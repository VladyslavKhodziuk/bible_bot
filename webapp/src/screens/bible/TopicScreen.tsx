import { Link, useParams } from 'react-router-dom'
import { useTopic } from '../../api/topics'
import { useT } from '../../i18n/useT'
import { useBackButton } from './lib/useBackButton'
import { Loading } from './Loading'
import { ScreenError } from './ScreenError'
import './search.css'

export function TopicScreen() {
  const t = useT()
  const { id = '' } = useParams()
  const topic = useTopic(id)
  useBackButton('/bible')
  if (topic.isError) return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void topic.refetch()} />
  if (!topic.data) return <Loading />
  const { emoji, name, intro, verses } = topic.data
  return (
    <section className="screen search">
      <h1>
        <span aria-hidden="true">{emoji}</span> {name}
      </h1>
      <p>{intro}</p>
      <ul className="search__list">
        {verses.map((v) => (
          <li key={`${v.abbrev}.${v.chapter}.${v.verse}`}>
            <Link to={`/bible/read/${v.abbrev}/${v.chapter}?v=${v.verse}`} className="search__hit tap">
              <b>
                {v.book_name} {v.chapter}:{v.verse}
              </b>
              <span>{v.text}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
