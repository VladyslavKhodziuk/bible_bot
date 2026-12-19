import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes, useLocation } from 'react-router-dom'
import { i18nUk, server } from '../../test/server'
import { TestProviders } from '../../test/TestProviders'
import { BibleHome } from './BibleHome'

const dict = {
  ...i18nUk,
  'app.error.generic': 'Щось пішло не так',
  'app.bible.title': 'Біблія',
  'app.bible.search_placeholder': 'Пошук за словом',
  'app.bible.bookmarks_row': 'Закладки · {count}',
  'app.bible.ot': 'Старий Заповіт',
  'app.bible.nt': 'Новий Заповіт',
  'app.bible.dc_title': 'Другоканонічні книги',
  'app.bible.chapters_one': '{count} розділ',
  'app.bible.chapters_few': '{count} розділи',
  'app.bible.chapters_many': '{count} розділів',
  'app.bible.chapters_other': '{count} розділу',
}
const book = (abbrev: string, name: string, testament: string, chapters: number) => ({ abbrev, name, testament, chapters })
const topics = Array.from({ length: 12 }, (_, i) => ({ id: `t${i}`, name: `Тема ${i}`, emoji: '🙏' }))

function mock(books: ReturnType<typeof book>[]) {
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/bible/:tr/books', () => HttpResponse.json({ items: books })),
    http.get('/api/topics', () => HttpResponse.json(topics)),
    http.get('/api/bookmarks', () => HttpResponse.json({ items: [{ id: 1 }, { id: 2 }], total: 2, max: 200 })),
  )
}

const Where = () => <p data-testid="where">{useLocation().pathname}</p>
function renderHome() {
  render(
    <>
      <BibleHome />
      <Routes>
        <Route path="*" element={<Where />} />
      </Routes>
    </>,
    { wrapper: (p) => <TestProviders {...p} route="/bible" /> },
  )
}

test('renders search, 12 topics, bookmarks row and books with plural chapters', async () => {
  mock([book('gn', 'Буття', 'ot', 50), book('ex', 'Вихід', 'ot', 2), book('tb', 'Товит', 'dc', 14), book('mt', 'Матвій', 'nt', 28)])
  renderHome()
  await screen.findByText('Буття')
  expect(screen.getByRole('link', { name: 'Пошук за словом' })).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: /Тема/ })).toHaveLength(12)
  expect(screen.getByRole('link', { name: /Закладки · 2/ })).toBeInTheDocument()
  expect(screen.getByText('50 розділів')).toBeInTheDocument()
  expect(screen.getByText('2 розділи')).toBeInTheDocument()
  expect(screen.getByText('Другоканонічні книги')).toBeInTheDocument()
  expect(screen.getByText('Товит')).toBeInTheDocument()
  expect(screen.queryByText('Матвій')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Новий Заповіт' }))
  expect(screen.getByText('Матвій')).toBeInTheDocument()
  expect(screen.queryByText('Буття')).not.toBeInTheDocument()
})

test('no dc subtitle without dc books; missing OT disables its segment and selects NT', async () => {
  mock([book('mt', 'Матвій', 'nt', 28)])
  renderHome()
  await screen.findByText('Матвій')
  expect(screen.getByRole('button', { name: 'Старий Заповіт' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Новий Заповіт' })).toHaveAttribute('aria-pressed', 'true')
  expect(screen.queryByText('Другоканонічні книги')).not.toBeInTheDocument()
})

test('taps navigate: book, search, topic', async () => {
  mock([book('gn', 'Буття', 'ot', 50)])
  renderHome()
  await userEvent.click(await screen.findByRole('link', { name: /Буття/ }))
  expect(screen.getByTestId('where')).toHaveTextContent('/bible/book/gn')
  await userEvent.click(screen.getByRole('link', { name: 'Пошук за словом' }))
  expect(screen.getByTestId('where')).toHaveTextContent('/bible/search')
  await userEvent.click(screen.getByRole('link', { name: 'Тема 3' }))
  expect(screen.getByTestId('where')).toHaveTextContent('/bible/topic/t3')
})

test('tap targets use the 44px token', async () => {
  mock([book('gn', 'Буття', 'ot', 50)])
  renderHome()
  const row = await screen.findByRole('link', { name: /Буття/ })
  expect(row.className).toContain('tap')
  expect(within(row).getByText('Буття')).toBeInTheDocument()
})

test('shows an error with retry when /api/me fails', async () => {
  server.use(http.get('/api/me', () => HttpResponse.json({}, { status: 500 })))
  renderHome()
  expect(await screen.findByRole('alert')).toBeInTheDocument()
  expect(screen.getByRole('button')).toBeInTheDocument()
})

test('shows an error when the books request fails', async () => {
  mock([])
  server.use(http.get('/api/bible/:tr/books', () => HttpResponse.json({}, { status: 500 })))
  renderHome()
  expect(await screen.findByRole('alert')).toBeInTheDocument()
})

test('a topics failure degrades silently', async () => {
  mock([book('gn', 'Буття', 'ot', 50)])
  server.use(http.get('/api/topics', () => HttpResponse.json({}, { status: 500 })))
  renderHome()
  expect(await screen.findByText('Буття')).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})
