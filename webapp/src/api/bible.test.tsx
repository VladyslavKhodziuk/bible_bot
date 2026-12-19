import { renderHook, waitFor, act } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { useSearch, useChapter } from './bible'
import { useUpdateTranslation } from './me'
import { useTopic } from './topics'

test('useSearch does not fetch for queries shorter than 2 chars', async () => {
  let calls = 0
  server.use(http.get('/api/bible/search', () => (calls++, HttpResponse.json({ items: [], total: 0, truncated: false }))))
  const { result } = renderHook(() => useSearch('a', 'ru_synodal', null), { wrapper: TestProviders })
  await new Promise((r) => setTimeout(r, 30))
  expect(result.current.fetchStatus).toBe('idle')
  expect(calls).toBe(0)
})

test('useSearch does not fetch with an empty translation', async () => {
  const { result } = renderHook(() => useSearch('свет', '', null), { wrapper: TestProviders })
  await new Promise((r) => setTimeout(r, 30))
  expect(result.current.fetchStatus).toBe('idle')
})

test('useSearch sends q, translation and testament', async () => {
  let url = ''
  server.use(
    http.get('/api/bible/search', ({ request }) => {
      url = request.url
      return HttpResponse.json({ items: [], total: 0, truncated: false })
    }),
  )
  const { result } = renderHook(() => useSearch('свет', 'ru_synodal', 'ot'), { wrapper: TestProviders })
  await waitFor(() => expect(result.current.isSuccess).toBe(true))
  const p = new URL(url).searchParams
  expect([p.get('q'), p.get('translation'), p.get('testament')]).toEqual(['свет', 'ru_synodal', 'ot'])
})

test('useChapter requests the chapter path', async () => {
  let path = ''
  server.use(http.get('/api/bible/:tr/:ab/:ch', ({ request }) => ((path = new URL(request.url).pathname), HttpResponse.json({ verses: [] }))))
  const { result } = renderHook(() => useChapter('ru_synodal', 'gn', 1), { wrapper: TestProviders })
  await waitFor(() => expect(result.current.isSuccess).toBe(true))
  expect(path).toBe('/api/bible/ru_synodal/gn/1')
})

test('useUpdateTranslation PATCHes settings', async () => {
  let body: unknown
  server.use(http.patch('/api/me/settings', async ({ request }) => ((body = await request.json()), HttpResponse.json({}))))
  const { result } = renderHook(() => useUpdateTranslation(), { wrapper: TestProviders })
  await act(() => result.current.mutateAsync('en_kjv'))
  expect(body).toEqual({ translation: 'en_kjv' })
})

test('useUpdateTranslation refetches topic verses', async () => {
  let calls = 0
  server.use(
    http.get('/api/topics/:id', () => (calls++, HttpResponse.json({ verses: [] }))),
    http.patch('/api/me/settings', () => HttpResponse.json({})),
  )
  const { result } = renderHook(() => ({ topic: useTopic('faith'), upd: useUpdateTranslation() }), { wrapper: TestProviders })
  await waitFor(() => expect(result.current.topic.isSuccess).toBe(true))
  await act(() => result.current.upd.mutateAsync('en_kjv'))
  await waitFor(() => expect(calls).toBe(2))
})
