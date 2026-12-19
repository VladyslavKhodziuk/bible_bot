import { Route, Routes, useSearchParams } from 'react-router-dom'
import { useT } from '../i18n/useT'
import { FavoritesTab } from './prayers/FavoritesTab'
import { RequestEditor } from './prayers/RequestEditor'
import { RequestsTab } from './prayers/RequestsTab'
import { TodayTab } from './prayers/TodayTab'
import { TopicPrayer } from './prayers/TopicPrayer'
import { TopicsScreen } from './prayers/TopicsScreen'
import './prayers/prayers.css'

const TABS = ['today', 'mine', 'favorites'] as const
type Tab = (typeof TABS)[number]

function PrayersHome() {
  const t = useT()
  const [params, setParams] = useSearchParams()
  const raw = params.get('tab')
  const tab: Tab = TABS.find((x) => x === raw) ?? 'today'
  return (
    <section className="screen prayers">
      <h1>{t('app.tabs.prayers')}</h1>
      <div className="prayers__seg" role="group">
        {TABS.map((x) => (
          <button
            key={x}
            className="prayers__chip tap"
            aria-pressed={tab === x}
            onClick={() => setParams({ tab: x }, { replace: true })}
          >
            {t(`app.prayers.tab_${x}`)}
          </button>
        ))}
      </div>
      {tab === 'today' && <TodayTab />}
      {tab === 'mine' && <RequestsTab />}
      {tab === 'favorites' && <FavoritesTab />}
    </section>
  )
}

export function Prayers() {
  return (
    <Routes>
      <Route index element={<PrayersHome />} />
      <Route path="requests/:id" element={<RequestEditor />} />
      <Route path="topics" element={<TopicsScreen />} />
      <Route path="topics/:id" element={<TopicPrayer />} />
    </Routes>
  )
}
