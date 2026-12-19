import { renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server, meFixture } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { useT } from './useT'

test('useT substitutes vars and shows [key] when missing', async () => {
  server.use(http.get('/api/i18n/:lang', () => HttpResponse.json({ 'a.hello': 'Hi, {name}! {n}' })))
  const { result } = renderHook(() => useT(), { wrapper: TestProviders })
  await waitFor(() => expect(result.current('a.hello', { name: 'Ann', n: 2 })).toBe('Hi, Ann! 2'))
  expect(result.current('no.such')).toBe('[no.such]')
})

test('useT loads no dictionary before me and returns empty strings', async () => {
  const langs: string[] = []
  server.use(
    http.get('/api/me', async () => {
      await new Promise((r) => setTimeout(r, 50))
      return HttpResponse.json({ ...meFixture, lang: 'en' })
    }),
    http.get('/api/i18n/:lang', ({ params }) => {
      langs.push(String(params.lang))
      return HttpResponse.json({ 'a.k': 'V' })
    }),
  )
  const { result } = renderHook(() => useT(), { wrapper: TestProviders })
  expect(result.current('a.k')).toBe('')
  await waitFor(() => expect(result.current('a.k')).toBe('V'))
  expect(langs).toEqual(['en'])
})
