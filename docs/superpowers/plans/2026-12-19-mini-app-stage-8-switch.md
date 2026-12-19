# Этап 8 «Переключение» — план

Модель: Opus на весь этап (исполнение — в этой сессии, без субагентов). Ветка `feature/mini-app-stage-1-bible`. TDD: тест → падение → код → тест зелёный → коммит. По ходу — только тесты изменённого кода; полный прогон — один раз в конце (задача 13).

## Решения владельца (2026-12-19, «да, по всем рекомендациям»)

1. Пуш → экран: путь в URL кнопки `web_app` (`WEBAPP_URL + "/plans/progress/12"`), без `startapp` и `/newapp`.
2. Без `/start`: `requestWriteAccess` при включении уведомлений в приложении; ошибка «bot can't initiate conversation» не выключает пуши навсегда.
3. Удаление старой reply-клавиатуры — админ-командой `/broadcast_moved`, один раз (ключ в `migrations_applied.txt`).
4. Тексты `/start` и «переехал» — черновики ниже, утверждаются вместе с планом.
5. `/app` — удалить.
6. Старые ключи локалей — оставить (удаление отдельной задачей после запуска).
7. Из мелочей аудита — DES-1 и SEC-1; DEF-2…6 — после запуска.
8. Превью 640×360 для @BotFather делает владелец.
9. Smoke-тест тёмной темы — поправлен (1fd6576).

## Точки в коде (graphify, 2026-12-19)

| Что | Где |
|---|---|
| `/start` | `handlers/start.py:42` `cmd_start` (+ `onboard:*`, `open_menu` там же) |
| Пуши | `services/scheduler.py:68` `_deliver`, `:92` `_send_verse_to_user`, `:151` `_send_prayer_to_user`, `:241` `_send_plans_to_user`; `:61` `_unsubscribe` |
| Роутеры | `main.py:15-16` импорт, `:81-104` `include_router`; `:34` `set_bot_commands` (start/menu/help) |
| Аналитика | `services/analytics_service.py:38` `_CALLBACK_CATEGORY`, `:101` `classify_callback`; `middlewares/analytics.py:21,62` импорт и вызов `handlers.freetext.reset_strikes` |
| Платежи Stars | `handlers/donate.py:208` `process_pre_checkout`, `:216` `process_successful_payment`, `:261` `_notify_admin_donation` (→ `DonateService.add`) |
| Ответ админа | `handlers/feedback.py:182` `relay_admin_reply` (`F.reply_to_message`, `FeedbackService.find_relay`) |
| Админ-фильтр, https-проверка | `handlers/app_entry.py:21` `is_admin`, `:27` разбор `WEBAPP_URL` |
| Метка миграций | `database.py:53-65` `_MIGRATIONS_SENTINEL`, `_applied_migrations`, `_mark_migration` |
| Маршруты приложения | `/`, `/bible/read/:abbrev/:chapter`, `/plans/progress/:id`, `/prayers` (`webapp/src/app/router.tsx`, `screens/*/`) |
| Тема | `webapp/src/app/telegramTheme.ts` `initTelegramTheme` (читает тему один раз) |
| SDK | `@telegram-apps/sdk` 3.11.8: `requestWriteAccess` есть; `initData.user.allows_write_to_pm` есть |

Найдено попутно: `relay_admin_reply` ловит **любой** reply и молча выходит — в aiogram это считается обработкой, дальше апдейт не идёт. После этапа 8 обычный пользователь, ответивший реплаем на старое сообщение бота, не получит «переехал». Чиним в задаче 4 (админ-проверка в фильтре).

## Тексты (черновик на утверждение, задача 2)

Новые ключи `moved.*` во всех 4 локалях. Кнопки пушей — существующие ключи (`verse.open_chapter`, `pray.notif.push_open`, `plan.menu_button`), новых не надо.

