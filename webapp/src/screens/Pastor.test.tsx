import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { i18nUk, server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { Pastor } from './Pastor'

const dict = {
  ...i18nUk,
  'app.ai.title': 'ШІ Пастир',
  'app.ai.intro': 'Розкажи, що на серці',
  'app.ai.consent.title': 'Перш ніж почати',
  'app.ai.consent.body': 'Я — ШІ. Можна {limit} запитання на день.',
  'app.ai.consent.agree': 'Розумію, продовжити',
  'app.ai.placeholder': 'Напиши запитання',
  'app.ai.send': 'Надіслати',
  'app.ai.thinking': 'Пастир думає…',
  'app.ai.remaining': 'Залишилось: {remaining} з {limit}',
  'app.ai.limit_reached': 'На сьогодні все ({limit})',
  'app.ai.too_short': 'Закоротке: мінімум {min}',
  'app.ai.too_long': 'Задовге: максимум {max}',
  'app.ai.unavailable': 'Зараз не виходить відповісти',
  'app.ai.busy': 'Попереднє запитання ще обробляється',
  'app.ai.crisis.title': 'Ти не сам',
  'app.ai.crisis.contacts': 'Телефон: 7333',
  'app.error.generic': 'Щось пішло не так',
  'app.error.retry': 'Ще раз',
}

const status = (over: object = {}) => ({
  consented: true,
  limit: 3,
  remaining: 3,
  history: [],
  ...over,
})

function mock(...handlers: Parameters<typeof server.use>) {
  server.use(http.get('/api/i18n/:lang', () => HttpResponse.json(dict)), ...handlers)
}

function renderPastor() {
  render(
    <Routes>
      <Route path="/pastor/*" element={<Pastor />} />
    </Routes>,
    { wrapper: (p) => <TestProviders {...p} route="/pastor" /> },
  )
}

const field = () => screen.findByRole('textbox', { name: 'Напиши запитання' })
const sendBtn = () => screen.getByRole('button', { name: 'Надіслати' })

test('without consent: shows the consent screen, "agree" posts consent and opens the chat', async () => {
  let consented = false
  let posts = 0
  mock(
    http.get('/api/ai/status', () => HttpResponse.json(status({ consented }))),
    http.post('/api/ai/consent', () => {
      posts += 1
      consented = true
      return new HttpResponse(null, { status: 204 })
    }),
  )
  renderPastor()
  expect(await screen.findByText('Я — ШІ. Можна 3 запитання на день.')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Розумію, продовжити' }))
  expect(await field()).toBeInTheDocument()
  expect(posts).toBe(1)
})

test("today's history is shown with the remaining counter", async () => {
  mock(
    http.get('/api/ai/status', () =>
      HttpResponse.json(
        status({
          remaining: 2,
          history: [{ question: 'Як пробачити?', answer: 'Пробач, як і тобі', is_crisis: false, created_at: '2026-12-19T10:00:00' }],
        }),
      ),
    ),
  )
  renderPastor()
  expect(await screen.findByText('Як пробачити?')).toBeInTheDocument()
  expect(screen.getByText('Пробач, як і тобі')).toBeInTheDocument()
  expect(await screen.findByText('Залишилось: 2 з 3')).toBeInTheDocument()
})

test('ask: the button is blocked while thinking, then the answer and counter appear', async () => {
  let asked = false
  let release: () => void = () => {}
  const gate = new Promise<void>((r) => (release = r))
  mock(
    http.get('/api/ai/status', () =>
      HttpResponse.json(
        asked
          ? status({ remaining: 2, history: [{ question: 'Як молитись?', answer: 'Просто говори', is_crisis: false, created_at: '2026-12-19T10:00:00' }] })
          : status(),
      ),
    ),
    http.post('/api/ai/ask', async () => {
      await gate
      asked = true
      return HttpResponse.json({ answer: 'Просто говори', is_crisis: false, remaining: 2 })
    }),
  )
  renderPastor()
  await userEvent.type(await field(), 'Як молитись?')
  await userEvent.click(sendBtn())
  expect(await screen.findByText('Пастир думає…')).toBeInTheDocument()
  expect(sendBtn()).toBeDisabled()
  release()
  expect(await screen.findByText('Просто говори')).toBeInTheDocument()
  expect(await screen.findByText('Залишилось: 2 з 3')).toBeInTheDocument()
  expect(screen.queryByText('Пастир думає…')).not.toBeInTheDocument()
})

test('crisis answer shows the help card with contacts', async () => {
  let asked = false
  mock(
    http.get('/api/ai/status', () =>
      HttpResponse.json(
        asked
          ? status({ remaining: 2, history: [{ question: 'Мені дуже важко', answer: 'Ми поруч', is_crisis: true, created_at: '2026-12-19T10:00:00' }] })
          : status(),
      ),
    ),
    http.post('/api/ai/ask', () => {
      asked = true
      return HttpResponse.json({ answer: 'Ми поруч', is_crisis: true, remaining: 2 })
    }),
  )
  renderPastor()
  await userEvent.type(await field(), 'Мені дуже важко')
  await userEvent.click(sendBtn())
  expect(await screen.findByText('Ми поруч')).toBeInTheDocument()
  expect(await screen.findByText('Ти не сам')).toBeInTheDocument()
  expect(await screen.findByText('Телефон: 7333')).toBeInTheDocument()
})

test('model unavailable: notice with contacts, the question stays in the field, counter unchanged', async () => {
  mock(
    http.get('/api/ai/status', () => HttpResponse.json(status())),
    http.post('/api/ai/ask', () => HttpResponse.json({ answer: null, is_crisis: false, remaining: 3 })),
  )
  renderPastor()
  await userEvent.type(await field(), 'Як молитись?')
  await userEvent.click(sendBtn())
  expect(await screen.findByText('Зараз не виходить відповісти')).toBeInTheDocument()
  expect(await screen.findByText('Телефон: 7333')).toBeInTheDocument()
  expect(await field()).toHaveValue('Як молитись?')
  expect(await screen.findByText('Залишилось: 3 з 3')).toBeInTheDocument()
})

test('no attempts left: the field is disabled and the limit text is shown', async () => {
  mock(http.get('/api/ai/status', () => HttpResponse.json(status({ remaining: 0 }))))
  renderPastor()
  expect(await screen.findByText('На сьогодні все (3)')).toBeInTheDocument()
  expect(await field()).toBeDisabled()
})

test('validation: too short disables send, too long shows the hint', async () => {
  mock(http.get('/api/ai/status', () => HttpResponse.json(status())))
  renderPastor()
  const input = await field()
  await userEvent.type(input, 'abc')
  expect(sendBtn()).toBeDisabled()
  await userEvent.clear(input)
  await userEvent.click(input)
  await userEvent.paste('x'.repeat(1001))
  expect(screen.getByText('Задовге: максимум 1000')).toBeInTheDocument()
  expect(sendBtn()).toBeDisabled()
})

test('a second request while one is running (429) shows the busy notice', async () => {
  mock(
    http.get('/api/ai/status', () => HttpResponse.json(status())),
    http.post('/api/ai/ask', () => HttpResponse.json({ error: 'throttled' }, { status: 429 })),
  )
  renderPastor()
  await userEvent.type(await field(), 'Як молитись?')
  await userEvent.click(sendBtn())
  expect(await screen.findByText('Попереднє запитання ще обробляється')).toBeInTheDocument()
})

test('answer text is rendered as plain text, not HTML', async () => {
  mock(
    http.get('/api/ai/status', () =>
      HttpResponse.json(
        status({ history: [{ question: 'q?', answer: 'Привіт <b>друже</b>', is_crisis: false, created_at: '2026-12-19T10:00:00' }] }),
      ),
    ),
  )
  renderPastor()
  expect(await screen.findByText('Привіт друже')).toBeInTheDocument()
  await waitFor(() => expect(document.querySelector('b')).toBeNull())
})

test('status error shows retry', async () => {
  mock(http.get('/api/ai/status', () => HttpResponse.json({ error: 'x' }, { status: 500 })))
  renderPastor()
  expect(await screen.findByRole('button', { name: 'Ще раз' })).toBeInTheDocument()
})
