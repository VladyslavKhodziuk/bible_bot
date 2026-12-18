import { useT } from '../i18n/useT'

export function Prayers() {
  const t = useT()
  return (
    <section className="screen">
      <h1>{t('app.tabs.prayers')}</h1>
    </section>
  )
}