| Ключ | ru | uk | en | es |
|---|---|---|---|---|
| `moved.start_new` | Привет, {name}! 👋\n\nBible Way теперь — приложение прямо в Telegram: Библия, планы чтения, молитвы и ИИ Пастырь в одном месте.\n\nНажми кнопку ниже, чтобы открыть. | Привіт, {name}! 👋\n\nBible Way тепер — застосунок просто в Telegram: Біблія, плани читання, молитви та ШІ Пастир в одному місці.\n\nНатисни кнопку нижче, щоб відкрити. | Hi, {name}! 👋\n\nBible Way is now an app right inside Telegram: the Bible, reading plans, prayers and the AI Pastor in one place.\n\nTap the button below to open it. | ¡Hola, {name}! 👋\n\nBible Way ahora es una app dentro de Telegram: la Biblia, planes de lectura, oraciones y el Pastor IA en un solo lugar.\n\nPulsa el botón de abajo para abrirla. |
| `moved.start_back` | С возвращением, {name}! Всё теперь в приложении — нажми кнопку ниже. | З поверненням, {name}! Усе тепер у застосунку — натисни кнопку нижче. | Welcome back, {name}! Everything is in the app now — tap the button below. | ¡Bienvenido de nuevo, {name}! Ahora todo está en la app: pulsa el botón de abajo. |
| `moved.text` | Bible Way переехал в приложение 📱\nВсё, что было в меню бота, теперь там, а ваши закладки, планы и дни со Словом сохранены. Стих и молитва дня по-прежнему придут сюда, в чат. | Bible Way переїхав у застосунок 📱\nУсе, що було в меню бота, тепер там, а ваші закладки, плани та дні зі Словом збережені. Вірш і молитва дня, як і раніше, приходитимуть сюди, у чат. | Bible Way has moved into an app 📱\nEverything from the bot menu is there now, and your bookmarks, plans and days with the Word are saved. The verse and prayer of the day will still come here, to this chat. | Bible Way se ha mudado a una app 📱\nTodo lo que había en el menú del bot está ahí, y tus marcadores, planes y días con la Palabra se conservan. El versículo y la oración del día seguirán llegando aquí, a este chat. |
| `moved.menu_hint` (только в рассылке, где кнопки нет) | Открыть — кнопка «Bible Way» слева от поля ввода. | Відкрити — кнопка «Bible Way» ліворуч від поля введення. | To open it, tap the “Bible Way” button next to the message field. | Para abrirla, pulsa el botón «Bible Way» junto al campo de mensaje. |
| `moved.open` | 📖 Открыть Bible Way | 📖 Відкрити Bible Way | 📖 Open Bible Way | 📖 Abrir Bible Way |

Имя: `html.escape(first_name or "друг")` — как сейчас.

## Задачи

### 1. `services/webapp_link.py` — ссылки в приложение
- Тест `tests/services/test_webapp_link.py`: `app_url("/plans/progress/3")` → `https://x.app/plans/progress/3` (без двойного `/`); пустой / `http://` `WEBAPP_URL` → `None`; `app_button(text, path)` → `InlineKeyboardButton(web_app=WebAppInfo(url=...))` или `None`.
- Код: `app_url(path: str = "/") -> str | None`, `app_button(text, path) -> InlineKeyboardButton | None`. https-проверка переезжает сюда из `app_entry.py`. Без `WEBAPP_URL` Telegram отверг бы `web_app`-кнопку на `http`, поэтому `None` → сообщение уходит без кнопки (и строка в лог один раз при старте, задача 9).
- Файл — в списки ruff/mypy/coverage (CLAUDE.md, `ci.yml`).

### 2. Локали `moved.*`
- Тест: ключи `moved.*` есть во всех 4 файлах и `t()` не возвращает `[moved…]` (в `tests/services/test_webapp_link.py` или отдельный `tests/test_locales_moved.py`).
- Код: тексты из таблицы выше.

### 3. `/start` → приветствие + кнопка `web_app`
- Тесты `tests/handlers/test_start.py` (фейковый `Message`, `UserService` на временной БД из `conftest`): новый пользователь создаётся (язык из `language_code`), один ответ `moved.start_new` с кнопкой `web_app` на `/`; старый — `moved.start_back`; без `WEBAPP_URL` — тот же текст без кнопки.
- Код: `cmd_start` переписан; `onboard:*` и `open_menu` удалены (часовой пояс предлагает приложение — `TimezoneOffer`).

