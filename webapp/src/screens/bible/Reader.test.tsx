import { StrictMode } from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { i18nUk, meFixture, server } from '../../test/server'
import { TestProviders } from '../../test/TestProviders'
import { BibleHome } from './BibleHome'
import { Reader } from './Reader'

const dict = {
  ...i18nUk,
  'app.error.generic': 'Щось пішло не так',
  'app.loading': 'Завантаження…',
  'app.bible.title': 'Біблія',
  'app.bible.translation': 'Переклад',
  'app.bible.verse_add_bookmark': 'В закладки',
  'app.bible.font_size': 'Розмір шрифту',
  'app.bible.prev': 'Назад',
  'app.bible.next': 'Далі',
  'app.bible.choose_chapter': 'Обери розділ',
  'app.bible.counter_close': 'Закрити',
  'app.bible.counter_progress_toast': 'День зі Словом зараховано',
  'app.bible.translation_missing_book': 'У цьому перекладі немає такої книги.',
  'app.bible.bookmarks_row': 'Закладки · {count}',
  'app.bible.search_placeholder': 'Пошук',
  'app.bible.ot': 'ЗЗ',
  'app.bible.nt': 'НЗ',
  'app.bible.chapters_one': '{count}',
  'app.bible.chapters_few': '{count}',
  'app.bible.chapters_many': '{count}',
  'app.bible.chapters_other': '{count}',
  'counter.onboarding': '<b>Лічильник</b> днів',
  'counter.milestones.7': 'Тиждень зі Словом',
  'counter.donate_addendum': 'Підтримай проєкт',
  'counter.daily_progress': 'Днів: {streak}',
  'translation_names.ua_ogienko': 'Огієнко',
  'translation_names.ua_khomenko': 'Хоменко',
}
const books = [
  { abbrev: 'gn', name: 'Буття', testament: 'ot', chapters: 50 },
  { abbrev: 'ex', name: 'Вихід', testament: 'ot', chapters: 40 },
]
const chapter = (abbrev: string, n: number, extra: object = {}) => ({
  abbrev,
  book_name: abbrev === 'gn' ? 'Буття' : 'Вихід',
  chapter: n,
  chapters_in_book: abbrev === 'gn' ? 50 : 40,
  translation: 'ua_ogienko',
  verses: Array.from({ length: 20 }, (_, i) => `Текст ${i + 1}`),
  bookmarks: {},
  prev: n > 1 ? { abbrev, chapter: n - 1 } : null,
  next: abbrev === 'gn' && n === 50 ? { abbrev: 'ex', chapter: 1 } : { abbrev, chapter: n + 1 },
  ...extra,
})

let reads: unknown[]
let gets: string[]
let readReply: () => Response
let explained: number
let me: typeof meFixture
let missingIn = ''
let booksFor: (tr: string) => typeof books
let marks: Record<string, number>

beforeEach(() => {
  reads = []
  gets = []
  explained = 0
  marks = {}
  me = { ...meFixture }
  readReply = () => HttpResponse.json({ reading_days: 1, chapters_read: 1, kind: null, milestone: null })
  booksFor = () => books
  missingIn = ''
  localStorage.clear()
  Element.prototype.scrollIntoView = vi.fn()
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/me', () => HttpResponse.json(me)),
    http.get('/api/bible/translations', () =>
      HttpResponse.json({ current: me.translation, items: [{ code: 'ua_ogienko', name_key: 'translation_names.ua_ogienko' }, { code: 'ua_khomenko', name_key: 'translation_names.ua_khomenko' }] }),
    ),
    http.get('/api/bible/:tr/books', ({ params }) => HttpResponse.json({ items: booksFor(String(params.tr)) })),
    http.get('/api/bible/:tr/:ab/:ch', ({ params }) => {
      if (missingIn === params.tr) return HttpResponse.json({ error: 'not_found' }, { status: 404 })
      gets.push(`${String(params.ab)}/${String(params.ch)}`)
      return HttpResponse.json(chapter(String(params.ab), Number(params.ch), { bookmarks: marks }))
    }),
    http.post('/api/bible/read', async ({ request }) => {
      reads.push(await request.json())
      return readReply()
    }),
    http.post('/api/me/counter/explained', () => {
      explained += 1
      return new HttpResponse(null, { status: 204 })
    }),
    http.get('/api/topics', () => HttpResponse.json([])),
    http.get('/api/bookmarks', () => HttpResponse.json({ items: [], total: 0, max: 200 })),
  )
})

