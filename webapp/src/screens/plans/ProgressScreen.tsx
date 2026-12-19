import { useCallback, useState } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { ApiError } from '../../api/client'
import { useMe } from '../../api/me'
import { useAbandon, useCompleteDay, useProgress, useSetNotification, type CompleteDayOut } from '../../api/plans'
import { useT } from '../../i18n/useT'
import { useBackButton } from '../bible/lib/useBackButton'
import { CounterCard } from '../bible/CounterCard'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { confirmAction, useMainButton } from './lib'
import { PlanCover } from './PlanCover'
import '../bible/reader.css'
import './plans.css'

export function ProgressScreen() {
  const t = useT()
  const nav = useNavigate()
  const id = Number(useParams().id)
  useBackButton('/plans')
  const { data: me } = useMe()
  const q = useProgress(id)
  const complete = useCompleteDay(id)
  const abandon = useAbandon(id)
  const notify = useSetNotification(id)
  const [last, setLast] = useState<CompleteDayOut | null>(null)
  const [card, setCard] = useState(true)
  const p = q.data
  const canMark = !!p && p.status === 'active' && !p.completed_today && !complete.isPending
  const mark = useCallback(() => complete.mutate(undefined, { onSuccess: (r) => { setLast(r); setCard(true) } }), [complete])
  const native = useMainButton(t('app.plans.mark_done'), p?.status === 'active', canMark, mark)

  if (q.error instanceof ApiError && q.error.status === 404) return <Navigate to="/plans" replace />
  if (q.isError) return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!p || !me) return <Loading />

  const finish = new Date(p.finish_estimate).toLocaleDateString(me.lang, { day: 'numeric', month: 'long' })
  const milestone = last?.milestone ? t(`app.plans.milestone_${last.milestone}`) : ''
  return (
    <section className="screen progress">
      <PlanCover src={p.cover} className="plan-cover--wide" />
      <h1>
        {p.emoji} {p.name}
      </h1>
      {p.status === 'completed' ? (
        <p>{t('app.plans.finished_title')}</p>
      ) : (
        <>
          <p>{t('app.plans.day_of', { day: p.day, total: p.total_days })}</p>
          <progress max={100} value={p.percent} aria-label={`${p.percent}%`} />
          <p className="muted">{t('app.plans.eta', { date: finish })}</p>
        </>
      )}
      {last?.result === 'plan_finished' && <p role="status">{t('app.plans.finished_title')}</p>}
      {milestone && <p role="status">{milestone}</p>}
      {p.completed_today && p.status === 'active' && <p role="status">{t('app.plans.done_today')}</p>}
      {p.today_readings.length > 0 && (
        <>
          <h2>{t('app.plans.today_readings')}</h2>
          <ul className="progress__readings">
            {p.today_readings.map((r) => (
              <li key={`${r.abbrev}-${r.chapter}`}>
                <Link className="plan-card tap" to={`/bible/read/${r.abbrev}/${r.chapter}`}>
                  {r.book_name} {r.chapter}
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
      {complete.isError && <p role="alert">{t('app.error.generic')}</p>}
      {!native && p.status === 'active' && (
        <button className="plans__btn tap" disabled={!canMark} onClick={mark}>
          {p.completed_today ? t('app.plans.done_today') : t('app.plans.mark_done')}
        </button>
      )}
      {p.status === 'active' && (
        <>
          <h2>{t('app.plans.notification')}</h2>
          <label className="progress__row">
            <input
              type="checkbox"
              checked={p.notification_enabled}
              onChange={(e) => notify.mutate({ enabled: e.target.checked })}
            />
            {t('app.plans.notif_on')}
          </label>
          <label className="progress__row">
            {t('app.plans.notif_time')}
            <input
              type="time"
              value={p.notification_time}
              onChange={(e) => e.target.value && notify.mutate({ time: e.target.value })}
            />
          </label>
          <button
            className="plans__btn plans__btn--danger tap"
            onClick={() =>
              void confirmAction(t('app.plans.abandon_confirm', { name: p.name }), t('app.plans.abandon')).then(
                (ok) => ok && abandon.mutate(undefined, { onSuccess: () => nav('/plans', { replace: true }) }),
              )
            }
          >
            {t('app.plans.abandon')}
          </button>
        </>
      )}
      {last?.kind && card && (
        <CounterCard
          card={{ reading_days: last.reading_days, kind: last.kind, milestone: last.counter_milestone, chapters_read: 0 }}
          onClose={() => setCard(false)}
        />
      )}
    </section>
  )
}
