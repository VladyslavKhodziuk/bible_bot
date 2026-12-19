import { Route, Routes } from 'react-router-dom'
import { BibleHome } from './bible/BibleHome'
import { BookmarksScreen } from './bible/BookmarksScreen'
import { BookGrid } from './bible/BookGrid'
import { Reader } from './bible/Reader'

export function Bible() {
  return (
    <Routes>
      <Route index element={<BibleHome />} />
      <Route path="bookmarks" element={<BookmarksScreen />} />
      <Route path="book/:abbrev" element={<BookGrid />} />
      <Route path="read/:abbrev/:chapter" element={<Reader />} />
    </Routes>
  )
}
