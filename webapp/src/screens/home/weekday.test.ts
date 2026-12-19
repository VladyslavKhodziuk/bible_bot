import { weekdayIn } from './weekday'

// 2026-12-20 is a Sunday; 23:30 UTC is already Monday in Kiritimati (UTC+14) and still Sunday in Pago Pago (UTC-11).
const now = new Date('2026-12-20T23:30:00Z')

test('Monday is 1, Sunday is 7, in the given zone', () => {
  expect(weekdayIn('UTC', now)).toBe(7)
  expect(weekdayIn('Pacific/Kiritimati', now)).toBe(1)
  expect(weekdayIn('Pacific/Pago_Pago', now)).toBe(7)
})

test('unknown zone falls back to UTC', () => {
  expect(weekdayIn('Nope/Nowhere', now)).toBe(7)
})
