# Этап 5 «Профиль» — подробный план

> **Статус (2026-12-19):** задачи 1–4 (бэкенд) выполнены — коммиты 3371319, 3ee7c97, 91acfdd, fac824c. Осталось: 5 (переводы), 6 (экраны), 7 (e2e и полный прогон), 8 (ревью Opus). Подробности и отклонения — в `HANDOFF.md`, раздел «Этап 5».

Ветка: `feature/mini-app-stage-1-bible` (коммиты уйдут в PR #21 после пуша; пуш и мёрдж — только по «да» владельца). **План и разработка — Sonnet; на Opus — задачи 1 (язык/пояс/уведомления), 2 (Stars), 8 (финальное ревью).**

Скиллы: `ponytail:ponytail`, TDD; бэкенд — `python-best-practices`, `code:api-design`, `devops:security-basics`, для Stars `ai:telegram-bots`; фронтенд — `telegram-mini-app-skill` (`openInvoice`, MainButton, BackButton, haptics), `web:react-next`. Тесты — только изменённого кода; полный прогон один раз в конце.

## Решения владельца (2026-12-19)

- Часовой пояс: выбор из списка + **одноразовое** предложение «Обновить пояс на X?», если зона браузера отличается от сохранённой. Молча не меняем никогда.
- Донаты: **Stars + внешние ссылки сразу**. Оплату в настоящем Telegram проверяет владелец руками.
- История планов: список завершённых/оставленных + «Пройти снова» **и статистика плана** (дней пройдено из N, процент, даты начала/конца).
- Отзыв/баг/идея/вопрос автору: **только текст**, как в боте.
- Язык интерфейса — как в боте: `set_language` меняет и перевод Библии на перевод этого языка; в интерфейсе подсказка об этом. Перевод потом меняется отдельно.
- Время уведомлений — **любое HH:MM** (нативный выбор времени), не часовые слоты бота.

## Решения исполнителя (проверить при ревью)

- **Один `PATCH /api/me/settings`** расширяем необязательными полями `lang`, `timezone` (кроме `translation`); нужно ≥ 1 поле, иначе 422. Если пришли `lang` и `translation` вместе — сначала язык, потом перевод. Отдельный `PATCH /api/me/notifications` для двух пушей (`verse`, `prayer`: `enabled?`, `time?` по `^([01]\d|2[0-3]):[0-5]\d$`). Оба — с throttle.
- `MeOut` дополняем: `notifications_enabled`, `notification_time`, `prayer_notifications_enabled`, `prayer_notification_time`. Фото — из `initData.user.photo_url` на клиенте, сервер его не хранит.
- **Пояс:** API принимает любую зону, проходящую `timezones.is_valid`; список для выбора — `GET /api/me/timezones` (`SUPPORTED_TIMEZONES` + текущая, если не в списке; подписи `tz_label(tz, lang)`). Одноразовость предложения — клиентский флаг в `localStorage` (на зону браузера: отклонил или принял — больше не спрашиваем про эту зону).
- **Планы:** активные — из существующего `/api/plans`; история — `GET /api/plans/history` поверх `PlanService.get_history` (статус, название, `completed_days`/`total_days`, проценты, даты); «Пройти снова» — существующий `POST /plans/{plan_id}/…` (активация), а для `abandoned` — `PlanService.resume`, если эндпоинта нет в API, добавить `POST /plans/progress/{id}/resume`. Уведомления активных планов — ссылка на экран прогресса плана (уже есть).
- **Stars:** `POST /api/donate/stars-invoice {amount}` → `{url}` через `bot.create_invoice_link(currency="XTR", provider_token="")`, сумма `DONATE_STARS_MIN..MAX` (иначе 422), payload `donate_{tg_id}_{amount}` как в боте. **Запись `Donation` — только в `successful_payment` бота**, из API не пишем. Доступ к `Bot` — через `app.state.bot` (кладётся в `main.py` при сборке сервера; в тестах/e2e — заглушка; нет бота → 503).
- `GET /api/donate/options`: пресеты, min/max и список внешних способов по правилам `keyboards/donate.py` (Monobank — `lang in (uk, ru)`, Bizum — зона из `SPAIN_ZONES`, Revolut/PayPal/Crypto — всем; только при непустой переменной). Ссылки отдаём только непустые. Номер Bizum — для кнопки «Скопировать».
- **Обратная связь:** `POST /api/feedback {kind, text}`, `kind ∈ ALL_KINDS`, текст 5…2000 (`MIN_TEXT_LENGTH = 5` как в боте; в плане изначально было 10 — исправлено при разработке), throttle. Логику `_notify_admin` и relay-маппинга (сейчас приватная в `handlers/feedback.py`) выносим в `services/feedback_service.py` публичной функцией — и бот, и API зовут её (CLAUDE.md: хендлеры не импортируют приватное друг у друга). **Текст не логируем, не кладём в алерты и аналитику**; 422 не должен эхом возвращать текст.
- FAQ: `faq.q.*`/`faq.a.*` уже в `/api/i18n`; отдельного API нет. «Вопрос автору» — тот же `/api/feedback` с `kind=question`.
- Аналитика: `api_category` строит имя по первому сегменту пути, поэтому категории — `api:me`, `api:donate`, `api:feedback`, `api:plans` (общей `api:profile` нет; решено при разработке).
- Закладки в Профиле — ссылка на `BookmarksScreen` (маршрут Библии), не копия.

## Задача 1 — настройки, язык, пояс, уведомления (Sonnet → Opus-ревью сразу)

Файлы: `api/schemas.py`, `api/routers/me.py`, `tests/api/test_me*.py`, `services/user_service.py` (если нужна валидация), `tests/services/test_scheduler*.py`.

- Схемы `SettingsIn` (опциональные `translation`, `lang`, `timezone`), `NotificationsIn`, дополнение `MeOut`; `GET /me/timezones`.
- Тесты: смена языка меняет перевод и `GET /me`; невалидная зона / время → 422; пустое тело → 422; уведомления пишутся в поля и сбрасывают кеш (`UserService.forget`); **планировщик берёт новое время и пояс** (тест `send_daily_verses` выбирает пользователя по новому `notification_time`/`timezone`).
- Коммит: `feat(api): язык, часовой пояс и уведомления в настройках`.

## Задача 2 — донаты (Sonnet → Opus-ревью сразу)

Файлы: `api/routers/donate.py` (новый), `api/app.py`, `main.py` (положить `bot` в `app.state`), `tests/api/test_donate.py`.

- `GET /donate/options`, `POST /donate/stars-invoice` (границы суммы, нет бота → 503, ошибка Telegram → 502 без деталей).
- Тесты: границы 1/2500/0/2501; правила Monobank (uk/ru), Bizum (Madrid/Canary), пустые переменные скрывают кнопки; `create_invoice_link` вызван с `XTR`, пустым `provider_token`, нужным payload; `Donation` из API не создаётся.
- Коммит: `feat(api): донаты — пресеты, способы и инвойс Stars`.

## Задача 3 — обратная связь (Sonnet)

Файлы: `services/feedback_service.py`, `handlers/feedback.py`, `api/routers/feedback.py`, `tests/api/test_feedback.py`, тест бота на вынесенную функцию.

- Вынести уведомление админов + `save_relay` в сервис; бот переключить на неё (поведение прежнее).
- API: валидация kind/длины, throttle, `FeedbackService.add` + уведомление; текст не попадает в логи/алерты.
- Тест relay: сообщение в группу сохраняет `FeedbackRelay`, ответ админа находит автора.
- Коммит: `feat(api): отзывы и вопрос автору из Mini App`.

## Задача 4 — история планов и статистика (Sonnet)

Файлы: `api/routers/plans.py`, `api/schemas.py`, `tests/api/test_plans*.py`.

- `GET /plans/history`: завершённые + отложенные пользователя (чужие не видны); поля — название, статус, `completed_days`, `total_days`, процент, `started_at`, `completed_at`. Эндпоинт «Пройти снова»/возобновить, если его нет.
- Тесты: только свои планы, порядок (свежие сверху), расчёт процентов, возобновление упирается в `MAX_ACTIVE_PLANS`.
- Коммит: `feat(api): история планов со статистикой`.

## Задача 5 — переводы (Sonnet)

- `app.profile.*` в 4 локалях (шапка, статистика, настройки, пояс-предложение, уведомления, помощь/формы, донаты, история планов, подсказка про смену перевода) + ключи в `tests/api/test_i18n.py`. Порядок ключей и плейсхолдеры одинаковы в ru/en/es/uk.
- Коммит: `feat(i18n): тексты профиля`.

## Задача 6 — экраны (Sonnet)

Файлы: `webapp/src/screens/Profile.tsx` + `webapp/src/screens/profile/*` (`Header`, `Stats`, `Settings`, `TimezoneOffer`, `Notifications`, `Help`, `FeedbackForm`, `Donate`, `PlanHistory`, `profile.css`), `webapp/src/api/profile.ts`, `router.tsx` (`/profile/*`), `lib` с `fromUtc` (вынести из `prayers/lib.ts` в общий — закладки тоже показывают даты).

- Шапка: аватар/первая буква, имя. Статистика: главы, дни со Словом, дни в молитве, активные планы (≤ 3, ссылки).
- Настройки: язык (после `PATCH` инвалидировать `me` и `i18n` — интерфейс меняется сразу), `TranslationPicker`, пояс (список + разовое предложение), время пушей (`<input type="time">`) и переключатели.
- Помощь: FAQ-аккордеон, формы (MainButton «Отправить», BackButton, haptics), донаты: пресеты + своя сумма → `openInvoice(url)` → по статусу `paid` тост «Спасибо», внешние ссылки через `openLink`, Bizum — копирование.
- История планов: карточки со статистикой и «Пройти снова».
- Тесты vitest: смена языка обновляет текст; предложение пояса показывается один раз; ошибки сети; пустые состояния.
- Коммиты по экранам: `feat(webapp): профиль — …`.

## Задача 7 — e2e и закрытие (Sonnet)

- `webapp/e2e/profile.spec.ts` (светлая и тёмная): смена языка, пояс, время пуша, отправка отзыва, история планов; Stars — только до получения ссылки (мок `openInvoice`).
- `scripts/e2e_server.py`: заглушка `bot` с `create_invoice_link`.
- Один полный прогон: pytest + покрытие ≥ 90 %, ruff, mypy, eslint, tsc, vitest, `pnpm build`, `pnpm e2e`; `export_openapi` + `pnpm gen:api`; обновить `CLAUDE.md` (Wiring п. 9: `app.state.bot`, новые роутеры), `HANDOFF.md`, списки ruff/mypy/покрытия в `pyproject.toml` и CI.
- Коммиты: `test(e2e): профиль`, `docs: HANDOFF — итог этапа 5`.

## Задача 8 — финальное ревью (Opus)

Проверить: пояс/время не перезаписываются молча и планировщик не пропускает/не дублирует рассылку после смены; смена языка не ломает перевод; сумма Stars только из границ, `Donation` пишет только бот, `PreCheckoutQuery` по-прежнему `ok=True`; чужие данные недоступны (история планов, relay); текст отзывов не в логах/алертах/422/аналитике; throttle на записях; пользователь без `/start` (создан через API) не ломает новые эндпоинты.

## Не делаем на этапе 5

Вложения в отзывы; хранение фото; онбординг пользователей, созданных через API до `/start`, и удаление старого меню бота (этап 8); Alembic; уведомления отдельных планов в Профиле (остаются на экране плана); реальная оплата Stars в тестах (проверка владельцем в настоящем Telegram).
