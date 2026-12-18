# Bible Way → Telegram Mini App: план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Перенести весь пользовательский опыт Bible Way из inline-меню чата в Telegram Mini App (5 вкладок), сохранив всех пользователей и их данные, с чистой архитектурой и плотным покрытием тестами.

**Architecture:** FastAPI-приложение запускается uvicorn'ом в том же asyncio-цикле, что и поллинг aiogram, и раздаёт `/api/*` и собранный React-фронтенд из `webapp/dist`. API — тонкий адаптер над существующими `services/*`, авторизация по подписи `initData`. Бот после переключения оставляет только `/start`, рассылки, Stars и ответы админа.

**Tech Stack:** Python 3.12, aiogram 3.28, SQLAlchemy 2.0 + aiosqlite, FastAPI, uvicorn, Pydantic v2, pytest + pytest-asyncio + httpx; React 18 + TypeScript + Vite, `@telegram-apps/sdk-react`, TanStack Query, Vitest + React Testing Library + MSW, Playwright; ruff, mypy, eslint, prettier; GitHub Actions; Railway.

**Spec:** [docs/superpowers/specs/2026-12-18-mini-app-migration-design.md](../specs/2026-12-18-mini-app-migration-design.md) · картинки: [2026-12-18-mini-app-image-assets.md](../specs/2026-12-18-mini-app-image-assets.md) · прототип: [2026-12-18-mini-app-prototype.jpg](../specs/2026-12-18-mini-app-prototype.jpg)

## Как устроен этот план

Дизайн охватывает 9 этапов, и каждый следующий опирается на интерфейсы
предыдущего. Поэтому:

- **Часть A — дорожная карта** всех этапов: цель, результат, критерии
  готовности и скиллы каждого этапа.
- **Часть B — подробные задачи этапа 0 (фундамент).** Этап 0 сам по себе даёт
  работающий результат: API с авторизацией, пустое приложение в Telegram для
  админов, тесты и CI.
- **Подробный план каждого следующего этапа** пишется отдельным файлом
  `docs/superpowers/plans/YYYY-MM-DD-mini-app-stage-N-<name>.md` через
  `superpowers:writing-plans`, когда предыдущий этап смёрджен — по реальному
  коду, а не по догадкам.

## Global Constraints

- Один процесс: бот, планировщик и API в одном `python main.py`; никакого второго процесса, пишущего в `bot.db`.
- Схему БД только дополняем: новые таблицы/колонки с дефолтами через `create_all` или `run_migrations()` с датированным ключом; ничего не удаляем и не переименовываем.
- `tg_id` берётся **только** из проверенной подписи `initData`; ни один эндпоинт не принимает его параметром.
- `auth_date` старше **86400 с** отклоняется (401).
- Сервисы не импортируют ни `aiogram`, ни `fastapi`, ни `pydantic`-схемы API (новые и переносимые сервисы; старые правятся по мере переноса).
- Все пользовательские строки — через `locales/{ru,en,es,uk}.yaml`; новый ключ добавляется сразу во все 4 файла; ключи Mini App — с префиксом `app.`.
- `DEFAULT_LANG` = `uk`; 4 языка интерфейса, 7 переводов Библии.
- Счётчики «дней со Словом» и «дней молитвы» только растут; в интерфейсе никаких «подряд».
- Лимиты: 3 активных плана; 200 активных молитвенных просьб; ИИ — 3 запроса в день; троттлинг — `THROTTLE_MAX_EVENTS` за `THROTTLE_WINDOW_SEC`.
- Тексты молитвенных просьб, ИИ-запросов и отзывов не пишутся в логи, аналитику и алерты.
- Минимальная кликабельная зона 44 px; проверка на ширине 375 px; обе темы Telegram.
- Новый код — через TDD; покрытие `api/` и новых/изменённых сервисов ≥ 90 % строк; CI зелёный перед мёрджем в `main`.
- Перед каждым деплоем этапа — бэкап и `scripts/verify_data.py snapshot`; после — `verify_data.py compare`; расхождение = откат.
- CLAUDE.md обновляется в каждом этапе, где появляются новые папки, правила или команды.

## Review Focus

1. **Подделанный или чужой `initData`** (подпись другого бота, изменённое поле `user`, повтор старого) → 401, без создания пользователя. Тесты — Задача 4.
2. **Пользователь, которого ещё нет в базе, открывает приложение раньше `/start`** → создаётся так же, как через `/start` (язык и пояс из `language_code`), и сразу видит интерфейс на своём языке. Тест — Задача 5.
3. **Ошибка внутри сервиса** (исключение, не доменная ошибка) → 500 с JSON `{"error": "internal"}`, без трейсбека и личных данных в ответе, один алерт админу на ключ. Тест — Задача 3.
4. **Запрос к несуществующему `/api/...`** → JSON 404, а не `index.html` SPA (иначе фронт молча «съест» ошибку). Тест — Задача 9.
5. **Деплой на Railway без Volume или с пустой базой** → приложение не стартует молча с нуля (сохраняется существующий гард `verify_persistence`, API поднимается только после него). Тест — Задача 7.

---

# Часть A. Дорожная карта

Каждый этап: отдельная ветка `feature/mini-app-stage-N-<name>` → PR → CI
зелёный → ревью → мёрдж → бэкап + деплой + `verify_data`. Порядок строгий.

Общие скиллы на **каждом** этапе: `superpowers:writing-plans` (подробный
план этапа), `superpowers:subagent-driven-development` (исполнение),
`superpowers:test-driven-development` (каждая задача),
`superpowers:systematic-debugging` (при падениях),
`superpowers:verification-before-completion` (перед «готово»),
`superpowers:requesting-code-review` + `code-review` (перед PR),
`code:git-workflow` (ветки, коммиты).

