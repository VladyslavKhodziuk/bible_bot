import { Route, Routes } from 'react-router-dom'
import { BibleHome } from './bible/BibleHome'

export function Bible() {
  return (
    <Routes>
      <Route index element={<BibleHome />} />
    </Routes>
  )
}
