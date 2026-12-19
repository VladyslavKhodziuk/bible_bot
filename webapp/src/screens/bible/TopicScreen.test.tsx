import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes, useLocation } from 'react-router-dom'
import { i18nUk, server } from '../../test/server'
import { TestProviders } from '../../test/TestProviders'
import { TopicScreen } from './TopicScreen'

const dict = { ...i18nUk, 'app.error.generic': 'Щось пішло не так' }
const topic = {
  id: 'hope',
  name: 'Надія',
  emoji: '🌅',
  intro: 'Коли важко',
  verses: [{ abbrev: 'jr', book_name: 'Єремії', chapter: 29, verse: 11, text: 'Бо Я знаю наміри' }],
}

const Where = () => {
  const l = useLocation()
  return <p data-testid="where">{l.pathname + l.search}</p>
}
function renderTopic() {
  render(
    <Routes>
      <Route path="/bible/topic/:id" element={<TopicScreen />} />
      <Route path="*" element={<Where />} />
    </Routes>,
    { wrapper: (p) => <TestProviders {...p} route="/bible/topic/hope" /> },
  )
}

test('shows name, intro and verses; tap opens the chapter at the verse', async () => {
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/topics/hope', () => HttpResponse.json(topic)),
  )
  renderTopic()
  expect(await screen.findByRole('heading', { name: /Надія/ })).toBeInTheDocument()
  expect(screen.getByText('Коли важко')).toBeInTheDocument()
  expect(screen.getByText('Бо Я знаю наміри')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link', { name: /Єремії 29:11/ }))
  expect(screen.getByTestId('where')).toHaveTextContent('/bible/read/jr/29?v=11')
})

test('API error shows a message with retry', async () => {
  server.use(
    http.get('/api/i18n/:lang', () => HttpResponse.json(dict)),
    http.get('/api/topics/hope', () => HttpResponse.json({ error: 'x' }, { status: 404 })),
  )
  renderTopic()
  expect(await screen.findByText('Щось пішло не так')).toBeInTheDocument()
})
