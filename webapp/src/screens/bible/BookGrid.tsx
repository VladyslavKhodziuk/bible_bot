import { Link, Navigate, useParams } from 'react-router-dom'
import { useBooks } from '../../api/bible'
import { useMe, type MeOut } from '../../api/me'
import { useT } from '../../i18n/useT'
import { useBackButton } from './lib/useBackButton'
import { Loading } from './Loading'
import { ScreenError } from './ScreenError'
import './reader.css'

export function BookGrid() {
  const t = useT()
  const me = useMe()
  if (me.isError) return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void me.refetch()} />
  if (!me.data) return <Loading />
  return <Loaded me={me.data} />
}

function Loaded({ me }: { me: MeOut }) {
  const t = useT()
  const { abbrev } = useParams()
  const books = useBooks(me.translation)
  useBackButton('/bible')
  if (books.isError) return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void books.refetch()} />
  if (!books.data) return <Loading />
  const book = books.data.find((b) => b.abbrev === abbrev)
  if (!book) return <Navigate to="/bible" replace state={{ notice: 'translation_missing_book' }} />
  return (
    <section className="screen">
      <h1>{book.name}</h1>
      <p className="muted">{t('app.bible.choose_chapter')}</p>
      <ul className="book-grid">
        {Array.from({ length: book.chapters }, (_, i) => (
          <li key={i}>
            <Link to={`/bible/read/${book.abbrev}/${i + 1}`} className="book-grid__ch tap">
              {i + 1}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
