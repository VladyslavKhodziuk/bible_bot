import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes, useLocation } from 'react-router-dom'
import { vi } from 'vitest'
import { i18nUk, server } from '../test/server'
import { TestProviders } from '../test/TestProviders'
import { Prayers } from './Prayers'

const dict = {
  ...i18nUk,
  'app.loading': 'Завантаження…',
  'app.error.generic': 'Щось пішло не так',
  'app.error.retry': 'Ще раз',
  'app.prayers.tab_today': 'Сьогодні',
  'app.prayers.tab_mine': 'Мої',
  'app.prayers.tab_favorites': 'Обране',
  'app.prayers.amen': 'Амінь',
  'app.prayers.amen_done': 'Бог чує',
  'app.prayers.days_praying': 'Днів у молитві: {days}',
  'app.prayers.counter_progress_toast': 'День зараховано',
  'app.prayers.close': 'Закрити',
  'app.prayers.topics': 'За темами',
  'app.prayers.topics_title': 'Молитви за темами',
  'app.prayers.another': 'Інша',
  'app.prayers.empty_today': 'Молитви немає',
  'app.prayers.fav_add': 'В обране',
  'app.prayers.fav_remove': 'Прибрати з обраного',
  'app.prayers.fav_limit': 'Ліміт обраного: {max}',
  'app.prayers.fav_empty': 'Збережених немає',
  'app.prayers.mine_active': 'Активні',
  'app.prayers.mine_answered': 'Почуті',
  'app.prayers.tag_all': 'Усі',
  'app.prayers.tag_family': 'Родина',
  'app.prayers.tag_work': 'Робота',
  'app.prayers.tag_health': 'Здоров’я',
  'app.prayers.tag_gratitude': 'Подяка',
  'app.prayers.tag_none': 'Без мітки',
  'app.prayers.search': 'Пошук',
  'app.prayers.add': 'Додати молитву',
  'app.prayers.edit_title': 'Змінити прохання',
  'app.prayers.new_title': 'Нове прохання',
  'app.prayers.field_title': 'Про що молитва',
  'app.prayers.field_text': 'Подробиці',
  'app.prayers.field_tag': 'Мітка',
  'app.prayers.save': 'Зберегти',
  'app.prayers.delete': 'Видалити',
  'app.prayers.delete_confirm': 'Видалити «{title}»?',
  'app.prayers.mark_answered': 'Позначити почутою',
  'app.prayers.mark_active': 'Повернути в активні',
  'app.prayers.answered_on': 'Почута {date}',
  'app.prayers.limit_reached': 'Ліміт: {max}',
  'app.prayers.empty_active': 'Прохань немає',
  'app.prayers.empty_answered': 'Почутих немає',
  'app.prayers.empty_search': 'Нічого не знайдено',
  'pray.counter.onboarding': '<b>Перший день у молитві</b>',
  'pray.counter.daily_progress': 'Уже {streak} днів',
  'pray.counter.milestones.3': 'Три дні!',
  'counter.donate_addendum': 'Підтримай проєкт',
}

const prayer = (id = 'p1', over: object = {}) => ({
  id, title: `Молитва ${id}`, text: `Текст ${id}`, ref: { abbrev: 'ps', chapter: 23, verse: 1, book: 'Псалми', text: 'Господь — пастир мій' },
  is_favorite: false, ...over,
})
const today = (over: object = {}) => ({ prayer: prayer(), date: '2026-12-19', amen_today: false, prayer_days: 2, ...over })
const req = (id: number, over: object = {}) => ({
  id, title: `Прохання ${id}`, text: null, tag: null, answered_at: null,
  created_at: '2026-12-01T10:00:00', updated_at: '2026-12-01T10:00:00', ...over,
})
const list = (items: object[], max = 200) => ({ items, total: items.length, max })

function mock(handlers: Parameters<typeof server.use>) {
  server.use(http.get('/api/i18n/:lang', () => HttpResponse.json(dict)), ...handlers)
}
const Where = () => {
  const l = useLocation()
  return <p data-testid="where">{l.pathname + l.search}</p>
}
function renderAt(route: string) {
  render(
    <>
      <Routes>
        <Route path="/prayers/*" element={<Prayers />} />
      </Routes>
      <Where />
    </>,
    { wrapper: (p) => <TestProviders {...p} route={route} /> },
  )
}

// The dictionary loads after /api/me: wait for a translated label before querying by name.
const ready = () => screen.findByRole('button', { name: 'Сьогодні' })

test('today: amen posts once, shows the counter note and hides the button', async () => {
  let calls = 0
  let done = false
  mock([
    http.get('/api/prayers/today', () => HttpResponse.json(today({ amen_today: done, prayer_days: done ? 1 : 0 }))),
    http.post('/api/prayers/amen', () => {
      calls += 1
      done = true
      return HttpResponse.json({ count: 1, same_day: false, kind: 'onboarding', milestone: null })
    }),
  ])
  renderAt('/prayers')
  await ready()
  expect(await screen.findByText('Текст p1')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Амінь/ }))
  expect(await screen.findByText('Перший день у молитві')).toBeInTheDocument()
  expect(await screen.findByText(/Бог чує · Днів у молитві: 1/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Амінь/ })).not.toBeInTheDocument()
  expect(calls).toBe(1)
})

