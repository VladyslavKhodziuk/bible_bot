# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Multilingual Telegram Bible bot ("Bible Way") built on **aiogram 3.13** with async **SQLAlchemy 2.0 + aiosqlite**. Supports 4 UI languages (ru/en/es/uk) and 7 Bible translations. Features: chapter reading, search, topics, bookmarks, reading plans with notifications, prayer of the day, prayer favorites, dual "days-with-the-Word" counters (reading + prayer — only grow, never reset), per-user timezones, Telegram Stars donations, a notifications hub, an FAQ + "ask the author" flow, an AI Pastor backed by Gemini, and an in-process analytics/alerting stack.

## Mini App migration (in progress)

The bot is being moved to a Telegram Mini App (FastAPI in this process + React in `webapp/`), stage by stage. Start every new session by reading `HANDOFF.md` (state, decisions, pitfalls, next step), then the plan in `docs/superpowers/plans/`. One stage = one session; each stage gets its own detailed plan written from the real code after the previous stage is merged. Executors and task reviewers run on Sonnet, the final whole-branch review on Opus 5.5. Model per stage: stages 1, 2, 5 plan and build on Sonnet; stages 3, 4 (DB schema, scheduler/push, counters) are planned on Opus; stages 6, 7, 8 (AI/privacy, audit, switch-over) run on Opus; the final review is always Opus. Switch to Opus mid-stage for DB schema/migrations, auth/permissions, pushes/timezones/counters, deploy/data operations, or after 3 stuck fix rounds. Full table: `HANDOFF.md`. Never touch the real `bot.db`, never run `main.py` with a fake token, never push or merge without the owner's yes.

## Правила владельца (выполнять строго, дословно)

Указания владельца выполняются точно, без самодеятельности и без «улучшений». Неясное или спорящее с этим файлом — спросить одним коротким вопросом, не угадывать. То, что уже сказано здесь, не переспрашивать. Отвечать по-русски, коротко; последняя строка ответа — что пропущено или не проверено.

### Начало сессии
1. Прочитать `HANDOFF.md` (раздел этапа: «Где остановились») и этот файл. Код пока не трогать.
2. Искать код через `graphify` (`graphify def/callers/outline`), файлы читать диапазонами строк.

### Лимит Claude Code — 90% (обязательно)
1. Лимит ≥ 90% (5-часовой или недельный) → работу остановить сразу: новых шагов не начинать, коммитить нечего — только дописать «Где остановились» в `HANDOFF.md`.
2. Владельца предупредить автоматически: `PushNotification` + первая строка ответа «⛔ Лимит N%, работа остановлена».
3. Проверять `get_usage` (ccd_session_mgmt) в начале каждого хода и перед каждым крупным шагом (тесты, ревью, субагент). Уже ≥ 80% — не запускать полный прогон и субагентов, сначала спросить.
4. Автоматика: хуки `UserPromptSubmit`/`PreToolUse` в `.claude/settings.json` → `scripts/usage_guard.sh` (при ≥ 90% `continue:false` + уведомление `notify-send`). Процент приходит через статус-строку, поэтому хук срабатывает в терминальном `claude`; во вкладке Code десктоп-приложения работает пункт 3. Порог можно сдвинуть: `CLAUDE_USAGE_STOP_PCT`.

### Скиллы (вызывать через Skill ДО работы; это не пожелание)
| Что делаешь | Скиллы |
|---|---|
| Любой код: фича, правка, баг | `ponytail:ponytail`, `superpowers:test-driven-development` |
| Python/FastAPI/БД | + `python-best-practices` (при конфликте побеждает проект: без Alembic, слои, а не доменные пакеты) |
| Фронтенд Mini App | + `telegram-mini-app-skill` (тема, `BackButton`, haptics, `Safe Area`, `ready()`), `web:react-next` |
| Новая фича бота | `feature` (чеклист: 4 локали, `_CALLBACK_CATEGORY`, `main.py`) |
| Перед рефакторингом | `impact`; найти место: `where` |
| Ревью | `ponytail:ponytail-review`; перед словом «готово» — `superpowers:verification-before-completion` |
| План/исполнение этапа | `superpowers:writing-plans`, `superpowers:subagent-driven-development` |

Файлы скиллов лежат в основной папке `bible_bot/.claude/skills/` (в git не входят). В бриф каждой задачи для субагента вписывать их полные пути и какие разделы нужны.

### Тесты и проверки
- TDD: новый тест написать, запустить, увидеть падение, потом код. Запускать только тесты изменённого кода.
- Полный прогон (pytest с покрытием, ruff, mypy, `pnpm lint/tsc/test/build`, e2e) — **один раз в конце этапа**, не после каждой задачи. Ревьюеры тесты не перезапускают.
- Перед «готово» назвать, что именно запускалось и что нет.

