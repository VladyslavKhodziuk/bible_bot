import { fromUtc, matchesQuery } from './lib'

test('fromUtc reads naive datetimes as UTC and keeps explicit zones', () => {
  expect(fromUtc('2026-12-10T23:30:00').toISOString()).toBe('2026-12-10T23:30:00.000Z')
  expect(fromUtc('2026-12-10T23:30:00Z').toISOString()).toBe('2026-12-10T23:30:00.000Z')
  expect(fromUtc('2026-12-10T23:30:00+02:00').toISOString()).toBe('2026-12-10T21:30:00.000Z')
})

test('matchesQuery is case-insensitive over title and text', () => {
  expect(matchesQuery({ title: 'За родину', text: null }, '  РОДИН ')).toBe(true)
  expect(matchesQuery({ title: 'x', text: 'Здоров’я мами' }, 'мами')).toBe(true)
  expect(matchesQuery({ title: 'x', text: null }, 'y')).toBe(false)
  expect(matchesQuery({ title: 'x', text: null }, '')).toBe(true)
})
