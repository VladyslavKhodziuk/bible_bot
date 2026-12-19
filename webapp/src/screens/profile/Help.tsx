import { Link } from 'react-router-dom'
import { useT } from '../../i18n/useT'

export const FAQ_IDS = ['can_do', 'help_me', 'what_here', 'progress', 'free', 'start'] as const

export function Help() {
  const t = useT()
  return (
    <>
      <h2>{t('app.profile.help_title')}</h2>
      <ul className="profile__list">
        <li>
          <Link className="profile__row tap" to="/profile/faq">
            {t('app.profile.faq')}
          </Link>
        </li>
        {(
          [
            ['question', 'ask_author'],
            ['idea', 'feedback_idea'],
            ['bug', 'feedback_bug'],
            ['review', 'feedback_review'],
          ] as const
        ).map(([kind, key]) => (
          <li key={kind}>
            <Link className="profile__row tap" to={`/profile/feedback/${kind}`}>
              {t(`app.profile.${key}`)}
            </Link>
          </li>
        ))}
        <li>
          <Link className="profile__row tap" to="/profile/donate">
            ❤️ {t('app.profile.donate_title')}
          </Link>
        </li>
        <li>
          <Link className="profile__row tap" to="/profile/history">
            {t('app.profile.history_title')}
          </Link>
        </li>
      </ul>
    </>
  )
}

export function FaqScreen() {
  const t = useT()
  return (
    <section className="screen profile">
      <h1>{t('app.profile.faq')}</h1>
      {FAQ_IDS.map((id) => (
        <details key={id} className="profile__faq">
          <summary>{t(`faq.q.${id}`)}</summary>
          <p>{t(`faq.a.${id}`).replace(/<[^>]+>/g, '')}</p>
        </details>
      ))}
    </section>
  )
}
