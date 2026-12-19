import { hapticFeedback } from '@telegram-apps/sdk-react'
import type { TFn } from '../../i18n/useT'

export function prayerCounterText(
  t: TFn,
  kind: 'onboarding' | 'milestone' | 'progress',
  days: number,
  milestone: number | null,
): string {
  const text =
    kind === 'onboarding'
      ? t('pray.counter.onboarding')
      : kind === 'milestone'
        ? `${t(`pray.counter.milestones.${milestone}`)}\n\n${t('counter.donate_addendum')}`
        : t('pray.counter.daily_progress', { streak: days })
  return text.replace(/<[^>]+>/g, '').trim()
}

export function buzz(): void {
  try {
    hapticFeedback.notificationOccurred('success')
  } catch {
    // not inside Telegram
  }
}

/** Case-insensitive match on title or text; empty query matches everything. */
export function matchesQuery(r: { title: string; text: string | null }, q: string): boolean {
  const needle = q.trim().toLowerCase()
  return !needle || r.title.toLowerCase().includes(needle) || (r.text ?? '').toLowerCase().includes(needle)
}

/** The API sends naive UTC datetimes ("2026-12-10T23:30:00"); without a zone JS would read them as local time. */
export function fromUtc(iso: string): Date {
  return new Date(/(Z|[+-]\d\d:\d\d)$/.test(iso) ? iso : `${iso}Z`)
}
