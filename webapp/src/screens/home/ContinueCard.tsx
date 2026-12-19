import { Link } from 'react-router-dom'
import type { HomeOut } from '../../api/home'
import type { TFn } from '../../i18n/useT'

type Resume = NonNullable<HomeOut['resume']>

export function ContinueCard({ resume, t }: { resume: Resume; t: TFn }) {
  const plan = resume.kind === 'plan'
  const label = plan
    ? t('app.home.continue_plan', { plan: resume.plan_name, day: resume.day, total: resume.total_days })
    : t('app.home.continue_position', { book: resume.book_name, chapter: resume.chapter })
  const to = `/bible/read/${resume.abbrev}/${resume.chapter}${plan ? '' : `?v=${resume.verse}`}`
  return (
    <section className="home-card home-continue">
      <h2>{t('app.home.continue_title')}</h2>
      <p>{label}</p>
      <Link className="home-btn tap" to={to}>
        {t('app.home.continue_cta')} →
      </Link>
    </section>
  )
}
