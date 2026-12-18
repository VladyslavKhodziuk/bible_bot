import { useT } from '../i18n/useT'

export function Profile() {
  const t = useT()
  return (
    <section className="screen">
      <h1>{t('app.tabs.profile')}</h1>
    </section>
  )
}