### 4. Роутер `moved` + починка реплая админа
- Тесты `tests/handlers/test_moved.py`: любой callback (`read:ch:GEN:1`, `open_menu`, `xyz`) → `callback.answer()` + сообщение `moved.text` с кнопкой; любой текст/команда `/menu` в личке → то же; сообщение в группе → тишина; реплай обычного пользователя в личке → «переехал»; реплай админа на уведомление (есть `FeedbackRelay`) → доставка автору как раньше.
- Код: `handlers/moved.py` (`router.callback_query()` и `router.message(F.chat.type == "private")`); `relay_admin_reply` — админ-проверка и чат переезжают в фильтры декоратора, чтобы чужие реплаи шли дальше.

### 5. Пуши с кнопками в приложение
- Тесты (обновить `tests/services/test_scheduler_plans.py`, новый `tests/services/test_scheduler_push_buttons.py`): стих → одна кнопка `web_app` на `/bible/read/<abbrev>/<chapter>` (`verse.open_chapter`); молитва → `/prayers` (`pray.notif.push_open`); один план → `/plans/progress/<id>` (`plan.menu_button`); несколько → по кнопке на каждый `progress.id` с именем плана; без `WEBAPP_URL` → без `reply_markup`. Ни одной `callback_data` в пушах.
- Код: три функции `_send_*_to_user`. Тексты пушей не меняются.
- Поведение меняется: день со Словом раньше засчитывала кнопка «Прочитал» в пуше; теперь — чтение главы в приложении (`/api/bible/read` → `CounterService.touch`). Счётчик по-прежнему только растёт.

### 6. `_deliver`: не выключать пуши тем, кто не нажимал `/start`
- Тест: `TelegramForbiddenError("Forbidden: bot can't initiate conversation with a user")` → `_unsubscribe` не вызван, аналитика `error`; `"bot was blocked by the user"` → отписка, как раньше.
- Код: проверка текста ошибки в `_deliver` (`shortcut:` комментарий — опора на текст ошибки Telegram, нет отдельного кода).

### 7. Приложение: разрешение писать
- Тест vitest (`Settings.test.tsx`, мок SDK): включение стиха или молитвы дня при `allows_write_to_pm !== true` вызывает `requestWriteAccess`; при `true` — не вызывает; выключение — не вызывает; отказ пользователя не мешает сохранить настройку.
- Код: `webapp/src/screens/profile/Settings.tsx` (+ маленький помощник в `webapp/src/app/`, если нужен в двух местах).
- e2e: открыть приложение сразу на `/plans/progress/<id>`, `/prayers`, `/bible/read/GEN/1` — нужный экран, кнопка «Назад» ведёт в корень вкладки (`useBackButton(to)` уже переходит на фиксированный путь). Если `screens.ts`/a11y уже открывает эти пути напрямую — добавить только проверку заголовка экрана.

### 8. Админ-команда `/broadcast_moved`
- Тесты `tests/handlers/test_broadcast_moved.py` (фейковый бот): не-админ → идёт в `moved`; админ → всем пользователям из `users` уходит `moved.text + moved.menu_hint` с `ReplyKeyboardRemove`; `RetryAfter` → повтор; `Forbidden` одного не обрывает рассылку; по окончании ключ `2026-12_moved_broadcast` записан, админ получает «отправлено N, ошибок M»; повторный вызов → «уже сделано», рассылки нет; второй вызов во время идущей рассылки → «уже идёт».
- Код: в `handlers/moved.py` (команда — до общего обработчика) + функция в `services/scheduler.py` рядом с `_deliver` (переиспользует `_deliver`, пауза 0,05 с ≈ 20/с, работает фоновой задачей `asyncio`, чтобы не держать апдейт). `_applied_migrations`/`_mark_migration` из `database.py` — сделать публичными (`applied_migrations`, `mark_migration`).
- Ключ пишется **в конце**: если Railway перезапустит бота посреди рассылки, повтор дошлёт всем заново (часть получит сообщение дважды) — это лучше, чем недослать. Пометка `shortcut:`.
- Время: ~20 пользователей в секунду (1000 — меньше минуты).

### 9. Menu Button и команды
- Тест `tests/test_main_setup.py` (мок `Bot`): при https `WEBAPP_URL` вызывается `set_chat_menu_button(MenuButtonWebApp(text="Bible Way", web_app=WebAppInfo(url=...)))`; без — не вызывается, warning в лог; `set_my_commands` — только `/start`.
- Код: `main.py` — `setup_menu_button(bot)` best-effort рядом с `set_bot_commands` (сеть на старте не должна ронять бота).

