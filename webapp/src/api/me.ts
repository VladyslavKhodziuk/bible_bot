import { useMutation, useQuery, useQueryClient, type UseQueryResult } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

export type MeOut = components['schemas']['MeOut']

export function useMe(): UseQueryResult<MeOut> {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      const me = await apiFetch<MeOut>('/api/me')
      document.documentElement.lang = me.lang // screen readers pick the pronunciation from it
      return me
    },
  })
}

export function useUpdateTranslation() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (translation: string) =>
      apiFetch<MeOut>('/api/me/settings', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ translation }),
      }),
    onSuccess: () =>
      Promise.all(['me', 'chapter', 'bookmarks', 'topic'].map((k) => qc.invalidateQueries({ queryKey: [k] }))),
  })
}