### Модели и токены
- По умолчанию Sonnet. Opus только для: схема БД и миграции, счётчики, авторизация, финальное ревью ветки.
- Отчёты субагентов короткие, подробности в файл; в диспатч не вставлять историю прошлых задач; брифы — файлом.

### Ветки и git
- Одна ветка разработки Mini App (сейчас `feature/mini-app-stage-1-bible`); следующие этапы идут в ней же, отдельных веток на этап нет. С `main` постоянно не мёрджить. Проверка — локальный запуск. В `main` — один раз, когда готов MVP, и только после «да» владельца.
- Пуш и мёрдж только по прямому «да» владельца. Настоящий `bot.db` не трогать, `main.py` с поддельным токеном не запускать.
- Коммиты на русском, формат `тип(область): суть`; коммитить только свои файлы.
- Чужие скиллы и файлы: скачивать только по «да» владельца, сначала прочитать целиком.

### Конец сессии (автоматически, без напоминания)
Перед завершением хода, в котором менялся код или решения, обновить `HANDOFF.md`, раздел этапа:
- **Где остановились:** что сделано (коммиты), что в работе (незакоммиченное, красные тесты), следующий шаг командой/файлом.
- Решения владельца и отложенное — одной строкой каждое.
- Закоммитить только `HANDOFF.md`.
Это проверяет Stop-хук (`.claude/settings.json` → `scripts/handoff_check.sh`): пока `HANDOFF.md` не обновлён после последней работы, ход не закончится. Хук не обходить и не отключать.

## Commands

```powershell
# Setup
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run the bot (long-poll, blocks) — also serves the Mini App API on $PORT (default 8080)
python main.py
curl localhost:8080/api/health   # {"status":"ok"}
```

### E2E (Mini App, Playwright)

```bash
cd webapp
pnpm exec playwright install --only-shell chromium   # once, downloads the browser
pnpm build && pnpm e2e                               # light + dark projects, 375x812
```

Playwright starts `scripts/e2e_server.py` itself (SPA from `webapp/dist` + API on `127.0.0.1:8090`, temporary DB, test token, no Telegram/scheduler; a stub bot answers `create_invoice_link`/`send_message`) using `venv/bin/python`. The Telegram mock lives in `webapp/e2e/fixtures.ts`.

Env vars (loaded by `config.py` via `python-dotenv`):
- `BOT_TOKEN` — Telegram bot token (**required**, raises on missing).
- `GEMINI_API_KEY` — Google Gemini key for AI Pastor (**required**, raises on missing).
- `ADMIN_IDS` — comma-separated tg IDs for feedback notifications and admin alerts (optional).
- `PORT` — port of the FastAPI server that runs inside the bot process (default `8080`; Railway sets it).
- `WEBAPP_URL` — public https URL of the Mini App (default empty). `/app` (admins only, `handlers/app_entry.py`) shows the `web_app` button only for an `https://` value, otherwise tells the admin it is unset.
- `DEFAULT_TZ` — IANA zone used for new users / unknown-zone fallback (default `Europe/Madrid`).
- `FEEDBACK_REVIEW_CHAT_ID` / `FEEDBACK_BUG_CHAT_ID` / `FEEDBACK_IDEA_CHAT_ID` — group chats per feedback kind; missing → falls back to ADMIN_IDS DM.
- `DONATE_MONOBANK_URL` / `DONATE_MONOBANK_CARD` / `DONATE_REVOLUT_URL` / `DONATE_PAYPAL_URL` / `DONATE_CRYPTO_URL` / `DONATE_BIZUM_PHONE` — external donation links/numbers; a button only renders if its env var is set.
- `REPORT_CHAT_ID` / `REPORT_TIME` — daily analytics report destination + send time (HH:MM, server local). Falls back to ADMIN_IDS DM.
- `MONTHLY_REPORT_DAY` (default 25) / `CLEANUP_DAY` (default 5) — day-of-month for the monthly report and for purging old `activity_hourly` rows.
- `THROTTLE_MAX_EVENTS` (default 15) / `THROTTLE_WINDOW_SEC` (default 3) — per-user rate limit enforced by `AnalyticsMiddleware`.
- `ALERT_COOLDOWN_SEC` (default 300) / `ALERT_MEM_THRESHOLD` / `ALERT_DISK_THRESHOLD` — alert dedup window and resource thresholds.
- `AI_REQUEST_RETENTION_DAYS` (default 90) — AI request texts are purged after this many days (privacy). Keep ≥ 45 so monthly reports stay accurate.

