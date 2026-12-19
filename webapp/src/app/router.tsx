import { Route, Routes } from 'react-router-dom'
import { Bible } from '../screens/Bible'
import { Home } from '../screens/Home'
import { Pastor } from '../screens/Pastor'
import { Plans } from '../screens/Plans'
import { Prayers } from '../screens/Prayers'
import { Profile } from '../screens/Profile'

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/bible/*" element={<Bible />} />
      <Route path="/plans/*" element={<Plans />} />
      <Route path="/prayers/*" element={<Prayers />} />
      <Route path="/pastor/*" element={<Pastor />} />
      <Route path="/profile/*" element={<Profile />} />
    </Routes>
  )
}
