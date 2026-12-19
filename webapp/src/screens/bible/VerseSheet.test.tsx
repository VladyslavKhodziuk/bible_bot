import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { i18nUk, meFixture, server } from '../../test/server'
import { TestProviders } from '../../test/TestProviders'
import type { ChapterOut } from '../../api/bible'
import { VerseSheet } from './VerseSheet'

const sdk = vi.hoisted(() => ({ haptic: vi.fn(), open: vi.fn() }))
vi.mock('@telegram-apps/sdk-react', () => ({
  hapticFeedback: { notificationOccurred: sdk.haptic },
  openTelegramLink: sdk.open,
}))

const dict = {
  ...i18nUk,
  'app.error.generic': 'Щось пішло не так',
  'app.bible.verse_add_bookmark': 'В закладки',
  'app.bible.verse_remove_bookmark': 'Прибрати із закладок',
  'app.bible.verse_copy': 'Копіювати',
  'app.bible.verse_share': 'Поділитись',
  'app.bible.note_placeholder': 'Нотатка',
  'app.bible.note_save': 'Зберегти',
  'app.bible.copied': 'Скопійовано',
  'app.bible.bookmark_saved': 'Закладку збережено',
  'app.bible.bookmark_limit': 'Ліміт закладок: {max}',
  'app.bible.counter_close': 'Закрити',
}
const chap = (bookmarks: Record<string, number> = {}): ChapterOut => ({
  abbrev: 'gn',
  book_name: 'Буття',
  chapter: 1,
  chapters_in_book: 50,
  translation: 'ua_ogienko',
  verses: ['Спочатку', 'А земля'],
  bookmarks,
  prev: null,
  next: null,
})

let posts: unknown[]
let patches: unknown[]
let deletes: string[]
let onClose: () => void

beforeEach(() => {
  posts = []
  patches = []
  deletes = []
  onClose = vi.fn()
  sdk.haptic.mockReset()
  sdk.open.mockReset()
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/me', () => HttpResponse.json(meFixture)),
    http.get('/api/bookmarks', () =>
      HttpResponse.json({ items: [{ id: 7, abbrev: 'gn', book_name: 'Буття', chapter: 1, verse: 2, note: 'стара', text: 'А земля', translation: 'ua_ogienko', created_at: '2026-01-01T00:00:00Z' }], total: 1, max: 200 }),
    ),
    http.post('/api/bookmarks', async ({ request }) => {
      posts.push(await request.json())
      await new Promise((r) => setTimeout(r, 30))
      return HttpResponse.json({ id: 9 }, { status: 201 })
    }),
    http.patch('/api/bookmarks/:id', async ({ request }) => {
      patches.push(await request.json())
      return HttpResponse.json({ id: 7 })
    }),
    http.delete('/api/bookmarks/:id', ({ params }) => {
      deletes.push(String(params.id))
      return new HttpResponse(null, { status: 204 })
    }),
  )
})

const open = (verse = 1, c = chap()) =>
  render(<VerseSheet chap={c} verse={verse} onClose={onClose} />, { wrapper: (p) => <TestProviders {...p} /> })

test('add: one POST with the translation even on a double tap, haptic, saved message', async () => {
  open()
  const add = await screen.findByRole('button', { name: 'В закладки' })
  await userEvent.dblClick(add)
  await waitFor(() => expect(posts).toHaveLength(1))
  expect(posts[0]).toEqual({ translation: 'ua_ogienko', abbrev: 'gn', chapter: 1, verse: 1, note: null })
  expect(await screen.findByText('Закладку збережено')).toBeInTheDocument()
  expect(sdk.haptic).toHaveBeenCalledWith('success')
})

test('a note over 500 characters is not sent', async () => {
  open()
  await userEvent.click(await screen.findByRole('textbox'))
  await userEvent.paste('x'.repeat(501))
  expect(screen.getByText('501/500')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'В закладки' })).toBeDisabled()
})

test('bookmarked verse: remove sends DELETE, note is edited with PATCH', async () => {
  open(2, chap({ '2': 7 }))
  const box = await screen.findByDisplayValue('стара')
  await userEvent.clear(box)
  await userEvent.click(screen.getByRole('button', { name: 'Зберегти' }))
  await waitFor(() => expect(patches).toEqual([{ note: null }]))
  await userEvent.click(screen.getByRole('button', { name: 'Прибрати із закладок' }))
  await waitFor(() => expect(deletes).toEqual(['7']))
})

test('copy writes "ref — text" and says so', async () => {
  const writeText = vi.fn().mockResolvedValue(undefined)
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
  open()
  await userEvent.click(await screen.findByRole('button', { name: 'Копіювати' }))
  expect(writeText).toHaveBeenCalledWith('Буття 1:1 — Спочатку')
  expect(await screen.findByText('Скопійовано')).toBeInTheDocument()
})

test('no share button without VITE_BOT_URL', async () => {
  open()
  await screen.findByRole('button', { name: 'Копіювати' })
  expect(screen.queryByRole('button', { name: 'Поділитись' })).not.toBeInTheDocument()
})

test('copy does not throw when clipboard is missing', async () => {
  Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true })
  open()
  await userEvent.click(await screen.findByRole('button', { name: 'Копіювати' }))
  expect(await screen.findByText('Щось пішло не так')).toBeInTheDocument()
})

test('share opens an encoded t.me/share/url link', async () => {
  vi.stubEnv('VITE_BOT_URL', 'https://t.me/x_bot')
  open()
  await userEvent.click(await screen.findByRole('button', { name: 'Поділитись' }))
  const url = String(sdk.open.mock.calls[0]?.[0])
  expect(url.startsWith('https://t.me/share/url?url=')).toBe(true)
  expect(url.endsWith(`&text=${encodeURIComponent('Буття 1:1 — Спочатку')}`)).toBe(true)
})

afterEach(() => vi.unstubAllEnvs())

test('409 limit shows the localized message with max from detail', async () => {
  server.use(http.post('/api/bookmarks', () => HttpResponse.json({ error: 'limit_exceeded', detail: '200' }, { status: 409 })))
  open()
  await userEvent.click(await screen.findByRole('button', { name: 'В закладки' }))
  expect(await screen.findByText('Ліміт закладок: 200')).toBeInTheDocument()
  expect(sdk.haptic).not.toHaveBeenCalled()
})

test('the close button calls onClose', async () => {
  open()
  await userEvent.click(await screen.findByRole('button', { name: 'Закрити' }))
  expect(onClose).toHaveBeenCalledTimes(1)
})
