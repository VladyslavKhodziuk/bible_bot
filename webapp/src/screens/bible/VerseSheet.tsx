import { useEffect, useRef, useState } from 'react'
import { hapticFeedback, openTelegramLink } from '@telegram-apps/sdk-react'
import type { ChapterOut } from '../../api/bible'
import { useAddBookmark, useBookmarks, useRemoveBookmark, useUpdateNote } from '../../api/bookmarks'
import { ApiError } from '../../api/client'
import { useT } from '../../i18n/useT'
import { shareUrl } from './lib/shareUrl'
import { NOTE_MAX, NoteInput } from './NoteInput'
import './sheet.css'

export function VerseSheet({ chap, verse, onClose }: { chap: ChapterOut; verse: number; onClose: () => void }) {
  const t = useT()
  const botUrl: string = import.meta.env.VITE_BOT_URL ?? '' // build-time; without it a share link would be broken
  const add = useAddBookmark()
  const remove = useRemoveBookmark()
  const update = useUpdateNote()
  const id = chap.bookmarks[String(verse)]
  const saved = useBookmarks().data?.items.find((b) => b.id === id)?.note ?? ''
  const [draft, setDraft] = useState<string | null>(null)
  const [msg, setMsg] = useState('')
  const note = draft ?? saved
  const text = chap.verses[verse - 1] ?? ''
  const ref = `${chap.book_name} ${chap.chapter}:${verse}`
  const sheet = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null
    sheet.current?.focus()
    return () => prev?.focus()
  }, [])

  const run = (p: Promise<unknown>, ok: string, buzz = false) =>
    p.then(
      () => {
        setMsg(ok)
        if (buzz)
          try {
            hapticFeedback.notificationOccurred('success')
          } catch {
            // not inside Telegram
          }
      },
      (e: unknown) =>
        setMsg(e instanceof ApiError && e.status === 409 ? t('app.bible.bookmark_limit', { max: String(e.detail) }) : t('app.error.generic')),
    )

  const tooLong = note.length > NOTE_MAX
  return (
    <div className="sheet__backdrop" onClick={onClose}>
      <div
        ref={sheet}
        className="sheet"
        role="dialog"
        aria-modal="true"
        aria-label={ref}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
        onKeyDown={(e) => e.key === 'Escape' && onClose()}
      >
        <button className="sheet__close tap" aria-label={t('app.bible.counter_close')} onClick={onClose}>
          ✕
        </button>
        <p className="sheet__verse">
          <b>{ref}</b> {text}
        </p>
        <NoteInput value={note} onChange={setDraft} />
        {msg && <p role="status">{msg}</p>}
        <div className="sheet__row">
          {id === undefined ? (
            <button
              className="sheet__btn tap"
              disabled={add.isPending || tooLong}
              onClick={() =>
                void run(
                  add.mutateAsync({ translation: chap.translation, abbrev: chap.abbrev, chapter: chap.chapter, verse, note: note.trim() || null }),
                  t('app.bible.bookmark_saved'),
                  true,
                )
              }
            >
              {t('app.bible.verse_add_bookmark')}
            </button>
          ) : (
            <>
              <button
                className="sheet__btn tap"
                disabled={update.isPending || tooLong}
                onClick={() => void run(update.mutateAsync({ id, note: note.trim() || null }), t('app.bible.bookmark_saved'))}
              >
                {t('app.bible.note_save')}
              </button>
              <button
                className="sheet__btn tap"
                disabled={remove.isPending}
                onClick={() => void remove.mutateAsync(id).then(onClose, () => setMsg(t('app.error.generic')))}
              >
                {t('app.bible.verse_remove_bookmark')}
              </button>
            </>
          )}
          <button
            className="sheet__btn tap"
            onClick={() => void run(Promise.resolve().then(() => navigator.clipboard.writeText(`${ref} — ${text}`)), t('app.bible.copied'))}
          >
            {t('app.bible.verse_copy')}
          </button>
          {botUrl && (
            <button
              className="sheet__btn tap"
              onClick={() => {
                const url = shareUrl(`${ref} — ${text}`, botUrl)
                try {
                  openTelegramLink(url)
                } catch {
                  window.open(url, '_blank')
                }
              }}
            >
              {t('app.bible.verse_share')}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