### Этап 0. Фундамент — подробно в Части B

- **Результат:** тестовая инфраструктура Python и фронта, ruff/mypy/eslint,
  CI; скрипты бэкапа, сверки и анонимизации данных; FastAPI в процессе бота
  с авторизацией, `/api/me`, `/api/i18n`; React-каркас с темой Telegram,
  дизайн-токенами и 5 вкладками-заглушками; деплой; команда `/app` в боте
  только для `ADMIN_IDS`.
- **Готово, когда:** админ открывает приложение из бота на телефоне, видит
  своё имя и язык, переключает 5 вкладок в светлой и тёмной теме; CI зелёный;
  `verify_data compare` без расхождений.
- **Скиллы:** `arch:architecture-design`, `code:python`, `code:api-design`,
  `devops:security-basics` (initData), `web:react-next`,
  `frontend-design:frontend-design` + `my-skills:hallmark` (дизайн-токены по
  прототипу), `devops:github-actions`, `devops:linux-server`/Railway по
  `DEPLOY.md`, `ai:telegram-bots` (команда `/app`, кнопка `web_app`);
  плагины: `py-pit` (`fastapi-init`, `pytest-service`, `settings-config`),
  `pyright-lsp`, `playwright`.

### Этап 1. Библия

- **Результат:** список книг (ВЗ/НЗ), глава со сплошным скроллом, смена
  перевода, поиск с фильтром заветов, темы, закладки (долгое нажатие на стих,
  заметка), `ReadingPosition`, `ChapterRead`. `CounterService.touch` при
  открытии главы; ответ несёт `CounterResult`, фронт показывает
  онбординг/веху.
- **API:** `GET /api/bible/books`, `GET /api/bible/{translation}/{abbrev}/{chapter}`,
  `GET /api/bible/search`, `GET /api/topics`, `GET /api/topics/{id}`,
  `/api/bookmarks` CRUD, `POST /api/me/counter/explained`.
- **Данные:** таблицы `ReadingPosition`, `ChapterRead` (новые).
- **Рефакторинг:** вынести Telegram-разметку из `counter_display` в слой
  бота (`arch:refactoring`), если API нужен её «сырой» результат.
- **Готово, когда:** E2E: открыть Бытие 1 → прокрутить → закладка с заметкой
  → найти «любовь» → открыть результат; глава засчитана один раз при двух
  открытиях.
- **Скиллы:** `code:api-design`, `code:sql` (индексы `ChapterRead`,
  `ON CONFLICT DO NOTHING`), `web:react-next`, `web:html-css-js`,
  `frontend-design:frontend-design`, `web:web-performance` (длинные главы —
  виртуализация списка при необходимости), `design:ux-copy`.

### Этап 2. Главная

- **Результат:** приветствие по времени суток пользователя, «Продолжить
  чтение» (последний тронутый план, иначе `ReadingPosition`), стих дня на
  фоне `verse-bg-<weekday>` (поделиться / в закладки), размышление дня
  (`wisdom_of_day`), вход в «Духовного собеседника», индикатор счётчика.
- **API:** `GET /api/home`.
- **Готово, когда:** у пользователя без плана карточка ведёт на последнюю
  главу; с планом — в план; стих дня совпадает с тем, что приходит в пуше.
- **Скиллы:** `frontend-design:frontend-design`, `my-skills:hallmark`,
  `design:ux-copy`.

### Этап 3. Несколько планов

- **Результат:** до 3 активных планов; `PlanService.list_active`,
  `activate` без «abandon остальных» и с ошибкой `LimitExceeded` / повтора;
  все операции по `progress_id` с проверкой владельца; колонка
  `PlanProgress.updated_at`; планировщик объединяет пуши одной минуты в одно
  сообщение. Бот до этапа 8 берёт первый активный план. Экраны: «Мои планы»
  с прогрессом, рекомендуемые, фильтры «Все / Короткие (≤ 14 дней) /
  Длинные», экран плана, отметка дня через `MainButton`, время уведомления.
  Обложки `plan-<id>.jpg` с градиентом-заглушкой.
- **API:** `/api/plans`, `/api/plans/{plan_id}`, `/api/plans/progress/{id}`
  (+ `complete-day`, `abandon`, `notification`).
- **Готово, когда:** тесты сервиса на лимит, повтор, чужой `progress_id`,
  отметку дня дважды за день; тест планировщика на объединение пушей; E2E —
  запустить 2 плана и отметить день в каждом.
- **Скиллы:** `arch:refactoring`, `arch:solid`, `code:sql`, `ai:telegram-bots`
  (планировщик), `arch:architecture-review` (после этапа — проверить границы
  сервисов).

### Этап 4. Молитвы

- **Результат:** вкладки «Молитва дня» (карточка, «Аминь» →
  `PrayerCounterService.touch`, разделы, случайная), «Мои молитвы» (новая
  таблица `PrayerRequest`, CRUD, метки `family/work/health/gratitude/other`,
  «услышана» = `answered_at`, мягкое удаление, очистка через 30 дней в
  `_maintenance`, лимит 200), «Избранное».
- **API:** `/api/prayers/today`, `/api/prayers/sections`, `/api/prayers/{id}`,
  `POST /api/prayers/amen`, `/api/prayers/favorites` CRUD,
  `/api/prayer-requests` CRUD.
- **Готово, когда:** E2E — добавить молитву с меткой, отметить услышанной,
  найти в фильтре «Услышанные», удалить; «Аминь» дважды за день растит
  счётчик один раз; текст просьбы не встречается в логах (тест на `caplog`).
- **Скиллы:** `code:api-design`, `code:sql`, `devops:security-basics`
  (личные данные), `design:ux-copy`, `frontend-design:frontend-design`.