Tests and checks (CI: `.github/workflows/ci.yml`, jobs `python` / `web` / `e2e`):

```bash
venv/bin/python -m pytest -q --cov --cov-fail-under=90      # coverage gate: api/*, services/{errors,reading_service,bookmark_service,counter_display,prayer_request_service,ai_pastor_service,webapp_link}.py, handlers/{moved,start}.py
venv/bin/ruff check api services/errors.py services/reading_service.py services/bookmark_service.py services/counter_display.py services/prayer_request_service.py services/ai_pastor_service.py services/webapp_link.py handlers/moved.py handlers/start.py tests            # ruff is enforced only on new paths; legacy code is not clean yet
venv/bin/ruff format --check api services/errors.py services/reading_service.py services/bookmark_service.py services/counter_display.py services/prayer_request_service.py services/ai_pastor_service.py services/webapp_link.py handlers/moved.py handlers/start.py tests scripts/verify_data.py scripts/anonymize_db.py scripts/e2e_server.py scripts/export_openapi.py   # CI checks formatting too — run it before every push (same path list as .github/workflows/ci.yml)
venv/bin/mypy api services/errors.py services/reading_service.py services/bookmark_service.py services/counter_display.py services/prayer_request_service.py services/ai_pastor_service.py services/webapp_link.py handlers/moved.py handlers/start.py                        # strict only for these; list them explicitly
cd webapp && pnpm lint && pnpm exec tsc --noEmit && pnpm test && pnpm build
```

E2E in CI sets `E2E_PYTHON` (interpreter for `scripts/e2e_server.py`; default `../venv/bin/python`). `bot.db` (SQLite) is auto-created on first run by `init_db()`.

## Architecture

