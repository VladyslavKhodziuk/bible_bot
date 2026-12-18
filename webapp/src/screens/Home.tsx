import { useMe } from '../api/me'
import { dayPart, hourIn } from '../app/greeting'
import { useT } from '../i18n/useT'

export function Home() {
  const t = useT()
  const { data: me } = useMe()
  const part = dayPart(hourIn(me?.timezone ?? 'UTC'))
  const greeting = t(`app.greeting.${part}`)
  return (
    <section className="screen">
      <h1>{me?.first_name ? `${greeting}, ${me.first_name}` : greeting}</h1>
    </section>
  )
}
