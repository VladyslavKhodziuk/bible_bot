import { useT } from '../i18n/useT'

export function Bible() {
  const t = useT()
  return (
    <section className="screen">
      <h1>{t('app.tabs.bible')}</h1>
    </section>
  )
}
