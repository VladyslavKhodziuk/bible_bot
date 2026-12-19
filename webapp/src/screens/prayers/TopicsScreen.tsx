import { Link } from 'react-router-dom'
import { useTopics } from '../../api/prayers'
import { useT } from '../../i18n/useT'
import { useBackButton } from '../bible/lib/useBackButton'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'

export function TopicsScreen() {
  const t = useT()
  useBackButton('/prayers')
  const q = useTopics()
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  return (
    <section className="screen prayers">
      <h1>{t('app.prayers.topics_title')}</h1>
      {q.data.sections.map((s) => (
        <div key={s.id}>
          <h2>{s.name}</h2>
          <ul className="prayers__list">
            {s.topics.map((tp) => (
              <li key={tp.id}>
                <Link className="prayer-row__body tap" to={`/prayers/topics/${tp.id}`}>
                  {tp.emoji} {tp.name}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}
