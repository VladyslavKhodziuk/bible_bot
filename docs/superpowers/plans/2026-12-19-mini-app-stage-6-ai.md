# Этап 6 «ИИ Пастырь» — подробный план

> **Статус (2026-12-19):** этап выполнен целиком (задачи 1–6). Итог — в `HANDOFF.md`, «Итог этапа 6».

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** чат «ИИ Пастырь» в Mini App (отдельная вкладка) поверх существующего `AIPastorService`: согласие, лимит 3 в день по поясу пользователя без гонки, история за сегодня, кризисная карточка с контактами помощи.

**Architecture:** сервис `services/ai_pastor_service.py` получает атомарную «бронь» попытки (условная вставка строки `AIRequest`, как лимит 200 в `PrayerRequestService.create`) и день по поясу пользователя; бот и API зовут один метод `AIPastorService.ask`. API `api/routers/ai.py` (`/api/ai/status|consent|ask`) + защита «один запрос в полёте на пользователя». Фронт — экран `webapp/src/screens/Pastor.tsx` + `screens/pastor/*`, вкладка в `TabBar`.

**Tech Stack:** FastAPI, SQLAlchemy 2 async + aiosqlite, `google-genai` (подменяется в тестах), React 19 + TanStack Query, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-18-mini-app-migration-design.md` (карта функций: «ИИ-пастор → чат-экран, `/api/ai/*`»), `docs/superpowers/plans/2026-12-18-mini-app-migration.md` («Этап 6»), `HANDOFF.md` → «Этап 6».

Ветка: `feature/mini-app-stage-1-bible` (коммиты уйдут в PR #21 после пуша; пуш — только по «да» владельца, мёрдж — нет). **Модели: задачи 1, 2, 6 — Opus; 3, 4, 5 — Sonnet.** Исполнение — в этой сессии по задачам (модель переключается `set_session_model`), коммит и короткий отчёт после каждой.

Скиллы: `ponytail:ponytail`, `superpowers:test-driven-development`; бэкенд — `python-best-practices`, `code:api-design`, `devops:security-basics`, `code:python`; тексты — `design:ux-copy`; фронтенд — `telegram-mini-app-skill`, `web:react-next`.

## Решения владельца (2026-12-19)

- **Модель — Gemini, бесплатный уровень, как в боте** (сравнивали DeepSeek, Qwen, Mistral, платный Gemini — владелец не хочет платить). Лимит **3 в день**. `MODEL_NAME` не меняем (по журналу Google с 2026-12-01 `gemini-2.5-flash` сам уходит на `gemini-3.5-flash-lite`; владелец проверяет в AI Studio).
- Название чата — **«ИИ Пастырь»**; чат в стиле ChatGPT: лента сообщений, поле ввода внизу.
- **Отдельная вкладка** (шестая) в нижней панели.
- **«День» лимита — по поясу пользователя** (полночь в `User.timezone`), и в Mini App, и в боте.
- Ответ-заглушка при сбое Gemini **попытку не тратит** (как в боте).
- Остальное как в боте: история сегодняшних пар видна после перезахода; контакты помощи те же 4 (ru 8-800-2000-122, uk 7333, es 717 003 717, en befrienders.org); вопрос 5…1000 символов; ИИ в чате бота работает параллельно до этапа 8.
- В тексте согласия (бот и Mini App) — строка, что вопросы обрабатывает Google (бесплатный уровень Gemini может использовать тексты для улучшения моделей).

## Global Constraints

- Тексты вопросов и ответов — особо чувствительные данные: **не логировать, не класть в алерты, аналитику, тела 422**; в логах только `user_id`, длина, флаг кризиса.
- Ни одного настоящего запроса к Google в тестах и e2e: клиент подменяется через `services.ai_pastor_service._client` / `get_client`.
- Схема БД не меняется (таблицы `ai_requests`, `ai_consent` уже есть).
- Ответ модели на клиенте — **только текст** (`white-space: pre-wrap`, теги срезаются `replace(/<[^>]+>/g, '')`), никакого `dangerouslySetInnerHTML`.
- Пользователь, созданный через API без `/start`, работает как все (`current_user` создаёт его; согласие и лимит — по `tg_id`).
- Новые модули — в списки ruff / ruff format / mypy / покрытия: `pyproject.toml`, `.github/workflows/ci.yml`, `CLAUDE.md`.

## Review Focus

1. **Двойной тап / две вкладки:** два одновременных `ask` не дают больше 3 попыток в день и не тратят две попытки на одно нажатие (защита «в полёте» → 429).
2. **Полночь по поясу:** пользователь в `Europe/Kyiv` в 00:30 по Киеву (21:30/22:30 UTC прошлого дня) получает новый лимит; запрос в 23:50 по Киеву считается в «сегодня».
3. **Сбой Gemini:** заглушка не тратит попытку, вопрос остаётся в поле ввода, чат показывает контакты помощи; бронь удалена.
4. **Падение процесса между бронью и ответом:** строка-бронь (`response_text == ""`) остаётся и тратит попытку, но не попадает в историю и контекст модели (shortcut, см. задачу 1).
5. **Текст вопроса нигде не всплывает:** логи (`caplog` на INFO), алерты, 422, аналитика.

---

### Задача 1: сервис — день по поясу, атомарная бронь, единый `ask` (Opus)

**Files:**
- Modify: `services/ai_pastor_service.py`, `handlers/ai_pastor.py`
- Create: `tests/services/test_ai_pastor_service.py`
- Modify: `pyproject.toml`, `.github/workflows/ci.yml`, `CLAUDE.md` (сервис в списки ruff/format/mypy/покрытия)

**Interfaces:**
- Produces:
  - `DAILY_LIMIT = 3`, `MIN_QUESTION_LENGTH = 5`, `MAX_QUESTION_LENGTH = 1000` — переезжают в сервис (хендлер импортирует).
  - `@dataclass(frozen=True) class AskResult: answer: str | None; is_crisis: bool; remaining: int` — `answer is None` = модель недоступна, попытка возвращена.
  - `def day_start_utc(tz: str) -> datetime` — полночь сегодня в зоне `tz` как naive UTC.
  - `AIPastorService.requests_today(user_id: int, tz: str) -> int`, `can_make_request(user_id: int, tz: str) -> tuple[bool, int]`.
  - `AIPastorService.today_history(user_id: int, tz: str) -> list[AIRequest]` — завершённые пары за сегодня, старые сверху.
  - `AIPastorService.ask(user_id: int, text: str, lang: str, tz: str) -> AskResult` — `LimitExceeded(DAILY_LIMIT)`, если брони нет.
  - `has_consented`, `give_consent`, `cleanup_old_requests` — без изменений.

- [x] **Step 1: Тесты (падают).** Фикстура: временная БД как в `tests/services/test_prayer_request_service.py`; `_client` подменяется заглушкой с `models.generate_content(model, contents, config)` → `SimpleNamespace(text=..., candidates=[SimpleNamespace(finish_reason=None)])`; `asyncio.sleep` в ретраях патчится в 0. Тесты:
  - `test_day_start_utc_kyiv` — при `now` = 2026-12-19 22:30 UTC и `tz="Europe/Kyiv"` → `datetime(2026, 12, 19, 22, 0)` (полночь 20.12 по Киеву).
  - `test_ask_success_saves_and_returns` — `answer` без маркера, `is_crisis is False`, `remaining == 2`, строка с непустым `response_text`.
  - `test_ask_crisis_marker` — ответ `"...\n[CRISIS]"` → `is_crisis is True`, маркера в `answer` нет.
  - `test_ask_limit_three` — 3 успешных `ask`, четвёртый → `LimitExceeded`, клиент на четвёртом не вызывается.
  - `test_ask_concurrent_does_not_exceed_limit` — 2 уже есть, `asyncio.gather` двух `ask` с медленной заглушкой → ровно один успех и один `LimitExceeded`.
  - `test_ask_failure_returns_attempt` — заглушка бросает `ConnectionError` 3 раза → `answer is None`, `remaining == 3`, строк в БД нет.
  - `test_limit_resets_at_user_midnight` — строка с `created_at` = вчера 21:30 UTC не считается для `Europe/Kyiv` после 22:00 UTC.
  - `test_pending_row_not_in_history` — строка с `response_text=""` считается в `requests_today`, но не в `today_history` и не уходит в `contents` модели.
  - `test_question_text_not_logged` — `caplog.at_level(logging.INFO)`; ни успех, ни сбой не пишут текст вопроса/ответа в лог.
- [x] **Step 2:** `cd … && ../bible_bot/venv/bin/python -m pytest tests/services/test_ai_pastor_service.py -q` → FAIL.
- [x] **Step 3: Реализация.**
  - `day_start_utc` — через `timezones.local_now(tz)`: `replace(hour=0, minute=0, second=0, microsecond=0)` → `astimezone(UTC)` → без `tzinfo`.
  - Бронь — одна условная вставка `insert(AIRequest).from_select(..., select(literal(...)).where(count_today < DAILY_LIMIT)).returning(AIRequest.id)` с `request_text=text[:2000]`, `response_text=""`; `None` → `LimitExceeded(DAILY_LIMIT)`. Комментарий: `shortcut: бронь остаётся при падении процесса и тратит попытку, чистится сроком хранения; при жалобах — чистить брони старше 5 минут в _maintenance`.
  - Вызов модели вынести в `async def _generate(contents: list[types.Content], user_id: int) -> tuple[str, bool] | None` (ретраи, алерты `gemini_down/permanent/network/truncated`, разбор маркера — как сейчас; в логах и `detail` алертов — код и класс ошибки, без текста запроса). Успех → `UPDATE response_text, is_crisis`; `None` → `DELETE` брони.
  - История для модели — `today_history` без текущей брони (последние `SESSION_MEMORY_SIZE`).
  - Убрать `send_request`; лог-строки на `%s` вместо f-строк в изменённом коде.
- [x] **Step 4: Бот.** `handlers/ai_pastor.py`: `tz = user.timezone if user else DEFAULT_TZ`; `can_make_request(user_id, tz)`; `ask(...)`; `LimitExceeded` → `ai_pastor.limit_reached`; `answer is None` → `_get_fallback_message(lang)` (HTML-заглушка бота остаётся в сервисе, публичной: `fallback_message(lang)`); `remaining` из `AskResult`. Поведение бота иначе не меняется.
- [x] **Step 5:** тесты задачи + `ruff check`/`ruff format --check`/`mypy` по сервису → PASS. Проверить, что импорт хендлера не падает: `python -c "import handlers.ai_pastor"` (без запуска бота).
- [x] **Step 6: Коммит** `feat(ai): лимит по поясу пользователя и атомарная бронь попытки`.

### Задача 2: API `/api/ai/*` (Opus)

**Files:**
- Create: `api/routers/ai.py`, `tests/api/test_ai.py`
- Modify: `api/app.py` (подключить роутер), `api/schemas.py`, `webapp/openapi.json`, `webapp/src/api/schema.d.ts`, списки ruff/mypy/покрытия (если роутеры не покрыты маской `api`)

**Interfaces:**
- Consumes: задача 1 (`AIPastorService.ask/has_consented/give_consent/today_history/can_make_request`, `AskResult`, `DAILY_LIMIT`, `MIN/MAX_QUESTION_LENGTH`).
- Produces (контракт для фронта):

| Метод и путь | Тело → ответ | Заметки |
|---|---|---|
| `GET /api/ai/status` | → `AiStatusOut {consented, limit, remaining, history: [AiMessageOut {question, answer, is_crisis, created_at}]}` | без throttle; история — сегодня по поясу, старые сверху |
| `POST /api/ai/consent` | → 204 | throttle; повтор — 204 |
| `POST /api/ai/ask` | `AiAskIn {text: 5..1000 после strip}` → `AiAnswerOut {answer: str \| null, is_crisis, remaining}` | throttle; нет согласия → 403 `forbidden`; лимит → 409 `limit_exceeded`; уже идёт запрос этого пользователя → 429 `throttled`; `answer: null` — модель недоступна, попытка не потрачена (200, не 5xx: иначе `ApiObservabilityMiddleware` шлёт админам второй алерт поверх `gemini_*`) |

- [x] **Step 1: Тесты (падают)** `tests/api/test_ai.py`, Gemini подменён как в задаче 1:
  - `test_status_new_user` — `consented False`, `remaining 3`, `history []`; пользователь без `/start` создаётся.
  - `test_ask_requires_consent` → 403.
  - `test_consent_then_ask` → 200, `answer`, `remaining 2`; `status.history` содержит пару.
  - `test_ask_crisis` → `is_crisis true`.
  - `test_ask_limit` — 4-й → 409 `limit_exceeded`.
  - `test_ask_unavailable` — заглушка падает → `answer null`, `remaining 3`.
  - `test_ask_in_flight_guard` — два параллельных запроса (`asyncio.gather` через `httpx.AsyncClient` + ASGITransport, медленная заглушка) → один 200, один 429.
  - `test_ask_validation_no_echo` — текст 4 символа и 1001 → 422, в теле ответа нет текста вопроса.
  - `test_ask_text_not_logged` — `caplog` INFO: текста нет.
- [x] **Step 2:** pytest файла → FAIL.
- [x] **Step 3: Реализация.** Схемы в `api/schemas.py`; `AiAskIn.text` — `strip` + длина через `field_validator`/`constr`. Роутер `APIRouter(prefix="/ai")`, `CurrentUser`, `tz = user.timezone`. Защита «в полёте»: модульное `_in_flight: set[int]`; занят → `raise Throttled`; `try/finally discard`. Отметить в `CLAUDE.md` → «Single process only» (состояние в памяти).
- [x] **Step 4:** pytest файла → PASS; `scripts/export_openapi.py > webapp/openapi.json`; `cd webapp && pnpm gen:api`; `tests/api/test_openapi_contract.py` → PASS; ruff/format/mypy по `api`.
- [x] **Step 5: Коммит** `feat(api): ИИ Пастырь — статус, согласие, вопрос`.

### Задача 3: тексты `app.ai.*` (Sonnet, `design:ux-copy`)

**Files:** `locales/{ru,en,es,uk}.yaml`, `tests/api/test_i18n.py`

**Interfaces:** Produces ключи (без HTML, плейсхолдеры одинаковы во всех 4 локалях):
`app.tabs.pastor` (коротко: «Пастырь»), `app.ai.title` («ИИ Пастырь»), `app.ai.intro`, `app.ai.consent.title`, `app.ai.consent.body` (не пастор/врач/психолог; в кризисе — к специалисту; лимит `{limit}` в день; **вопросы обрабатывает Google Gemini, не пишите имён и адресов**), `app.ai.consent.agree`, `app.ai.placeholder`, `app.ai.send`, `app.ai.thinking`, `app.ai.remaining` (`{remaining}`, `{limit}`), `app.ai.limit_reached` (`{limit}`), `app.ai.too_short` (`{min}`), `app.ai.too_long` (`{max}`), `app.ai.unavailable`, `app.ai.busy`, `app.ai.crisis.title`, `app.ai.crisis.contacts` (по языку: ru 8-800-2000-122, uk 7333, es 717 003 717, en befrienders.org).

- [x] **Step 1:** тесты `test_ai_keys_present(lang)` и `test_ai_placeholders_match_across_locales` (по образцу профиля), `app.ai.` — в исключения `_app_only`, `app.tabs.pastor` — в `_APP_KEYS` → FAIL.
- [x] **Step 2:** ключи в 4 локали; в ботовый `ai_pastor.consent_text` — та же строка про Google (4 локали) → PASS.
- [x] **Step 3: Коммит** `feat(i18n): тексты ИИ Пастыря`.

### Задача 4: экран чата (Sonnet, `telegram-mini-app-skill`, `web:react-next`)

**Files:**
- Create: `webapp/src/api/ai.ts`, `webapp/src/screens/Pastor.tsx`, `webapp/src/screens/pastor/{Consent,Chat,Message,CrisisCard,Composer}.tsx`, `webapp/src/screens/pastor/pastor.css`, `webapp/src/screens/Pastor.test.tsx`
- Modify: `webapp/src/components/TabBar.tsx` (6-я вкладка `/pastor`, иконка `MessageCircleHeart`), `webapp/src/app/router.tsx` (`/pastor/*`)

**Interfaces:** Consumes контракт задачи 2 (типы из `schema.d.ts`) и ключи задачи 3. Produces `useAiStatus()`, `useConsent()`, `useAsk()` в `api/ai.ts`.

- [x] **Step 1: vitest (падают)** `Pastor.test.tsx`:
  - без согласия — экран согласия; «Согласен» → `POST /ai/consent` → чат.
  - история из `status` показана (вопрос справа, ответ слева).
  - отправка: кнопка и поле заблокированы, виден «думает…»; ответ появился, счётчик «осталось 2 из 3».
  - `is_crisis` → `CrisisCard` с контактами.
  - `answer: null` → сообщение `unavailable` + контакты, текст вопроса остаётся в поле, счётчик не изменился.
  - `remaining 0` → поле выключено, `limit_reached`.
  - < 5 символов — кнопка выключена; > 1000 — подсказка `too_long`.
  - теги в ответе не рендерятся как HTML (`<b>x</b>` → текст `x`).
- [x] **Step 2: Реализация.** Лента — `role="log"` `aria-live="polite"`, автопрокрутка вниз; поле `textarea` растёт до 5 строк, своя кнопка отправки (не MainButton — в чате она перекрывает ввод); haptics `impactOccurred('light')` на отправке, `notificationOccurred('success'|'error')` на ответе; после ответа — инвалидировать `status`. Заголовок экрана — `app.ai.title`. Вкладок шесть: проверить ширину на 375 px (подписи не обрезаются).
- [x] **Step 3:** `pnpm test -- Pastor`, `pnpm lint`, `pnpm exec tsc --noEmit` → PASS.
- [x] **Step 4: Коммит** `feat(webapp): ИИ Пастырь — чат, согласие, кризисная карточка`.

### Задача 5: e2e, полный прогон, документы (Sonnet)

**Files:** `scripts/e2e_server.py`, `webapp/e2e/pastor.spec.ts`, `HANDOFF.md`, `CLAUDE.md`

- [x] **Step 1:** `scripts/e2e_server.py` — `_StubGemini` (`models.generate_content` → текст + `"[CRISIS]"`, если в последнем вопросе есть слово `кризис`), ставится в `services.ai_pastor_service._client` до старта сервера.
- [x] **Step 2:** `webapp/e2e/pastor.spec.ts` (светлая и тёмная): согласие → вопрос → ответ и счётчик 2/3 → кризисный вопрос → карточка → третий вопрос → поле выключено.
- [x] **Step 3: Один полный прогон:** pytest с `--cov --cov-fail-under=90`, ruff check + `ruff format --check` (пути из CI), mypy, `pnpm lint`, `tsc`, `pnpm test`, `pnpm build`, `E2E_PYTHON=… pnpm e2e`.
- [x] **Step 4:** `CLAUDE.md` — Wiring п. 9 (`/api/ai/*`, `_in_flight`), AI Pastor (день по поясу, бронь, `AskResult`), Single process (`_in_flight`); `HANDOFF.md` — итог.
- [x] **Step 5: Коммит** `test(e2e): ИИ Пастырь, заглушка Gemini`.

### Задача 6: финальное ревью (Opus)

Проверить: приватность текстов (логи, алерты, 422, аналитика, `hide_parameters`); гонка лимита и защита «в полёте»; стоимость (никаких лишних вызовов модели: проверка согласия и лимита до вызова); ключ Gemini только на сервере, в e2e/тестах — заглушка; кризисные контакты по 4 языкам; пользователь без `/start`; полночь по поясу; бот после правки работает как раньше. Исправления — отдельными коммитами `fix(...)`. Затем `HANDOFF.md` (итог, уроки, промпт этапа 7) и вопрос владельцу про пуш.
