import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

type S = components['schemas']
export type PrayerOut = S['PrayerOut']
export type PrayerTodayOut = S['PrayerTodayOut']
export type AmenOut = S['AmenOut']
export type PrayerTopicsOut = S['PrayerTopicsOut']
export type PrayerTopicCardOut = S['PrayerTopicCardOut']
export type PrayerFavoritesOut = S['PrayerFavoritesOut']
export type PrayerRequestOut = S['PrayerRequestOut']
export type PrayerRequestsOut = S['PrayerRequestsOut']
export type PrayerTag = NonNullable<PrayerRequestOut['tag']>
export const PRAYER_TAGS: PrayerTag[] = ['family', 'work', 'health', 'gratitude']

export type RequestBody = { title: string; text: string | null; tag: PrayerTag | null }
export type RequestPatch = Partial<RequestBody> & { answered?: boolean }

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
})

export const usePrayerToday = () =>
  useQuery({ queryKey: ['prayer-today'], queryFn: () => apiFetch<PrayerTodayOut>('/api/prayers/today') })

export const useTopics = () =>
  useQuery({ queryKey: ['prayer-topics'], queryFn: () => apiFetch<PrayerTopicsOut>('/api/prayers/topics') })

export const fetchTopicCard = (id: string, other?: string) =>
  apiFetch<PrayerTopicCardOut>(`/api/prayers/topics/${id}${other ? `?random=true&exclude=${encodeURIComponent(other)}` : ''}`)

export const fetchRandomPrayer = (exclude?: string) =>
  apiFetch<PrayerOut>(`/api/prayers/random${exclude ? `?exclude=${encodeURIComponent(exclude)}` : ''}`)

export const useTopicCard = (id: string) =>
  useQuery({ queryKey: ['prayer-topic', id], queryFn: () => fetchTopicCard(id) })

export const useFavorites = () =>
  useQuery({ queryKey: ['prayer-favorites'], queryFn: () => apiFetch<PrayerFavoritesOut>('/api/prayers/favorites') })

export const useRequests = () =>
  useQuery({ queryKey: ['prayer-requests'], queryFn: () => apiFetch<PrayerRequestsOut>('/api/prayers/requests') })

function useInvalidating<V, R>(fn: (v: V) => Promise<R>, keys: string[]) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => Promise.all(keys.map((k) => qc.invalidateQueries({ queryKey: [k] }))),
  })
}

// "Amen" moves the day counter shown in /api/me and on Home.
export const useAmen = () =>
  useInvalidating(() => apiFetch<AmenOut>('/api/prayers/amen', json('POST')), ['prayer-today', 'me', 'home'])

export const useSetFavorite = () =>
  useInvalidating(
    (v: { id: string; on: boolean }) =>
      apiFetch<void>(`/api/prayers/favorites/${encodeURIComponent(v.id)}`, json(v.on ? 'PUT' : 'DELETE')),
    ['prayer-favorites', 'prayer-today', 'prayer-topic'],
  )

const REQ = ['prayer-requests']
export const useCreateRequest = () =>
  useInvalidating((b: RequestBody) => apiFetch<PrayerRequestOut>('/api/prayers/requests', json('POST', b)), REQ)

export const useUpdateRequest = () =>
  useInvalidating(
    (v: { id: number; patch: RequestPatch }) =>
      apiFetch<PrayerRequestOut>(`/api/prayers/requests/${v.id}`, json('PATCH', v.patch)),
    REQ,
  )

export const useDeleteRequest = () =>
  useInvalidating((id: number) => apiFetch<void>(`/api/prayers/requests/${id}`, json('DELETE')), REQ)
