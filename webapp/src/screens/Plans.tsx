import { Route, Routes } from 'react-router-dom'
import { PlanDetail } from './plans/PlanDetail'
import { PlansHome } from './plans/PlansHome'
import { ProgressScreen } from './plans/ProgressScreen'

export function Plans() {
  return (
    <Routes>
      <Route index element={<PlansHome />} />
      <Route path="progress/:id" element={<ProgressScreen />} />
      <Route path=":planId" element={<PlanDetail />} />
    </Routes>
  )
}
