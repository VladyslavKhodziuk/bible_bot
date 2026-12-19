import { adjacentChapter } from './nav'

const b = (abbrev: string, chapters: number) => ({ abbrev, chapters, name: abbrev, testament: 'ot' as const })
const books = [b('gn', 50), b('ex', 40), b('mt', 28)]

test('crosses book boundaries both ways', () => {
  expect(adjacentChapter(books, 'gn', 50, 1)).toEqual({ abbrev: 'ex', chapter: 1 })
  expect(adjacentChapter(books, 'ex', 1, -1)).toEqual({ abbrev: 'gn', chapter: 50 })
  expect(adjacentChapter(books, 'gn', 3, 1)).toEqual({ abbrev: 'gn', chapter: 4 })
})

test('edges give null', () => {
  expect(adjacentChapter(books, 'gn', 1, -1)).toBeNull()
  expect(adjacentChapter(books, 'mt', 28, 1)).toBeNull()
})

test('translation without OT starts at mt', () => {
  const nt = [b('mt', 28), b('mk', 16)]
  expect(adjacentChapter(nt, 'mt', 1, -1)).toBeNull()
  expect(adjacentChapter(nt, 'mt', 1, 1)).toEqual({ abbrev: 'mt', chapter: 2 })
})
