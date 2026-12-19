import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

export type BookmarkOut = components['schemas']['BookmarkOut']
type BookmarksOut = components['schemas']['BookmarksOut']
type BookmarkIn = components['schemas']['BookmarkIn']

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export function useBookmarks() {
  return useQuery({ queryKey: ['bookmarks'], queryFn: () => apiFetch<BookmarksOut>('/api/bookmarks') })
}

// A bookmark changes the list, the marks inside open chapters and the verse-of-the-day button on Home.
function useBookmarkMutation<V>(fn: (v: V) => Promise<unknown>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => Promise.all(['bookmarks', 'chapter', 'home'].map((k) => qc.invalidateQueries({ queryKey: [k] }))),
  })
}

export function useAddBookmark() {
  return useBookmarkMutation((b: BookmarkIn) => apiFetch<BookmarkOut>('/api/bookmarks', json('POST', b)))
}

export function useUpdateNote() {
  return useBookmarkMutation(({ id, note }: { id: number; note: string | null }) =>
    apiFetch<BookmarkOut>(`/api/bookmarks/${id}`, json('PATCH', { note })),
  )
}

export function useRemoveBookmark() {
  return useBookmarkMutation((id: number) => apiFetch<void>(`/api/bookmarks/${id}`, { method: 'DELETE' }))
}
