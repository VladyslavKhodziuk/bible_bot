import { matchesQuery } from './lib'


test('matchesQuery is case-insensitive over title and text', () => {
  expect(matchesQuery({ title: 'За родину', text: null }, '  РОДИН ')).toBe(true)
  expect(matchesQuery({ title: 'x', text: 'Здоров’я мами' }, 'мами')).toBe(true)
  expect(matchesQuery({ title: 'x', text: null }, 'y')).toBe(false)
  expect(matchesQuery({ title: 'x', text: null }, '')).toBe(true)
})
