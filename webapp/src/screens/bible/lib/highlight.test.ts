import { splitHighlight } from './highlight'

test('splits around the match', () => {
  expect(splitHighlight('abcdef', 0, 2)).toEqual(['', 'ab', 'cdef'])
  expect(splitHighlight('abcdef', 2, 2)).toEqual(['ab', 'cd', 'ef'])
  expect(splitHighlight('abcdef', 4, 2)).toEqual(['abcd', 'ef', ''])
})

test('empty match leaves text in the first part', () => {
  expect(splitHighlight('abc', 1, 0)).toEqual(['abc', '', ''])
})
