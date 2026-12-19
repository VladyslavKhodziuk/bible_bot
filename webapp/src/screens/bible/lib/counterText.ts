import type { TFn } from '../../../i18n/useT'

export function counterCardText(
  t: TFn,
  kind: 'onboarding' | 'milestone' | 'progress',
  days: number,
  milestone: number | null,
): string {
  const text =
    kind === 'onboarding'
      ? t('counter.onboarding')
      : kind === 'milestone'
        ? `${t(`counter.milestones.${milestone}`)}\n\n${t('counter.donate_addendum')}`
        : t('counter.daily_progress', { streak: days })
  return text.replace(/<[^>]+>/g, '').trim()
}