test('today: already prayed today shows the counter instead of the button', async () => {
  mock([http.get('/api/prayers/today', () => HttpResponse.json(today({ amen_today: true, prayer_days: 5 })))])
  renderAt('/prayers')
  await ready()
  expect(await screen.findByText(/Бог чує · Днів у молитві: 5/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Амінь/ })).not.toBeInTheDocument()
})

test('today: milestone card text comes from the milestone key', async () => {
  mock([
    http.get('/api/prayers/today', () => HttpResponse.json(today())),
    http.post('/api/prayers/amen', () => HttpResponse.json({ count: 3, same_day: false, kind: 'milestone', milestone: 3 })),
  ])
  renderAt('/prayers')
  await ready()
  await userEvent.click(await screen.findByRole('button', { name: /Амінь/ }))
  expect(await screen.findByText(/Три дні!/)).toBeInTheDocument()
})

test('today: API error shows retry', async () => {
  mock([http.get('/api/prayers/today', () => HttpResponse.json({ error: 'x' }, { status: 500 }))])
  renderAt('/prayers')
  await ready()
  expect(await screen.findByRole('button', { name: 'Ще раз' })).toBeInTheDocument()
})

test('today: favorite toggle sends PUT', async () => {
  let put = false
  mock([
    http.get('/api/prayers/today', () => HttpResponse.json(today())),
    http.put('/api/prayers/favorites/p1', () => {
      put = true
      return new HttpResponse(null, { status: 204 })
    }),
  ])
  renderAt('/prayers')
  await ready()
  await userEvent.click(await screen.findByRole('button', { name: 'В обране' }))
  await waitFor(() => expect(put).toBe(true))
})

