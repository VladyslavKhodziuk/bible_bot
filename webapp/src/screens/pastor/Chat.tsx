import { hapticFeedback } from '@telegram-apps/sdk-react'
import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client'
import { askPastor, MAX_QUESTION, MIN_QUESTION, useRefreshAiStatus, type AiStatusOut } from '../../api/ai'
import { useT } from '../../i18n/useT'
import { CrisisCard } from './CrisisCard'

const plain = (s: string) => s.replace(/<[^>]+>/g, '')

function haptic(kind: 'light' | 'success' | 'error'): void {
  try {
    if (kind === 'light') hapticFeedback.impactOccurred('light')
    else hapticFeedback.notificationOccurred(kind)
  } catch {
    // not inside Telegram
  }
}

type Notice = 'unavailable' | 'busy' | 'generic' | null

export function Chat({ status }: { status: AiStatusOut }) {
  const t = useT()
  const refresh = useRefreshAiStatus()
  const [text, setText] = useState('')
  const [pending, setPending] = useState<string | null>(null)
  const [notice, setNotice] = useState<Notice>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const value = text.trim()
  const exhausted = status.remaining <= 0
  const tooLong = value.length > MAX_QUESTION
  const canSend = !pending && !exhausted && value.length >= MIN_QUESTION && !tooLong

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end' })
  }, [status.history.length, pending, notice])

  async function send() {
    if (!canSend) return
    haptic('light')
    setNotice(null)
    setPending(value)
    try {
      const res = await askPastor(value)
      if (res.answer === null) {
        setNotice('unavailable')
        haptic('error')
        return
      }
      setText('')
      await refresh()
      haptic('success')
    } catch (e) {
      haptic('error')
      const code = e instanceof ApiError ? e.status : 0
      if (code === 429) setNotice('busy')
      else {
        setNotice('generic')
        if (code === 409 || code === 403) await refresh()
      }
    } finally {
      setPending(null)
    }
  }

  return (
    <>
      <div className="pastor__log" role="log" aria-live="polite">
        {status.history.length === 0 && !pending && <p className="muted">{t('app.ai.intro')}</p>}
        {status.history.map((m) => (
          <div key={m.created_at + m.question} className="pastor__pair">
            <p className="pastor__bubble pastor__bubble--me">{m.question}</p>
            {m.is_crisis && <CrisisCard />}
            <p className="pastor__bubble">{plain(m.answer)}</p>
          </div>
        ))}
        {pending && (
          <div className="pastor__pair">
            <p className="pastor__bubble pastor__bubble--me">{pending}</p>
            <p className="pastor__bubble muted" role="status">
              {t('app.ai.thinking')}
            </p>
          </div>
        )}
        {notice === 'unavailable' && (
          <div role="alert">
            <p className="pastor__bubble">{t('app.ai.unavailable')}</p>
            <CrisisCard title={false} />
          </div>
        )}
        {notice === 'busy' && <p role="alert">{t('app.ai.busy')}</p>}
        {notice === 'generic' && <p role="alert">{t('app.error.generic')}</p>}
        <div ref={endRef} />
      </div>
      <form
        className="pastor__composer"
        onSubmit={(e) => {
          e.preventDefault()
          void send()
        }}
      >
        <p className="pastor__hint muted">
          {exhausted
            ? t('app.ai.limit_reached', { limit: status.limit })
            : tooLong
              ? t('app.ai.too_long', { max: MAX_QUESTION })
              : t('app.ai.remaining', { remaining: status.remaining, limit: status.limit })}
        </p>
        <div className="pastor__row">
          <textarea
            aria-label={t('app.ai.placeholder')}
            placeholder={t('app.ai.placeholder')}
            rows={2}
            value={text}
            disabled={exhausted}
            onChange={(e) => setText(e.target.value)}
          />
          <button type="submit" className="pastor__send tap" disabled={!canSend}>
            {t('app.ai.send')}
          </button>
        </div>
      </form>
    </>
  )
}
