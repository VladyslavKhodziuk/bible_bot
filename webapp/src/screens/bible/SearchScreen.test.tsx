import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes, useLocation } from 'react-router-dom'
import { i18nUk, server } from '../../test/server'
import { TestProviders } from '../../test/TestProviders'
import { SearchScreen } from './SearchScreen'

const dict = {
  ...i18nUk,
  'app.error.generic': 'Щось пішло не так',
  'app.error.retry': 'Повторити',
  'app.bible.search_placeholder': 'Пошук за словом',
  'app.bible.search_all': 'Вся Біблія',
  'app.bible.ot': 'Старий Заповіт',
  'app.bible.nt': 'Новий Заповіт',
  'app.bible.search_found': 'Знайдено: {count}',
  'app.bible.search_truncated': 'Показано перші результати.',
  'app.bible.search_empty': 'Нічого не знайдено',
  'app.bible.search_min': 'Введи щонайменше 2 символи',
}
const hit = { abbrev: 'jo', book_name: 'Івана', chapter: 3, verse: 16, text: 'Бог так полюбив світ', match_start: 8, match_len: 7 }
const calls: URLSearchParams[] = []

function mock(out: object | number = { items: [hit], total: 1, truncated: false }) {
  calls.length = 0
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/bible/search', ({ request }) => {
      calls.push(new URL(request.url).searchParams)
      return typeof out === 'number' ? HttpResponse.json({ error: 'x' }, { status: out }) : HttpResponse.json(out)
    }),
  )
}

const Where = () => {
  const l = useLocation()
  return <p data-testid="where">{l.pathname + l.search}</p>
}
function renderSearch() {
  render(
    <Routes>
      <Route path="/bible/search" element={<SearchScreen />} />
      <Route path="*" element={<Where />} />
    </Routes>,
    { wrapper: (p) => <TestProviders {...p} route="/bible/search" /> },
  )
}
const type = (text: string) => userEvent.type(screen.getByRole('searchbox'), text)
const wait = (ms: number) => act(() => new Promise((r) => setTimeout(r, ms)))

test('debounces typing into one request, highlights the match, shows count', async () => {
  mock()
  renderSearch()
  await screen.findByRole('searchbox')
  await type('любов')
  expect(calls).toHaveLength(0)
  expect(await screen.findByText('Знайдено: 1')).toBeInTheDocument()
  expect(calls).toHaveLength(1)
  expect(calls[0].get('q')).toBe('любов')
  expect(calls[0].get('translation')).toBe('ua_ogienko')
  expect(screen.getByText('Івана 3:16')).toBeInTheDocument()
  expect(document.querySelector('mark')?.textContent).toBe('полюбив')
})

test('a 1-char query sends nothing and shows the hint', async () => {
  mock()
  renderSearch()
  await screen.findByRole('searchbox')
  await type('н')
  await wait(500)
  expect(calls).toHaveLength(0)
  expect(screen.getByText('Введи щонайменше 2 символи')).toBeInTheDocument()
})

test('testament chips change the testament param', async () => {
  mock()
  renderSearch()
  await screen.findByRole('searchbox')
  await type('не')
  await screen.findByText('Знайдено: 1')
  await userEvent.click(screen.getByRole('button', { name: 'Старий Заповіт' }))
  await screen.findByText('Знайдено: 1')
  expect(calls.at(-1)?.get('testament')).toBe('ot')
  expect(screen.getByRole('button', { name: 'Старий Заповіт' })).toHaveAttribute('aria-pressed', 'true')
})

test('truncated shows the hint, empty shows the empty state', async () => {
  mock({ items: [hit], total: 200, truncated: true })
  renderSearch()
  await screen.findByRole('searchbox')
  await type('не')
  expect(await screen.findByText('Показано перші результати.')).toBeInTheDocument()
})

test('empty result', async () => {
  mock({ items: [], total: 0, truncated: false })
  renderSearch()
  await screen.findByRole('searchbox')
  await type('не')
  expect(await screen.findByText('Нічого не знайдено')).toBeInTheDocument()
})

test('tap on a hit opens the verse', async () => {
  mock()
  renderSearch()
  await screen.findByRole('searchbox')
  await type('не')
  await userEvent.click(await screen.findByRole('link', { name: /Івана 3:16/ }))
  expect(screen.getByTestId('where')).toHaveTextContent('/bible/read/jo/3?v=16')
})

test('API error shows a message with retry', async () => {
  mock(500)
  renderSearch()
  await screen.findByRole('searchbox')
  await type('не')
  expect(await screen.findByText('Щось пішло не так')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Повторити' })).toBeInTheDocument()
})

test('results disappear at once when the query drops below 2 characters', async () => {
  mock()
  renderSearch()
  await type('любов')
  expect(await screen.findByText('Знайдено: 1')).toBeInTheDocument()
  await userEvent.clear(screen.getByRole('searchbox'))
  await userEvent.type(screen.getByRole('searchbox'), 'л')
  expect(screen.queryByText('Знайдено: 1')).not.toBeInTheDocument()
  expect(screen.getByText('Введи щонайменше 2 символи')).toBeInTheDocument()
})

test('shows an error when /api/me fails', async () => {
  mock()
  server.use(http.get('/api/me', () => HttpResponse.json({}, { status: 500 })))
  renderSearch()
  expect(await screen.findByRole('alert')).toBeInTheDocument()
})