### Этап 5. Профиль

- **Результат:** аватар (из `initData.user.photo_url`), статистика «главы
  прочитано» (с подписью «с момента запуска»), «дней со Словом», «активные
  планы»; избранные стихи (закладки); настройки — язык, перевод, часовой пояс
  (одноразовое предложение обновить, без молчаливой перезаписи),
  уведомления (стих дня, молитва, каждый план); помощь: FAQ, отзыв/баг/идея,
  вопрос автору; донаты: Stars через `createInvoiceLink` + `openInvoice`,
  внешние ссылки по тем же правилам показа, что в `keyboards/donate.py`.
- **API:** `GET/PATCH /api/me`, `PATCH /api/me/settings`, `GET /api/faq`,
  `POST /api/feedback`, `POST /api/donate/invoice`, `GET /api/donate/methods`.
- **Готово, когда:** смена языка мгновенно меняет интерфейс; Stars-платёж
  проходит в тестовом окружении Telegram и записывает `Donation`; отзыв
  приходит в нужную группу, ответ админа доходит пользователю.
- **Скиллы:** `ai:telegram-bots` (Stars, invoice link), `code:api-design`,
  `design:ux-copy`, `devops:security-basics`.

### Этап 6. Духовный собеседник (ИИ)

- **Результат:** экран согласия (один раз), чат с историей сегодняшних 3
  пар, счётчик оставшихся запросов, кризисный ответ выделяется и показывает
  контакты помощи (как сейчас в боте).
- **API:** `GET /api/ai/status`, `POST /api/ai/consent`, `POST /api/ai/ask`
  (лимит + отдельный строгий троттлинг).
- **Готово, когда:** тесты с подменённым Gemini-клиентом: лимит 3, согласие,
  кризисный маркер, сетевая ошибка → локализованный ответ.
- **Скиллы:** `code:python`, `devops:security-basics`, `design:ux-copy`.

### Этап 7. Аудит и полировка

- **Результат:** исправленные находки аудитов; визуальные регрессии
  Playwright в обеих темах; Lighthouse-проверка производительности.
- **Скиллы:** `devops:security-basics` + `security-review`,
  `design:accessibility-review`, `design:design-critique`,
  `web:web-performance`, `arch:architecture-review`,
  `ponytail:ponytail-audit`, `simplify`; после проверки владельцем —
  сторонние `Impeccable` / `UI UX Pro Max`.
- **Готово, когда:** нет находок уровня «важно»; все экраны проходят
  проверку контраста и 44 px; время до интерактива на среднем телефоне
  < 2 с.

### Этап 8. Переключение

- **Результат:** `/start` → приветствие + кнопка «Открыть Bible Way»;
  `setChatMenuButton` на Mini App для всех; пуши планировщика с кнопкой
  `web_app` и `startapp` (`verse`, `plan_<progress_id>`, `prayer`); роутер
  `moved` ловит любые старые callback и текст → «Bible Way переехал» +
  кнопка; разовая рассылка `ReplyKeyboardRemove` (с паузами под лимиты
  Telegram); удаление старых `handlers/` и `keyboards/` (список — в дизайне);
  обновление CLAUDE.md и DEPLOY.md.
- **Готово, когда:** бэкап + `verify_data` до и после; тесты: старый
  callback → сообщение о переезде; `startapp` открывает нужный экран;
  ни один сервис не потерял вызывающих (`graphify affected`).
- **Скиллы:** `ai:telegram-bots`, `arch:refactoring`, `code:git-workflow`,
  `superpowers:finishing-a-development-branch`.

---

# Часть B. Этап 0 — подробные задачи

Ветка: `feature/mini-app-stage-0-foundation`.

## Структура файлов этапа 0

```
pyproject.toml                 # ruff, mypy, pytest, coverage
requirements.txt               # + fastapi, uvicorn
requirements-dev.txt           # pytest, pytest-asyncio, pytest-cov, httpx, ruff, mypy
config.py                      # + WEBAPP_URL, API_PORT, INIT_DATA_MAX_AGE
main.py                        # gather(polling, uvicorn)
services/errors.py             # доменные исключения
services/analytics_service.py  # + kind "api"
api/__init__.py
api/app.py                     # create_app(): роутеры, ошибки, статика
api/auth.py                    # проверка initData, current_user
api/middleware.py              # троттлинг, аналитика, алерты
api/schemas.py                 # MeOut, ErrorOut
api/server.py                  # build_server()
api/routers/__init__.py
api/routers/health.py
api/routers/me.py
api/routers/i18n.py
handlers/app_entry.py          # /app для ADMIN_IDS
scripts/verify_data.py
scripts/anonymize_db.py
tests/conftest.py
tests/helpers/init_data.py
tests/api/test_auth.py  test_app.py  test_me.py  test_i18n.py  test_static.py  test_server.py
tests/services/test_user_service.py  test_analytics_api_kind.py
tests/scripts/test_verify_data.py  test_anonymize_db.py
tests/handlers/test_app_entry.py
webapp/                        # Vite + React + TS (см. Задачу 8)
.github/workflows/ci.yml
nixpacks.toml
```

---

### Task 1: Python-окружение, инструменты качества и тестовая база

**Files:**
- Create: `pyproject.toml`, `requirements-dev.txt`, `tests/conftest.py`, `tests/services/test_user_service.py`
- Modify: `.gitignore` (`.coverage`, `htmlcov/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`)

**Interfaces:**
- Produces: фикстура `db` (autouse, function scope) — чистая схема перед каждым тестом; переменные окружения тестов: `BOT_TOKEN="123456:TEST-TOKEN"`, `GEMINI_API_KEY="test"`, `BOT_DATA_DIR=<tmp>`, `ADMIN_IDS="1"`. Константа `tests.conftest.TEST_BOT_TOKEN`.

