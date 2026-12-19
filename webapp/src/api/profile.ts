import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { MeOut } from './me'
import type { components } from './schema'

type S = components['schemas']
export type TimezonesOut = S['TimezonesOut']
export type DonateOptionsOut = S['DonateOptionsOut']
export type DonateMethodOut = S['DonateMethodOut']
export type PlanHistoryItemOut = S['PlanHistoryItemOut']
export type FeedbackKind = S['FeedbackIn']['kind']
export type SettingsPatch = { lang?: MeOut["lang"]; translation?: string; timezone?: string }
export type NotifPatch = S['NotificationsIn']

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
})

export const useTimezones = () =>
  useQuery({ queryKey: ['timezones'], queryFn: () => apiFetch<TimezonesOut>('/api/me/timezones') })

export const useDonateOptions = () =>
  useQuery({ queryKey: ['donate-options'], queryFn: () => apiFetch<DonateOptionsOut>('/api/donate/options') })

export const usePlanHistory = () =>
  useQuery({
    queryKey: ['plan-history'],
    queryFn: () => apiFetch<{ items: PlanHistoryItemOut[] }>('/api/plans/history'),
  })

// Language changes the UI dictionary and (as in the bot) the Bible translation, so everything is refetched;
// the timezone changes the prayer of the day, so the same applies.
export function useUpdateSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (patch: SettingsPatch) => apiFetch<MeOut>('/api/me/settings', json('PATCH', patch)),
    onSuccess: () => qc.invalidateQueries(),
  })
}

export function useUpdateNotifications() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (patch: NotifPatch) => apiFetch<MeOut>('/api/me/notifications', json('PATCH', patch)),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['me'] }),
  })
}

export const useSendFeedback = () =>
  useMutation({
    mutationFn: (b: { kind: FeedbackKind; text: string }) => apiFetch<void>('/api/feedback', json('POST', b)),
  })

export const createStarsInvoice = (amount: number) =>
  apiFetch<{ url: string }>('/api/donate/stars-invoice', json('POST', { amount }))

export function useResumePlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiFetch<unknown>(`/api/plans/progress/${id}/resume`, json('POST')),
    onSuccess: () => qc.invalidateQueries(),
  })
}
