import { useCallback } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../api/client'
import { useMe } from '../api/me'

export type TFn = (key: string, vars?: Record<string, string | number>) => string

export function useT(): TFn {
  const { data: me } = useMe()
  const { data: dict } = useQuery({
    queryKey: ['i18n', me?.lang],
    queryFn: () => apiFetch<Record<string, string>>(`/api/i18n/${me?.lang}`),
    enabled: !!me,
    staleTime: Infinity,
  })
  return useCallback<TFn>(
    (key, vars) => {
      if (!dict) return '' // dictionary not loaded yet: no [key] flash
      const raw = dict[key]
      if (raw === undefined) return `[${key}]`
      return raw.replace(/\{(\w+)\}/g, (m, name: string) =>
        vars && name in vars ? String(vars[name]) : m,
      )
    },
    [dict],
  )
}
