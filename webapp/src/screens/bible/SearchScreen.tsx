import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useSearch } from '../../api/bible'
import { useMe } from '../../api/me'
import { useT } from '../../i18n/useT'
import { splitHighlight } from './lib/highlight'
import { useBackButton } from './lib/useBackButton'
import { Loading } from './Loading'
import { ScreenError } from './ScreenError'
import './search.css'

const DEBOUNCE_MS = 350
type Testament = 'ot' | 'nt' | null

export function SearchScreen() {
  const t = useT()
  const me = useMe()
  const [text, setText] = useState('')
  const [q, setQ] = useState('')
  const [testament, setTestament] = useState<Testament>(null)
  useBackButton('/bible')
  useEffect(() => {
    const id = setTimeout(() => setQ(text.trim()), DEBOUNCE_MS)
    return () => clearTimeout(id)
  }, [text])
  const search = useSearch(q, me.data?.translation ?? '', testament)
  const data = search.data
  const enough = text.trim().length >= 2
  if (me.isError) return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void me.refetch()} />

  return (
    <section className="screen search">
      <input
        type="search"
        className="search__input"
        autoFocus
        maxLength={100}
        value={text}
        placeholder={t('app.bible.search_placeholder')}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="search__chips">
        {([null, 'ot', 'nt'] as const).map((c) => (
          <button key={c ?? 'all'} className="search__chip tap" aria-pressed={testament === c} onClick={() => setTestament(c)}>
            {t(c ? `app.bible.${c}` : 'app.bible.search_all')}
          </button>
        ))}
      </div>
      {!enough && <p>{t('app.bible.search_min')}</p>}
      {search.isError && <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void search.refetch()} />}
      {enough && search.isFetching && !data && <Loading />}
      {data && enough && (
        <>
          <p>{data.items.length === 0 ? t('app.bible.search_empty') : t('app.bible.search_found', { count: data.total })}</p>
          {data.truncated && <p>{t('app.bible.search_truncated')}</p>}
          <ul className="search__list">
            {data.items.map((h) => {
              const [a, m, b] = splitHighlight(h.text, h.match_start, h.match_len)
              return (
                <li key={`${h.abbrev}.${h.chapter}.${h.verse}`}>
                  <Link to={`/bible/read/${h.abbrev}/${h.chapter}?v=${h.verse}`} className="search__hit tap">
                    <b>
                      {h.book_name} {h.chapter}:{h.verse}
                    </b>
                    <span>
                      {a}
                      <mark>{m}</mark>
                      {b}
                    </span>
                  </Link>
                </li>
              )
            })}
          </ul>
        </>
      )}
    </section>
  )
}
