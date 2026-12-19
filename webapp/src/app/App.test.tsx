import { render, screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { vi } from 'vitest'
import { server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { App } from './App'

test('App shows greeting with first_name from /api/me', async () => {
  server.use(
    http.get('/api/home', () =>
      HttpResponse.json({
        verse: { abbrev: 'jo', book_name: 'Івана', chapter: 3, verse: 16, text: 'x', translation: 'ua_ogienko', bookmark_id: null },
        wisdom: null,
        resume: null,
      }),
    ),
  )
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-12-18T12:00:00Z') }) // 13:00 Kyiv -> day
  render(<App />, { wrapper: TestProviders })
  expect(await screen.findByRole('heading', { name: 'Добрий день, Олексій' })).toBeInTheDocument()
  vi.useRealTimers()
})