test('today: favorite limit (409) shows the limit message', async () => {
  mock([
    http.get('/api/prayers/today', () => HttpResponse.json(today())),
    http.put('/api/prayers/favorites/p1', () => HttpResponse.json({ error: 'limit_exceeded' }, { status: 409 })),
  ])
  renderAt('/prayers')
  await ready()
  await userEvent.click(await screen.findByRole('button', { name: 'В обране' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Ліміт обраного')
})

test('favorites tab: lists saved prayers and the empty state', async () => {
  mock([http.get('/api/prayers/favorites', () => HttpResponse.json({ items: [prayer('a', { is_favorite: true })], max: 10 }))])
  renderAt('/prayers?tab=favorites')
  await ready()
  expect(await screen.findByText('Текст a')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Прибрати з обраного' })).toBeInTheDocument()
})

test('favorites tab: empty', async () => {
  mock([http.get('/api/prayers/favorites', () => HttpResponse.json({ items: [], max: 10 }))])
  renderAt('/prayers?tab=favorites')
  await ready()
  expect(await screen.findByText('Збережених немає')).toBeInTheDocument()
})

const mine = [
  req(1, { title: 'За сім’ю', tag: 'family', text: 'для дітей' }),
  req(2, { title: 'Робота', tag: 'work' }),
  req(3, { title: 'Дякую', tag: 'gratitude', answered_at: '2026-12-10T10:00:00' }),
]

test('mine: active/answered split, tag filter and text search', async () => {
  mock([http.get('/api/prayers/requests', () => HttpResponse.json(list(mine)))])
  renderAt('/prayers?tab=mine')
  await ready()
  expect(await screen.findByText('За сім’ю')).toBeInTheDocument()
  expect(screen.queryByText('Дякую')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Робота' }))
  expect(screen.queryByText('За сім’ю')).not.toBeInTheDocument()
  expect(screen.getByText('Робота', { selector: 'b' })).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Усі' }))
  await userEvent.type(screen.getByRole('searchbox', { name: 'Пошук' }), 'ДІТЕЙ')
  expect(screen.getByText('За сім’ю')).toBeInTheDocument()
  expect(screen.queryByText('Робота', { selector: 'b' })).not.toBeInTheDocument()
  await userEvent.clear(screen.getByRole('searchbox'))
  await userEvent.type(screen.getByRole('searchbox'), 'немає такого')
  expect(screen.getByText('Нічого не знайдено')).toBeInTheDocument()
  await userEvent.clear(screen.getByRole('searchbox'))
  await userEvent.click(screen.getByRole('button', { name: 'Почуті' }))
  expect(screen.getByText('Дякую')).toBeInTheDocument()
})

test('mine: empty states', async () => {
  mock([http.get('/api/prayers/requests', () => HttpResponse.json(list([])))])
  renderAt('/prayers?tab=mine')
  await ready()
  expect(await screen.findByText('Прохань немає')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Почуті' }))
  expect(screen.getByText('Почутих немає')).toBeInTheDocument()
})

test('mine: the checkbox marks a request answered', async () => {
  const bodies: unknown[] = []
  mock([
    http.get('/api/prayers/requests', () => HttpResponse.json(list(mine))),
    http.patch('/api/prayers/requests/1', async ({ request }) => {
      bodies.push(await request.json())
      return HttpResponse.json(req(1, { answered_at: '2026-12-19T10:00:00' }))
    }),
  ])
  renderAt('/prayers?tab=mine')
  await ready()
  const row = (await screen.findByText('За сім’ю')).closest('li') as HTMLElement
  await userEvent.click(within(row).getByRole('checkbox', { name: 'Позначити почутою' }))
  await waitFor(() => expect(bodies).toEqual([{ answered: true }]))
})

test('mine: at the limit the add button is disabled and the limit is shown', async () => {
  mock([http.get('/api/prayers/requests', () => HttpResponse.json({ items: [req(1)], total: 200, max: 200 }))])
  renderAt('/prayers?tab=mine')
  await ready()
  expect(await screen.findByRole('button', { name: 'Додати молитву' })).toBeDisabled()
  expect(screen.getByText('Ліміт: 200')).toBeInTheDocument()
})

test('editor: create posts trimmed fields and returns to the list', async () => {
  const bodies: unknown[] = []
  mock([
    http.get('/api/prayers/requests', () => HttpResponse.json(list([]))),
    http.post('/api/prayers/requests', async ({ request }) => {
      bodies.push(await request.json())
      return HttpResponse.json(req(9), { status: 201 })
    }),
  ])
  renderAt('/prayers?tab=mine')
  await ready()
  await userEvent.click(await screen.findByRole('button', { name: 'Додати молитву' }))
  const save = await screen.findByRole('button', { name: 'Зберегти' })
  expect(save).toBeDisabled()
  await userEvent.type(screen.getByLabelText('Про що молитва'), '  Нове  ')
  await userEvent.click(screen.getByRole('button', { name: 'Здоров’я' }))
  await userEvent.click(save)
  await waitFor(() => expect(bodies).toEqual([{ title: 'Нове', text: null, tag: 'health' }]))
  await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/prayers?tab=mine'))
})

test('editor: edit sends the changes, delete asks for confirmation', async () => {
  const bodies: unknown[] = []
  let deleted = false
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  mock([
    http.get('/api/prayers/requests', () => HttpResponse.json(list(mine))),
    http.patch('/api/prayers/requests/2', async ({ request }) => {
      bodies.push(await request.json())
      return HttpResponse.json(req(2))
    }),
    http.delete('/api/prayers/requests/2', () => {
      deleted = true
      return new HttpResponse(null, { status: 204 })
    }),
  ])
  renderAt('/prayers/requests/2')
  const title = await screen.findByLabelText('Про що молитва')
  expect(title).toHaveValue('Робота')
  await userEvent.type(title, '!')
  await userEvent.click(screen.getByRole('button', { name: 'Зберегти' }))
  await waitFor(() => expect(bodies).toEqual([{ title: 'Робота!', text: null, tag: 'work' }]))
  renderAt('/prayers/requests/2')
  await userEvent.click((await screen.findAllByRole('button', { name: 'Видалити' }))[0])
  await waitFor(() => expect(deleted).toBe(true))
})

test('editor: unknown id goes back to the list', async () => {
  mock([http.get('/api/prayers/requests', () => HttpResponse.json(list(mine)))])
  renderAt('/prayers/requests/999')
  await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/prayers?tab=mine'))
})

test('editor: server limit (409) shows the limit message', async () => {
  mock([
    http.get('/api/prayers/requests', () => HttpResponse.json(list([]))),
    http.post('/api/prayers/requests', () => HttpResponse.json({ error: 'limit_exceeded' }, { status: 409 })),
  ])
  renderAt('/prayers/requests/new')
  await userEvent.type(await screen.findByLabelText('Про що молитва'), 'x')
  await userEvent.click(screen.getByRole('button', { name: 'Зберегти' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Ліміт: 200')
})

test('topics: list and a pool topic with "another"', async () => {
  let other = ''
  mock([
    http.get('/api/prayers/topics', () =>
      HttpResponse.json({ sections: [{ id: 's', name: 'Щоденні', topics: [{ id: 'morning', emoji: '🌅', name: 'Ранкова' }] }] }),
    ),
    http.get('/api/prayers/topics/morning', ({ request }) => {
      const u = new URL(request.url)
      other = u.searchParams.get('exclude') ?? ''
      return HttpResponse.json({
        topic: { id: 'morning', emoji: '🌅', name: 'Ранкова' },
        prayer: prayer(u.searchParams.has('random') ? 'p2' : 'p1'),
        is_pool: true,
      })
    }),
    http.get('/api/prayers/favorites', () => HttpResponse.json({ items: [], max: 10 })),
  ])
  renderAt('/prayers/topics')
  await userEvent.click(await screen.findByRole('link', { name: /Ранкова/ }))
  expect(await screen.findByText('Текст p1')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Інша/ }))
  expect(await screen.findByText('Текст p2')).toBeInTheDocument()
  expect(other).toBe('p1')
})
