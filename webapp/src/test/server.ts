import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'

export const i18nUk = {
  'app.tabs.home': 'Головна',
  'app.tabs.bible': 'Біблія',
  'app.tabs.plans': 'Плани',
  'app.tabs.prayers': 'Молитви',
  'app.tabs.profile': 'Профіль',
  'app.tabs.pastor': 'Пастир',
  'app.greeting.morning': 'Доброго ранку',
  'app.greeting.day': 'Добрий день',
  'app.greeting.evening': 'Добрий вечір',
  'app.greeting.night': 'Доброї ночі',
}

export const meFixture = {
  tg_id: 1,
  first_name: 'Олексій',
  lang: 'uk',
  translation: 'ua_ogienko',
  timezone: 'Europe/Kyiv',
  reading_days: 3,
  prayer_days: 2,
  chapters_read: 0,
}

export const server = setupServer(
  http.get('/api/i18n/:lang', () => HttpResponse.json(i18nUk)),
  http.get('/api/me', () => HttpResponse.json(meFixture)),
)
