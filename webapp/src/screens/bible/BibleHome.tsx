import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useBooks, type BookOut } from '../../api/bible'
import { useBookmarks } from '../../api/bookmarks'
import { useMe, type MeOut } from '../../api/me'
import { useTopics } from '../../api/topics'
import { useT } from '../../i18n/useT'
import { pluralKey } from './lib/plural'
import './BibleHome.css'

export function BibleHome() {
  const t = useT()
  const me = useMe()
  if (me.isError) {
    // the dictionary needs /api/me, so t() is empty here: plain fallback text
    return (
      <section className="screen bible-home" role="alert">
        <p>{t('app.error.generic') || 'Something went wrong'}</p>
        <button className="bible-home__btn tap" onClick={() => void me.refetch()}>
          ↻
        </button>
      </section>
    )
  }
  if (!me.data) return null
  return <Loaded me={me.data} />
}

function Loaded({ me }: { me: MeOut }) {
  const t = useT()
  const books = useBooks(me.translation).data ?? []
  const topics = useTopics().data ?? []
  const bookmarks = useBookmarks().data ?? []
  const ot = books.filter((b) => b.testament !== 'nt')
  const nt = books.filter((b) => b.testament === 'nt')
  const [picked, setPicked] = useState<'ot' | 'nt' | null>(null)
  const side = picked ?? (ot.length || !nt.length ? 'ot' : 'nt')
  const shown = side === 'ot' ? ot.filter((b) => b.testament === 'ot') : nt
  const dc = side === 'ot' ? ot.filter((b) => b.testament === 'dc') : []

  const row = (b: BookOut, i: number) => (
    <li key={b.abbrev}>
      <Link to={`/bible/book/${b.abbrev}`} className="bible-home__book tap">
        <span className="bible-home__num">{i + 1}</span>
        <span className="bible-home__name">{b.name}</span>
        <span className="bible-home__meta">{t(`app.bible.chapters_${pluralKey(me.lang, b.chapters)}`, { count: b.chapters })}</span>
      </Link>
    </li>
  )

  return (
    <section className="screen bible-home">
      <h1>{t('app.bible.title')}</h1>
      <Link to="/bible/search" className="bible-home__search tap">
        {t('app.bible.search_placeholder')}
      </Link>
      <ul className="bible-home__topics">
        {topics.map((tp) => (
          <li key={tp.id}>
            <Link to={`/bible/topic/${tp.id}`} className="bible-home__topic tap">
              <span aria-hidden="true">{tp.emoji}</span>
              {tp.name}
            </Link>
          </li>
        ))}
      </ul>
      <Link to="/bible/bookmarks" className="bible-home__bookmarks tap">
        🔖 {t('app.bible.bookmarks_row', { count: bookmarks.length })}
      </Link>
      <div className="bible-home__seg">
        {(['ot', 'nt'] as const).map((s) => (
          <button
            key={s}
            className="bible-home__segbtn tap"
            aria-pressed={side === s}
            disabled={s === 'ot' ? !ot.length : !nt.length}
            onClick={() => setPicked(s)}
          >
            {t(`app.bible.${s}`)}
          </button>
        ))}
      </div>
      <ul className="bible-home__list">{shown.map(row)}</ul>
      {dc.length > 0 && (
        <>
          <h2>{t('app.bible.dc_title')}</h2>
          <ul className="bible-home__list">{dc.map((b, i) => row(b, shown.length + i))}</ul>
        </>
      )}
    </section>
  )
}
