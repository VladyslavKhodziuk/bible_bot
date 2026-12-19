import { useHome } from '../api/home'
import { useMe } from '../api/me'
import { dayPart, hourIn } from '../app/greeting'
import { useT } from '../i18n/useT'
import { pluralKey } from './bible/lib/plural'
import { Loading } from './bible/Loading'
import { ScreenError } from './bible/ScreenError'
import { ContinueCard } from './home/ContinueCard'
import { VerseCard } from './home/VerseCard'
import { WisdomCard } from './home/WisdomCard'
import './home/home.css'

export function Home() {
  const t = useT()
  const meQ = useMe()
  const homeQ = useHome()
  const me = meQ.data
  const home = homeQ.data
  const failed = meQ.isError || homeQ.isError
  if (failed)
    return (
      <ScreenError
        message={t('app.error.generic')}
        retryLabel={t('app.error.retry')}
        onRetry={() => void Promise.all([meQ.refetch(), homeQ.refetch()])}
      />
    )
  if (!me || !home) return <Loading />
  const greeting = t(`app.greeting.${dayPart(hourIn(me.timezone))}`)
  return (
    <section className="screen home">
      <h1>{me.first_name ? `${greeting}, ${me.first_name}` : greeting}</h1>
      <p className="home__days">{t(`app.home.days_${pluralKey(me.lang, me.reading_days)}`, { count: me.reading_days })}</p>
      {home.resume && <ContinueCard resume={home.resume} t={t} />}
      <VerseCard verse={home.verse} timezone={me.timezone} t={t} />
      {home.wisdom && <WisdomCard wisdom={home.wisdom} t={t} />}
    </section>
  )
}
