import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useBookmarks, useRemoveBookmark, useUpdateNote, type BookmarkOut } from '../../api/bookmarks'
import { useT } from '../../i18n/useT'
import { useBackButton } from './lib/useBackButton'
import { NOTE_MAX, NoteInput } from './NoteInput'
import { ScreenError } from './ScreenError'
import './sheet.css'

export function BookmarksScreen() {
  const t = useT()
  const list = useBookmarks()
  const remove = useRemoveBookmark()
  useBackButton('/bible')
  if (list.isError) return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void list.refetch()} />
  if (!list.data) return null
  const { items, total } = list.data
  return (
    <section className="screen bookmarks">
      <h1>{t('app.bible.bookmarks_row', { count: total })}</h1>
      {remove.isError && <p role="status">{t('app.error.generic')}</p>}
      {items.length === 0 && <p>{t('app.bible.bookmarks_empty_hint')}</p>}
      <ul className="bookmarks__list">
        {items.map((b) => (
          <Item key={b.id} b={b} onRemove={() => remove.mutate(b.id)} />
        ))}
      </ul>
    </section>
  )
}

function Item({ b, onRemove }: { b: BookmarkOut; onRemove: () => void }) {
  const t = useT()
  const update = useUpdateNote()
  const [draft, setDraft] = useState<string | null>(null)
  return (
    <li className="bookmarks__item">
      <Link to={`/bible/read/${b.abbrev}/${b.chapter}?v=${b.verse}`} className="bookmarks__ref tap">
        {b.book_name} {b.chapter}:{b.verse}
      </Link>
      <p>{b.text}</p>
      {draft === null ? (
        b.note && <p className="bookmarks__note">{b.note}</p>
      ) : (
        <>
          <NoteInput value={draft} onChange={setDraft} />
          <button
            className="sheet__btn tap"
            disabled={update.isPending || draft.length > NOTE_MAX}
            onClick={() => update.mutate({ id: b.id, note: draft.trim() || null }, { onSuccess: () => setDraft(null) })}
          >
            {t('app.bible.note_save')}
          </button>
          {update.isError && <p role="status">{t('app.error.generic')}</p>}
        </>
      )}
      <div className="sheet__row">
        {draft === null && (
          <button className="sheet__btn tap" onClick={() => setDraft(b.note ?? '')}>
            {t('app.bible.note_placeholder')}
          </button>
        )}
        <button className="sheet__btn tap" onClick={onRemove}>
          {t('app.bible.verse_remove_bookmark')}
        </button>
      </div>
    </li>
  )
}
