import { renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { useT } from './useT'

test('useT substitutes vars and shows [key] when missing', async () => {
  server.use(http.get('/api/i18n/:lang', () => HttpResponse.json({ 'a.hello': 'Hi, {name}! {n}' })))
  const { result } = renderHook(() => useT(), { wrapper: TestProviders })
  await waitFor(() => expect(result.current('a.hello', { name: 'Ann', n: 2 })).toBe('Hi, Ann! 2'))
  expect(result.current('no.such')).toBe('[no.such]')
})