- [ ] **Step 1: Подготовить Python 3.12** — локально стоит 3.14, проект на 3.12 (`.python-version`). `uv venv --python 3.12 venv` (или `pyenv install 3.12`), затем `pip install -r requirements.txt -r requirements-dev.txt`.
  Проверка: `venv/bin/python --version` → `Python 3.12.x`.

- [ ] **Step 2: `requirements-dev.txt`** — `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `ruff`, `mypy`, `types-PyYAML` с закреплёнными версиями.

- [ ] **Step 3: `pyproject.toml`** — `[tool.pytest.ini_options]`: `asyncio_mode = "auto"`, `testpaths = ["tests"]`; `[tool.ruff]`: `target-version = "py312"`, `line-length = 100`, правила `E,F,I,UP,B,SIM`, исключить `scripts/archive`; `[tool.mypy]`: `strict = true` только для `api/`, `services/errors.py` и новых сервисов (через `[[tool.mypy.overrides]]`), `ignore_missing_imports` для остального; `[tool.coverage.run]`: `source = ["api", "services"]`; `[tool.coverage.report]`: `include = ["api/*", "services/errors.py"]` — список расширяется в каждом этапе на сервисы, которые этап создаёт или меняет (порог 90 % считается по нему).

- [ ] **Step 4: `tests/conftest.py`** — выставить env **до** импорта `config` (на уровне модуля, `os.environ.setdefault`), `BOT_DATA_DIR` = `tempfile.mkdtemp()`; autouse-фикстура `db`: `Base.metadata.drop_all` + `create_all` через `database.engine`, плюс сброс `UserService`-кэша и in-memory состояния `AnalyticsService`.

- [ ] **Step 5: Написать первый тест**

```python
async def test_get_or_create_creates_user_with_lang_from_telegram():
    user, is_new = await UserService.get_or_create(
        42, username="u", first_name="Ann", language_code="es")
    assert is_new is True
    assert user.lang == "es"
    again, is_new2 = await UserService.get_or_create(
        42, username="u", first_name="Ann", language_code="es")
    assert is_new2 is False and again.id == user.id
```

- [ ] **Step 6: Запустить** `pytest -v` → PASS; `ruff check api services/errors.py tests` → чисто.

- [ ] **Step 7: Commit** — `git add pyproject.toml requirements-dev.txt tests .gitignore && git commit -m "test: pytest-инфраструктура, ruff и mypy"`.

---

### Task 2: Скрипты сохранности данных

**Files:**
- Create: `scripts/verify_data.py`, `scripts/anonymize_db.py`, `tests/scripts/test_verify_data.py`, `tests/scripts/test_anonymize_db.py`
- Modify: `DEPLOY.md` (раздел «Перед каждым деплоем Mini App»)

**Interfaces:**
- Produces: `async def snapshot(db_path: Path) -> dict[str, int]`; `def compare(before: dict[str, int], after: dict[str, int]) -> list[str]` (список расхождений; пусто = ок); CLI `python scripts/verify_data.py snapshot <db> <out.json>` и `compare <before.json> <db>` (exit 1 при расхождении); `def anonymize(src: Path, dst: Path) -> None`, CLI `python scripts/anonymize_db.py <src> <dst>`.

- [ ] **Step 1: Тесты**

```python
async def test_snapshot_counts(tmp_db_with_data):
    s = await snapshot(tmp_db_with_data)
    assert s["users"] == 2 and s["bookmarks"] == 3
    assert s["plans_active"] == 1 and s["donations_stars_sum"] == 250
    assert s["reading_days_sum"] == 17 and s["prayer_days_sum"] == 4

def test_compare_allows_growth_but_flags_loss():
    before = {"users": 10, "bookmarks": 5}
    assert compare(before, {"users": 11, "bookmarks": 5}) == []
    assert compare(before, {"users": 9, "bookmarks": 5}) == ["users: 10 → 9"]
    assert compare(before, {"users": 10}) == ["bookmarks: отсутствует"]

def test_anonymize_replaces_personal_fields(tmp_db_with_data, tmp_path):
    anonymize(tmp_db_with_data, tmp_path / "anon.db")
    # username/first_name у users, feedback и donations → "user<N>"; feedback.text,
    # ai_requests.request_text/response_text → "[redacted]"; счётчики и id не меняются
