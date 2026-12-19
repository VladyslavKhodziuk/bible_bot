import { useQuery } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

export type HomeOut = components['schemas']['HomeOut']

export function useHome() {
  // The verse of the day changes with the date; refetch on mount, not on every window focus.
  return useQuery({ queryKey: ['home'], queryFn: () => apiFetch<HomeOut>('/api/home'), refetchOnWindowFocus: false })
}