### Wiring (`main.py`)
1. `init_db()` creates SQLAlchemy tables (`Base.metadata.create_all` — adds tables only, never alters columns).
2. `run_migrations()` applies one-shot SQL migrations that can't be expressed in `create_all` (e.g. backfilling new column defaults onto existing rows). See "Migrations" below.
3. `BibleService.load()`, `TopicService.load()`, `PlanService.load()`, `PrayerService.load()` read all YAML/JSON data files into class-level in-memory caches — loaded **once at startup**, shared across requests.
4. `AlertService.init(bot)` stashes the `Bot` so any code (services, scheduler, middleware) can DM admins without passing `bot` around. It runs **first**, before `init_db()`/`run_migrations()` (creating `Bot` makes no network call), so a migration that refuses to run (e.g. duplicate active plans) can alert admins.
5. `AnalyticsMiddleware` is registered as an **outer** middleware on `dp.update` — it sees every update, does throttling, records analytics, converts handler exceptions into admin alerts before re-raising, and resets the freetext strike counter on any successful interaction.
6. `set_bot_commands(bot)` and `bot_meta.prewarm(bot)` run best-effort (network blips at boot don't block startup).
7. Every handler module's `router` is `include_router()`ed on a single `Dispatcher`. **Order matters** (see below).
8. `setup_scheduler(bot)` starts an `AsyncIOScheduler` cron job that ticks every minute (see Scheduler below).
9. `build_server(create_app(static_dir=..., bot=bot))` (`api/server.py`) builds the uvicorn server for the Mini App API. It is created only here — after `init_db`, migrations, `.load()`, `AlertService.init` and `verify_persistence()`, and only if that returns `PersistenceStatus.OK`. `verify_persistence` never raises; on the sentinel case "was N>0 users, now 0" it alerts admins and returns `EMPTY_AFTER_DATA`: the bot keeps running as before, but the API server is not built or started (critical log line). Only writes and search share the bot's per-user throttle bucket (`api/middleware.py`, `AnalyticsService.allow`): `POST /api/bible/read`, `GET /api/bible/search`, bookmark/settings/plan/prayer writes; every other GET is not throttled. `create_app(bot=...)` stores the process `Bot` in `app.state.bot`; only endpoints that talk to Telegram use it, through `api/bot.py::require_bot` (503 when it is `None`, e.g. in tests/e2e): `POST /api/donate/stars-invoice` (`create_invoice_link`, XTR) and `POST /api/feedback` (admin notification). `Donation` rows are written only by the bot's `successful_payment` handler, never by the API. Profile endpoints (stage 5): `PATCH /api/me/settings` (`translation`/`lang`/`timezone`, ≥1 field; `lang` also resets the translation, like the bot), `PATCH /api/me/notifications` (`verse`/`prayer`: `enabled?`, `time?` HH:MM), `GET /api/me/timezones`, `GET /api/donate/options`, `GET /api/plans/history`, `POST /api/plans/progress/{id}/resume`. AI Pastor (stage 6, `api/routers/ai.py`): `GET /api/ai/status` (consent, limit, remaining, today's history), `POST /api/ai/consent` (204), `POST /api/ai/ask` (`{text}` 5..1000 → `{answer, is_crisis, remaining}`; no consent → 403, limit → 409, a second question of the same user while one is running → 429, Gemini failure → 200 with `answer: null` and the attempt not spent); texts of questions/answers are never logged. Static files come from `webapp/dist` if that folder exists (`api/static.py`: `/assets/*` immutable, any other non-`/api` GET → file or `index.html`; unknown `/api/*` and wrong methods return JSON `{"error": ...}`, never the SPA). Types contract: after changing API schemas run `venv/bin/python scripts/export_openapi.py > webapp/openapi.json` and `pnpm gen:api` in `webapp/`; `tests/api/test_openapi_contract.py` fails on drift.
10. `dp.start_polling(bot, drop_pending_updates=True)` and `server.serve()` run as two tasks in the same loop; whichever exits first stops the other (`server.should_exit`, `dp.stop_polling()`). uvicorn's own signal handlers are disabled — Ctrl+C is handled by `asyncio.run`. Pending updates are dropped on (re)start so the bot doesn't replay a stale backlog.
11. On shutdown: scheduler stops, `AnalyticsService.flush()` writes any buffered hour aggregate, then `bot.session.close()`.

**Router order** in `main.py` (top to bottom):
- `reply_menu` — **first**. The persistent reply-keyboard buttons ("Main menu / Settings / FAQ / Support") arrive as plain text; matching them with an exact-label filter here lets them work as a global FSM-escape even when feedback/donate are awaiting input.
- `feedback`, `donate` — own FSM states that intercept text input; must come before plain-text catch-alls.
- `start`, `menu`, `help`, `settings`, `read`, `verse`, `topics`, `pray`, `prayer_notifications`, `prayer_favorites`, `bookmarks`, `notifications`, `cabinet`, `search`, `plan`, `ai_pastor`, `app_entry` (`/app`, admin-only filter; non-admins fall through) — normal feature routers.
- `chatid` — **before** `freetext`, so forwarded messages (`F.forward_origin`) reach the chat-id reveal before the catch-all.
- `freetext` — **last**. Catches all unhandled text and runs the soft escalation prompt (see "Freetext catch-all").

When adding a new feature module under `handlers/`, you must both import it in `main.py` and `dp.include_router(...)` it — there is no auto-discovery.

### Layering
- **`handlers/<feature>.py`** — each module exports `router = Router()` and registers aiogram message/callback handlers. Callback-data uses `:` as separator (e.g. `read:ch:<abbrev>:<chapter>`, `changelang:<code>`, `pray:amen`, `faq:q:<id>`). Handlers stay thin: resolve user → call services → render via keyboards + i18n. `noop` callbacks are explicitly ignored by analytics.
- **`services/<feature>_service.py`** — all business logic, DB access, and external API calls. Services are **stateless static/classmethod** classes; data caches (Bibles, plans, topics, prayers) live as class-level dicts populated by `.load()`. Cross-cutting helpers live alongside: `i18n.py`, `timezones.py`, `counter_display.py`, `share.py`, `bot_meta.py`, and screen-text builders (`menu_text.py`, `cabinet_text.py`, `settings_text.py`, `prayer_text.py`). Text or helpers needed by more than one handler go here — handlers must not import private `_functions` from each other.
- **`keyboards/<feature>.py`** — builders returning `InlineKeyboardMarkup` (plus `keyboards/reply.py` for the persistent `ReplyKeyboardMarkup` shown under the input box). Callback-data shapes are defined here implicitly; if you change a prefix, grep both `keyboards/` and `handlers/` **and** update `_CALLBACK_CATEGORY` in `services/analytics_service.py` so the new prefix is categorized.
- **`middlewares/analytics.py`** — the single outer middleware: throttling, analytics recording, exception → admin-alert conversion, and freetext-strike reset on success.
- **`locales/{ru,en,es,uk}.yaml`** — translations consumed via `services.i18n.t("dotted.key", lang, **fmt_kwargs)`. Missing keys return the bracketed key (`[menu.read]`) for visible debugging, never an exception.
- **`models.py`** — all SQLAlchemy models: `User`, `Bookmark`, `ChapterRead`, `ReadingPosition`, `PrayerFavorite`, `Feedback`, `FeedbackRelay`, `PlanProgress`, `PrayerRequest` ("My prayers", Mini App only: soft delete, limit 200 live rows, texts are personal data — never log them), `Donation`, `AIRequest`, `AIConsent`, `ActivityHourly`. `database.py` provides `async_session` (an `async_sessionmaker`) and `Base`.
- **`timeutils.py`** — `utcnow()` helper; use it instead of `datetime.utcnow()` for column defaults.
- **`data/`** — read-only content shipped with the repo:
  - `bibles/<code>.json` — full text per translation (7 files). Loaded into `BibleService._bibles[code]`.
  - `books.yaml` — canonical 66-book metadata; `data["abbrev"]` order defines `_book_order`, the index used to align translations. **All Bible JSONs must use the same book order as `books.yaml`.**
  - `plans/*.yaml` — reading plans (id, names per lang, day → readings).
  - `topics.yaml` — themed verse collections.
  - `prayers_of_day.yaml`, `verses_of_day.yaml`, `wisdom_of_day.yaml` — daily-rotation content.
- **`scripts/`** — ad-hoc one-shot scripts. `scripts/archive/` holds retired migration scripts kept for history; don't run them.

### Migrations

There's no Alembic. Two paths:
- **New tables / new columns with safe defaults on a fresh DB** — just add to `models.py`; `init_db()` picks them up on next start. `create_all` never alters existing tables, so existing rows get the SQLAlchemy-level default when read.
- **Backfilling defaults onto existing rows or other one-shot SQL** — add a block to `run_migrations()` in `database.py`. The key (e.g. `"2026-06_notification_defaults"`) is written to `migrations_applied.txt` (sibling of `bot.db`) once executed, so the next start skips it. Pick stable, dated keys; never edit or remove a past block (delete the sentinel line instead if you really need a replay).

### SQLite tuning

`database.py` installs a `connect` listener that runs on every new connection:
- `journal_mode=WAL` — readers don't block the writer; required because the scheduler flush, streak/counter writes, AI requests, and handlers all write concurrently.
- `busy_timeout=5000` — wait up to 5s for a contested write instead of erroring with "database is locked".
- `synchronous=NORMAL` — WAL-safe and significantly faster than `FULL`.

### Single process only

The bot is designed to run as **exactly one process** (one Railway replica). Running two copies breaks it silently:
- **Scheduler** — each process runs its own APScheduler tick, so every user gets the daily verse, plan push and prayer **twice**, and reports are sent twice.
- **API server** — uvicorn runs inside the same process and loop as polling and shares all the in-memory state below (throttling, analytics buffer, alert dedup, per-update caches). It must not become a second process or a separate worker.
- **Polling** — two `start_polling` loops on one token fight over updates (Telegram returns `Conflict`).
- **State kept in process memory**, not in the DB: FSM states (`Dispatcher()` uses the default `MemoryStorage` — feedback/donate input is lost on restart), throttling and the hour's analytics buffer (`AnalyticsService`), alert dedup (`AlertService._last_sent`), freetext strikes (`handlers/freetext._strikes`), the "question in flight" set of `/api/ai/ask` (`api/routers/ai._in_flight`), the per-update user cache.
- **SQLite** — `bot.db` is a local file; a second host would have its own database.

Scaling out would need: a shared FSM storage (e.g. Redis), throttling/analytics/alert state moved to shared storage, the scheduler running in one place only, and a server database instead of SQLite. Don't add new cross-update state to module/class globals without noting it here.

### Key cross-cutting patterns

**Bible data model.** `BibleService` keeps every translation as `list[Book]` where `Book.chapters = list[list[str]]` (chapters → verses). Books are aligned across translations purely by **list index**, mapped to abbreviations through `_book_order` from `books.yaml`. Never look up by name across translations; always go via `abbrev` → `get_book_index`.

**Verse of the day.** `BibleService.get_verse_of_day()` seeds `random.Random` with `date.toordinal()` so every user on the same translation sees the same verse for a given UTC date. Do not introduce per-user randomness here.

**Per-user timezones.** `User.timezone` holds an IANA zone (default from `DEFAULT_TZ`). All "what time is it for this user?" logic flows through `services/timezones.py` — `local_hhmm(tz)`, `local_today(tz)`, `local_now(tz)`. The scheduler matches `User.notification_time` against the user's *local* HH:MM, **not** server time, by iterating distinct zones and matching per-zone in SQL (keeps the query bounded). When adding new daily/scheduled features, always compare against `local_hhmm(user.timezone)`, never `datetime.now()`.

**Reading counter (`services/counter_service.py`).** Cumulative "days with the Word" — **only grows, never resets, no freezes**. Call `CounterService.touch(tg_id)` from any handler that should count as "engagement" (reading a chapter, opening verse of day, completing a plan day). It returns a `CounterResult` (`is_first_time`, `same_day`, `streak_grew`, `milestone_reached`, `already_explained`). The caller renders any UI through `services/counter_display.py` — `format_counter_indicator()` for the inline header, `build_counter_extra()` for the optional follow-up message (onboarding card on first day, milestone card with donate prompt, or a dismissible growth message). After showing onboarding the caller must call `CounterService.mark_explained(tg_id)` so it isn't shown again. The scheduler calls `touch()` when delivering the daily verse.

> Historical note: the `User.longest_streak`, `freezes_available`, and `streak_explained` columns date from the old Duolingo-style streak (with burns and freezes). That model was removed; the columns remain only because we don't drop columns from SQLite. `streak_explained` is still actively used as the onboarding-shown flag. The others are dead — see comments in `models.py`.

**Prayer counter (`services/prayer_counter_service.py`).** Independent counter (`User.current_prayer_streak`, `last_prayer_date`) that grows only when the user taps "Аминь" on the daily prayer card. Same "only-grows" semantics as the reading counter; no separate onboarding flag because `pray:amen` is the single touch site. Do not conflate with the reading counter.

**Reading plans — several at once.** A user may have up to `MAX_ACTIVE_PLANS = 3` active `PlanProgress` rows (a partial unique index allows one active row per plan; `activate` raises `Conflict` / `LimitExceeded` / `NotFound`). Every `PlanService` method takes an optional `progress_id` (owner-checked; a foreign id behaves like "not found"); without it the bot acts on the **current plan** = `get_active` = the one touched last (`PlanProgress.updated_at`). Anything that writes a plan row must set `updated_at` (or call `PlanService.touch`). The scheduler sends several plans due in the same minute as one message (buttons `plan:open:<progress_id>`).

**Scheduler (`services/scheduler.py`).** Two APScheduler cron jobs run every minute. `send_daily_verses()` dispatches, in order: (1) verse of the day to `User.notifications_enabled` users at their local `notification_time`, (2) reading-plan pushes for active `PlanProgress` rows at their local `notification_time` (with a soft "we miss you" nudge after `_PLAN_NUDGE_AFTER_DAYS` idle days), (3) prayer-of-the-day to users with `prayer_notifications_enabled` (default **on** at 10:00) at their local `prayer_notification_time`. A separate `_maintenance()` job (so a failure in recipient selection never cancels it) does (4) `AnalyticsService.flush()` (persists the current hour's aggregate row), (5) RAM/disk health-check, (6) if server-local HH:MM matches `REPORT_TIME`: daily activity report (and monthly on `MONTHLY_REPORT_DAY`, and `activity_hourly` cleanup on `CLEANUP_DAY`, plus AI-request retention purge and `PrayerRequestService.purge_deleted()` — soft-deleted prayer requests are erased after 30 days). The tick only runs the DB queries; sending runs in a background `asyncio` task (`_send_all`), so a long broadcast never makes APScheduler skip the next tick (`max_instances=1`, exact-minute matching). All pushes go through `_deliver()`: one retry after `TelegramRetryAfter`; on `TelegramForbiddenError` (user blocked the bot / deleted account) all three pushes are switched off for that user, silently. Per-user failures are caught and logged so one bad chat never blocks the batch; only `TelegramNetworkError` / `TelegramServerError` / `TelegramRetryAfter` trigger admin alerts.

**Analytics (`services/analytics_service.py` + `models.ActivityHourly`).** Hourly aggregates only — no per-event rows. Counters accumulate in class-level memory and are upserted into the row for the current hour each minute by `flush()`. Throttling state (`THROTTLE_MAX_EVENTS` per `THROTTLE_WINDOW_SEC`) is also in-memory; throttled callbacks get a `⏳` answer and the handler is never invoked. Categories come from callback-data prefix via `_CALLBACK_CATEGORY` — **if you add a new callback prefix, register it there** or it will be bucketed as `other`. Current prefixes include `read`, `verse_of_day`, `random`, `search`, `ai_pastor`, `plan`, `bm`/`bookmarks`, `pray`/`pray_notif`/`pf`, `topic`/`topics`, `donate`, `fb`, `notif`/`settings`/`setlang`/`changelang`/`changetrans`, `counter`, `cabinet`/`open_menu`/`menu`/`faq`. Times are server-local because the report is an ops view in one zone.

**Admin alerts (`services/alert_service.py`).** `AlertService.alert_error(key, title, detail)` DMs every admin in `ADMIN_IDS`. Identical `key`s are deduped to one message per `ALERT_COOLDOWN_SEC` so crash loops don't flood. The middleware uses `handler_error:<category>` as its key; the scheduler uses `telegram_infra:<ExceptionClass>` and `health_mem` / `health_disk`. Pick stable, low-cardinality keys when adding new alert sites.

**AI Pastor (`services/ai_pastor_service.py`).** Uses `google-genai` with model `gemini-2.5-flash` (free tier). Daily limit `DAILY_LIMIT = 3`; the "day" is midnight in the **user's timezone** (`day_start_utc(tz)`), for both the bot and the API. `AIPastorService.ask(user_id, text, lang, tz) -> AskResult(answer, is_crisis, remaining)` is the one entry point: it first **reserves** an attempt with a single conditional insert (a row with an empty `response_text`; `LimitExceeded` if none left — no race between parallel requests), then calls Gemini, then fills in the answer; on failure the reservation is deleted (the attempt is not spent) and `answer` is `None` — the bot shows `fallback_message(lang)`, the API returns `answer: null`. Reservation rows (empty response) count toward the limit but are not history/context. User must accept terms once (`AIConsent`). The system prompt makes the model append `[CRISIS]`/`[NORMAL]`; it is parsed and stripped. Transient errors retry up to 3× (1/2/4 s). Context = last 3 completed pairs of today. Logs and alerts carry only user_id, length, crisis flag and error class/code — never question/answer text or Gemini error messages. `cleanup_old_requests()` runs daily from the scheduler (`AI_REQUEST_RETENTION_DAYS`).

**Donations.** Telegram Stars flow lives in `handlers/donate.py` and `services/donate_service.py`. `PreCheckoutQuery` must always be answered with `ok=True` for Stars to clear; successful payments insert a `Donation` row and notify `ADMIN_IDS`. The donate screen shows all methods directly — no region-selection step. `donate_main_keyboard(lang, in_spain)` gates each button: **Monobank** for uk/ru UI users, **Bizum** for users in a Spanish timezone (`SPAIN_ZONES` = Madrid/Canary, defined in `services/timezones.py`), **Revolut/PayPal/Crypto** for everyone. Every external-URL button is additionally gated on its env var being non-empty — see `keyboards/donate.py`. Donation links/card/phone live only in `.env`; `config.py` defaults to empty so no secrets are committed.

**Feedback / FAQ / "Ask the author".** The admin notification + `FeedbackRelay` saving lives in `FeedbackService.notify_admins(bot, user_id=, username=, first_name=, lang=, kind=, text=)` (public; used by both `handlers/feedback.py` and `POST /api/feedback`); `MIN_TEXT_LENGTH` (5) lives in `services/feedback_service.py`. Feedback text is personal data: never log it, never put it in alerts/analytics or in 422 bodies. Four feedback kinds in `services/feedback_service.py`: `idea`, `bug`, `review`, `question`. The first three flow from cabinet → FSM → `Feedback` row + group/admin notification. `question` is the "ask the author" entry inside the FAQ rubric (`faq:menu` → `faq:ask` → FSM), routed to the `question` feedback group if set, otherwise to the `idea` group, otherwise to `ADMIN_IDS` DMs. The `FeedbackRelay` table maps the bot's notification message (in either a feedback group **or** an admin's DM) back to the user's tg_id, so when an admin replies (reply-to-message) to it, the bot DMs the reply to the original user. The persistent reply-keyboard button "FAQ" opens the inline question list; question answers come from `faq.a.<id>` translation keys.

**Notifications hub.** `handlers/notifications.py` + `keyboards/notifications.py` consolidate three independent toggles into one screen (`notif:hub`): verse-of-day, prayer-of-day, and the active reading plan. Each routes to its own time-picker / toggle. When adding a new daily push, surface it here so users don't have to dig.

**Freetext catch-all (`handlers/freetext.py`).** Anything that escapes every other router lands here. A per-user in-memory strike counter (`_strikes`) escalates the reply across four steps: hint → stronger hint → "use feedback?" → main menu, then resets. `AnalyticsMiddleware` and `reply_menu` call `reset_strikes(tg_id)` whenever the user does something structured, so the escalation only fires for genuine streaks of free-text messages.

**Share links.** Decorative `t.me/share/url` buttons depend on the bot's username. `services/bot_meta.get_bot_username(bot)` caches it per-process and **never raises** — on network failure it returns `None` and callers simply omit the share line. `bot_meta.prewarm(bot)` runs at startup to warm the cache. `services/share.build_share_url(text, link_url)` constructs the URL with `quote` (not `quote_plus`) so spaces become `%20` and literal `+` survives intact.

**i18n contract.** All user-facing strings go through `t()`. The 4 locale files must stay in sync — if you add a key in `ru.yaml`, add it to `en.yaml`, `es.yaml`, `uk.yaml` too, or users on other languages will see `[key.path]`. Format placeholders use Python `str.format` syntax (`{name}`, `{count}`). `DEFAULT_LANG` is `uk`.

**Per-update user cache (`services/user_service.py`).** `AnalyticsMiddleware` calls `UserService.start_update_cache()` at the start of every update, so handlers may call `UserService.get(tg_id)` freely — only the first call per update hits the DB. Outside an update (scheduler) there is no cache. **Any code that writes to `User` must call `UserService.forget(tg_id)`** (all `UserService.set_*`, `create`, `CounterService.touch`/`mark_explained`, `PrayerCounterService.touch` already do), or a later `get` in the same update returns stale data. When a user row is missing, fall back to `DEFAULT_LANG` and `BibleService.get_translation_for_lang(lang)`, never a hardcoded language.

**User language vs translation.** `User.lang` is the **UI** language (one of 4); `User.translation` is the **Bible** translation code (one of 7, e.g. `ru_synodal`). These are independent — a Ukrainian-UI user may read the KJV. `BibleService.get_translation_for_lang()` picks a sensible default when first creating a user.

### Mini App stage 1: Bible (`api/routers/{bible,topics,bookmarks}.py`, `webapp/src/screens/bible/`)

- **Tables/columns** (additive only): `ChapterRead` (one row per `(user_id, abbrev, chapter)` regardless of translation, `INSERT ... ON CONFLICT DO NOTHING`), `ReadingPosition`, `Bookmark.translation` (migration `2026-12_bookmarks_translation`; `NULL` = old bookmark, no verse remap).
- **`services/reading_service.py`** (`ReadingService`): marks a chapter as opened, stores the position, counts chapters. `POST /api/bible/read` is the only thing that counts a day (`CounterService.touch`); **`GET` of a chapter has no side effects**.
- **`counter_display.counter_kind()`** picks the card kind (`onboarding` / `milestone` / `progress` / `None`); `build_counter_extra` (bot) uses it too. `BibleService.convert_ref()` remaps a verse number between translations (Psalms differ), used for bookmarks made in another translation.
- **Bookmark limit is 200** (`MAX_BOOKMARKS`, also in the bot); note <= 500 chars; a foreign bookmark id is 404. Search: `q` 2-100 chars, at most 200 results (`truncated` flag).
- **Frontend**: screens in `webapp/src/screens/bible/` (BibleHome, BookGrid, Reader, VerseSheet, SearchScreen, TopicScreen, BookmarksScreen, CounterCard; helpers in `lib/`), data hooks in `webapp/src/api/{bible,bookmarks,topics}.ts`, texts only from `app.bible.*`. `VITE_BOT_URL` (build time) enables the share button.

### Mini App look and UI checks (`webapp/DESIGN.md` is the source of truth)

- Colours only through tokens in `webapp/src/app/tokens.css`. Surfaces are translucent glass over an iridescent gradient (`--ambient` on `body::before`); `backdrop-filter` only on floating parts (`.tabbar`, `.reader__bar`, `.pastor__composer`); buttons stay solid `--color-accent`.
- The tab bar is a floating pill (`webapp/src/components/TabBar.tsx`, `.tabbar*` in `theme.css`). Anything fixed/sticky at the bottom offsets by `--tabbar-space`. Six tabs, their icons and labels are the owner's.
- UI checks in `webapp/e2e/`: `a11y.spec.ts` (contrast ≥ 4.5:1 and targets ≥ 44 px, 17 screens from `screens.ts`, both themes, uk/es), `tabbar.spec.ts`, `perf.spec.ts` (home interactive < 2 s on a throttled phone), `visual.spec.ts` (`pnpm e2e:visual`, local only — skipped in CI; after a visual change run with `--update-snapshots=all`, then again to confirm). New screen → add it to `screens.ts`.

### Deploy build (Railway)

`nixpacks.toml` adds Node 22 + pnpm to the Python build and runs `cd webapp && pnpm install --frozen-lockfile && pnpm build`, so one service serves both the bot and `webapp/dist`; start is still `python main.py`, Volume/`BOT_DATA_DIR` unchanged. Manual owner steps (domain, `WEBAPP_URL`, @BotFather) are in `DEPLOY.md` A6.2. New API endpoint → tests + `export_openapi.py` + `pnpm gen:api`.