```

- [ ] **Step 2: Запустить** → FAIL (модулей нет).

- [ ] **Step 3: Реализовать.** Метрики `snapshot`: `users`, `bookmarks`, `prayer_favorites`, `plans_active`, `plans_completed`, `plans_abandoned`, `donations`, `donations_stars_sum`, `feedback`, `reading_days_sum` (`SUM(current_streak)`), `prayer_days_sum` (`SUM(current_prayer_streak)`). Таблицы, которых ещё нет (будущие этапы), пропускаются без ошибки. `compare` считает расхождением только уменьшение или пропажу ключа. Работа с копией через `sqlite3` стандартной библиотеки, `anonymize` сначала делает `.backup` в `dst`, потом правит только `dst`.

- [ ] **Step 4: Запустить** `pytest tests/scripts -v` → PASS.

- [ ] **Step 5: DEPLOY.md** — порядок: `sqlite3 /data/bot.db ".backup /data/backup-<дата>.db"` → `snapshot` → деплой → `compare`; при выходе 1 — откат на прошлый деплой Railway и восстановление бэкапа.

- [ ] **Step 6: Commit** — `feat(scripts): сверка и анонимизация базы перед деплоем`.

---

### Task 3: Доменные ошибки и каркас FastAPI

**Files:**
- Create: `services/errors.py`, `api/__init__.py`, `api/app.py`, `api/schemas.py`, `api/routers/__init__.py`, `api/routers/health.py`, `tests/api/test_app.py`
- Modify: `requirements.txt` (прямые: `fastapi`, `uvicorn` — закрепить, пересобрать locked-блок по правилу в шапке файла)

**Interfaces:**
- Produces:
  - `services/errors.py`: `class DomainError(Exception)`; `class NotFound(DomainError)`; `class Forbidden(DomainError)`; `class LimitExceeded(DomainError)` с полем `limit: int`; `class Conflict(DomainError)`.
  - `api/app.py`: `def create_app(*, static_dir: Path | None = None) -> FastAPI` — все роутеры под префиксом `/api`.
  - `api/schemas.py`: `class ErrorOut(BaseModel): error: str; detail: str | None = None`.
  - Ответы ошибок: `NotFound` → 404 `{"error":"not_found"}`, `Forbidden` → 403 `forbidden`, `LimitExceeded` → 409 `limit_exceeded` + `detail` с лимитом, `Conflict` → 409 `conflict`, `RequestValidationError` → 422 `validation`, любое другое исключение → 500 `{"error":"internal"}`.
  - `GET /api/health` → `{"status":"ok"}` (без авторизации).

- [ ] **Step 1: Тесты** — фикстура `client` (`httpx.AsyncClient(transport=ASGITransport(create_app()))`), тестовый роутер, подключённый только в тесте, бросает каждое исключение:

```python
@pytest.mark.parametrize("exc,status,code", [
    (NotFound(), 404, "not_found"), (Forbidden(), 403, "forbidden"),
    (LimitExceeded(limit=3), 409, "limit_exceeded"), (Conflict(), 409, "conflict"),
    (RuntimeError("secret tg_id=42"), 500, "internal"),
])
async def test_errors_are_mapped(client_with_raiser, exc, status, code):
    r = await client_with_raiser.get("/api/_raise", params={"kind": type(exc).__name__})
    assert r.status_code == status and r.json()["error"] == code
    assert "secret" not in r.text  # Review Focus 3

async def test_health(client):
    assert (await client.get("/api/health")).json() == {"status": "ok"}
```

- [ ] **Step 2: Запустить** → FAIL.
- [ ] **Step 3: Реализовать** `services/errors.py`, `create_app`, обработчики исключений (`app.exception_handler`), `health`.
- [ ] **Step 4: Запустить** `pytest tests/api/test_app.py -v` → PASS; `mypy api services/errors.py` → без ошибок.
- [ ] **Step 5: Commit** — `feat(api): каркас FastAPI и доменные ошибки`.

---

### Task 4: Авторизация по initData

**Files:**
- Create: `api/auth.py`, `tests/helpers/__init__.py`, `tests/helpers/init_data.py`, `tests/api/test_auth.py`
- Modify: `config.py` (+ `INIT_DATA_MAX_AGE = 86400`)

**Interfaces:**
- Consumes: `UserService.get_or_create(tg_id, *, username, first_name, language_code) -> tuple[User, bool]`.
- Produces:
  - `@dataclass(frozen=True) class TgIdentity: tg_id: int; username: str | None; first_name: str | None; language_code: str | None; photo_url: str | None`
  - `def parse_init_data(raw: str, *, bot_token: str, max_age: int, now: int | None = None) -> TgIdentity` — бросает `InvalidInitData(Exception)`; проверка через `aiogram.utils.web_app.safe_parse_webapp_init_data`.
  - `async def current_identity(request: Request, authorization: str | None = Header(None)) -> TgIdentity` — FastAPI-зависимость; заголовок вида `tma <raw>`; любая ошибка → 401 `{"error":"unauthorized"}`; при успехе кладёт результат в `request.state.identity` (его читает middleware из Задачи 6).
  - `async def current_user(identity: TgIdentity = Depends(current_identity)) -> User` — `get_or_create`.
  - `tests/helpers/init_data.py`: `def make_init_data(*, bot_token: str, user: dict, auth_date: int, extra: dict | None = None) -> str` — подписывает по алгоритму Telegram (секрет = HMAC-SHA256(key=`"WebAppData"`, msg=bot_token), `hash` = HMAC-SHA256(secret, data_check_string)); `def auth_header(tg_id: int = 42, **user_fields) -> dict[str, str]`.

- [ ] **Step 1: Тесты** (`TEST_BOT_TOKEN` из conftest, `now` фиксирован):

```python
def test_valid_init_data():
    raw = make_init_data(bot_token=TEST_BOT_TOKEN, user={"id": 42, "first_name": "Ann",
                         "language_code": "uk"}, auth_date=1_000_000)
    ident = parse_init_data(raw, bot_token=TEST_BOT_TOKEN, max_age=86400, now=1_000_100)
    assert ident == TgIdentity(42, None, "Ann", "uk", None)

@pytest.mark.parametrize("mutate", ["other_token", "tampered_user", "no_hash", "garbage"])
def test_invalid_init_data(mutate): ...  # → InvalidInitData

def test_expired_init_data():  # auth_date = now - 86401 → InvalidInitData
def test_exactly_max_age_is_ok():  # now - 86400 → ok

@pytest.mark.parametrize("header", [None, "", "Bearer abc", "tma ", "tma garbage"])
async def test_endpoint_rejects(client, header):  # GET /api/me → 401, users table пуста