function renderReader(route = '/bible/read/gn/1', strict = false) {
  const tree = (
    <Routes>
      <Route path="/bible/read/:abbrev/:chapter" element={<Reader />} />
      <Route path="/bible" element={<BibleHome />} />
    </Routes>
  )
  render(strict ? <StrictMode>{tree}</StrictMode> : tree, {
    wrapper: (p) => <TestProviders {...p} route={route} />,
  })
}

test('shows each verse on its own line and the bottom bar', async () => {
  renderReader()
  await screen.findByText('Текст 1')
  expect(screen.getByText('Текст 20')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Буття 1' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Буття 1/ })).toHaveAttribute('href', '/bible/book/gn')
  expect(screen.getByRole('button', { name: 'Назад' })).toBeDisabled()
  expect(screen.getByRole('link', { name: 'Далі' })).toHaveAttribute('href', '/bible/read/gn/2')
})

test('the arrow on gn 50 leads to ex 1', async () => {
  renderReader('/bible/read/gn/50')
  expect(await screen.findByRole('link', { name: 'Далі' })).toHaveAttribute('href', '/bible/read/ex/1')
})

test('POST read goes once per shown chapter, survives StrictMode, rerender and font change', async () => {
  renderReader('/bible/read/gn/1', true)
  await screen.findByText('Текст 1')
  await waitFor(() => expect(reads).toHaveLength(1))
  expect(reads[0]).toEqual({ translation: 'ua_ogienko', abbrev: 'gn', chapter: 1 })
  await userEvent.click(screen.getByRole('button', { name: 'Розмір шрифту' }))
  await waitFor(() => expect(gets).toContain('gn/2'))
  expect(reads).toHaveLength(1)
  await userEvent.click(screen.getByRole('link', { name: 'Далі' }))
  await waitFor(() => expect(reads).toHaveLength(2))
  expect(reads[1]).toMatchObject({ abbrev: 'gn', chapter: 2 })
})

test('prefetches the next chapter with GET only', async () => {
  renderReader()
  await waitFor(() => expect(gets).toContain('gn/2'))
  expect(reads).toHaveLength(1)
})

test('keeps reading when the read request fails', async () => {
  readReply = () => new HttpResponse(null, { status: 500 })
  renderReader()
  await screen.findByText('Текст 1')
  await waitFor(() => expect(reads).toHaveLength(1))
  expect(screen.getByText('Текст 1')).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('?v=16 scrolls to the verse and highlights it', async () => {
  renderReader('/bible/read/gn/1?v=16')
  const verse = await screen.findByText('Текст 16')
  await waitFor(() => expect(Element.prototype.scrollIntoView).toHaveBeenCalled())
  expect(verse.closest('p')).toHaveClass('reader__verse--hit')
  expect(screen.getByText('Текст 15').closest('p')).not.toHaveClass('reader__verse--hit')
})

test('Aa cycles the font size and stores the step', async () => {
  renderReader()
  await screen.findByText('Текст 1')
  const list = screen.getByTestId('verses')
  expect(list).toHaveStyle({ fontSize: '17px' })
  await userEvent.click(screen.getByRole('button', { name: 'Розмір шрифту' }))
  expect(list).toHaveStyle({ fontSize: '19px' })
  expect(localStorage.getItem('bible.fontStep')).toBe('2')
})

test('changing translation PATCHes settings and redraws', async () => {
  let patched: unknown
  server.use(
    http.patch('/api/me/settings', async ({ request }) => {
      patched = await request.json()
      me = { ...me, translation: 'ua_khomenko' }
      return HttpResponse.json(me)
    }),
  )
  renderReader()
  await screen.findByText('Текст 1')
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Переклад' }), 'ua_khomenko')
  await waitFor(() => expect(patched).toEqual({ translation: 'ua_khomenko' }))
  await waitFor(() => expect(reads).toHaveLength(2))
  expect(reads[1]).toMatchObject({ translation: 'ua_khomenko' })
})

test('a book missing in the new translation leads to /bible with a hint', async () => {
  booksFor = (tr) => (tr === 'ua_khomenko' ? [books[1]] : books)
  missingIn = 'ua_khomenko'
  server.use(
    http.patch('/api/me/settings', () => {
      me = { ...me, translation: 'ua_khomenko' }
      return HttpResponse.json(me)
    }),
  )
  renderReader()
  await screen.findByText('Текст 1')
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Переклад' }), 'ua_khomenko')
  expect(await screen.findByText('У цьому перекладі немає такої книги.')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Біблія' })).toBeInTheDocument()
})

test('onboarding card shows once, closing calls explained', async () => {
  readReply = () => HttpResponse.json({ reading_days: 1, chapters_read: 1, kind: 'onboarding', milestone: null })
  renderReader('/bible/read/gn/1', true)
  expect(await screen.findByText('Лічильник днів')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link', { name: 'Далі' }))
  await waitFor(() => expect(reads).toHaveLength(2))
  expect(screen.getAllByText('Лічильник днів')).toHaveLength(1)
  await userEvent.click(screen.getByRole('button', { name: 'Закрити' }))
  await waitFor(() => expect(explained).toBe(1))
  expect(screen.queryByText('Лічильник днів')).not.toBeInTheDocument()
})

test('milestone card has no donate button', async () => {
  readReply = () => HttpResponse.json({ reading_days: 7, chapters_read: 7, kind: 'milestone', milestone: 7 })
  renderReader()
  expect(await screen.findByText(/Тиждень зі Словом/)).toBeInTheDocument()
  expect(screen.getAllByRole('button').map((b) => b.getAttribute('aria-label'))).not.toContain('Підтримати')
  await userEvent.click(screen.getByRole('button', { name: 'Закрити' }))
  expect(explained).toBe(0)
})

test('progress shows a short status, null shows nothing', async () => {
  readReply = () => HttpResponse.json({ reading_days: 4, chapters_read: 4, kind: 'progress', milestone: null })
  renderReader()
  expect(await screen.findByText(/День зі Словом зараховано/)).toBeInTheDocument()
})

test('null kind shows no card or status', async () => {
  renderReader()
  await waitFor(() => expect(reads).toHaveLength(1))
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Закрити' })).not.toBeInTheDocument()
})

test('shows an error with retry when /api/me fails', async () => {
  server.use(http.get('/api/me', () => new HttpResponse(null, { status: 500 })))
  renderReader()
  expect(await screen.findByRole('alert')).toBeInTheDocument()
})

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

test('a long press on a verse opens the sheet and highlights it; a short tap does not', async () => {
  renderReader()
  const verse = (await screen.findByText('Текст 3')).closest('p')!
  fireEvent.pointerDown(verse, { clientX: 5, clientY: 5 })
  fireEvent.pointerUp(verse)
  await wait(600)
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  fireEvent.pointerDown(verse, { clientX: 5, clientY: 5 })
  await wait(600)
  expect(await screen.findByRole('dialog')).toBeInTheDocument()
  expect(verse).toHaveClass('reader__verse--sel')
})

test('scrolling (pointer moves) cancels the long press', async () => {
  renderReader()
  const verse = (await screen.findByText('Текст 3')).closest('p')!
  fireEvent.pointerDown(verse, { clientX: 5, clientY: 5 })
  fireEvent.pointerMove(verse, { clientX: 5, clientY: 60 })
  await wait(600)
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

test('a bookmarked verse is marked with 🔖', async () => {
  marks = { '3': 11 }
  renderReader()
  const verse = (await screen.findByText('Текст 3')).closest('p')!
  expect(verse).toHaveTextContent('🔖')
  expect(screen.getByText('Текст 4').closest('p')).not.toHaveTextContent('🔖')
})

test('shows a loading status while the first chapter loads', async () => {
  server.use(http.get('/api/bible/:tr/:ab/:ch', async () => (await delay(200), HttpResponse.json(chapter('gn', 1)))))
  renderReader()
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Завантаження'))
})
