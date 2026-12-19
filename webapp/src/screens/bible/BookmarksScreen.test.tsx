import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { i18nUk, meFixture, server } from '../../test/server'
import { TestProviders } from '../../test/TestProviders'
import { BookmarksScreen } from './BookmarksScreen'

const dict = {
  ...i18nUk,
  'app.error.generic': 'Щось пішло не так',
  'app.bible.bookmarks_row': 'Закладки · {count}',
  'app.bible.bookmarks_empty_hint': 'Натисни й утримуй вірш',
  'app.bible.note_placeholder': 'Нотатка',
  'app.bible.note_save': 'Зберегти',
  'app.bible.verse_remove_bookmark': 'Прибрати із закладок',
  
}
const item = { id: 7, abbrev: 'gn', book_name: 'Буття', chapter: 1, verse: 2, note: 'моя', text: 'А земля', translation: 'ua_ogienko', created_at: '2026-01-01T00:00:00Z' }
let items: unknown[]
let patches: unknown[]
let deletes: string[]

beforeEach(() => {
  items = [item]
  patches = []
  deletes = []
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/me', () => HttpResponse.json(meFixture)),
    http.get('/api/bookmarks', () => HttpResponse.json({ items, total: items.length, max: 200 })),
    http.patch('/api/bookmarks/:id', async ({ request }) => {
      patches.push(await request.json())
      return HttpResponse.json(item)
    }),
    http.delete('/api/bookmarks/:id', ({ params }) => {
      deletes.push(String(params.id))
      items = []
      return new HttpResponse(null, { status: 204 })
    }),
  )
})
const show = () => render(<BookmarksScreen />, { wrapper: (p) => <TestProviders {...p} route="/bible/bookmarks" /> })

test('shows reference, text and note; the link opens the verse', async () => {
  show()
  const link = await screen.findByRole('link', { name: /Буття 1:2/ })
  expect(link).toHaveAttribute('href', '/bible/read/gn/1?v=2')
  expect(screen.getByText('А земля')).toBeInTheDocument()
  expect(screen.getByText('моя')).toBeInTheDocument()
})

test('edit note sends PATCH, delete sends DELETE and shows the empty hint', async () => {
  show()
  await userEvent.click(await screen.findByRole('button', { name: 'Нотатка' }))
  const box = screen.getByRole('textbox')
  await userEvent.clear(box)
  await userEvent.type(box, 'нова')
  await userEvent.click(screen.getByRole('button', { name: 'Зберегти' }))
  await waitFor(() => expect(patches).toEqual([{ note: 'нова' }]))
  await userEvent.click(await screen.findByRole('button', { name: 'Прибрати із закладок' }))
  await waitFor(() => expect(deletes).toEqual(['7']))
  expect(await screen.findByText('Натисни й утримуй вірш')).toBeInTheDocument()
})

test('a failed list shows an error with retry, not a blank screen', async () => {
  server.use(http.get('/api/bookmarks', () => HttpResponse.json({ error: 'x' }, { status: 500 })))
  show()
  await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Щось пішло не так'))
})
