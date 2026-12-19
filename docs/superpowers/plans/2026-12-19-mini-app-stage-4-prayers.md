# Этап 4 «Молитвы» — подробный план

Ветка: `feature/mini-app-stage-1-bible`. **План, схема и ревью — Opus, разработка (сервисы по плану, API, экраны, тесты) — Sonnet.** Ревью на Opus — сразу после задачи 2 (таблица, лимит, очистка) и в конце по всей ветке этапа.

Скиллы: `ponytail:ponytail`, TDD; бэкенд — `python-best-practices`, `code:sql`; фронтенд — `telegram-mini-app-skill` (MainButton, BackButton, haptics, popup), `web:react-next`. Тесты — только изменённого кода; полный прогон один раз в конце.

## Решения владельца (2026-12-19)

- «Мои молитвы» — новая функция (в боте нет).
- Галочка = «услышана»: просьба уходит во вкладку «Услышанные»; можно вернуть в активные.
- Метки: семья, работа, здоровье, благодарность.
- Лимит **200 просьб** на человека — считаются **все не удалённые** (активные + услышанные).
- Удаление мягкое, удалённые хранятся **30 дней**, потом стираются.
- «Аминь» засчитывает день в молитве через `PrayerCounterService.touch` (как в боте).
- Навигация по просьбам: вкладки «Активные / Услышанные» + **фильтр по метке + поиск по тексту**, свежие сверху.
- Просьбу **можно редактировать**: заголовок, текст, метка.
- Лимит запросов (throttle) — **только на запись**: снять с `GET /api/me`, тем, списка закладок; оставить на `PATCH /me/settings`, `POST /me/counter/explained`, записи закладок. В молитвах — на «Аминь», избранное и все записи просьб.

## Решения исполнителя (Opus, проверить при ревью)

- **Без метки = `NULL`** вместо пятой метки `other` из дизайна (владелец назвал четыре).
- **Просьба = заголовок ≤ 120 + текст ≤ 1000 (необязателен)**, как в дизайне. Пробелы по краям срезаются; пустой заголовок → 422.
- **Миграция не нужна**: таблица новая, `create_all` создаёт её вместе с индексами. Блок в `run_migrations` не добавляем.
- **Лимит без гонки**: вставка одним `INSERT … SELECT … WHERE (SELECT COUNT(*) …) < 200`; SQLite пишет по одному, двойной тап на 199-й не даст 201.
- **Восстановления из удалённых в интерфейсе нет** (30 дней — страховка для поддержки, не корзина). Сразу после удаления — тост «Удалено» без «Отменить».
- **Молитва дня в приложении — по дате пользователя** (`local_today(tz)`), как и засчитывание «Аминь». Бот оставляем как есть (берёт дату сервера): около полуночи бот и приложение могут показать разные молитвы — терпимо, бот уходит на этапе 8.
- **Просьбы — под `/api/prayers/requests`**, один роутер `api/routers/prayers.py`, одна категория аналитики `api:prayers`.
- Поиск и фильтр — **на клиенте**: сервер отдаёт все не удалённые (≤ 200 строк).

## Задача 1 — throttle только на запись (Sonnet)

Файлы: `api/app.py`, `api/routers/{me,topics,bookmarks}.py`, `tests/api/test_middleware.py` (или где проверяется throttle), `CLAUDE.md` (пункт 9 «Wiring»).

- Убрать `dependencies=[Depends(throttle)]` с `include_router` для `me`, `topics`, `bookmarks`; повесить `Depends(throttle)` на `PATCH /me/settings`, `POST /me/counter/explained`, `POST/PATCH/DELETE /bookmarks*` (как в `plans.py`).
- Тесты: при исчерпанном лимите `GET /api/me`, `GET /api/topics`, `GET /api/bookmarks` → 200; `POST /api/bookmarks` → 429.
- `CLAUDE.md`: «throttle — только на запись (`POST /bible/read`, поиск, записи закладок/настроек/планов/молитв)».
- Коммит: `fix(api): лимит запросов только на запись и поиск`.

## Задача 2 — таблица и сервис просьб (Sonnet → ревью Opus сразу)

Файлы: `models.py`, `services/prayer_request_service.py`, `services/scheduler.py` (`_maintenance`), `tests/services/test_prayer_request_service.py`, `tests/services/test_scheduler*.py` (найти существующий тест `_maintenance`).

Модель `PrayerRequest` (`prayer_requests`):

| Колонка | Тип |
|---|---|
| `id` | int PK |
| `user_id` | BigInteger, not null (tg_id, как у `PrayerFavorite`) |
| `title` | String(120), not null |
| `text` | String(1000), null |
| `tag` | String(16), null — `family` / `work` / `health` / `gratitude` |
| `answered_at` | DateTime, null |
| `created_at`, `updated_at` | DateTime, default `utcnow` |
| `deleted_at` | DateTime, null |

Индексы: `ix_prayer_requests_user (user_id, deleted_at)` (список и подсчёт лимита), `ix_prayer_requests_deleted (deleted_at)` (очистка).

`PrayerRequestService` (статические методы, ошибки из `services/errors.py`):

