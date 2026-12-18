import { useCallback } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../api/client'
import { useMe } from '../api/me'

const DEFAULT_LANG = 'uk'

export type TFn = (key: string, vars?: Record<string, string | number>) => string

export function useT(): TFn {
  const { data: me } = useMe()
  const lang = me?.lang ?? DEFAULT_LANG
  const { data: dict } = useQuery({
    queryKey: ['i18n', lang],
    queryFn: () => apiFetch<Record<string, string>>(`/api/i18n/${lang}`),
    staleTime: Infinity,
  })
  return useCallback<TFn>(
    (key, vars) => {
      const raw = dict?.[key]
      if (raw === undefined) return `[${key}]`
      return raw.replace(/\{(\w+)\}/g, (m, name: string) =>
        vars && name in vars ? String(vars[name]) : m,
      )
    },
    [dict],
  )
}
