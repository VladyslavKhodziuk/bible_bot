import { useState } from 'react'
import { Navigate, useParams } from 'react-router-dom'
import { ApiError } from '../../api/client'
import { fetchTopicCard, useFavorites, useTopicCard, type PrayerTopicCardOut } from '../../api/prayers'
import { useT } from '../../i18n/useT'
import { useBackButton } from '../bible/lib/useBackButton'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { PrayerCard } from './PrayerCard'

export function TopicPrayer() {
  const t = useT()
  const id = useParams().id ?? ''
  useBackButton('/prayers/topics')
  const q = useTopicCard(id)
  const favs = useFavorites()
  const [other, setOther] = useState<PrayerTopicCardOut | null>(null)
  const [failed, setFailed] = useState(false)
  if (q.error instanceof ApiError && q.error.status === 404) return <Navigate to="/prayers/topics" replace />
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  const card = other ?? q.data
  // The favorites list is the source of truth: it refreshes after every toggle, the local card does not.
  const isFav = favs.data ? favs.data.items.some((p) => p.id === card.prayer.id) : card.prayer.is_favorite
  return (
    <section className="screen prayers">
      <h1>
        {card.topic.emoji} {card.topic.name}
      </h1>
      <PrayerCard prayer={{ ...card.prayer, is_favorite: isFav }} />
      {card.is_pool && (
        <button
          className="prayers__btn prayers__btn--ghost tap"
          onClick={() =>
            fetchTopicCard(id, card.prayer.id).then(
              (c) => {
                setOther(c)
                setFailed(false)
              },
              () => setFailed(true),
            )
          }
        >
          🎲 {t('app.prayers.another')}
        </button>
      )}
      {failed && <p role="alert">{t('app.error.generic')}</p>}
    </section>
  )
}
