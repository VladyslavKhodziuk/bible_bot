import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes, useLocation } from 'react-router-dom'
import { i18nUk, server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { Home } from './Home'

const dict = {
  ...i18nUk,
  'app.loading': 'Завантаження…',
  'app.error.generic': 'Щось пішло не так',
  'app.home.continue_title': 'Продовжити читання',
  'app.home.continue_plan': '{plan} · день {day} з {total}',
  'app.home.continue_position': '{book} {chapter}',
  'app.home.continue_cta': 'Продовжити',
  'app.home.verse_title': 'Вірш дня',
  'app.home.verse_bookmark': 'У закладки',
  'app.home.verse_bookmarked': 'У закладках',
  'app.home.verse_share': 'Поділитися',
  'app.home.wisdom_title': 'Роздум дня',
  'app.home.days_one': '{count} день зі Словом',
  'app.home.days_few': '{count} дні зі Словом',
  'app.home.days_many': '{count} днів зі Словом',
  'app.home.days_other': '{count} дня зі Словом',
}
const verse = { abbrev: 'jo', book_name: 'Івана', chapter: 3, verse: 16, text: 'Бо так Бог полюбив світ', translation: 'ua_ogienko', bookmark_id: null }
const wisdom = { abbrev: 'pr', book_name: 'Приповісті', chapter: 3, verse: 5, text: 'Надійся на Господа', translation: 'ua_ogienko', theme: 'trust', reflection: 'Довір шлях Богові.' }
const plan = { kind: 'plan', plan_id: 'nt_30', plan_name: 'НЗ за 30 днів', day: 4, total_days: 30, percent: 10, abbrev: 'mt', book_name: 'Матвія', chapter: 5 }
const position = { kind: 'position', abbrev: 'ps', book_name: 'Псалми', chapter: 23, verse: 4, translation: 'ua_ogienko' }

function mock(home: object) {
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/home', () => HttpResponse.json(home)),
  )
}
const Where = () => {
  const l = useLocation()
  return <p data-testid="where">{l.pathname + l.search}</p>
}
function renderHome() {
  render(
    <>
      <Home />
      <Routes>
        <Route path="*" element={<Where />} />
      </Routes>
    </>,
    { wrapper: (p) => <TestProviders {...p} route="/" /> },
  )
}

test('new user: verse and wisdom, no continue card, no AI entry', async () => {
  mock({ verse, wisdom, resume: null })
  renderHome()
  expect(await screen.findByText(/Бо так Бог полюбив світ/)).toBeInTheDocument()
  expect(screen.getByText('Довір шлях Богові.')).toBeInTheDocument()
  expect(screen.queryByText('Продовжити читання')).not.toBeInTheDocument()
  expect(screen.queryByText(/собесідник|pastor/i)).not.toBeInTheDocument()
})

test('days chip shows reading_days with plural form', async () => {
  mock({ verse, wisdom, resume: null })
  renderHome()
  expect(await screen.findByText('3 дні зі Словом')).toBeInTheDocument()
})

test('wisdom card hidden when the API has none', async () => {
  mock({ verse, wisdom: null, resume: null })
  renderHome()
  await screen.findByText(/Бо так Бог полюбив світ/)
  expect(screen.queryByText('Роздум дня')).not.toBeInTheDocument()
})

test('plan resume opens the chapter of today\'s reading', async () => {
  mock({ verse, wisdom, resume: plan })
  renderHome()
  expect(await screen.findByText('НЗ за 30 днів · день 4 з 30')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link', { name: /Продовжити/ }))
  expect(screen.getByTestId('where')).toHaveTextContent('/bible/read/mt/5')
})

test('position resume opens the saved verse', async () => {
  mock({ verse, wisdom, resume: position })
  renderHome()
  expect(await screen.findByText('Псалми 23')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link', { name: /Продовжити/ }))
  expect(screen.getByTestId('where')).toHaveTextContent('/bible/read/ps/23?v=4')
})

test('bookmark button posts the verse and flips to the saved state', async () => {
  mock({ verse, wisdom, resume: null })
  let body: unknown
  server.use(
    http.post('/api/bookmarks', async ({ request }) => {
      body = await request.json()
      return HttpResponse.json({ id: 7 }, { status: 201 })
    }),
  )
  renderHome()
  await userEvent.click(await screen.findByRole('button', { name: 'У закладки' }))
  await waitFor(() => expect(body).toMatchObject({ translation: 'ua_ogienko', abbrev: 'jo', chapter: 3, verse: 16 }))
})

test('already bookmarked verse shows the saved state and does not post again', async () => {
  mock({ verse: { ...verse, bookmark_id: 5 }, wisdom, resume: null })
  renderHome()
  expect(await screen.findByRole('button', { name: 'У закладках' })).toBeDisabled()
})

test('share button is hidden without VITE_BOT_URL', async () => {
  mock({ verse, wisdom, resume: null })
  renderHome()
  await screen.findByText(/Бо так Бог полюбив світ/)
  expect(screen.queryByRole('button', { name: 'Поділитися' })).not.toBeInTheDocument()
})

test('API error shows a retry screen', async () => {
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/home', () => HttpResponse.json({ error: 'x' }, { status: 500 })),
  )
  renderHome()
  await screen.findByText('Щось пішло не так')
  expect(screen.getByRole('alert')).toBeInTheDocument()
})

test('bookmark state follows fresh data: home is refetched after a bookmark change', async () => {
  let homeCalls = 0
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/home', () => {
      homeCalls += 1
      return HttpResponse.json({ verse: { ...verse, bookmark_id: homeCalls > 1 ? 7 : null }, wisdom, resume: null })
    }),
    http.post('/api/bookmarks', () => HttpResponse.json({ id: 7 }, { status: 201 })),
  )
  renderHome()
  await userEvent.click(await screen.findByRole('button', { name: 'У закладки' }))
  await waitFor(() => expect(homeCalls).toBe(2))
  expect(screen.getByRole('button', { name: 'У закладках' })).toBeDisabled()
})
