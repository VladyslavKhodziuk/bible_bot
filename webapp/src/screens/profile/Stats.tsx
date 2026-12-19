import { Link } from 'react-router-dom'
import type { MeOut } from '../../api/me'
import { usePlans } from '../../api/plans'
import { useT } from '../../i18n/useT'

export function Stats({ me }: { me: MeOut }) {
  const t = useT()
  const active = usePlans().data?.active ?? []
  return (
    <>
      <dl className="profile__stats">
        <div>
          <dt>{t('app.profile.stats_chapters')}</dt>
          <dd>{me.chapters_read}</dd>
          <small>{t('app.profile.stats_chapters_hint')}</small>
        </div>
        <div>
          <dt>{t('app.profile.stats_reading_days')}</dt>
          <dd>{me.reading_days}</dd>
        </div>
        <div>
          <dt>{t('app.profile.stats_prayer_days')}</dt>
          <dd>{me.prayer_days}</dd>
        </div>
      </dl>
      <h2>{t('app.profile.stats_plans')}</h2>
      {active.length === 0 ? (
        <p className="profile__muted">{t('app.profile.stats_plans_empty')}</p>
      ) : (
        <ul className="profile__list">
          {active.slice(0, 3).map((p) => (
            <li key={p.id}>
              <Link className="profile__row tap" to={`/plans/progress/${p.id}`}>
                {p.emoji} {p.name} <span>{p.percent}%</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Link className="profile__row tap" to="/bible/bookmarks">
        🔖 {t('app.profile.bookmarks')}
      </Link>
    </>
  )
}