### 10. Удаление старого чата бота
Порядок: сначала задачи 3–9 (новые пути покрыты тестами), потом удаление; после — `graphify update .` и проверка ниже.

**Удаляются:**
- `handlers/`: `menu`, `help`, `settings`, `read`, `verse`, `topics`, `pray`, `prayer_notifications`, `prayer_favorites`, `bookmarks`, `notifications`, `cabinet`, `search`, `plan`, `ai_pastor`, `app_entry`, `freetext`, `reply_menu`.
- `handlers/donate.py` — всё, кроме `process_pre_checkout`, `process_successful_payment`, `_notify_admin_donation` (FSM, экраны, `_send_invoice` — удалить; счёт Stars выставляет API `POST /api/donate/stars-invoice`).
- `handlers/feedback.py` — всё, кроме `relay_admin_reply` (FSM и экраны отзывов — в приложении, `POST /api/feedback`).
- `keyboards/` — весь пакет (после удаления импортёров у всех 16 файлов ноль вызывающих).
- `services/`: `menu_text`, `cabinet_text`, `settings_text`, `prayer_text`, `plan_text` (импортёры — только удаляемые handlers; `plan_text` уже без импортёров).
- `tests/handlers/`: `test_ai_pastor_handler`, `test_app_entry`, `test_bookmark_texts`, `test_plan_open`.
- `main.py`: импорты и `include_router` удалённых; новый порядок: `chatid` → `feedback` (реплай админа) → `donate` (платежи) → `start` → `moved` (последним).
- `middlewares/analytics.py`: импорт и вызов `reset_strikes`.
- `services/analytics_service.py`: `_CALLBACK_CATEGORY` удалить; `classify_callback` → `"moved"` для любого callback (кроме `noop` → `None`), метка `"moved": "🚚 Переезд"` в `_CATEGORY_LABEL` (видно, сколько людей ещё жмут старые кнопки). Обновить тест аналитики.

**Остаются (проверка вызывающих, graphify 2026-12-19, без удаляемых handlers):**

| Сервис | Останутся вызывающие |
|---|---|
| `ai_pastor_service` | `api/routers/ai.py`, `api/schemas.py`, `scheduler` |
| `alert_service`, `analytics_service` | `main.py`, `database.py`, `scheduler`, `middlewares/analytics.py`, `api/middleware.py` |
| `bible_service` | `main.py`, `scheduler`, `api/routers/{bible,plans,home,topics,bookmarks}`, `user_service`, `topic_service`, `prayer_service` |
| `bookmark_service` | `api/routers/{bookmarks,bible,home}` |
| `bot_meta` | `main.py` (prewarm), `scheduler` (ссылка «Поделиться» в молитве) |
| `counter_display` | `scheduler`, `api/routers/{plans,prayers,bible}`, `api/schemas.py` |
| `counter_service`, `prayer_counter_service`, `reading_service` | `api/routers/{plans,me,prayers,bible}`, `counter_display` |
| `donate_service` | `handlers/donate.py` (`successful_payment`) |
| `feedback_service` | `handlers/feedback.py` (реплай), `api/routers/feedback.py` |
| `i18n`, `timezones`, `user_service` | `api/*`, `scheduler`, `handlers/{start,donate,feedback,moved}`, `middlewares/analytics.py` |
| `plan_service`, `prayer_service`, `prayer_favorite_service`, `prayer_request_service`, `topic_service` | `api/routers/*`, `scheduler`, `main.py` |
| `share` | `scheduler` (`prayer_share_link_html`); функции, которые звал только `prayer_text`, — удалить, если `graphify callers` пуст |
| `scheduler`, `errors` | `main.py`; `api/*` |

Проверка после удаления: `graphify update .`; для каждого сервиса из таблицы `graphify importers services/<f>.py` — не пусто; `grep -rn "from keyboards\|handlers\.\(menu\|freetext\|reply_menu\)" --include=*.py .` — пусто; `python -c "import main"` (импорт без запуска).

