import { useState } from 'react'
import { Link } from 'react-router-dom'
import { usePlans, type PlanOut } from '../../api/plans'
import { useMe } from '../../api/me'
import { useT } from '../../i18n/useT'
import { pluralKey } from '../bible/lib/plural'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { SHORT_DAYS } from './lib'
import { PlanCover } from './PlanCover'
import './plans.css'

type Filter = 'all' | 'short' | 'long'

export function PlansHome() {
  const t = useT()
  const { data: me } = useMe()
  const plansQ = usePlans()
  const [filter, setFilter] = useState<Filter>('all')
  if (plansQ.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void plansQ.refetch()} />
  if (!plansQ.data || !me) return <Loading />
  const { active, catalog } = plansQ.data
  const shown = catalog.filter((p) => filter === 'all' || (filter === 'short') === (p.days <= SHORT_DAYS))
  const days = (p: PlanOut) => t(`app.plans.days_${pluralKey(me.lang, p.days)}`, { count: p.days })
  return (
    <section className="screen plans">
      <h1>{t('app.plans.title')}</h1>
      {active.length === 0 ? (
        <p className="muted">{t('app.plans.empty_active')}</p>
      ) : (
        <ul className="plans__list">
          {active.map((p) => (
            <li key={p.id}>
              <Link className="plan-card tap" to={`/plans/progress/${p.id}`}>
                <PlanCover src={p.cover} />
                <span className="plan-card__body">
                  <b>
                    {p.emoji} {p.name}
                  </b>
                  <span>{t('app.plans.day_of', { day: p.day, total: p.total_days })}</span>
                  <progress max={100} value={p.percent} aria-label={`${p.percent}%`} />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <h2>{t('app.plans.recommended')}</h2>
      <div className="plans__filters" role="group">
        {(['all', 'short', 'long'] as const).map((f) => (
          <button key={f} className="chip tap" aria-pressed={filter === f} onClick={() => setFilter(f)}>
            {t(`app.plans.filter_${f}`)}
          </button>
        ))}
      </div>
      <ul className="plans__list">
        {shown.map((p) => (
          <li key={p.id}>
            <Link className="plan-card tap" to={p.active_progress_id ? `/plans/progress/${p.active_progress_id}` : `/plans/${p.id}`}>
              <PlanCover src={p.cover} />
              <span className="plan-card__body">
                <b>
                  {p.emoji} {p.name}
                </b>
                <span>{p.active_progress_id ? t('app.plans.in_progress') : days(p)}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
