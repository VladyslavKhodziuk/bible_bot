import { useFavorites } from '../../api/prayers'
import { useT } from '../../i18n/useT'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { PrayerCard } from './PrayerCard'

export function FavoritesTab() {
  const t = useT()
  const q = useFavorites()
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  if (q.data.items.length === 0) return <p className="muted">{t('app.prayers.fav_empty')}</p>
  return (
    <>
      {q.data.items.map((p) => (
        <PrayerCard key={p.id} prayer={p} favMax={q.data.max} />
      ))}
    </>
  )
}
