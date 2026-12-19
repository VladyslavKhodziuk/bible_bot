import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

export type PlansOut = components['schemas']['PlansOut']
export type PlanOut = components['schemas']['PlanOut']
export type PlanDetailOut = components['schemas']['PlanDetailOut']
export type ProgressOut = components['schemas']['ProgressOut']
export type CompleteDayOut = components['schemas']['CompleteDayOut']

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
})

export const usePlans = () => useQuery({ queryKey: ['plans'], queryFn: () => apiFetch<PlansOut>('/api/plans') })

export const usePlan = (id: string) =>
  useQuery({ queryKey: ['plan', id], queryFn: () => apiFetch<PlanDetailOut>(`/api/plans/${id}`) })

export const useProgress = (id: number) =>
  useQuery({ queryKey: ['progress', id], queryFn: () => apiFetch<ProgressOut>(`/api/plans/progress/${id}`) })

// A plan change touches the lists, the Home "continue" card and the counter in /api/me.
function usePlanMutation<V, R>(fn: (v: V) => Promise<R>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => Promise.all(['plans', 'plan', 'progress', 'home', 'me'].map((k) => qc.invalidateQueries({ queryKey: [k] }))),
  })
}

export const useStartPlan = () =>
  usePlanMutation((planId: string) => apiFetch<ProgressOut>(`/api/plans/${planId}/start`, json('POST')))

export const useCompleteDay = (id: number) =>
  usePlanMutation(() => apiFetch<CompleteDayOut>(`/api/plans/progress/${id}/complete-day`, json('POST')))

export const useAbandon = (id: number) =>
  usePlanMutation(() => apiFetch<void>(`/api/plans/progress/${id}/abandon`, json('POST')))

export const useSetNotification = (id: number) =>
  usePlanMutation((b: { enabled?: boolean; time?: string }) =>
    apiFetch<ProgressOut>(`/api/plans/progress/${id}/notification`, json('PATCH', b)),
  )
