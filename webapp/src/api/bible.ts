import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

type S = components['schemas']
export type TranslationOut = S['TranslationOut']
export type TranslationsOut = S['TranslationsOut']
export type BookOut = S['BookOut']
export type ChapterOut = S['ChapterOut']
export type ReadIn = S['ReadIn']
export type ReadOut = S['ReadOut']
export type SearchOut = S['SearchOut']

const chapterOptions = (translation: string, abbrev: string, chapter: number) => ({
  queryKey: ['chapter', translation, abbrev, chapter],
  queryFn: () => apiFetch<ChapterOut>(`/api/bible/${translation}/${abbrev}/${chapter}`),
  staleTime: 5 * 60_000,
})

export function useTranslations() {
  return useQuery({
    queryKey: ['translations'],
    queryFn: () => apiFetch<TranslationsOut>('/api/bible/translations'),
    staleTime: Infinity,
  })
}

export function useBooks(translation: string) {
  return useQuery({
    queryKey: ['books', translation],
    queryFn: async () => (await apiFetch<{ items: BookOut[] }>(`/api/bible/${translation}/books`)).items,
    staleTime: Infinity,
  })
}

export function useChapter(translation: string, abbrev: string, chapter: number) {
  return useQuery(chapterOptions(translation, abbrev, chapter))
}

export function prefetchChapter(qc: QueryClient, translation: string, abbrev: string, chapter: number) {
  return qc.prefetchQuery(chapterOptions(translation, abbrev, chapter))
}

export function useMarkRead() {
  return useMutation({
    mutationFn: (body: Omit<ReadIn, 'verse'> & { verse?: number }) =>
      apiFetch<ReadOut>('/api/bible/read', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
  })
}

export function useSearch(q: string, translation: string, testament: 'ot' | 'nt' | null) {
  const params = new URLSearchParams({ q, translation })
  if (testament) params.set('testament', testament)
  return useQuery({
    queryKey: ['search', q, translation, testament],
    queryFn: ({ signal }) => apiFetch<SearchOut>(`/api/bible/search?${params}`, { signal }),
    enabled: q.length >= 2 && translation !== '',
  })
}

export function useExplainCounter() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiFetch<void>('/api/me/counter/explained', { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['me'] }),
  })
}
