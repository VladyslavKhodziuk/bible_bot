import { useT } from '../../i18n/useT'

export function Loading() {
  const t = useT()
  return (
    <p role="status" className="muted">
      {t('app.loading')}
    </p>
  )
}
