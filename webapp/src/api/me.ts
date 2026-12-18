import { useQuery, type UseQueryResult } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

export type MeOut = components['schemas']['MeOut']

export function useMe(): UseQueryResult<MeOut> {
  return useQuery({ queryKey: ['me'], queryFn: () => apiFetch<MeOut>('/api/me') })
}
