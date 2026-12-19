import { useCallback, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import {
  PRAYER_TAGS,
  useCreateRequest,
  useDeleteRequest,
  useRequests,
  useUpdateRequest,
  type PrayerRequestOut,
  type PrayerTag,
} from '../../api/prayers'
import { ApiError } from '../../api/client'
import { useT } from '../../i18n/useT'
import { useBackButton } from '../bible/lib/useBackButton'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { confirmAction, useMainButton } from '../plans/lib'

const BACK = '/prayers?tab=mine'

export function RequestEditor() {
  const t = useT()
  const raw = useParams().id
  useBackButton(BACK)
  const q = useRequests()
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  if (raw === 'new') return <Form key="new" />
  const found = q.data.items.find((r) => r.id === Number(raw))
  return found ? <Form key={found.id} existing={found} /> : <Navigate to={BACK} replace />
}

function Form({ existing }: { existing?: PrayerRequestOut }) {
  const t = useT()
  const nav = useNavigate()
  const create = useCreateRequest()
  const update = useUpdateRequest()
  const del = useDeleteRequest()
  const [title, setTitle] = useState(existing?.title ?? '')
  const [text, setText] = useState(existing?.text ?? '')
  const [tag, setTag] = useState<PrayerTag | null>(existing?.tag ?? null)
  const busy = create.isPending || update.isPending || del.isPending
  const canSave = title.trim().length > 0 && !busy
  const done = { onSuccess: () => nav(BACK, { replace: true }) }
  const save = useCallback(() => {
    const body = { title: title.trim(), text: text.trim() || null, tag }
    if (existing) update.mutate({ id: existing.id, patch: body }, done)
    else create.mutate(body, done)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, text, tag, existing, update, create])
  const native = useMainButton(t('app.prayers.save'), true, canSave, save)
  const err = [create, update, del].find((m) => m.isError)?.error
  const limit = err instanceof ApiError && err.status === 409
  return (
    <section className="screen prayers">
      <h1>{t(existing ? 'app.prayers.edit_title' : 'app.prayers.new_title')}</h1>
      <label className="prayers__field">
        {t('app.prayers.field_title')}
        <input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label className="prayers__field">
        {t('app.prayers.field_text')}
        <textarea value={text} maxLength={1000} rows={6} onChange={(e) => setText(e.target.value)} />
      </label>
      <div className="prayers__field">
        {t('app.prayers.field_tag')}
        <div className="prayers__seg" role="group">
          <button className="prayers__chip tap" aria-pressed={tag === null} onClick={() => setTag(null)}>
            {t('app.prayers.tag_none')}
          </button>
          {PRAYER_TAGS.map((g) => (
            <button key={g} className="prayers__chip tap" aria-pressed={tag === g} onClick={() => setTag(g)}>
              {t(`app.prayers.tag_${g}`)}
            </button>
          ))}
        </div>
      </div>
      {err && <p role="alert">{limit ? t('app.prayers.limit_reached', { max: 200 }) : t('app.error.generic')}</p>}
      {!native && (
        <button className="prayers__btn tap" disabled={!canSave} onClick={save}>
          {t('app.prayers.save')}
        </button>
      )}
      {existing && (
        <button
          className="prayers__btn prayers__btn--danger tap"
          disabled={busy}
          onClick={() =>
            void confirmAction(t('app.prayers.delete_confirm', { title: existing.title }), t('app.prayers.delete')).then(
              (ok) => ok && del.mutate(existing.id, done),
            )
          }
        >
          {t('app.prayers.delete')}
        </button>
      )}
    </section>
  )
}
