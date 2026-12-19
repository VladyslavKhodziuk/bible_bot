import { renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { meFixture, server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { useMe } from './me'

test('useMe sets <html lang> to the user language (screen readers)', async () => {
  document.documentElement.lang = 'uk'
  server.use(http.get('/api/me', () => HttpResponse.json({ ...meFixture, lang: 'es' })))
  const { result } = renderHook(() => useMe(), { wrapper: TestProviders })
  await waitFor(() => expect(result.current.isSuccess).toBe(true))
  expect(document.documentElement.lang).toBe('es')
})
