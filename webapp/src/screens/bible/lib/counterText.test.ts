import { counterCardText } from './counterText'

const dict: Record<string, string> = {
  'counter.onboarding': '📖 <b>Первый день</b>\n\nТекст',
  'counter.milestones.7': 'Неделя!',
  'counter.donate_addendum': 'Поддержи',
  'counter.daily_progress': 'Уже {streak} дней',
}
const t = (k: string, v?: Record<string, string | number>) =>
  (dict[k] ?? `[${k}]`).replace(/\{(\w+)\}/g, (_, n: string) => String(v?.[n]))

test('onboarding strips tags', () => {
  expect(counterCardText(t, 'onboarding', 1, null)).toBe('📖 Первый день\n\nТекст')
})

test('milestone adds donate addendum', () => {
  const s = counterCardText(t, 'milestone', 7, 7)
  expect(s).toContain('Неделя!')
  expect(s).toContain('Поддержи')
})

test('progress shows days', () => {
  expect(counterCardText(t, 'progress', 12, null)).toBe('Уже 12 дней')
})
