import { dayPart, hourIn } from './greeting'

test.each([
  [4, 'night'],
  [5, 'morning'],
  [11, 'morning'],
  [12, 'day'],
  [17, 'day'],
  [18, 'evening'],
  [22, 'evening'],
  [23, 'night'],
  [0, 'night'],
])('dayPart(%i) = %s', (h, part) => expect(dayPart(h)).toBe(part))

test('hourIn uses the given IANA zone', () => {
  const d = new Date('2026-12-18T23:30:00Z')
  expect(hourIn('Europe/Kyiv', d)).toBe(1)
  expect(hourIn('America/New_York', d)).toBe(18)
})

test('hourIn falls back to UTC on a bad zone', () => {
  expect(hourIn('Not/AZone', new Date('2026-12-18T07:00:00Z'))).toBe(7)
})
