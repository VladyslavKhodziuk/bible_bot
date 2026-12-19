import type { HomeOut } from '../../api/home'
import type { TFn } from '../../i18n/useT'

export function WisdomCard({ wisdom, t }: { wisdom: NonNullable<HomeOut['wisdom']>; t: TFn }) {
  return (
    <section className="home-card">
      <h2>{t('app.home.wisdom_title')}</h2>
      <p>{wisdom.reflection}</p>
      <p className="muted">
        {wisdom.book_name} {wisdom.chapter}:{wisdom.verse} — {wisdom.text}
      </p>
    </section>
  )
}
