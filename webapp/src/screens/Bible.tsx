import { Route, Routes } from 'react-router-dom'
import { BibleHome } from './bible/BibleHome'
import { BookmarksScreen } from './bible/BookmarksScreen'
import { BookGrid } from './bible/BookGrid'
import { Reader } from './bible/Reader'
import { SearchScreen } from './bible/SearchScreen'
import { TopicScreen } from './bible/TopicScreen'

export function Bible() {
  return (
    <Routes>
      <Route index element={<BibleHome />} />
      <Route path="search" element={<SearchScreen />} />
      <Route path="topic/:id" element={<TopicScreen />} />
      <Route path="bookmarks" element={<BookmarksScreen />} />
      <Route path="search" element={<SearchScreen />} />
      <Route path="topic/:id" element={<TopicScreen />} />
      <Route path="book/:abbrev" element={<BookGrid />} />
      <Route path="read/:abbrev/:chapter" element={<Reader />} />
    </Routes>
  )
}
