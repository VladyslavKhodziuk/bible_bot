# HANDOFF — переезд Bible Way на Telegram Mini App

Состояние на 2026-12-18. Ветка `feature/mini-app-stage-0-foundation`, PR [#18](https://github.com/VladyslavKhodziuk/bible_bot/pull/18) в `main`, не смёрджен. Владелец пишет по-русски: все ответы ему — по-русски.

## Цель

Перенести бота «Bible Way» (aiogram 3 + SQLAlchemy 2 async + SQLite, один процесс на Railway) в Telegram Mini App. Пять вкладок по прототипу: Главная, Библия, Планы, Молитвы, Профиль. Пользователи, данные и функции остаются прежними. Важны чистая архитектура, чистый код и много тестов.

Где читать:
- Дизайн: `docs/superpowers/specs/2026-12-18-mini-app-migration-design.md`
- План (дорожная карта этапов 0–8 + 12 подробных задач этапа 0): `docs/superpowers/plans/2026-12-18-mini-app-migration.md`
- Картинки (13 штук, владелец делает сам): `docs/superpowers/specs/2026-12-18-mini-app-image-assets.md`
- Прототип: `docs/superpowers/specs/2026-12-18-mini-app-prototype.jpg` (тексты на нём — ИИ-мусор, берём только раскладку; тексты из `locales/`)

## Принятые решения (и почему)

| Решение | Почему / что отвергнуто |
|---|---|
| **Чат бота сужается до `/start`, рассылок и ответов админа; всё остальное в Mini App** (вариант Б) | Выбор владельца. Отвергнут вариант А «вместе»: проще, но владелец хочет только Mini App. Старое меню удаляется только в конце (этап 8), до этого бот работает как раньше. |
| **FastAPI + React (Vite) в одном процессе с ботом**, один сервис Railway | Один файл SQLite, один писатель; деплой вместе с ботом. Отвергнуто: aiohttp вместо FastAPI (ручная валидация и документация), фронтенд отдельно на Cloudflare/Vercel (два деплоя, CORS), Next.js/Nuxt (нужен свой Node-процесс, SSR внутри Telegram не нужен). |
| React 19 + TS + Vite 8, `@telegram-apps/sdk-react` 3.3.9, TanStack Query, react-router 7 | Лучшие готовые библиотеки под Telegram. |
| База **та же**, схема только дополняется, ничего не удаляется и не переименовывается; перед каждым этапом бэкап + `verify_data.py` | «Перенос всей базы пользователей» понят как сохранность данных. Postgres — отдельный большой этап, если понадобится. |
| «Мои молитвы» — делать; галочка = «услышана» (уходит в «Отвеченные»); метки: семья, работа, здоровье, благодарность | Решение владельца (в боте этого нет, это новая функция). Лимит 200 просьб на человека, удалённые хранятся 30 дней. |
| Счётчик прочитанных глав — считать **с запуска** приложения | Раньше не считалось; честно показывать «с момента запуска». |
| **Несколько активных планов** (не больше 3) | Решение владельца; бот был под один план — этапу 3 придётся переделать пуши, «Продолжить чтение» и настройки уведомлений. |
| Картинки: владелец делает сам по спецификации; **текста на картинках нет** | 4 языка (иначе 20 обложек), обрезка миниатюр, правка текста кодом. Пока нет картинок — градиент с эмодзи. Исключение: превью для BotFather 640×360. |
| **Палитра владельца:** #E0B1CB, #BE95C4, #9F86C0, #5E548E, #231942 (градиент от #231942 к #E0B1CB) | Заменила зелёную с прототипа. Бренд-токены намеренно НЕ зависят от цветов темы Telegram; от Telegram зависит только `data-theme`. Контраст ≥ 5,15:1, записан в `webapp/DESIGN.md`. |
| Приложение до этапа 8 открывается **только админам через `/app`** (inline `web_app`-кнопка) | Привязка в @BotFather показала бы кнопку запуска всем; пользователи, открывшие приложение до `/start`, остались бы без онбординга, а первая рассылка отключила бы им пуши навсегда (`TelegramForbiddenError`). |
| Если база после непустого sentinel пуста — **API не стартует**, бот работает как раньше | Настоящий `verify_persistence` не бросает исключений, только шлёт алерт; теперь возвращает `PersistenceStatus`. |
| Линтер (ruff) и mypy-strict только на **новом** коде (`api`, `services/errors.py`, `tests`, 4 новых скрипта) | В старом коде 131 замечание в 66 файлах; чистить его не в рамках миграции. |
| Скиллы: сторонние `npx skills add …` **не ставить без просмотра владельцем** | Чужой код. Использованы уже установленные: superpowers (brainstorming, writing-plans, subagent-driven-development), frontend-design, hallmark, web:react-next, code:python, code:api-design, devops:*, ai:telegram-bots. Карточка плагинов (playwright, pyright-lsp, py-pit, ultrapowers-dev) показана, ставить решает владелец. |

**Процесс работы (решение владельца):** подробный план пишется отдельно для каждого этапа, когда предыдущий смёрджен (так имена функций берутся из настоящего кода). Исполнение — superpowers:subagent-driven-development: свежий исполнитель на **Sonnet** на задачу → ревьюер на Sonnet → финальное ревью всей ветки на **Opus 5.5**. **Каждый этап — в новой сессии**, чтобы контекст не заполнялся. Подпись коммитов: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` (в зависимости от модели сессии). Сообщения коммитов — по-русски, conventional commits.

## Какая модель на каком этапе

Правило: **Sonnet пишет и проверяет задачи, Opus нужен там, где ошибка трудно обратима или бьёт по данным и всем пользователям.** Финальное ревью всей ветки на Opus 5.5 — на каждом этапе (в этапе 0 оно нашло 3 важных проблемы, пропущенные проверками по задачам).

| Этап | План этапа | Исполнители и ревью задач | Что обязательно на Opus |
|---|---|---|---|
| 1. Библия | Sonnet | Sonnet | Финальное ревью; отдельно проверить чтение больших текстов и поиск из памяти. |
| 2. Главная | Sonnet | Sonnet | Финальное ревью; задачи, трогающие счётчики дней (`CounterService.touch`, «только растут»). |
| 3. Планы (до 3 активных) | **Opus** | Sonnet по плану от Opus | План и схема БД: бот был под один план — переделать рассылки, «Продолжить чтение», центр уведомлений. Ревью задач с миграцией и рассылками. Самый рискованный этап по данным. |
| 4. Молитвы | **Opus** для схемы | Sonnet (экраны, тесты) | Новые таблицы, лимит 200 просьб, хранение удалённых 30 дней, связь «Аминь» со счётчиком. |
| 5. Профиль | Sonnet | Sonnet | Финальное ревью; задачи с часовым поясом, языком и уведомлениями (влияют на время рассылок). |
| 6. ИИ-собеседник | **Opus** | Opus для серверной части, Sonnet для экрана | Согласие, лимит 3 в день, кризисная метка, срок хранения запросов, ключ Gemini: приватность и безопасность. |
| 7. Аудит | **Opus целиком** | Opus | Безопасность, нагрузка, доступность; можно отдельно `/code-review` на высоком уровне. |
| 8. Переключение | **Opus целиком** | Sonnet только для механического удаления старых меню, ревью на Opus | Необратимые шаги: бэкап, откат, регистрация в @BotFather, онбординг пользователей, созданных через API. Ошибка задевает всех. |

**Переключаться на Opus посреди этапа, когда:** задача касается схемы БД или миграций; входа, подписи, прав или чужих данных; рассылок, часовых поясов или счётчиков; деплоя или операций с данными на Railway; исполнитель на Sonnet после 3 кругов исправлений не закрыл замечания; ревью задач подряд находит проблемы на стыках.

**Спокойно на Sonnet:** экраны и компоненты по прототипу, эндпоинты только на чтение, тесты, переводы в 4 локалях, документы, механический рефакторинг.

## Что сделано (этап 0 «Фундамент», 25 коммитов, всё в PR #18)

- Тестовая инфраструктура: pytest (+cov, порог 90 % на `api/*` и `services/errors.py`), ruff, mypy; тесты изолированы от настоящей базы (conftest с защитой пути).
- `scripts/verify_data.py` (snapshot/compare, строгие и допускающие дрейф метрики), `scripts/anonymize_db.py` (secure_delete + VACUUM, тест на сырые байты).
- `services/errors.py` (DomainError, NotFound, Forbidden, LimitExceeded, Conflict, Throttled).
- `api/`: фабрика `create_app`, вход через подпись `initData` (`Authorization: tma <raw>`, срок 86400 с, `auth_date` из будущего не дальше 300 с), `/api/health`, `/api/me`, `/api/i18n/{lang}`, лимиты и наблюдаемость (`api/middleware.py`), раздача SPA (`api/static.py`), JSON-ошибки, `api/server.py`.
- `main.py`: polling и uvicorn в одном цикле (`asyncio.wait(FIRST_COMPLETED)`), API стартует только после `init_db`/миграций/`.load()`/`verify_persistence() == OK`.
- `webapp/`: React-каркас, тема Telegram, 5 вкладок-заглушек, приветствие по часовому поясу (`src/app/greeting.ts`), типы из OpenAPI (`openapi.json` → `schema.d.ts`), Playwright e2e (светлая/тёмная, 375×812).
- Исправлена гонка в `UserService.get_or_create` (параллельные первые `/api/me` падали с 500).
- `.github/workflows/ci.yml` (python / web / e2e), `/app` для админов (`handlers/app_entry.py`), `nixpacks.toml`, `DEPLOY.md` A6.1–A6.2, `.env.example`.
- Финальное ревью Opus 5.5: критичных нет, 3 важных исправлены и перепроверены.

Проверено локально: pytest 104, vitest 16, Playwright 3 (+1 пропущен по плану), ruff, mypy, `pnpm build`.

## Что осталось

**Не проверено вообще:**
- Автопроверки на GitHub ни разу не запускались — первый запуск на PR #18 (в сессии включён Auto-fix: приложение разбудит на падение CI/конфликт/комментарии).
- Nixpacks на Railway: закреплённый набор nixpkgs (bc8f8d1b, ноябрь 2024) — нет `pnpm_10` (PR #19: pnpm через `npx`), а `nodejs_22` = 22.10.0, ниже требования Vite 8/rolldown (>=22.12): pnpm пропускал нативный биндинг rolldown. Исправлено `npm_config_use_node_version=22.24.0` в команде сборки (pnpm сам качает Node). Воспроизведено и проверено локально на настоящем Node 22.10.0 и той же команде.
- Привязка темы Telegram и работа на телефоне; `python main.py` с настоящим токеном — это руками владельца.

**Руками владельца:** бэкап и снимок данных перед мёрджем (`DEPLOY.md` A6.1), после выкладки `verify_data.py compare`; Railway-домен и `WEBAPP_URL` (A6.2); 13 картинок по спецификации; решить про сторонние скиллы. Регистрацию в @BotFather **не делать** до этапа 8.

**Этапы впереди** (подробный план есть только у этапа 0):
1. Библия
2. Главная
3. Планы чтения (несколько активных, до 3)
4. Молитвы («Мои молитвы», «Аминь» от молитвы дня, избранное)
5. Профиль
6. ИИ-собеседник
7. Аудит безопасности и качества
8. Переключение всех пользователей на Mini App, удаление старых меню, регистрация в @BotFather

## Этап 1 «Библия» (ветка `feature/mini-app-stage-1-bible`, не в `main`)

Сделано: задачи 1-17 плана `docs/superpowers/plans/…-stage-1-bible.md`: чтение главы с честным счётом («глава открыта»), смена перевода, поиск, темы, закладки с заметками, карточки счётчика. Полный прогон (2026-12-19, один раз в конце этапа): pytest 250 passed, покрытие 94.39 %; ruff и mypy зелёные; eslint, tsc зелёные; vitest 86 passed; `pnpm build`; Playwright 5 passed + 1 skipped (светлая и тёмная, 375×812). Прогон нашёл и исправил: фронтенд ждал массив в `/books` (API отдаёт `{items}`), тип `useMarkRead`, устаревший тест ключей i18n, формат `reading_service.py`, e2e-сервер не загружал Библию/темы.
Не проверено: на телефоне в настоящем Telegram, CI на GitHub, время ответа главы Псалма 118 и поиск «не» при 10 параллельных запросах (нагрузку проверяет финальное ревью Opus). Риск: лимит бота 15 запросов за 3 с на пользователя общий с API; быстрое листание глав (глава + предзагрузка + отметка) может его задеть; в e2e лимит поднят (`THROTTLE_MAX_EVENTS=1000` в `scripts/e2e_server.py`). Решение владельца: `VITE_BOT_URL` (сборка) или имя бота из API для кнопки «Поделиться» (без значения кнопка скрыта).
Финальное ревью Opus сделано, волна правок принята (d361c83). Троттлинг API сужен до `POST /api/bible/read` и `GET /api/bible/search` (8e000c8, владелец: «только запись и поиск»).

**Где остановились (2026-12-19):** идёт правка «дубликат закладки = тот же стих в том же переводе» (решение владельца). Тест `test_same_verse_in_other_translation_is_not_duplicate` добавлен в `tests/api/test_bookmarks.py`, **не закоммичен, красный не подтверждён**. Продолжать так: (1) `venv/bin/python -m pytest -q --no-cov tests/api/test_bookmarks.py -k other_translation` — убедиться, что падает; (2) `BookmarkService.get(..., translation: str | None = None)`: `None` — любой перевод (как у бота), строка — точное совпадение; `BookmarkService.add` и `api/routers/bookmarks.py:45` передают `translation`; (3) прогнать `tests/api/test_bookmarks.py tests/services/test_bookmark_service.py`, ruff, mypy по `api services/bookmark_service.py`; (4) коммит на русском с `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.

**Решение владельца по кнопке «Поделиться»:** пока оставить адрес бота в `VITE_BOT_URL` (сборка); имя бота из `/api/me` не делаем.
**Остаётся:** полный прогон один раз после правок (pytest+cov, ruff, mypy, pnpm lint/tsc/test/build, e2e с `E2E_PYTHON`), проверка руками локально (см. ниже), затем этап 2 «Главная» в той же ветке. В `main` — только в конце MVP и только по «да» владельца. Не пушить, `bot.db` не трогать.
Правила в `CLAUDE.md` переписаны (начало сессии, таблица скиллов, конец сессии); Stop-хук `scripts/handoff_check.sh` не даёт закончить ход, пока `HANDOFF.md` не обновлён.\nРабочая копия: `/home/vlady/code/github.com/VladyslavKhodziuk/bible_bot_stage1` (git worktree, ветка `feature/mini-app-stage-1-bible`); venv только в основной папке `bible_bot/venv`. Журнал решений (вне git): `.superpowers/sdd/2026-12-19-mini-app-stage-1-bible/progress.md`. Правила владельца (скиллы ponytail, TDD, Telegram Mini App, python-best-practices; тесты раз в конце этапа) — в `CLAUDE.md`.

## Локальный запуск для проверки руками

Настоящую `bot.db` не трогать, `main.py` с поддельным токеном не запускать. Из корня репозитория:

```bash
cd webapp && pnpm build && cd ..                          # собрать SPA в webapp/dist
E2E_PORT=8080 venv/bin/python scripts/e2e_server.py       # API + SPA на 127.0.0.1:8080, временная БД, без Telegram
# в другой вкладке (живая правка фронтенда): cd webapp && VITE_BOT_URL=https://t.me/<бот> pnpm dev
```

- Переменные e2e-сервера: `E2E_BOT_TOKEN` (по умолчанию `123456:E2E-TOKEN`), `E2E_PORT` (8090); `VITE_BOT_URL` читается при сборке/`pnpm dev` только из `webapp/.env` или из экспорта в шелле (корневой `.env` не читается; на Railway — build-переменная); без неё кнопки «Поделиться» нет.
- Открыть без Telegram можно только с подписанным `initData` и подменой `TelegramWebviewProxy` (как в `webapp/e2e/fixtures.ts`); проще посмотреть экран в Playwright: `cd webapp && pnpm exec playwright test --headed --project=mobile-light`.
- `pnpm dev` проксирует `/api` на `localhost:8080` (поэтому `E2E_PORT=8080`); для Playwright порт остаётся 8090.
- Для живого бота: `.env` с настоящими `BOT_TOKEN`, `GEMINI_API_KEY`, `WEBAPP_URL` (https, например туннель) и отдельная копия БД через `BOT_DATA_DIR`.

## Изменённые файлы (по областям)

- Бэкенд: `api/**`, `services/errors.py`, `services/user_service.py` (гонка), `database.py` (`PersistenceStatus`), `main.py`, `config.py`, `handlers/app_entry.py`, `locales/{ru,en,es,uk}.yaml` (ключи `app.*`).
- Фронтенд: `webapp/**` (`src/app`, `src/api`, `src/i18n`, `src/components`, `src/screens`, `src/test`, `e2e`, `DESIGN.md`, `openapi.json`).
- Скрипты: `scripts/{verify_data,anonymize_db,export_openapi,e2e_server}.py`.
- Тесты: `tests/api/**`, `tests/scripts/**`, `tests/handlers/**`, `tests/helpers/{signing,race}.py`, `tests/test_nixpacks.py`.
- Инфраструктура и документы: `.github/workflows/ci.yml`, `nixpacks.toml`, `pyproject.toml`, `requirements-dev.txt`, `.env.example`, `DEPLOY.md`, `CLAUDE.md`, `docs/superpowers/**`.

## Как запускать и тестировать

```bash
# Python (из корня репозитория)
venv/bin/python -m pytest -q --cov --cov-fail-under=90
venv/bin/ruff check api services/errors.py tests
venv/bin/ruff format --check api services/errors.py tests
venv/bin/mypy api services/errors.py

# Фронтенд (pnpm лежит в ~/.local/bin, ставился через corepack, без sudo)
cd webapp && pnpm lint && pnpm exec tsc --noEmit && pnpm test && pnpm build
pnpm e2e        # Chromium уже скачан в ~/.cache/ms-playwright

# После изменения схем API
venv/bin/python scripts/export_openapi.py > webapp/openapi.json && (cd webapp && pnpm gen:api)
```

Полный список команд и переменных окружения — в `CLAUDE.md`. Демо-сервер для просмотра фронтенда: временная база + подписанный `initData` (пример был в scratchpad `demo_api.py`/`demo_initdata.py`, их нужно написать заново; для SDK v3 в initData обязательно поле `signature`).

## Известные грабли

- **Никогда** не запускать `python main.py` с поддельным токеном (пойдёт в Telegram) и не трогать настоящую `bot.db` в корне репозитория (рядом лежат `bot.db-wal/-shm`). Тесты и демо — только на временной базе.
- Один процесс, одна реплика. API живёт в том же цикле, что и polling; не превращать в отдельный процесс/воркер.
- Любая запись в `User` требует `UserService.forget(tg_id)`.
- Новый хендлер подключать вручную в `main.py` до `chatid`/`freetext`; новый callback-префикс регистрировать в `_CALLBACK_CATEGORY`; новые ключи — сразу в 4 локали.
- SDK Telegram v3 вне Telegram: `init()` бросает, приложение падает обратно на `prefers-color-scheme`; без поля `signature` в launch params SDK отказывает.
- `pnpm@latest` в этой среде сломан — использовать закреплённый `pnpm@10.18.3` (`packageManager`); TypeScript закреплён на ~5.9.
- В Python 3.14 на машине vs 3.12 в CI/Railway; в CI нет `venv/` — e2e использует `E2E_PYTHON`.
- Playwright убивает e2e-сервер SIGKILL: во `/tmp` может оставаться каталог `bible_bot_e2e_*`.
- Данные: старый код линтером не чистить; не читать `data/bibles/*.json` целиком (см. `CLAUDE.local.md`, граф: `graphify`).
- Известная особенность: после первого нового пользователя следующий рестарт перезаписывает sentinel (тревога «база опустела» теряется) — старое поведение, задокументировано в `DEPLOY.md`; `verify_persistence` не менялся.

## Отложено на потом (из ревью; полный список — `.superpowers/sdd/2026-12-18-mini-app-migration/progress.md`, он не в git)

- Этап 1: мигание языка в `useT` (грузится `uk`, потом язык пользователя; двойной запрос) — рендерить после `me` или брать `language_code` из initData; в светлой теме `--color-text-muted` и `--color-accent` одного цвета; `apiFetch` не обрабатывает 204/не-JSON/офлайн; тема читается один раз.
- API: `assert isinstance` в обработчиках (ломается при `-O`), общий HTTP-обработчик теряет `exc.headers` (`Allow` на 405), `openapi.json` не описывает ошибки, `/assets` без слэша → 307, нет `WWW-Authenticate` на 401.
- Тесты и CI: Chromium не кэшируется в CI; `capture_signals` патчит приватное API uvicorn (два места); тест nixpacks проверяет только собственные строки.
- Деплой: при отсутствии `webapp/dist` API молча работает без фронтенда (в проде лучше падать громко; в DEPLOY.md есть проверка `curl`); `/app` захардкожен по-русски, категория аналитики `other` (команда для админов).
- Этап 8: онбординг и повторное включение пушей для пользователей, созданных через API до `/start`.

## Следующий конкретный шаг

1. Дождаться и посмотреть результат первого запуска CI на PR #18 (при падении Auto-fix разбудит сессию); владелец решает про мёрдж после бэкапа (A6.1).
2. Начать **новую сессию** (этап 1 «Библия») с сообщения:

> Прочитай CLAUDE.md и HANDOFF.md, перескажи, что понял, и предложи первый шаг. Код пока не трогай.

3. **Дизайн этапа 1 уже согласован и одобрен владельцем** (2026-12-18): `docs/superpowers/specs/2026-12-18-mini-app-stage-1-bible-design.md`. Обсуждать экран заново не нужно. После мёрджа PR #18: superpowers:writing-plans → подробный план этапа 1 по этому дизайну и реальному коду (`docs/superpowers/plans/…-stage-1-bible.md`), затем subagent-driven-development. Схему (`chapter_reads`, `reading_positions`, `bookmarks.translation`, миграция) в плане и ревью — на Opus. Лимит закладок поднят до 200 (и в боте) — решение владельца.