async def test_rejected_request_creates_no_user(client):  # Review Focus 1
```

- [ ] **Step 2: Запустить** → FAIL.
- [ ] **Step 3: Реализовать** `api/auth.py` и хелпер.
- [ ] **Step 4: Запустить** `pytest tests/api/test_auth.py -v` → PASS.
- [ ] **Step 5: Commit** — `feat(api): авторизация по initData Telegram`.

---

### Task 5: `/api/me` и `/api/i18n`

**Files:**
- Create: `api/routers/me.py`, `api/routers/i18n.py`, `tests/api/test_me.py`, `tests/api/test_i18n.py`
- Modify: `api/schemas.py`, `api/app.py`, `services/i18n.py` (+ публичная функция), `locales/{ru,en,es,uk}.yaml` (раздел `app:` с ключами вкладок: `app.tabs.home/bible/plans/prayers/profile`, `app.greeting.morning/day/evening/night`, `app.error.generic`, `app.error.offline`)

**Interfaces:**
- Consumes: `current_user` (Задача 4).
- Produces:
  - `class MeOut(BaseModel): tg_id: int; first_name: str | None; lang: Literal["ru","en","es","uk"]; translation: str; timezone: str; reading_days: int; prayer_days: int`
  - `GET /api/me` → `MeOut` (`reading_days` = `current_streak`, `prayer_days` = `current_prayer_streak`).
  - `services/i18n.py`: `def export_app_strings(lang: str) -> dict[str, str]` — плоский словарь `"app.tabs.home": "..."` из ветки `app` + ветки `faq`; неподдерживаемый язык → `DEFAULT_LANG`.
  - `GET /api/i18n/{lang}` → `dict[str, str]`, без авторизации, `Cache-Control: public, max-age=3600`.

- [ ] **Step 1: Тесты**

```python
async def test_me_creates_user_on_first_open(client):  # Review Focus 2
    r = await client.get("/api/me", headers=auth_header(77, first_name="Olya", language_code="ru"))
    assert r.status_code == 200
    assert r.json()["lang"] == "ru" and r.json()["reading_days"] == 0
    assert (await UserService.get(77)) is not None

async def test_me_returns_existing_user_settings(client): ...  # lang/translation не перезаписываются

def test_all_locales_have_same_app_keys():
    keys = {lang: set(export_app_strings(lang)) for lang in ("ru", "en", "es", "uk")}
    assert keys["ru"] == keys["en"] == keys["es"] == keys["uk"]

async def test_i18n_unknown_lang_falls_back_to_uk(client):
    assert (await client.get("/api/i18n/de")).json() == export_app_strings("uk")
```

- [ ] **Step 2: Запустить** → FAIL. **Step 3: Реализовать.** **Step 4: Запустить** → PASS.
- [ ] **Step 5: Commit** — `feat(api): /api/me и строки интерфейса /api/i18n`.

---

### Task 6: Middleware API — троттлинг, аналитика, алерты

**Files:**
- Create: `api/middleware.py`, `tests/api/test_middleware.py`, `tests/services/test_analytics_api_kind.py`
- Modify: `services/analytics_service.py` (kind `"api"` в `USER_KINDS` и `INBOUND_KINDS`), `api/app.py`

**Interfaces:**
- Consumes: `AnalyticsService.allow(tg_id) -> bool`, `AnalyticsService.record(tg_id, event_type, kind)`, `AlertService.alert_error(key, title, detail)`.
- Produces: `class ApiObservabilityMiddleware` (ASGI/`BaseHTTPMiddleware`). Троттлинг проверяется **после** авторизации, поэтому выполняется зависимостью `throttle(request)`, подключённой к роутерам вместе с `current_identity`; middleware только записывает аналитику и алерты по итогу ответа. Категория = `api:<первый сегмент после /api/>` (`/api/bible/...` → `api:bible`). Для запросов с валидным `tg_id` (из `request.state.identity`, который выставляет `current_identity`): `allow()` false → 429 `{"error":"throttled"}` + `record(..., "throttled")`; иначе `record(..., "api")`. На 500 — `record(..., "error")` + `alert_error(key=f"api_error:{category}", ...)` без тела запроса. `/api/health` и `/api/i18n` не считаются.

- [ ] **Step 1: Тесты** — превышение `THROTTLE_MAX_EVENTS` даёт 429; категория `api:me` попадает в `AnalyticsService._by_category`; при исключении `AlertService.alert_error` вызван один раз с ключом `api_error:<category>` (monkeypatch), и `detail` не содержит тела запроса.
- [ ] **Step 2: Запустить** → FAIL. **Step 3: Реализовать.** **Step 4: Запустить** → PASS.
- [ ] **Step 5: Commit** — `feat(api): троттлинг, аналитика и алерты для API`.

---

### Task 7: Запуск API в процессе бота

**Files:**
- Create: `api/server.py`, `tests/api/test_server.py`
- Modify: `main.py`, `config.py` (+ `API_PORT = int(os.getenv("PORT", "8080"))`, `WEBAPP_URL = os.getenv("WEBAPP_URL", "")`), `CLAUDE.md` (разделы Wiring, Commands, env vars, «Single process only» — API в том же процессе)

**Interfaces:**
- Consumes: `create_app(static_dir=...)` (Задача 3).
- Produces: `def build_server(app: FastAPI, *, port: int) -> uvicorn.Server` (`host="0.0.0.0"`, `log_level="info"`, `lifespan="on"`, без собственных сигнал-хендлеров — `server.install_signal_handlers = lambda: None` или `config` аналог для текущей версии uvicorn, чтобы Ctrl+C обрабатывал `main`). В `main()` после `verify_persistence()` и `setup_scheduler`: `await asyncio.gather(dp.start_polling(bot, drop_pending_updates=True), server.serve())`; в `finally` — `server.should_exit = True` до существующей остановки.

- [ ] **Step 1: Тест** — `build_server(create_app(), port=0)` поднимается в задаче, `GET /api/health` по реальному сокету → 200, `should_exit=True` → задача завершается за < 5 с. Второй тест: порядок в `main` — `verify_persistence` вызывается до `build_server(...).serve()` (monkeypatch обоих, записать порядок вызовов; Review Focus 5).
- [ ] **Step 2: Запустить** → FAIL. **Step 3: Реализовать.** **Step 4: Запустить** → PASS.
- [ ] **Step 5: Ручная проверка:** `python main.py` локально с dev-ботом → в логах `Uvicorn running on http://0.0.0.0:8080`, бот отвечает на `/start`, `curl localhost:8080/api/health` → `{"status":"ok"}`; Ctrl+C → «Бот остановлен корректно».
- [ ] **Step 6: Commit** — `feat: API и бот в одном процессе`.

