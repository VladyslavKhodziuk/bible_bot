import { Link } from 'react-router-dom'
import { useSetFavorite, type PrayerOut } from '../../api/prayers'
import { useT } from '../../i18n/useT'

export function PrayerCard({ prayer, favMax }: { prayer: PrayerOut; favMax?: number }) {
  const t = useT()
  const fav = useSetFavorite()
  const limit = fav.error && 'status' in fav.error && fav.error.status === 409
  return (
    <article className="prayer-card">
      <h2>{prayer.title}</h2>
      <p className="prayer-card__text">{prayer.text}</p>
      {prayer.ref && (
        <p className="muted">
          <Link to={`/bible/read/${prayer.ref.abbrev}/${prayer.ref.chapter}`}>
            {prayer.ref.book} {prayer.ref.chapter}:{prayer.ref.verse}
          </Link>{' '}
          · {prayer.ref.text}
        </p>
      )}
      <button
        className="prayers__btn prayers__btn--ghost tap"
        disabled={fav.isPending}
        aria-pressed={prayer.is_favorite}
        onClick={() => fav.mutate({ id: prayer.id, on: !prayer.is_favorite })}
      >
        {prayer.is_favorite ? t('app.prayers.fav_remove') : t('app.prayers.fav_add')}
      </button>
      {limit && <p role="alert">{t('app.prayers.fav_limit', { max: favMax ?? 10 })}</p>}
    </article>
  )
}
