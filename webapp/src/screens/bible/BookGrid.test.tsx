import { render, screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { i18nUk, server } from '../../test/server'
import { TestProviders } from '../../test/TestProviders'
import { BibleHome } from './BibleHome'
import { BookGrid } from './BookGrid'

const dict = {
  ...i18nUk,
  'app.bible.choose_chapter': 'Обери розділ',
  'app.bible.translation_missing_book': 'У цьому перекладі немає такої книги.',
  'app.bible.title': 'Біблія',
}

function renderGrid(abbrev: string) {
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/bible/:tr/books', () => HttpResponse.json({ items: [{ abbrev: 'gn', name: 'Буття', testament: 'ot', chapters: 50 }] })),
    http.get('/api/topics', () => HttpResponse.json([])),
    http.get('/api/bookmarks', () => HttpResponse.json([])),
  )
  render(
    <Routes>
      <Route path="/bible/book/:abbrev" element={<BookGrid />} />
      <Route path="/bible" element={<BibleHome />} />
    </Routes>,
    { wrapper: (p) => <TestProviders {...p} route={`/bible/book/${abbrev}`} /> },
  )
}

test('one button per chapter, each opens the reader', async () => {
  renderGrid('gn')
  expect(await screen.findByRole('heading', { name: 'Буття' })).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: /^\d+$/ })).toHaveLength(50)
  expect(screen.getByRole('link', { name: '50' })).toHaveAttribute('href', '/bible/read/gn/50')
})

test('an unknown book leads to /bible with a hint', async () => {
  renderGrid('zz')
  expect(await screen.findByText('У цьому перекладі немає такої книги.')).toBeInTheDocument()
})
