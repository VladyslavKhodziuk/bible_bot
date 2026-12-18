import { useT } from '../i18n/useT'

export function Plans() {
  const t = useT()
  return (
    <section className="screen">
      <h1>{t('app.tabs.plans')}</h1>
    </section>
  )
}
