import { useCallback, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { PRAYER_TAGS, useRequests, useUpdateRequest, type PrayerTag } from '../../api/prayers'
import { useMe } from '../../api/me'
import { useT } from '../../i18n/useT'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { useMainButton } from '../plans/lib'
import { fromUtc } from '../../lib/time'
import { matchesQuery } from './lib'

export function RequestsTab() {
  const t = useT()
  const nav = useNavigate()
  const { data: me } = useMe()
  const q = useRequests()
  const update = useUpdateRequest()
  const [answered, setAnswered] = useState(false)
  const [tag, setTag] = useState<PrayerTag | null>(null)
  const [query, setQuery] = useState('')
  const full = !!q.data && q.data.total >= q.data.max
  const add = useCallback(() => nav('/prayers/requests/new'), [nav])
  const native = useMainButton(t('app.prayers.add'), !!q.data, !full, add)
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data || !me) return <Loading />
  const shown = q.data.items.filter(
    (r) => !!r.answered_at === answered && (!tag || r.tag === tag) && matchesQuery(r, query),
  )
  const empty = q.data.items.some((r) => !!r.answered_at === answered)
    ? t('app.prayers.empty_search')
    : t(answered ? 'app.prayers.empty_answered' : 'app.prayers.empty_active')
  const chip = (value: PrayerTag | null, label: string) => (
    <button key={label} className="prayers__chip tap" aria-pressed={tag === value} onClick={() => setTag(value)}>
      {label}
    </button>
  )
  return (
    <>
      <div className="prayers__seg" role="group">
        <button className="prayers__chip tap" aria-pressed={!answered} onClick={() => setAnswered(false)}>
          {t('app.prayers.mine_active')}
        </button>
        <button className="prayers__chip tap" aria-pressed={answered} onClick={() => setAnswered(true)}>
          {t('app.prayers.mine_answered')}
        </button>
      </div>
      <div className="prayers__seg" role="group">
        {chip(null, t('app.prayers.tag_all'))}
        {PRAYER_TAGS.map((g) => chip(g, t(`app.prayers.tag_${g}`)))}
      </div>
      <input
        type="search"
        className="prayers__search"
        placeholder={t('app.prayers.search')}
        aria-label={t('app.prayers.search')}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {shown.length === 0 ? (
        <p className="muted">{empty}</p>
      ) : (
        <ul className="prayers__list">
          {shown.map((r) => (
            <li key={r.id} className="prayer-row">
              <input
                type="checkbox"
                className="prayer-row__check"
                checked={!!r.answered_at}
                disabled={update.isPending}
                aria-label={t(r.answered_at ? 'app.prayers.mark_active' : 'app.prayers.mark_answered')}
                onChange={() => update.mutate({ id: r.id, patch: { answered: !r.answered_at } })}
              />
              <Link className="prayer-row__body tap" to={`/prayers/requests/${r.id}`}>
                <b>{r.title}</b>
                <span className="muted">
                  {r.tag && `${t(`app.prayers.tag_${r.tag}`)} · `}
                  {r.answered_at
                    ? t('app.prayers.answered_on', {
                        date: fromUtc(r.answered_at).toLocaleDateString(me.lang, { day: 'numeric', month: 'long' }),
                      })
                    : fromUtc(r.created_at).toLocaleDateString(me.lang, { day: 'numeric', month: 'long' })}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {update.isError && <p role="alert">{t('app.error.generic')}</p>}
      {full && <p role="status">{t('app.prayers.limit_reached', { max: q.data.max })}</p>}
      {!native && (
        <button className="prayers__btn tap" disabled={full} onClick={add}>
          {t('app.prayers.add')}
        </button>
      )}
    </>
  )
}
