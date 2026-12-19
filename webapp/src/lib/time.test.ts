import { fromUtc } from './time'

test('fromUtc reads naive datetimes as UTC and keeps explicit zones', () => {
  expect(fromUtc('2026-12-10T23:30:00').toISOString()).toBe('2026-12-10T23:30:00.000Z')
  expect(fromUtc('2026-12-10T23:30:00Z').toISOString()).toBe('2026-12-10T23:30:00.000Z')
  expect(fromUtc('2026-12-10T23:30:00+02:00').toISOString()).toBe('2026-12-10T21:30:00.000Z')
})
