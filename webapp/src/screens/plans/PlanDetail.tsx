import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { ApiError } from '../../api/client'
import { useMe } from '../../api/me'
import { usePlan, usePlans, useStartPlan } from '../../api/plans'
import { useT } from '../../i18n/useT'
import { pluralKey } from '../bible/lib/plural'
import { useBackButton } from '../bible/lib/useBackButton'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { PlanCover } from './PlanCover'
import './plans.css'

export function PlanDetail() {
  const t = useT()
  const nav = useNavigate()
  const { planId = '' } = useParams()
  useBackButton('/plans')
  const { data: me } = useMe()
  const planQ = usePlan(planId)
  const plansQ = usePlans()
  const start = useStartPlan()
  if (planQ.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void planQ.refetch()} />
  if (!planQ.data || !me || !plansQ.data) return <Loading />
  const plan = planQ.data
  if (plan.active_progress_id) return <Navigate to={`/plans/progress/${plan.active_progress_id}`} replace />
  const full = plansQ.data.active.length >= plansQ.data.max_active
  const error =
    start.error instanceof ApiError
      ? start.error.status === 409 && start.error.code === 'limit_exceeded'
        ? t('app.plans.limit_reached', { max: plansQ.data.max_active })
        : start.error.status === 409
          ? t('app.plans.already_started')
          : t('app.error.generic')
      : start.isError
        ? t('app.error.generic')
        : ''
  return (
    <section className="screen plan-detail">
      <PlanCover src={plan.cover} className="plan-cover--wide" />
      <h1>
        {plan.emoji} {plan.name}
      </h1>
      <p className="muted">{t(`app.plans.days_${pluralKey(me.lang, plan.days)}`, { count: plan.days })}</p>
      <p>{plan.description}</p>
      <h2>{t('app.plans.first_days')}</h2>
      <ul className="plan-detail__days">
        {plan.first_days.map((d) => (
          <li key={d.day}>
            <b>{d.day}.</b> {d.readings.map((r) => `${r.book_name} ${r.chapter}`).join(', ')}
          </li>
        ))}
      </ul>
      {full && <p className="muted">{t('app.plans.limit_reached', { max: plansQ.data.max_active })}</p>}
      {error && <p role="alert">{error}</p>}
      <button
        className="plans__btn tap"
        disabled={full || start.isPending}
        onClick={() => start.mutate(plan.id, { onSuccess: (p) => nav(`/plans/progress/${p.id}`, { replace: true }) })}
      >
        {t('app.plans.start')}
      </button>
    </section>
  )
}
