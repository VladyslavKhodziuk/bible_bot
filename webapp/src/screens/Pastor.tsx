import { useT } from '../i18n/useT'
import { useAiStatus, useConsent } from '../api/ai'
import { Loading } from './bible/Loading'
import { ScreenError } from './bible/ScreenError'
import { Chat } from './pastor/Chat'
import { Consent } from './pastor/Consent'
import './pastor/pastor.css'

export function Pastor() {
  const t = useT()
  const q = useAiStatus()
  const consent = useConsent()
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  return (
    <section className="screen pastor">
      <h1>{t('app.ai.title')}</h1>
      {q.data.consented ? (
        <Chat status={q.data} />
      ) : (
        <Consent limit={q.data.limit} busy={consent.isPending} onAgree={() => consent.mutate()} />
      )}
    </section>
  )
}
