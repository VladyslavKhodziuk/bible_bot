import { useEffect } from 'react'
import type { AmenOut } from '../../api/prayers'
import { useT } from '../../i18n/useT'
import { prayerCounterText } from './lib'
import '../bible/reader.css'

type Card = AmenOut & { kind: NonNullable<AmenOut['kind']> }

/** Onboarding / milestone card, or a short toast for an ordinary day. */
export function CounterNote({ card, onClose }: { card: Card; onClose: () => void }) {
  const t = useT()
  const progress = card.kind === 'progress'
  useEffect(() => {
    if (!progress) return
    const id = setTimeout(onClose, 3000)
    return () => clearTimeout(id)
  }, [progress, onClose])
  const text = prayerCounterText(t, card.kind, card.count, card.milestone)
  if (progress)
    return (
      <p role="status" className="reader__toast">
        {t('app.prayers.counter_progress_toast')} · {text}
      </p>
    )
  return (
    <aside className="reader__card">
      <p>{text}</p>
      <button className="reader__close tap" aria-label={t('app.prayers.close')} onClick={onClose}>
        ✕
      </button>
    </aside>
  )
}
