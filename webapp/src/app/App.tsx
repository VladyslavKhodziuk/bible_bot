import { TabBar } from '../components/TabBar'
import { AppRoutes } from './router'

export function App() {
  return (
    <div className="app">
      <main className="app__content">
        <AppRoutes />
      </main>
      <TabBar />
    </div>
  )
}
