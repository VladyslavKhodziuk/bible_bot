import { Link } from 'react-router-dom'
import type { ChapterOut } from '../../api/bible'
import { useT } from '../../i18n/useT'

export function ReaderBar({ chap }: { chap: ChapterOut }) {
  const t = useT()
  const arrow = (ref: ChapterOut['prev'], label: string, glyph: string) =>
    ref ? (
      <Link to={`/bible/read/${ref.abbrev}/${ref.chapter}`} aria-label={label} className="reader__arrow tap">
        {glyph}
      </Link>
    ) : (
      <button disabled aria-label={label} className="reader__arrow tap">
        {glyph}
      </button>
    )
  return (
    <nav className="reader__bar">
      {arrow(chap.prev, t('app.bible.prev'), '‹')}
      <Link to={`/bible/book/${chap.abbrev}`} className="reader__where tap">
        {chap.book_name} {chap.chapter} ▴
      </Link>
      {arrow(chap.next, t('app.bible.next'), '›')}
    </nav>
  )
}
