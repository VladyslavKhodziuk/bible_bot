import { useEffect } from 'react'
import type { ReadOut } from '../../api/bible'
import { useT } from '../../i18n/useT'
import { counterCardText } from './lib/counterText'

type Card = ReadOut & { kind: NonNullable<ReadOut['kind']> }

export function CounterCard({ card, onClose }: { card: Card; onClose: () => void }) {
  const t = useT()
  const progress = card.kind === 'progress'
  useEffect(() => {
    if (!progress) return
    const id = setTimeout(onClose, 3000)
    return () => clearTimeout(id)
  }, [progress, onClose])
  if (progress)
    return (
      <p role="status" className="reader__toast">
        {t('app.bible.counter_progress_toast')} · {counterCardText(t, card.kind, card.reading_days, card.milestone)}
      </p>
    )
  return (
    <aside className="reader__card">
      <p>{counterCardText(t, card.kind, card.reading_days, card.milestone)}</p>
      <button className="reader__close tap" aria-label={t('app.bible.counter_close')} onClick={onClose}>
        ✕
      </button>
    </aside>
  )
}
