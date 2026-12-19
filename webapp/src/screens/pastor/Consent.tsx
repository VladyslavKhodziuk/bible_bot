import { useT } from '../../i18n/useT'

export function Consent({ limit, busy, onAgree }: { limit: number; busy: boolean; onAgree: () => void }) {
  const t = useT()
  return (
    <div className="pastor__consent">
      <h2>{t('app.ai.consent.title')}</h2>
      <p>{t('app.ai.consent.body', { limit })}</p>
      <button className="pastor__send tap" disabled={busy} onClick={onAgree}>
        {t('app.ai.consent.agree')}
      </button>
    </div>
  )
}
