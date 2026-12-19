import { Route, Routes } from 'react-router-dom'
import { BibleHome } from './bible/BibleHome'
import { BookGrid } from './bible/BookGrid'
import { Reader } from './bible/Reader'

export function Bible() {
  return (
    <Routes>
      <Route index element={<BibleHome />} />
      <Route path="book/:abbrev" element={<BookGrid />} />
      <Route path="read/:abbrev/:chapter" element={<Reader />} />
    </Routes>
  )
}