### 11. DES-1: тема меняется на лету
- Тест vitest (`telegramTheme.test.ts`, мок SDK): после события смены темы `data-theme` меняется `light` ↔ `dark`.
- Код: в `initTelegramTheme` подписка `themeParams.isDark.sub(...)` (или `on('theme_changed')`) → `data-theme`.

### 12. SEC-1: заголовки статики
- Тест `tests/api/test_static.py`: ответы статики (`/`, `/assets/x.js`, путь SPA) несут `X-Content-Type-Options: nosniff` и `Referrer-Policy: strict-origin-when-cross-origin`; `X-Frame-Options` нет.
- Код: `api/static.py`.

### 13. Конец этапа
- Полный прогон один раз (как в базовой проверке, с `E2E_PYTHON=../bible_bot/venv/bin/python` и `venv` из основной папки): pytest с покрытием ≥ 90 %, ruff, `ruff format --check`, mypy, openapi, eslint, tsc, vitest, build, e2e, `pnpm e2e:visual`.
- Финальное ревью ветки на Opus — `ponytail:ponytail-review`.
- `CLAUDE.md`: Router order, Layering, Feedback/FAQ, Notifications hub, Freetext, Single process (нет `_strikes`, есть флаг рассылки), Wiring (Menu Button), env `WEBAPP_URL` (теперь обязателен для кнопок), Mini App migration → «завершён после мёрджа».
- `DEPLOY.md`: A6.2 шаг 3 (BotFather без `/newapp`), «Stage 8 reminder» → закрыт задачей 6/7, порядок выкладки (блок ниже), откат.
- `HANDOFF.md`: новое состояние бота, что удалено, что осталось, отложенное (старые ключи локалей, DEF-2…6).

## Руками владельца (агент не делает)

1. **Бэкап** `bot.db` с Railway и `scripts/verify_data.py snapshot` (DEPLOY A6.1). Хранить локально до конца проверки.
2. **Railway:** домен сервиса и `WEBAPP_URL=https://…` (A6.2) — **до** выкладки: без него у `/start`, пушей и «переехал» не будет кнопки.
3. **@BotFather:** описание и короткое описание бота (`/setdescription`, `/setabouttext`), превью 640×360. `/newapp` не нужен. Menu Button бот ставит сам на старте.
4. **Пуш** ветки и **мёрдж PR #21** — только по прямому «да».
5. **Выкладка**, затем `verify_data.py compare` — код 0.
6. **Проверка с телефона обычного пользователя (не админа):** `/start` → кнопка открывает приложение; кнопка меню слева от поля ввода; старая кнопка в истории чата и любой текст → «переехал» с кнопкой; на следующий день — пуш стиха с кнопкой «читать главу» открывает главу.
7. После проверки — **`/broadcast_moved`** в личке боту (один раз); дождаться отчёта «отправлено N, ошибок M».

## Откат

- Схема БД в этапе 8 не меняется (только строка `2026-12_moved_broadcast` в `migrations_applied.txt`), поэтому откат = Railway → Deployments → предыдущая выкладка (`main` до мёрджа) → Redeploy. Таблицы этапов 1–7 старому коду не мешают (`create_all` только добавляет).
- Menu Button после отката останется «приложением»: @BotFather → Bot Settings → Menu Button → убрать (или `/setmenubutton`).
- Рассылку `ReplyKeyboardRemove` не откатить; старый `/start` сам вернёт reply-клавиатуру при следующем нажатии.
- Если после выкладки `verify_data.py compare` не 0 — сначала откат, потом восстановление `bot.db` из бэкапа (A6.1), только после этого разбираться.

## Риски

- Удаление роутеров пропустит живой путь — закрыто: тесты платежа (задача 10 оставляет `successful_payment`, тест на `DonateService.add`), реплая админа (задача 4), `chatid` (существующий путь, тест на пересланное сообщение — добавить, если нет).
- Рассылка задвоится — блокировка в процессе + ключ; при рестарте посреди — частичный повтор (принято).
- `web_app`-кнопки работают только в личке — все пуши личные; в группах `moved` молчит.
- Без `WEBAPP_URL` бот не падает, но без кнопок — поэтому шаг 2 владельца до выкладки.

Не входит: удаление старых ключей локалей, DEF-2…6, картинка-превью (владелец), Postgres.
