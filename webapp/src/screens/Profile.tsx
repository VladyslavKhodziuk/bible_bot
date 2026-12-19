import { Route, Routes } from 'react-router-dom'
import { useMe } from '../api/me'
import { useT } from '../i18n/useT'
import { Loading } from './bible/Loading'
import { ScreenError } from './bible/ScreenError'
import { Donate } from './profile/Donate'
import { FeedbackForm } from './profile/FeedbackForm'
import { FaqScreen, Help } from './profile/Help'
import { Header } from './profile/Header'
import { PlanHistory } from './profile/PlanHistory'
import { Settings } from './profile/Settings'
import { Stats } from './profile/Stats'
import './profile/profile.css'

function ProfileHome() {
  const t = useT()
  const q = useMe()
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  return (
    <section className="screen profile">
      <Header />
      <Stats me={q.data} />
      <Settings me={q.data} />
      <Help />
    </section>
  )
}

export function Profile() {
  return (
    <Routes>
      <Route index element={<ProfileHome />} />
      <Route path="faq" element={<FaqScreen />} />
      <Route path="feedback/:kind" element={<FeedbackForm />} />
      <Route path="donate" element={<Donate />} />
      <Route path="history" element={<PlanHistory />} />
    </Routes>
  )
}
