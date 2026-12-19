import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAmen, usePrayerToday, type AmenOut } from '../../api/prayers'
import { useT } from '../../i18n/useT'
import { CounterNote } from './CounterNote'
import { PrayerCard } from './PrayerCard'
import { buzz } from './lib'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'

export function TodayTab() {
  const t = useT()
  const q = usePrayerToday()
  const amen = useAmen()
  const [last, setLast] = useState<AmenOut | null>(null)
  const [note, setNote] = useState(true)
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  const { prayer, amen_today, prayer_days } = q.data
  const days = last?.count ?? prayer_days
  const onAmen = () =>
    amen.mutate(undefined, {
      onSuccess: (r) => {
        buzz()
        setLast(r)
        setNote(true)
      },
    })
  return (
    <>
      {prayer ? <PrayerCard prayer={prayer} /> : <p className="muted">{t('app.prayers.empty_today')}</p>}
      {amen_today ? (
        <p role="status">
          {t('app.prayers.amen_done')} · {t('app.prayers.days_praying', { days })}
        </p>
      ) : (
        <button className="prayers__btn tap" disabled={amen.isPending || !prayer} onClick={onAmen}>
          🙏 {t('app.prayers.amen')}
        </button>
      )}
      {amen.isError && <p role="alert">{t('app.error.generic')}</p>}
      <div className="prayers__links">
        <Link className="prayers__btn prayers__btn--ghost tap" to="/prayers/topics">
          {t('app.prayers.topics')}
        </Link>
      </div>
      {last?.kind && note && <CounterNote card={{ ...last, kind: last.kind }} onClose={() => setNote(false)} />}
    </>
  )
}