- `TAGS = ("family", "work", "health", "gratitude")`, `MAX_PRAYER_REQUESTS = 200`, `DELETED_RETENTION_DAYS = 30`.
- `list_for_user(user_id) -> list[PrayerRequest]` — не удалённые, `created_at` desc, `id` desc.
- `create(user_id, title, text, tag)` — одна вставка с условием на счётчик (см. решения); 0 строк → `LimitExceeded(200)`.
- `update(user_id, request_id, *, title=…, text=…, tag=…, answered: bool | None)` — только свои и не удалённые, иначе `NotFound`; `answered=True` ставит `answered_at = utcnow()`, если ещё пусто; `False` → `NULL`; `updated_at = utcnow()`. Сторожок «не передано» отличать от `None` (`text=None` = стереть текст).
- `delete(user_id, request_id)` — `deleted_at = utcnow()`; чужая/уже удалённая → `NotFound`.
- `purge_deleted(now=None) -> int` — жёсткое удаление строк с `deleted_at < now − 30 дней`.
- **Тексты просьб не логировать** (ни в `logger`, ни в `AlertService`); в логе — только id и число.
- `_maintenance`: `await PrayerRequestService.purge_deleted()` рядом с `AIPastorService.cleanup_old_requests()` (раз в сутки в `REPORT_TIME`).
- Тесты: создание/список (свежие сверху, удалённые не видны); 200-я создаётся, 201-я → `LimitExceeded`; удаление освобождает место; услышанные считаются в лимит; два параллельных `create` на 199 → ровно одна строка (хелпер `tests/helpers/race.py`); правка чужой → `NotFound`; `answered` туда-обратно; `text=None` стирает, непереданный — не трогает; `purge_deleted` стирает 31-дневные, оставляет 29-дневные и не удалённые; `_maintenance` в `REPORT_TIME` вызывает очистку.
- Добавить `services/prayer_request_service.py` в списки ruff/mypy/покрытия (`pyproject.toml`, `.github/workflows/ci.yml`, команды в `CLAUDE.md`).
- Коммит: `feat(prayers): таблица и сервис «Мои молитвы»`.

## Задача 3 — API молитв (Sonnet)

Файлы: `api/routers/prayers.py`, `api/schemas.py`, `api/app.py` (роутер без общего throttle), `services/counter_display.py` (`prayer_counter_kind`), `tests/api/test_prayers.py`, затем `scripts/export_openapi.py` + `pnpm gen:api`.

| Метод | Путь | Ответ | throttle |
|---|---|---|---|
| GET | `/api/prayers/today` | `{prayer: PrayerOut \| null, date, amen_today, prayer_days}` | — |
| POST | `/api/prayers/amen` | `{count, same_day, kind, milestone}` | да |
| GET | `/api/prayers/random?exclude=<id>` | `PrayerOut` | — |
| GET | `/api/prayers/topics` | `{sections: [{title, topics: [{id, emoji, name}]}]}` | — |
| GET | `/api/prayers/topics/{topic_id}?random=1&exclude=<id>` | `{topic, prayer: PrayerOut, is_pool}` | — |
| GET | `/api/prayers/favorites` | `{items: [PrayerOut], max: 10}` | — |
| PUT | `/api/prayers/favorites/{prayer_id}` | 204; неизвестный id → 404; лимит → 409 `limit_exceeded` | да |
| DELETE | `/api/prayers/favorites/{prayer_id}` | 204 | да |
| GET | `/api/prayers/requests` | `{items: [RequestOut], total, max: 200}` | — |
| POST | `/api/prayers/requests` | 201 `RequestOut`; 409 `limit_exceeded` | да |
| PATCH | `/api/prayers/requests/{id}` | `RequestOut`; чужая → 404 | да |
| DELETE | `/api/prayers/requests/{id}` | 204; чужая → 404 | да |

- `PrayerOut`: `id, title, text, ref: {abbrev, chapter, verse, book, text} | null, is_favorite` — из `PrayerService._build_prayer_dict` через публичные `get_prayer_of_day` / `get_prayer_by_id` / `get_topic_prayer` / `get_random_prayer`, перевод — `user.translation`, язык — `user.lang`.
- `/today`: `get_prayer_of_day(lang, translation, target_date=local_today(tz))`; `amen_today = user.last_prayer_date == local_today(tz)`.
- `/amen`: `PrayerCounterService.touch(user.tg_id)` → `kind` по `prayer_counter_kind(result, lang)`: `is_first_time` → `onboarding`; веха с текстом `pray.counter.milestones.N` → `milestone`; `streak_grew` → `progress`; повтор за день → `null` (зеркало `build_prayer_extra`, тест на каждую ветку). Тот же `CounterKind`, что у чтения.
- `RequestIn`: `title` (strip, 1–120), `text` (strip, ≤ 1000, пустой → `null`), `tag: Literal[TAGS] | null`. `RequestPatch`: те же поля необязательны + `answered: bool`; различать «не передано» через `model_fields_set`.
- `RequestOut`: `id, title, text, tag, answered_at, created_at, updated_at`.
- Тесты: чужие id → 404 на PATCH/DELETE; лимит → 409; 422 на пустой/длинный заголовок и неизвестную метку; «Аминь» дважды → второй `same_day`, счётчик +1 один раз; `/today` по поясу пользователя (два пояса, разные даты → разные молитвы); избранное: 11-я → 409, неизвестный `prayer_id` → 404; throttle висит только на записях; **текст просьбы не попадает в логи** (`caplog` на создании и на 500).
- Коммит: `feat(api): молитвы — молитва дня, «Аминь», темы, избранное, мои просьбы`.