---

### Task 8: Каркас фронтенда

**Files:**
- Create: `webapp/` — `package.json`, `vite.config.ts`, `tsconfig.json`, `eslint.config.js`, `.prettierrc`, `index.html`, `src/main.tsx`, `src/app/App.tsx`, `src/app/providers.tsx`, `src/app/router.tsx`, `src/app/theme.css`, `src/app/tokens.css`, `src/components/TabBar.tsx`, `src/screens/{Home,Bible,Plans,Prayers,Profile}.tsx`, `src/api/client.ts`, `src/api/me.ts`, `src/i18n/useT.ts`, `src/test/setup.ts`, `src/test/telegramMock.ts`, тесты `*.test.tsx`
- Modify: `.gitignore` (`webapp/node_modules`, `webapp/dist`, `webapp/playwright-report`)

**Interfaces:**
- Consumes: `GET /api/me` → `MeOut`, `GET /api/i18n/{lang}` (Задача 5).
- Produces:
  - `src/api/client.ts`: `export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T>` — добавляет `Authorization: tma ${initDataRaw}`; не-2xx → `throw new ApiError(status, body.error)`.
  - `src/api/me.ts`: `export function useMe(): UseQueryResult<MeOut>`.
  - `src/i18n/useT.ts`: `export function useT(): (key: string, vars?: Record<string, string | number>) => string` — подстановка `{name}`; отсутствующий ключ → `[key]`.
  - Маршруты: `/` (Home), `/bible`, `/plans`, `/prayers`, `/profile`; `TabBar` с 5 вкладками, иконки — `lucide-react`.
  - `tokens.css`: фирменные токены по палитре владельца `#231942 #5E548E #9F86C0 #BE95C4 #E0B1CB` и раскладке прототипа (акцент — `#5E548E`, мягкие сиреневые карточки, радиусы, отступы, шрифт), поверх переменных `--tg-theme-*`; тёмная тема через `themeParams`.

- [ ] **Step 1: Установить npm** — в системе есть Node 22, но нет npm: `corepack enable && corepack prepare pnpm@latest --activate` (используем pnpm) или поставить npm пакетом дистрибутива. Проверка: `pnpm --version`.
- [ ] **Step 2: Скаффолдинг** — `pnpm create vite webapp --template react-ts`; зависимости: `@telegram-apps/sdk-react`, `@tanstack/react-query`, `react-router-dom`, `lucide-react`; dev: `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom`, `msw`, `eslint`, `typescript-eslint`, `prettier`. В `vite.config.ts` — прокси `/api` → `http://localhost:8080` для `pnpm dev`.
- [ ] **Step 3: Дизайн-токены** — запустить `frontend-design:frontend-design` и `my-skills:hallmark` с прототипом (`docs/superpowers/specs/2026-12-18-mini-app-prototype.jpg`), зафиксировать палитру, типографику, радиусы и отступы в `tokens.css` и коротком `webapp/DESIGN.md`.
- [ ] **Step 4: Тесты (Vitest)**

```tsx
test('apiFetch sends tma header', async () => { /* MSW проверяет заголовок "tma <raw>" */ })
test('apiFetch throws ApiError with server code', async () => { /* 409 limit_exceeded */ })
test('TabBar renders 5 tabs from i18n and marks active', () => { /* app.tabs.* */ })
test('useT substitutes vars and shows [key] when missing', () => {})
test('App shows greeting with first_name from /api/me', async () => {})
```

- [ ] **Step 5: Запустить** `pnpm test` → FAIL. **Step 6: Реализовать.** **Step 7:** `pnpm test && pnpm lint && pnpm tsc --noEmit && pnpm build` → всё зелёное, `webapp/dist/index.html` есть.
- [ ] **Step 8: Commit** — `feat(webapp): каркас Mini App с темой Telegram и вкладками`.

---

### Task 9: Раздача фронтенда и контракт типов API

**Files:**
- Create: `tests/api/test_static.py`, `webapp/src/api/schema.d.ts` (генерируется), `scripts/export_openapi.py`
- Modify: `api/app.py`, `webapp/package.json` (скрипт `gen:api`)

**Interfaces:**
- Produces: при `static_dir` — `/assets/*` отдаются с `Cache-Control: public, max-age=31536000, immutable`; любой другой не-`/api` путь → `index.html` с `Cache-Control: no-cache`; `/api/<неизвестно>` → JSON 404 `not_found`. `python scripts/export_openapi.py > webapp/openapi.json`; `pnpm gen:api` → `openapi-typescript openapi.json -o src/api/schema.d.ts`; фронт берёт `MeOut` из `schema.d.ts`.

- [ ] **Step 1: Тесты**

```python
async def test_spa_fallback(static_client):  # GET /plans → index.html, 200
async def test_unknown_api_is_json_404(static_client):  # Review Focus 4
    r = await static_client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"] == "not_found"
async def test_assets_are_immutable(static_client): ...
```

- [ ] **Step 2: Запустить** → FAIL. **Step 3: Реализовать.** **Step 4: Запустить** → PASS; `pnpm gen:api && git diff --exit-code webapp/src/api/schema.d.ts` → без изменений.
- [ ] **Step 5: Commit** — `feat(api): раздача Mini App и типы из OpenAPI`.

