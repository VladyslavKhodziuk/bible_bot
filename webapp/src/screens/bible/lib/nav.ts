import type { components } from '../../../api/schema'

type Book = components['schemas']['BookOut']

export function adjacentChapter(
  books: Book[],
  abbrev: string,
  chapter: number,
  dir: 1 | -1,
): { abbrev: string; chapter: number } | null {
  const i = books.findIndex((b) => b.abbrev === abbrev)
  if (i < 0) return null
  const next = chapter + dir
  if (next >= 1 && next <= books[i].chapters) return { abbrev, chapter: next }
  const other = books[i + dir]
  if (!other) return null
  return { abbrev: other.abbrev, chapter: dir === 1 ? 1 : other.chapters }
}