## Задача 4 — переводы (Sonnet)

`app.prayers.*` в 4 локали + тест ключей в `tests/api/test_i18n.py` (по образцу `app.plans.*`). Тексты молитвы дня, «Аминь», счётчика, вех, тем, избранного — **брать у бота** (`pray.*`, `pray.counter.*`, `pray.fav.*`), не выдумывать; новое только для «Моих молитв»: вкладки «Сегодня / Мои / Избранное», «Активные / Услышанные», 4 метки и «Без метки», «Добавить молитву», «Поиск», «Отметить услышанной», «Вернуть в активные», «Удалить» + подтверждение, «Лимит: {max} просьб», «Сохранить», плейсхолдеры полей, пустые состояния.

## Задача 5 — экраны (Sonnet)

Файлы: `webapp/src/api/prayers.ts`, `webapp/src/screens/Prayers.tsx` (маршруты как у `Plans.tsx`), `webapp/src/screens/prayers/` (`PrayersHome`, `TodayTab`, `RequestsTab`, `FavoritesTab`, `RequestEditor`, `TopicsScreen`, `TopicPrayer`, `prayers.css`), тесты рядом. Повторно использовать `screens/bible/{CounterCard,Loading,ScreenError}`, `useBackButton` из `screens/bible/lib`.

- `/prayers` — сегменты «Сегодня / Мои / Избранное» (вкладка в `?tab=`, чтобы «назад» возвращал туда же).
  - **Сегодня:** карточка молитвы дня (заголовок, текст, стих ссылкой в читалку), кнопка «Аминь» (haptic `notificationOccurred('success')`), после — «N дней в молитве» и карточка онбординга/вехи по `kind`; сердечко избранного; ссылки «По темам» и «Случайная молитва».
  - **Мои:** «Активные / Услышанные», чипы меток, поле поиска (по заголовку и тексту, без учёта регистра); строка: галочка «услышана» (оптимистично), метка, заголовок; тап → редактор. **MainButton** «Добавить молитву» (вне Telegram — кнопка внизу); при 200 — выключена с подписью о лимите.
  - **Избранное:** список, тап → карточка, снять из избранного.
- `/prayers/requests/new`, `/prayers/requests/:id` — редактор: заголовок, текст, метка; MainButton «Сохранить»; «Удалить» с подтверждением (`popup` SDK, вне Telegram — `confirm`).
- `/prayers/topics`, `/prayers/topics/:id` — секции и карточка темы, «Другая» для пул-тем.
- Инвалидация: после «Аминь» — `prayers-today`, `me`, `home`; после записей просьб — `prayer-requests`; избранное — `prayer-favorites` и текущая карточка.
- Тесты: «Аминь» → POST, кнопка сменяется счётчиком; повторный заход в тот же день — сразу счётчик; создание, правка, отметка услышанной (уходит во вкладку), удаление; фильтр по метке + поиск; лимит 200; избранное 10; ошибка сети.
- Коммиты по экранам.

## Задача 6 — e2e и закрытие (Sonnet)

- `webapp/e2e/prayers.spec.ts`: «Аминь» → счётчик +1, повтор не добавляет; добавить просьбу с меткой, найти поиском, отметить услышанной → во вкладке «Услышанные», удалить; молитва в избранное и обратно. `scripts/e2e_server.py` — добавить `PrayerService.load()`, если ещё нет.
- Полный прогон по `CLAUDE.md` (один раз). `HANDOFF.md`, `CLAUDE.md` (модель `PrayerRequest` в «Layering», очистка в описании `_maintenance`, «Мои молитвы» в обзоре).

## Задача 7 — финальное ревью (Opus)

По diff этапа: чужие id просьб и избранного; гонка лимита 200 (тест), очистка через 30 дней не трогает живые строки; **приватность текстов просьб** — нет в логах, аналитике (`ApiObservabilityMiddleware` пишет только категорию), алертах 500 (проверить, что в `detail` нет тела запроса), ответах чужим; «Аминь» по поясу пользователя и «только растёт»; throttle только на записи; новая таблица на копии реальной схемы (`scripts/anonymize_db.py` → временная БД, **не `bot.db`**), `verify_data.py compare`.

## Не делаем на этапе 4

Молитва покаяния (`pray.repentance.*`: текст с HTML бота, нужен безопасный рендер — отдельной задачей позже, до этапа 8); уведомления о молитве в приложении (этап 5 «Профиль»); корзина/восстановление удалённых; поиск по серверу; напоминания по просьбам; «Поделиться» молитвой (можно добавить по образцу Главной, если владелец попросит).