---

### Task 10: E2E-каркас на Playwright

**Files:**
- Create: `webapp/playwright.config.ts`, `webapp/e2e/fixtures.ts`, `webapp/e2e/smoke.spec.ts`, `scripts/e2e_server.py`

**Interfaces:**
- Produces: `scripts/e2e_server.py` — поднимает `create_app(static_dir=webapp/dist)` на `127.0.0.1:8090` с временной базой и тестовым токеном; печатает готовый подписанный `initData` для `tg_id=42`. Фикстура Playwright `tgPage(theme: 'light' | 'dark')` — до загрузки страницы кладёт `window.Telegram.WebApp` (мок: `initData`, `themeParams`, `BackButton`, `MainButton`, `HapticFeedback`, `ready`, `expand`). Проекты Playwright: `mobile-light`, `mobile-dark` (375×812).

- [ ] **Step 1: Тест** `smoke.spec.ts`: приложение открывается, видно приветствие с именем, 5 вкладок переключаются, URL меняется; в тёмной теме фон берётся из `themeParams.bg_color`; кликабельные элементы TabBar ≥ 44×44 px.
- [ ] **Step 2: Запустить** `pnpm build && pnpm exec playwright test` → FAIL до реализации фикстур → PASS после.
- [ ] **Step 3: Commit** — `test(webapp): e2e-смоук на Playwright в обеих темах`.

---

### Task 11: CI на GitHub Actions

**Files:**
- Create: `.github/workflows/ci.yml`

**Interfaces:**
- Produces: workflow на `pull_request` и `push` в `main`; джобы:
  - `python`: Python 3.12, кэш pip, `ruff check .`, `ruff format --check api services/errors.py tests`, `mypy`, `pytest --cov --cov-fail-under=90` (порог считается по `api/` и `services/errors.py` на этапе 0; по мере этапов `source` расширяется на переносимые сервисы).
  - `web`: Node 22 + pnpm, кэш, `pnpm install --frozen-lockfile`, `lint`, `tsc --noEmit`, `test`, `build`, контракт `gen:api` + `git diff --exit-code`.
  - `e2e` (после `python` и `web`): `playwright install --with-deps chromium`, `playwright test`, отчёт как артефакт при падении.

- [ ] **Step 1:** Написать workflow (скилл `devops:github-actions`).
- [ ] **Step 2:** Открыть черновой PR → все три джобы зелёные. Нарочно сломать тест в отдельном коммите → CI красный → откатить коммит.
- [ ] **Step 3: Commit** — `ci: тесты, линтеры, сборка и e2e на каждый PR`.

---

### Task 12: Вход в Mini App для админов и деплой

**Files:**
- Create: `handlers/app_entry.py`, `tests/handlers/test_app_entry.py`, `nixpacks.toml`
- Modify: `main.py` (роутер `app_entry` — перед `freetext`), `services/analytics_service.py` (`_CALLBACK_CATEGORY` не нужен — команда; проверить, что `/app` классифицируется), `DEPLOY.md`, `CLAUDE.md`

**Interfaces:**
- Consumes: `WEBAPP_URL`, `ADMIN_IDS`.
- Produces: команда `/app`: для `tg_id in ADMIN_IDS` и непустого `WEBAPP_URL` — сообщение с `InlineKeyboardButton(web_app=WebAppInfo(url=WEBAPP_URL))`; для остальных — молча пропускается дальше (ведёт себя как сейчас). `nixpacks.toml`: фазы установки Node 22 + pnpm и Python 3.12, сборка `cd webapp && pnpm install --frozen-lockfile && pnpm build`, старт — прежний `python main.py`.

- [ ] **Step 1: Тесты** — `/app` от админа → ответ с кнопкой `web_app` на `WEBAPP_URL`; от не-админа → обработчик не отвечает; при пустом `WEBAPP_URL` админ получает понятное сообщение «WEBAPP_URL не задан».
- [ ] **Step 2: Запустить** → FAIL. **Step 3: Реализовать.** **Step 4: Запустить** → PASS.
- [ ] **Step 5: Деплой (вместе с владельцем):**
  1. Бэкап + `verify_data.py snapshot` (Задача 2).
  2. Railway: Settings → Networking → **Generate Domain**; Variables → `WEBAPP_URL=https://<домен>`.
  3. Владелец в @BotFather: `/newapp` (или Bot Settings → Configure Mini App) → URL = `WEBAPP_URL`, превью `botfather-preview.png` 640×360 (если уже готово; иначе позже).
  4. Мёрдж в `main` → Railway собирает → в логах `Uvicorn running` и `Persistence OK`.
  5. `verify_data.py compare` → без расхождений.
  6. С телефона админа: `/app` → приложение открывается, имя и язык верные, вкладки переключаются, тёмная тема работает.
- [ ] **Step 6:** Обновить `DEPLOY.md` (домен, `WEBAPP_URL`, BotFather, порядок деплоя с бэкапом) и `CLAUDE.md` (папки `api/`, `webapp/`, `tests/`, команды `pytest`, `pnpm dev/test/build`, правило «новый эндпоинт → тесты + `gen:api`»).
- [ ] **Step 7: Commit** — `feat: вход в Mini App для админов, сборка фронта на Railway`.

---

## Итог этапа 0

- [ ] `superpowers:requesting-code-review` по всей ветке, исправить важное.
- [ ] `superpowers:verification-before-completion`: `pytest`, `pnpm test`, `playwright test`, CI зелёный, ручная проверка на телефоне.
- [ ] `superpowers:finishing-a-development-branch` → PR → мёрдж.
- [ ] Написать подробный план этапа 1 (`superpowers:writing-plans`).
