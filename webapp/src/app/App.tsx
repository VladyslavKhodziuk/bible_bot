import { useEffect } from 'react'
import { TabBar } from '../components/TabBar'
import { AppRoutes } from './router'
import { askWriteAccessOnce } from './writeAccess'

export function App() {
  // Opened without /start, the bot cannot write: ask once so pushes can reach the user.
  useEffect(() => {
    void askWriteAccessOnce()
  }, [])
  return (
    <div className="app">
      <main className="app__content">
        <AppRoutes />
      </main>
      <TabBar />
    </div>
  )
}
