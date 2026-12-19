import { useNavigate } from 'react-router-dom'
import { usePlans, useStartPlan } from '../../api/plans'
import { useMe } from '../../api/me'
import { usePlanHistory, useResumePlan } from '../../api/profile'
import { fromUtc } from '../../lib/time'
import { useT } from '../../i18n/useT'
import { ApiError } from '../../api/client'
import { useBackButton } from '../bible/lib/useBackButton'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'

export function PlanHistory() {
  const t = useT()
  const nav = useNavigate()
  useBackButton('/profile')
  const lang = useMe().data?.lang
  const q = usePlanHistory()
  const plans = usePlans().data
  const start = useStartPlan()
  const resume = useResumePlan()
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  const date = (iso: string) => fromUtc(iso).toLocaleDateString(lang, { day: 'numeric', month: 'long', year: 'numeric' })
  const go = { onSuccess: () => nav('/plans', { replace: true }) }
  const err = start.error ?? resume.error
  // 409: either the active-plans limit or the plan is already running
  const errorText = (e: Error) =>
    !(e instanceof ApiError && e.status === 409)
      ? t('app.error.generic')
      : plans && plans.active.length >= plans.max_active
        ? t('app.plans.limit_reached', { max: plans.max_active })
        : t('app.plans.error_conflict')
  return (
    <section className="screen profile">
      <h1>{t('app.profile.history_title')}</h1>
      {q.data.items.length === 0 && <p className="profile__muted">{t('app.profile.history_empty')}</p>}
      <ul className="profile__list">
        {q.data.items.map((p) => (
          <li key={p.id} className="profile__card">
            <strong>
              {p.emoji} {p.name}
            </strong>
            <span>{t(p.status === 'completed' ? 'app.profile.history_completed' : 'app.profile.history_abandoned')}</span>
            <span>{t('app.profile.history_progress', { done: p.completed_count, total: p.total_days, percent: p.percent })}</span>
            <small>
              {t('app.profile.history_started', { date: date(p.started_at) })}
              {p.completed_at && ` · ${t('app.profile.history_finished', { date: date(p.completed_at) })}`}
            </small>
            <button
              className="profile__btn tap"
              disabled={start.isPending || resume.isPending}
              onClick={() => (p.status === 'completed' ? start.mutate(p.plan_id, go) : resume.mutate(p.id, go))}
            >
              {t(p.status === 'completed' ? 'app.profile.history_again' : 'app.profile.history_resume')}
            </button>
          </li>
        ))}
      </ul>
      {err && <p role="alert">{errorText(err)}</p>}
    </section>
  )
}
