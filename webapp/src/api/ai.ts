import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

type S = components['schemas']
export type AiStatusOut = S['AiStatusOut']
export type AiMessageOut = S['AiMessageOut']
export type AiAnswerOut = S['AiAnswerOut']

export const MIN_QUESTION = 5
export const MAX_QUESTION = 1000

const KEY = ['ai-status']

export const useAiStatus = () =>
  useQuery({ queryKey: KEY, queryFn: () => apiFetch<AiStatusOut>('/api/ai/status') })

export function useConsent() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiFetch<void>('/api/ai/consent', { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export const askPastor = (text: string) =>
  apiFetch<AiAnswerOut>('/api/ai/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })

export function useRefreshAiStatus() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: KEY })
}
