import { useCallback, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { useSendFeedback, type FeedbackKind } from '../../api/profile'
import { useT } from '../../i18n/useT'
import { useBackButton } from '../bible/lib/useBackButton'
import { useMainButton } from '../plans/lib'
import { buzz } from '../prayers/lib'

const KINDS = ['idea', 'bug', 'review', 'question'] as const
const MIN = 5
const TITLE = { idea: 'feedback_idea', bug: 'feedback_bug', review: 'feedback_review', question: 'ask_author' } as const

export function FeedbackForm() {
  const raw = useParams().kind
  const kind = KINDS.find((k) => k === raw)
  return kind ? <Form kind={kind} /> : <Navigate to="/profile" replace />
}

function Form({ kind }: { kind: FeedbackKind }) {
  const t = useT()
  const nav = useNavigate()
  useBackButton('/profile')
  const send = useSendFeedback()
  const [text, setText] = useState('')
  const [sent, setSent] = useState(false)
  const ok = text.trim().length >= MIN && !send.isPending && !sent
  const submit = useCallback(
    () =>
      send.mutate(
        { kind, text: text.trim() },
        {
          onSuccess: () => {
            buzz()
            setSent(true)
            setTimeout(() => nav('/profile', { replace: true }), 1500)
          },
        },
      ),
    [send, kind, text, nav],
  )
  const native = useMainButton(t('app.profile.feedback_send'), true, ok, submit)
  return (
    <section className="screen profile">
      <h1>{t(`app.profile.${TITLE[kind]}`)}</h1>
      <textarea
        className="profile__text"
        aria-label={t('app.profile.feedback_placeholder')}
        placeholder={t('app.profile.feedback_placeholder')}
        value={text}
        rows={8}
        maxLength={2000}
        onChange={(e) => setText(e.target.value)}
      />
      {text.length > 0 && text.trim().length < MIN && <p className="profile__muted">{t('app.profile.feedback_too_short', { min: MIN })}</p>}
      {sent && <p role="status">{t('app.profile.feedback_sent')}</p>}
      {send.isError && <p role="alert">{t('app.profile.feedback_failed')}</p>}
      {!native && (
        <button className="profile__btn tap" disabled={!ok} onClick={submit}>
          {t('app.profile.feedback_send')}
        </button>
      )}
    </section>
  )
}
