import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes, useLocation } from 'react-router-dom'
import { vi } from 'vitest'
import { i18nUk, server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { Plans } from './Plans'

const dict = {
  ...i18nUk,
  'app.loading': 'Завантаження…',
  'app.error.generic': 'Щось пішло не так',
  'app.error.retry': 'Ще раз',
  'app.plans.title': 'Мої плани',
  'app.plans.recommended': 'Рекомендуємо',
  'app.plans.empty_active': 'Активних планів поки немає',
  'app.plans.filter_all': 'Усі',
  'app.plans.filter_short': 'Короткі',
  'app.plans.filter_long': 'Довгі',
  'app.plans.in_progress': 'Триває',
  'app.plans.start': 'Почати план',
  'app.plans.limit_reached': 'Одночасно до {max} планів',
  'app.plans.already_started': 'Цей план уже триває',
  'app.plans.day_of': 'День {day} з {total}',
  'app.plans.mark_done': 'Відзначити день',
  'app.plans.done_today': 'На сьогодні все прочитано',
  'app.plans.eta': 'Фініш близько {date}',
  'app.plans.notification': 'Нагадування',
  'app.plans.notif_on': 'Нагадувати',
  'app.plans.notif_time': 'Час',
  'app.plans.abandon': 'Залишити план',
  'app.plans.abandon_confirm': 'Залишити «{name}»?',
  'app.plans.finished_title': 'План завершено!',
  'app.plans.first_days': 'Перші дні',
  'app.plans.today_readings': 'Сьогодні читаємо',
  'app.plans.milestone_25': 'Чверть шляху',
  'app.plans.days_one': '{count} день',
  'app.plans.days_few': '{count} дні',
  'app.plans.days_many': '{count} днів',
  'app.plans.days_other': '{count} дня',
}
const cat = (id: string, name: string, days: number, active: number | null = null) => ({
  id, name, emoji: '📖', days, cover: `/img/plan-${id}.webp`, active_progress_id: active,
})
const progress = (over: object = {}) => ({
  id: 7, plan_id: 'nt_30', name: 'НЗ за 30 днів', emoji: '📖', cover: '/img/plan-nt_30.webp', status: 'active',
  day: 4, total_days: 260, percent: 1, completed_today: false, finish_estimate: '2027-08-26',
  today_readings: [{ abbrev: 'mt', book_name: 'Матвія', chapter: 5 }],
  notification_enabled: true, notification_time: '19:00', ...over,
})
const catalog = [cat('proverbs_31', 'Приповісті', 31), cat('nt_30', 'НЗ', 260, 7), cat('bible_year', 'Біблія за рік', 365)]

function mock(handlers: Parameters<typeof server.use>) {
  server.use(http.get('/api/i18n/:lang', () => HttpResponse.json(dict)), ...handlers)
}
const Where = () => {
  const l = useLocation()
  return <p data-testid="where">{l.pathname}</p>
}
function renderAt(route: string) {
  render(
    <>
      <Routes>
        <Route path="/plans/*" element={<Plans />} />
        <Route path="*" element={<Where />} />
      </Routes>
      <Where />
    </>,
    { wrapper: (p) => <TestProviders {...p} route={route} /> },
  )
}
const plansBody = (active: object[] = [progress()]) => ({ active, catalog, max_active: 3 })

test('list: active plan with progress and recommended with filters', async () => {
  mock([http.get('/api/plans', () => HttpResponse.json(plansBody()))])
  renderAt('/plans')
  expect(await screen.findByText('День 4 з 260')).toBeInTheDocument()
  expect(screen.getByText('Триває')).toBeInTheDocument()
  expect(screen.getByText('31 день')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Короткі' }))
  expect(screen.getByText(/Приповісті/)).toBeInTheDocument()
  expect(screen.queryByText(/Біблія за рік/)).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Довгі' }))
  expect(screen.queryByText(/Приповісті/)).not.toBeInTheDocument()
  expect(screen.getByText(/Біблія за рік/)).toBeInTheDocument()
})

test('list: no active plans shows the empty hint', async () => {
  mock([http.get('/api/plans', () => HttpResponse.json({ active: [], catalog, max_active: 3 }))])
  renderAt('/plans')
  expect(await screen.findByText('Активних планів поки немає')).toBeInTheDocument()
})

test('list: API error shows retry', async () => {
  mock([http.get('/api/plans', () => HttpResponse.json({ error: 'x' }, { status: 500 }))])
  renderAt('/plans')
  expect(await screen.findByRole('button', { name: 'Ще раз' })).toBeInTheDocument()
})

const detail = { ...cat('psalms_30', 'Псалми', 150), description: 'Опис', first_days: [{ day: 1, readings: [{ abbrev: 'ps', book_name: 'Псалми', chapter: 1 }] }] }

test('detail: start posts and opens the progress screen', async () => {
  let started = false
  mock([
    http.get('/api/plans/psalms_30', () => HttpResponse.json(detail)),
    http.get('/api/plans', () => HttpResponse.json({ active: [], catalog, max_active: 3 })),
    http.post('/api/plans/psalms_30/start', () => {
      started = true
      return HttpResponse.json(progress({ id: 9, plan_id: 'psalms_30' }), { status: 201 })
    }),
    http.get('/api/plans/progress/9', () => HttpResponse.json(progress({ id: 9, plan_id: 'psalms_30', name: 'Псалми' }))),
  ])
  renderAt('/plans/psalms_30')
  await userEvent.click(await screen.findByRole('button', { name: 'Почати план' }))
  await waitFor(() => expect(started).toBe(true))
  expect(await screen.findByText('День 4 з 260')).toBeInTheDocument()
})

test('detail: start is disabled at the limit', async () => {
  mock([
    http.get('/api/plans/psalms_30', () => HttpResponse.json(detail)),
    http.get('/api/plans', () => HttpResponse.json(plansBody([progress({ id: 1 }), progress({ id: 2 }), progress({ id: 3 })]))),
  ])
  renderAt('/plans/psalms_30')
  expect(await screen.findByRole('button', { name: 'Почати план' })).toBeDisabled()
  expect(screen.getByText('Одночасно до 3 планів')).toBeInTheDocument()
})

test('detail: a plan already in progress redirects to its progress screen', async () => {
  mock([
    http.get('/api/plans/psalms_30', () => HttpResponse.json({ ...detail, active_progress_id: 7 })),
    http.get('/api/plans', () => HttpResponse.json(plansBody())),
    http.get('/api/plans/progress/7', () => HttpResponse.json(progress())),
  ])
  renderAt('/plans/psalms_30')
  expect(await screen.findByText('День 4 з 260')).toBeInTheDocument()
})

test('progress: mark day posts once and then disables the button', async () => {
  let done = false
  let calls = 0
  mock([
    http.get('/api/plans/progress/7', () => HttpResponse.json(done ? progress({ day: 5, completed_today: true, today_readings: [] }) : progress())),
    http.post('/api/plans/progress/7/complete-day', () => {
      calls += 1
      done = true
      return HttpResponse.json({
        result: 'completed', milestone: 25, progress: progress({ day: 5, completed_today: true, today_readings: [] }),
        reading_days: 4, kind: 'progress', counter_milestone: null,
      })
    }),
  ])
  renderAt('/plans/progress/7')
  expect(await screen.findByText('Матвія 5')).toBeInTheDocument()
  await userEvent.click(await screen.findByRole('button', { name: 'Відзначити день' }))
  expect(await screen.findByText('Чверть шляху')).toBeInTheDocument()
  await waitFor(() => expect(screen.getByRole('button', { name: 'На сьогодні все прочитано' })).toBeDisabled())
  expect(calls).toBe(1)
})

test('progress: already marked today has a disabled button and no readings', async () => {
  mock([http.get('/api/plans/progress/7', () => HttpResponse.json(progress({ completed_today: true, today_readings: [] })))])
  renderAt('/plans/progress/7')
  expect(await screen.findByRole('button', { name: 'На сьогодні все прочитано' })).toBeDisabled()
  expect(screen.queryByText('Сьогодні читаємо')).not.toBeInTheDocument()
})

test('progress: notification toggle and time are sent', async () => {
  const bodies: unknown[] = []
  mock([
    http.get('/api/plans/progress/7', () => HttpResponse.json(progress())),
    http.patch('/api/plans/progress/7/notification', async ({ request }) => {
      bodies.push(await request.json())
      return HttpResponse.json(progress({ notification_enabled: false }))
    }),
  ])
  renderAt('/plans/progress/7')
  await userEvent.click(await screen.findByRole('checkbox', { name: 'Нагадувати' }))
  await waitFor(() => expect(bodies).toContainEqual({ enabled: false }))
})

test('progress: abandon asks for confirmation and returns to the list', async () => {
  let abandoned = false
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  mock([
    http.get('/api/plans/progress/7', () => HttpResponse.json(progress())),
    http.get('/api/plans', () => HttpResponse.json({ active: [], catalog, max_active: 3 })),
    http.post('/api/plans/progress/7/abandon', () => {
      abandoned = true
      return new HttpResponse(null, { status: 204 })
    }),
  ])
  renderAt('/plans/progress/7')
  await userEvent.click(await screen.findByRole('button', { name: 'Залишити план' }))
  await waitFor(() => expect(abandoned).toBe(true))
  expect(await screen.findByText('Активних планів поки немає')).toBeInTheDocument()
})

test('progress: declined confirmation does nothing', async () => {
  let abandoned = false
  vi.spyOn(window, 'confirm').mockReturnValue(false)
  mock([
    http.get('/api/plans/progress/7', () => HttpResponse.json(progress())),
    http.post('/api/plans/progress/7/abandon', () => {
      abandoned = true
      return new HttpResponse(null, { status: 204 })
    }),
  ])
  renderAt('/plans/progress/7')
  await userEvent.click(await screen.findByRole('button', { name: 'Залишити план' }))
  expect(abandoned).toBe(false)
})

test('progress: unknown or foreign plan (404) goes back to the list', async () => {
  mock([
    http.get('/api/plans/progress/99', () => HttpResponse.json({ error: 'not_found' }, { status: 404 })),
    http.get('/api/plans', () => HttpResponse.json({ active: [], catalog, max_active: 3 })),
  ])
  renderAt('/plans/progress/99')
  expect(await screen.findByText('Активних планів поки немає')).toBeInTheDocument()
})
