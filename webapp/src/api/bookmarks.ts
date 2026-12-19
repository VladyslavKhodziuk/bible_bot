import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

export type BookmarkOut = components['schemas']['BookmarkOut']
export type BookmarksOut = components['schemas']['BookmarksOut']
export type BookmarkIn = components['schemas']['BookmarkIn']

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export function useBookmarks() {
  return useQuery({ queryKey: ['bookmarks'], queryFn: () => apiFetch<BookmarksOut>('/api/bookmarks') })
}

// A bookmark changes the list and the marks inside open chapters.
function useBookmarkMutation<V>(fn: (v: V) => Promise<unknown>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => Promise.all([qc.invalidateQueries({ queryKey: ['bookmarks'] }), qc.invalidateQueries({ queryKey: ['chapter'] })]),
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
