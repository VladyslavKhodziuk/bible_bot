import { hapticFeedback, openTelegramLink } from '@telegram-apps/sdk-react'
import { Link } from 'react-router-dom'
import { useAddBookmark } from '../../api/bookmarks'
import type { HomeOut } from '../../api/home'
import type { TFn } from '../../i18n/useT'
import { shareUrl } from '../bible/lib/shareUrl'
import { weekdayIn } from './weekday'

export function VerseCard({ verse, timezone, t }: { verse: HomeOut['verse']; timezone: string; t: TFn }) {
  const botUrl: string = import.meta.env.VITE_BOT_URL ?? '' // build-time; without it a share link would be broken
  const add = useAddBookmark()
  // From fresh /api/home data (refetched after any bookmark change); isSuccess bridges the gap until it arrives.
  const saved = verse.bookmark_id !== null || add.isSuccess
  const ref = `${verse.book_name} ${verse.chapter}:${verse.verse}`
  const save = () =>
    add
      .mutateAsync({ translation: verse.translation, abbrev: verse.abbrev, chapter: verse.chapter, verse: verse.verse, note: null })
      .then(() => {
        try {
          hapticFeedback.notificationOccurred('success')
        } catch {
          // not inside Telegram
        }
      })
      .catch(() => undefined) // a failed save leaves the button active; the user can tap again
  const share = () => {
    const url = shareUrl(`${ref} — ${verse.text}`, botUrl)
    try {
      openTelegramLink(url)
    } catch {
      window.open(url, '_blank')
    }
  }
  return (
    <section className="home-card home-verse" style={{ backgroundImage: `url(/img/verse-bg-${weekdayIn(timezone)}.webp)` }}>
      <div className="home-verse__shade">
        <h2>{t('app.home.verse_title')}</h2>
        <blockquote>{verse.text}</blockquote>
        <Link className="home-verse__ref" to={`/bible/read/${verse.abbrev}/${verse.chapter}?v=${verse.verse}`}>
          {ref}
        </Link>
        <div className="home-verse__row">
          <button className="home-btn tap" disabled={saved || add.isPending} onClick={() => void save()}>
            {saved ? t('app.home.verse_bookmarked') : t('app.home.verse_bookmark')}
          </button>
          {botUrl && (
            <button className="home-btn tap" onClick={share}>
              {t('app.home.verse_share')}
            </button>
          )}
        </div>
      </div>
    </section>
  )
}
