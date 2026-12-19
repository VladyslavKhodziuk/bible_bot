import { useT } from '../../i18n/useT'

/** Help contacts; shown under crisis answers and when the model is unavailable. */
export function CrisisCard({ title = true }: { title?: boolean }) {
  const t = useT()
  return (
    <aside className="pastor__crisis" role="note">
      {title && <strong>{t('app.ai.crisis.title')}</strong>}
      <p>{t('app.ai.crisis.contacts')}</p>
    </aside>
  )
}
