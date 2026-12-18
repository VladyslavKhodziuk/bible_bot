import { useQuery, type UseQueryResult } from '@tanstack/react-query'
import { apiFetch } from './client'

// Hand-written for now; replaced by types generated from OpenAPI later.
export interface MeOut {
  tg_id: number
  first_name: string | null
  lang: 'ru' | 'en' | 'es' | 'uk'
  translation: string
  timezone: string
  reading_days: number
  prayer_days: number
}

export function useMe(): UseQueryResult<MeOut> {
  return useQuery({ queryKey: ['me'], queryFn: () => apiFetch<MeOut>('/api/me') })
}
