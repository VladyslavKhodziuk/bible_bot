import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { vi } from 'vitest'
import { i18nUk, meFixture, server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { Profile } from './Profile'

const writeAccess = vi.hoisted(() => ({ askWriteAccess: vi.fn() }))
vi.mock('../app/writeAccess', () => writeAccess)

const uk = {
  ...i18nUk,
  'app.error.generic': 'Щось пішло не так',
  'app.profile.stats_reading_days': 'Днів зі Словом',
  'app.profile.stats_plans': 'Активні плани',
  'app.profile.stats_plans_empty': 'Немає планів',
  'app.profile.settings_title': 'Налаштування',
  'app.profile.language': 'Мова',
  'app.profile.timezone': 'Часовий пояс',
  'app.profile.translation': 'Переклад Біблії',
  'app.profile.tz_offer_title': 'Оновити пояс на {tz}?',
  'app.profile.tz_offer_text': 'Збережено: {current}',
  'app.profile.tz_offer_yes': 'Оновити',
  'app.profile.tz_offer_no': 'Не зараз',
  'app.profile.notif_verse': 'Вірш дня',
  'app.profile.notif_prayer': 'Молитва дня',
  'app.profile.feedback_idea': 'Запропонувати ідею',
  'app.profile.feedback_placeholder': 'Напиши повідомлення',
  'app.profile.feedback_send': 'Надіслати',
  'app.profile.feedback_sent': 'Дякуємо',
  'app.profile.feedback_failed': 'Не вдалося',
  'app.profile.feedback_too_short': 'Мінімум {min}',
  'app.profile.history_title': 'Історія планів',
  'app.profile.history_empty': 'Порожньо',
}
const me = {
  ...meFixture,
  notifications_enabled: true,
  notification_time: '09:00',
  prayer_notifications_enabled: true,
  prayer_notification_time: '10:00',
}
const en = { ...uk, 'app.profile.settings_title': 'Settings' }

function mock(extra: Parameters<typeof server.use> = [] as never, state = { me: { ...me } }) {
  server.use(
    http.get('/api/me', () => HttpResponse.json(state.me)),
    http.get('/api/i18n/:lang', ({ params }) => HttpResponse.json(params.lang === 'en' ? en : uk)),
    http.get('/api/plans', () => HttpResponse.json({ active: [], catalog: [], max_active: 3 })),
    http.get('/api/me/timezones', () => HttpResponse.json({ current: state.me.timezone, items: [{ name: 'Europe/Kyiv', label: 'Київ' }] })),
    http.get('/api/translations', () => HttpResponse.json({ items: [] })),
    ...extra,
  )
  return state
}
function renderAt(route: string) {
  render(
    <Routes>
      <Route path="/profile/*" element={<Profile />} />
    </Routes>,
    { wrapper: (p) => <TestProviders {...p} route={route} /> },
  )
}

beforeEach(() => localStorage.clear())

test('changing the language refetches me and the dictionary', async () => {
  const state = mock()
  let body: unknown
  server.use(
    http.patch('/api/me/settings', async ({ request }) => {
      body = await request.json()
      state.me = { ...state.me, lang: 'en' }
      return HttpResponse.json(state.me)
    }),
  )
  renderAt('/profile')
  await screen.findByText('Налаштування')
  await userEvent.selectOptions(screen.getByLabelText('Мова'), 'en')
  expect(await screen.findByText('Settings')).toBeInTheDocument()
  expect(body).toEqual({ lang: 'en' })
})

test('timezone offer is shown once per browser zone and never applied silently', async () => {
  vi.spyOn(Intl, 'DateTimeFormat').mockImplementation(
    () => ({ resolvedOptions: () => ({ timeZone: 'Asia/Tokyo' }) }) as Intl.DateTimeFormat,
  )
  let patched = false
  mock([http.patch('/api/me/settings', () => ((patched = true), HttpResponse.json(me)))])
  renderAt('/profile')
  await screen.findByText('Оновити пояс на Asia/Tokyo?')
  expect(patched).toBe(false)
  await userEvent.click(screen.getByRole('button', { name: 'Не зараз' }))
  expect(screen.queryByText('Оновити пояс на Asia/Tokyo?')).not.toBeInTheDocument()
  expect(patched).toBe(false)
  expect(localStorage.getItem('profile.tzAsked.Asia/Tokyo')).toBe('1')
  vi.restoreAllMocks()
})

test('feedback: too short is blocked, valid text is sent', async () => {
  let body: unknown
  mock([http.post('/api/feedback', async ({ request }) => ((body = await request.json()), new HttpResponse(null, { status: 204 })))])
  renderAt('/profile/feedback/idea')
  const field = await screen.findByLabelText('Напиши повідомлення')
  const send = screen.getByRole('button', { name: 'Надіслати' })
  await userEvent.type(field, 'abc')
  expect(send).toBeDisabled()
  expect(screen.getByText('Мінімум 5')).toBeInTheDocument()
  await userEvent.type(field, 'def')
  await userEvent.click(send)
  expect(await screen.findByText('Дякуємо')).toBeInTheDocument()
  expect(body).toEqual({ kind: 'idea', text: 'abcdef' })
})

test('feedback network error shows a message', async () => {
  mock([http.post('/api/feedback', () => HttpResponse.json({ error: 'x' }, { status: 503 }))])
  renderAt('/profile/feedback/bug')
  await userEvent.type(await screen.findByLabelText('Напиши повідомлення'), 'something wrong')
  await userEvent.click(screen.getByRole('button', { name: 'Надіслати' }))
  expect(await screen.findByText('Не вдалося')).toBeInTheDocument()
})

test('plan history empty state', async () => {
  mock([http.get('/api/plans/history', () => HttpResponse.json({ items: [] }))])
  renderAt('/profile/history')
  await waitFor(() => expect(screen.getByText('Порожньо')).toBeInTheDocument())
})

test('turning a push on asks Telegram to let the bot write; turning off does not', async () => {
  writeAccess.askWriteAccess.mockClear()
  const state = mock([], { me: { ...me, notifications_enabled: false } })
  server.use(
    http.patch('/api/me/notifications', () => HttpResponse.json(state.me)),
  )
  renderAt('/profile')
  await userEvent.click(await screen.findByRole('checkbox', { name: 'Вірш дня' }))
  expect(writeAccess.askWriteAccess).toHaveBeenCalledOnce()
  await userEvent.click(screen.getByRole('checkbox', { name: 'Молитва дня' }))
  expect(writeAccess.askWriteAccess).toHaveBeenCalledOnce()
})
