# HANDOFF — переезд Bible Way на Telegram Mini App

Состояние на 2026-12-19 (вечер). **Этапы 0–7 готовы и запушены**, плюс нижняя панель-«пилюля» и новые цвета (стекло и переливающийся фон) — всё в ветке `feature/mini-app-stage-1-bible` (рабочая копия `bible_bot_stage1`, git worktree), последний пуш `8659386`. **PR [#21](https://github.com/VladyslavKhodziuk/bible_bot/pull/21) в `main` — НЕ мёрджить** (мёрдж — в конце этапа 8, только по «да» владельца). Пуш — только по «да» владельца. **Этап 8 «Переключение» — код готов и запушен**: раздел «Где остановились (этап 8…)» ниже; дальше — пуш и мёрдж только по «да» владельца, по `DEPLOY.md` A6.4. Этап 0 — PR [#18](https://github.com/VladyslavKhodziuk/bible_bot/pull/18), смёрджен. Владелец пишет по-русски: все ответы ему — по-русски.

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

**Этапы** (подробные планы этапов 0–7 лежат в `docs/superpowers/plans/`; 0–7 готовы, дальше — 8):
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

**Где остановились (2026-12-19):** сделана правка «дубликат закладки = тот же стих в том же переводе» (решение владельца): `BookmarkService.get(..., translation=None)` — `None` ищет в любом переводе (бот), строка — этот перевод или закладку бота с `NULL` (экран главы показывает такие в любом переводе, иначе был бы видимый дубль). Тесты закладок/главы, ruff, mypy зелёные. Полный прогон после правки (2026-12-19): pytest 253 passed, покрытие 94.37 %; ruff, mypy (список из CI) зелёные; eslint, tsc, vitest 87, `pnpm build`; Playwright 5 passed + 1 skipped. Следующий шаг: проверка руками локально (см. ниже), затем этап 2 «Главная».

**Этап 2 «Главная» (в работе, 2026-12-19):** план `docs/superpowers/plans/2026-12-19-mini-app-stage-2-home.md`. Решения владельца: счётчик дней только за открытую главу (Главная не засчитывает); кнопка «Духовный собеседник» скрыта до этапа 6; фоны стиха дня — `webapp/public/img/verse-bg-1..7.webp` (исходники в `webapp/assets-src/`, не в git). Сделано: фоны, план, задача 1 (`GET /api/home`, `tests/api/test_home.py`), задача 2 (ключи `app.home.*` в 4 локалях), задача 3 (экран `webapp/src/screens/Home.tsx` + `screens/home/`: продолжить чтение, стих дня на фоне по дню недели в поясе пользователя, закладка, поделиться, размышление; vitest 98 passed), e2e `webapp/e2e/home.spec.ts` (светлая и тёмная, скриншоты проверены глазами, текст читается). Полный прогон этапа 2 (2026-12-19): pytest 266 passed, покрытие 94.80 %; ruff, mypy, eslint, tsc зелёные; vitest 98; `pnpm build`; Playwright 7 passed + 1 skipped. Финальное ревью Opus (2026-12-19): чужих данных и записи в `/api/home` нет (тесты), стих дня = рассылка (та же функция без даты). Исправлено: кнопка «В закладки» на Главной держала состояние первого показа — теперь из свежего `/api/home`, закладки обновляют ключ `home`. Оставлено как есть (одной строкой): фон стиха меняется в полночь пользователя, а сам стих — в полночь сервера (как в боте); у `ru_desp` ссылка со стиха дня из ВЗ ведёт в читалку, где книги нет (возврат на /bible с подсказкой — поведение этапа 1). Дальше: проверка руками локально, потом этап 3 «Планы» — план и схема на Opus. Отложено: «Продолжить» по позиции открывает читалку в текущем переводе пользователя, а не в `ReadingPosition.translation` (номер главы может сместиться у Псалмов при разных нумерациях).

**Этап 3 «Планы» (план готов, 2026-12-19):** `docs/superpowers/plans/2026-12-19-mini-app-stage-3-plans.md`. План и ревью — Opus, разработка — Sonnet (решение владельца). Решения владельца: отметка дня плана засчитывает день со Словом; день можно отметить без чтения; история и «Пройти снова» — этап 5. Решения исполнителя (на согласование): «Короткие» ≤ 45 дней (планов ≤ 14 дней нет); бот до этапа 8 работает с текущим планом (тронутым последним) и больше не бросает остальные; объединённый пуш с кнопками `plan:open:<id>`. Главный риск: `get_active` и 9 методов делают `scalar_one_or_none()` — при двух активных планах бот падает; закрывает задача 2. Задача 1 сделана (f4cf1e5): `PlanProgress.updated_at` с бэкфиллом, частичный уникальный индекс `uq_plan_progress_active`; при дублях миграция не применяется и шлёт алерт. Ревью Opus (5b1d803): `AlertService.init` перенесён до `init_db`/миграций (иначе алерт терялся); `/api/home` без лимита (по решению владельца лимит только на запись главы и поиск). Открытый вопрос владельцу: лимит сейчас висит и на `/me`, темах, закладках — расходится с `CLAUDE.md`. Задача 2 сделана (33038b0): `PlanService` — `list_active`, `get_progress`, `touch`, `disable_all_notifications`, лимит `MAX_ACTIVE_PLANS=3`, `activate` не бросает остальные (`Conflict`/`LimitExceeded`/`NotFound`), все методы бота принимают `progress_id` (None = текущий план, тронутый последним); 19 тестов `tests/services/test_plan_service.py`. Бот: алерты `plan.limit_alert`/`plan.already_active_alert`; `scheduler._unsubscribe` гасит все планы. Задача 3 сделана (1d6d8cf): `_send_plans_to_user` — один план как раньше, ≥2 в одну минуту — одно сообщение с кнопками `plan:open:<id>` (план становится текущим); тесты `tests/services/test_scheduler_plans.py`, `tests/handlers/test_plan_open.py`. Ревью Opus задач 2–3: блокирующих нет. Отложено: кнопки старых пушей `plan:read:<idx>` и экраны бота действуют на текущий план (редкая гонка, если между показом и нажатием тронут другой план в Mini App); лимит 3 мягкий при одновременном запуске двух разных планов (SQLite обычно отклонит вторую запись); центр уведомлений бота показывает только текущий план. Задачи 4–7 сделаны: `/api/plans*` (`api/routers/plans.py`, лимит запросов только на `start` и `complete-day`), тексты `app.plans.*`, обложки планов `webapp/public/img/plan-<id>.webp`, экраны `webapp/src/screens/plans/` (MainButton «Отметить день», подтверждение через `popup`, вне Telegram — обычная кнопка и `confirm`), e2e `webapp/e2e/plans.spec.ts`. Полный прогон этапа 3 (2026-12-19): pytest 324 passed, покрытие 95.42 %; ruff, mypy, eslint, tsc зелёные; vitest 111; `pnpm build`; Playwright 9 passed + 1 skipped. Финальное ревью Opus (задача 8) сделано, коммит 098ece4: двойной тап по «Отметить день» засчитывал день дважды — теперь день захватывается условным UPDATE (тест `test_concurrent_mark_day_advances_once`); MainButton не показывается у завершённого плана; e2e ждал загрузки экрана не везде (был флак). Не проверено: миграции на анонимизированной копии реальной базы — это шаг владельца перед мёрджем (DEPLOY A6.1), агент `bot.db` не открывает. Отложено: старые кнопки пуша действуют на текущий план; мягкий лимит в 3 плана при гонке двух `start` может дать 4; хаб уведомлений в боте показывает только текущий план; открытый вопрос владельцу — лимит запросов висит на `/api/me`, темах и закладках, хотя по CLAUDE.md только на чтении и поиске. Следующий шаг: проверка владельцем руками локально, затем этап 4 «Молитвы» (схема — Opus). Пуш и мёрдж — только по «да» владельца.

**Решение владельца по кнопке «Поделиться»:** пока оставить адрес бота в `VITE_BOT_URL` (сборка); имя бота из `/api/me` не делаем.
**Остаётся:** проверка руками локально (см. ниже), затем этап 2 «Главная» в той же ветке. В `main` — только в конце MVP и только по «да» владельца. Не пушить, `bot.db` не трогать.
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

- ~~ОБЯЗАТЕЛЬНО: нижняя панель в новом стиле~~ — **сделано 2026-12-19** (коммит см. `git log -- webapp/e2e/tabbar.spec.ts`): пилюля с отступом 12 px над Safe Area, высота 60 px, тень, активная вкладка на подложке `--color-surface-strong`; подписи 11 px, чтобы «Oraciones» влезло на 375 px. Высота панели — одна переменная `--tabbar-space` в `theme.css` (контент, `.reader__bar`, `.pastor__composer`). Тест `e2e/tabbar.spec.ts` (uk/es: отступы, подписи, контент над панелью); эталоны visual перезаписаны все 34. Не проверено: настоящий телефон в Telegram. Запушено (`8659386`).

- Этап 1: мигание языка в `useT` (грузится `uk`, потом язык пользователя; двойной запрос) — рендерить после `me` или брать `language_code` из initData; в светлой теме `--color-text-muted` и `--color-accent` одного цвета; `apiFetch` не обрабатывает 204/не-JSON/офлайн; тема читается один раз.
- API: `assert isinstance` в обработчиках (ломается при `-O`), общий HTTP-обработчик теряет `exc.headers` (`Allow` на 405), `openapi.json` не описывает ошибки, `/assets` без слэша → 307, нет `WWW-Authenticate` на 401.
- Тесты и CI: Chromium не кэшируется в CI; `capture_signals` патчит приватное API uvicorn (два места); тест nixpacks проверяет только собственные строки.
- Деплой: при отсутствии `webapp/dist` API молча работает без фронтенда (в проде лучше падать громко; в DEPLOY.md есть проверка `curl`); `/app` захардкожен по-русски, категория аналитики `other` (команда для админов).
- Этап 8: онбординг и повторное включение пушей для пользователей, созданных через API до `/start`.

## Следующий конкретный шаг

**Этап 8 «Переключение» в новом чате** — промпт в самом конце файла («Промпт для нового чата (этап 8)»), всё нужное для плана — в разделе «Этап 8 — подготовка». Начать с полного прогона (после панели и цветов его не было) и 8 вопросов владельцу. Проверка на телефоне (панель, цвета, этапы 5–7) — за владельцем.

## Этап 4 «Молитвы» (готов 2026-12-19, 10 коммитов a5f465d…607299f)

Состояние: этап 3 закончен и проверен (см. выше), ветка `feature/mini-app-stage-1-bible`, ничего не запушено. Для этапа 4 только прочитан код, правок нет. Модель: схему и план пишет **Opus**, экраны и тесты — Sonnet, финальное ревью — Opus.

Что уже есть в боте (читать перед планом):
- `services/prayer_service.py` (молитва дня, случайная, по id, темы; данные из `data/prayers_of_day.yaml` — файл целиком не читать), `services/prayer_counter_service.py` (`PrayerCounterService.touch(tg_id)` — счётчик «дней в молитве», только растёт, `MILESTONES`; единственное место вызова — `pray:amen` в `handlers/pray.py`), `services/prayer_favorite_service.py` (`MAX_PRAYER_FAVORITES = 10`, `add/remove/get/is_favorite/list_for_user/count_for_user`), модель `PrayerFavorite` (`user_id` = tg_id, `prayer_id`, `created_at`), уведомления `handlers/prayer_notifications.py`.
- Фронт: `webapp/src/screens/Prayers.tsx` — заглушка.

Решения владельца (из таблицы выше): «Мои молитвы» — новая функция (в боте нет); галочка = «услышана» (уходит в «Отвеченные»); метки: семья, работа, здоровье, благодарность; лимит 200 просьб на человека; удалённые хранятся 30 дней. Связь «Аминь» со счётчиком молитв — через `PrayerCounterService.touch`.

План этапа (шаги): 1) Opus: схема новых таблиц (просьба: текст, метка, статус, `answered_at`, `deleted_at`, индекс по пользователю; мягкое удаление и очистка через 30 дней в `_maintenance` планировщика; миграция по правилам `database.run_migrations`); 2) сервис `PrayerRequestService` (лимит 200 — `LimitExceeded`, владелец проверяется, `UserService.forget` не нужен, если `User` не пишем); 3) API `/api/prayers*` (молитва дня, «Аминь», избранное, мои просьбы, отвеченные) + `export_openapi` + `pnpm gen:api`; 4) тексты `app.prayers.*` в 4 локалях + ключи в `tests/api/test_i18n.py`; 5) экраны Sonnet; 6) e2e + один полный прогон; 7) ревью Opus (приватность текста просьб: не логировать, не отдавать чужим, не попадает в аналитику/алерты; очистка удалённых; гонки лимита).

Ответы владельца (2026-12-19): throttle — только на запись (снять с `GET /me`, тем, списка закладок; в молитвах — на «Аминь», избранное, записи просьб); в «Моих молитвах» — фильтр по метке + поиск по тексту (на клиенте), свежие сверху; просьбу можно редактировать (заголовок, текст, метка); лимит 200 — все не удалённые (активные + услышанные).

**Где остановились (2026-12-19):** план согласован владельцем; задачи 1–6 этапа 4 сделаны (план `docs/superpowers/plans/2026-12-19-mini-app-stage-4-prayers.md`): throttle только на запись (f4dff5c); таблица `prayer_requests` + `PrayerRequestService` (лимит 200 одной условной вставкой, очистка удалённых через 30 дней в `_maintenance`) и ревью Opus — найдено и исправлено: параметры SQL попадали в трейсбеки (`hide_parameters=True` в `database.py`); `/api/prayers/*` (молитва дня по поясу пользователя, «Аминь», темы, случайная, избранное, просьбы); тексты `app.prayers.*` + `pray.counter.*` в экспорте i18n; экраны `webapp/src/screens/prayers/`; e2e `webapp/e2e/prayers.spec.ts`. Фикстура e2e больше не считает `net::ERR_ABORTED` проблемой (навигация обрывала запросы — флак в home/plans). Полный прогон этапа 4: pytest 360 passed, покрытие 96,44 %; ruff, mypy, eslint, tsc зелёные; vitest 128; `pnpm build`; Playwright 11 passed. Для e2e вне основной папки: `E2E_PYTHON=<путь к bible_bot/venv/bin/python>`. Не проверено: телефон в настоящем Telegram, миграция (таблица новая, `create_all`) на копии реальной базы — шаг владельца. Финальное ревью Opus (задача 7) сделано: чужие id → 404, лимит 200 без гонки, тексты просьб не попадают в логи (включая трейсбеки SQL), алерты, ответ 422 и аналитику; «Аминь» по поясу пользователя. Исправлено: даты просьб приходят в UTC без зоны и читались как местные (be9c821, `fromUtc`). Отложено: у `prayer_favorites` нет уникального индекса (как в боте) — двойной PUT в узкое окно может дать дубль строки (кнопка блокируется на время запроса); при необходимости — миграция с дедупликацией. Молитва покаяния — отдельной задачей до этапа 8; уведомления о молитве — этап 5. Следующий шаг: проверка владельцем руками локально, затем этап 5 «Профиль» (Sonnet). Пуш и мёрдж — только по «да» владельца.

**Правило лимита (2026-12-19):** по указанию владельца — при лимите Claude Code ≥ 90% работа останавливается, владелец предупреждается автоматически. Правило — в `CLAUDE.md` («Лимит Claude Code — 90%»), автоматика — `scripts/usage_guard.sh` (хуки `UserPromptSubmit`/`PreToolUse` + статус-строка в `.claude/settings.json`). Хук знает процент только из статус-строки терминального `claude`; во вкладке Code десктоп-приложения правило выполняет сам агент через `get_usage`. Не проверено вживую: срабатывание хука в новой сессии (проверено подачей JSON на вход скрипта).

### Итог этапа 4 одним списком (для быстрого старта)

- Коммиты: a5f465d план · f4dff5c throttle только на запись · 13c8f73 таблица и сервис · 6add608 `hide_parameters` · 859124d API · 93c290d тексты · 31ae545 экраны · 053528b e2e и доки · be9c821 даты UTC · 607299f HANDOFF.
- Новые файлы: `services/prayer_request_service.py`, `api/routers/prayers.py`, `tests/services/test_prayer_request_service.py`, `tests/api/test_prayers.py`, `webapp/src/api/prayers.ts`, `webapp/src/screens/prayers/*` (`TodayTab`, `RequestsTab`, `RequestEditor`, `FavoritesTab`, `TopicsScreen`, `TopicPrayer`, `PrayerCard`, `CounterNote`, `lib.ts`, `prayers.css`), `webapp/src/screens/Prayers.test.tsx`, `webapp/e2e/prayers.spec.ts`.
- Изменено вне молитв: `api/app.py` и роутеры `me`/`topics`/`bookmarks` (throttle только на запись), `database.py` (`hide_parameters=True`), `services/i18n.py` (экспорт `pray.counter.*`), `services/counter_display.py` (`prayer_counter_kind`), `services/scheduler.py` (`purge_deleted` в `_maintenance`), `webapp/e2e/fixtures.ts` (`net::ERR_ABORTED` не проблема), `webapp/src/app/router.tsx` (`/prayers/*`), `scripts/e2e_server.py` (`PrayerService.load()`), списки ruff/mypy/покрытия в `pyproject.toml`, `.github/workflows/ci.yml`, `CLAUDE.md`.
- Последний полный прогон (2026-12-19, до правки дат): pytest 360, покрытие 96,44 %; ruff, mypy, eslint, tsc зелёные; vitest 128 (+2 после правки дат); `pnpm build`; Playwright 11 passed (3 прогона подряд).

### Уроки этапа 4 (грабли, которые съели время)

- **e2e вне основной папки:** `E2E_PYTHON=/home/vlady/code/github.com/VladyslavKhodziuk/bible_bot/venv/bin/python pnpm e2e` (в worktree нет `venv`, по умолчанию ищется `../venv/bin/python`). pnpm — `export PATH=$HOME/.local/bin:$PATH`.
- **vitest и `useT`:** словарь грузится после `/api/me`; до этого `t()` возвращает `''`. В тестах сначала дождаться переведённой надписи (`await screen.findByRole('button', { name: '…' })`), потом искать по имени.
- **e2e и нативные кнопки Telegram:** внутри мока MainButton — это `TelegramGameProxy.receiveEvent('main_button_pressed', '')`; подтверждение `popup` — `receiveEvent('popup_closed', { button_id: 'ok' })` (`window.confirm` в Telegram-моке не вызывается). Обычной кнопки-дубля при этом нет.
- **Управляемый чекбокс** в Playwright — `.click()`, не `.check()` (состояние меняется только после ответа сервера).
- **Даты из API** — UTC без зоны; на фронте читать через `fromUtc` (`webapp/src/screens/prayers/lib.ts`), иначе сдвиг на день около полуночи. При желании вынести в общий `lib` на этапе 5 (закладки тоже показывают `created_at`).
- **Приватность:** aiosqlite на уровне DEBUG пишет параметры SQL; в проде логирование не ниже INFO.
- Prettier в проекте не обязателен (старый код ему не соответствует); обязательны eslint и tsc.
- Модель переключать через `set_session_model` (`session_id: "self"`); в auto mode первый вызов может вернуться с просьбой повторить с полем `session` — повторить ровно с ним.

## Этап 5 «Профиль» (готов 2026-12-19; план `docs/superpowers/plans/2026-12-19-mini-app-stage-5-profile.md`, согласован владельцем)

**Модель:** план — Sonnet; разработка — Sonnet; **на Opus переключаться** для задач с часовым поясом, языком и уведомлениями (влияют на время рассылок всем), для Stars-платежей (`Donation`, `PreCheckoutQuery`) и для финального ревью. Скиллы: `ponytail:ponytail`, TDD; бэкенд — `python-best-practices`, `code:api-design`, `ai:telegram-bots` (Stars, `createInvoiceLink`), `devops:security-basics`; фронтенд — `telegram-mini-app-skill` (`openInvoice`, MainButton, BackButton, haptics), `web:react-next`.

**Что должно получиться** (дорожная карта `docs/superpowers/plans/2026-12-18-mini-app-migration.md`, раздел «Этап 5»; дизайн `docs/superpowers/specs/2026-12-18-mini-app-migration-design.md`, таблица функций):
- Шапка: аватар из `initData.user.photo_url` (нет — буква имени), имя.
- Статистика: «главы прочитано» (подпись «с момента запуска»), «дней со Словом», «дней в молитве», активные планы (до 3).
- Закладки (избранные стихи) — экран уже есть в Библии (`webapp/src/screens/bible/BookmarksScreen.tsx`): ссылка, не копия.
- Настройки: язык UI (4), перевод (7), часовой пояс — **никогда не перезаписывать молча**; если зона браузера (`Intl.DateTimeFormat().resolvedOptions().timeZone`) отличается от сохранённой, один раз предложить «Обновить пояс на X?».
- Уведомления: стих дня (вкл/время), молитва дня (вкл/время), каждый активный план (уже есть на экране прогресса плана — ссылка).
- Помощь: FAQ (`faq.q.*` / `faq.a.*` в локалях, уже экспортируются в `/api/i18n`), отзыв / баг / идея, вопрос автору.
- Донаты: Stars через `createInvoiceLink` + `openInvoice`; внешние ссылки по тем же правилам, что `keyboards/donate.py` (Monobank — uk/ru, Bizum — испанский пояс `SPAIN_ZONES`, Revolut/PayPal/Crypto — всем; кнопка только при непустой переменной окружения).
- История планов и «Пройти снова» — **перенесено сюда с этапа 3** (решение владельца).

**Что уже есть в коде (читать перед планом, через `graphify`):**
- `api/routers/me.py`: `GET /api/me` (`MeOut`: `tg_id, first_name, lang, translation, timezone, reading_days, prayer_days, chapters_read`), `PATCH /api/me/settings` (`SettingsIn` — **только `translation`**), `POST /api/me/counter/explained`. Throttle — только на записи.
- `services/user_service.py`: `set_language`, `set_translation`, `set_notifications(tg_id, enabled, time?)`, `set_prayer_notifications`, `set_timezone` — все делают `UserService.forget`.
- `services/timezones.py`: `is_valid`, `local_today`, `local_hhmm`, `label`, `offset_label`, `SPAIN_ZONES`, `resolve_user_timezone`.
- `models.User`: `notifications_enabled`/`notification_time` (стих дня, по умолчанию 09:00), `prayer_notifications_enabled`/`prayer_notification_time` (по умолчанию вкл, 10:00), `timezone`, `lang`, `translation`.
- Бот: `handlers/settings.py`, `handlers/notifications.py` (хаб), `handlers/prayer_notifications.py`, `handlers/donate.py` (Stars: `_send_invoice`, `pre_checkout_query` всегда `ok=True`, `successful_payment` → `DonateService.add` + уведомление админам), `handlers/feedback.py` + `services/feedback_service.py` (4 вида: idea/bug/review/question; группы `FEEDBACK_*_CHAT_ID`, иначе `ADMIN_IDS`; `FeedbackRelay` — ответ админа реплаем доходит пользователю), `handlers/cabinet.py`, `config.py` (`DONATE_*`, `DONATE_STAR_PRESETS`, `DONATE_STARS_MIN/MAX`).
- Фронт: `webapp/src/screens/Profile.tsx` — заглушка; `TranslationPicker.tsx` в `screens/bible/` (переиспользовать); `useMainButton`/`confirmAction` в `screens/plans/lib.ts`; `useBackButton` в `screens/bible/lib/`.

**Риски (проверить в плане):**
- Смена языка должна мгновенно менять интерфейс: `useT` берёт язык из `me` → после `PATCH` инвалидировать `me` и `i18n`.
- Смена пояса/времени меняет минуту рассылки: тест, что планировщик берёт новое значение; время валидировать `^([01]\d|2[0-3]):[0-5]\d$`.
- Stars из Mini App: invoice-ссылку создаёт бот (`bot.create_invoice_link`, `currency="XTR"`) — API нужен доступ к `Bot` (как у `AlertService`), сумма только из `DONATE_STARS_MIN..MAX`; запись `Donation` по-прежнему только в `successful_payment` бота, не из API.
- Отзыв из Mini App: те же группы и `FeedbackRelay`, чтобы ответ админа доходил; текст — личные данные (не логировать); throttle.
- Пользователи, созданные через API до `/start` (известно с этапа 0) — онбординг на этапе 8, здесь не трогать.

**Решения владельца (2026-12-19; вопросы закрыты):**
1. Пояс — выбор из списка **и** одноразовое предложение «Обновить пояс на X?», если зона браузера отличается; молча никогда не меняем. Одноразовость — флаг в `localStorage` на каждую зону браузера (принял/отклонил — больше не спрашиваем про эту зону).
2. Донаты — **Stars + внешние ссылки сразу**; оплату в настоящем Telegram проверяет владелец руками.
3. История планов — список (завершённые/отложенные) + «Пройти снова» **+ статистика плана** (дней из N, процент, даты).
4. Отзыв/баг/идея/вопрос автору — **только текст**, как в боте.
5. Язык — как в боте: смена языка меняет и перевод Библии (подсказка об этом в интерфейсе).
6. Время уведомлений — любое HH:MM (нативный `<input type="time">`), не слоты 06–22 как в боте.

### Контракт API профиля (готово, задачи 1–4)

| Метод и путь | Тело → ответ | Заметки |
|---|---|---|
| `GET /api/me` | → `MeOut` (+ `notifications_enabled`, `notification_time`, `prayer_notifications_enabled`, `prayer_notification_time`) | без throttle |
| `PATCH /api/me/settings` | `{translation?, lang?, timezone?}` (≥1) → `MeOut` | `lang` сначала, потом `translation`; зона через `timezones.is_valid`; 422 иначе; throttle |
| `PATCH /api/me/notifications` | `{verse?: {enabled?, time?}, prayer?: {…}}` → `MeOut` | время `^([01]\d\|2[0-3]):[0-5]\d$`; пустые объекты → 422; throttle |
| `GET /api/me/timezones` | → `{current, items:[{name, label}]}` | `SUPPORTED_TIMEZONES`, плюс текущая зона, если её нет в списке; подпись на языке пользователя |
| `GET /api/donate/options` | → `{presets:[{stars,usd}], min_stars, max_stars, methods:[{kind, url?, phone?}]}` | Monobank — lang uk/ru; Bizum — пояс из `SPAIN_ZONES` (только `phone`, для копирования); Revolut/PayPal/Crypto — всем; пустая переменная → способа нет |
| `POST /api/donate/stars-invoice` | `{amount 1..2500}` → `{url}` | `bot.create_invoice_link(currency="XTR", provider_token="")`, payload `donate_{tg_id}_{amount}`; нет бота → 503, ошибка Telegram → 502 без деталей; `Donation` из API **не** пишем |
| `POST /api/feedback` | `{kind: idea\|bug\|review\|question, text 5..2000 после strip}` → 204 | `FeedbackService.add` + `notify_admins` (группа или ЛС админов + `FeedbackRelay`); нет бота → 503; throttle; текст не логируется |
| `GET /api/plans/history` | → `{items:[{id, plan_id, name, emoji, status completed\|abandoned, completed_count, total_days, percent, started_at, completed_at}]}` | только свои, без активных, свежие сверху; даты UTC без зоны → на фронте `fromUtc` |
| `POST /api/plans/progress/{id}/resume` | → `ProgressOut` | возобновить отложенный; чужой → 404; не отложен / лимит 3 / такой план уже идёт → 409. «Пройти снова» для завершённого — существующий `POST /api/plans/{plan_id}/start` |
| активные планы | существующий `GET /api/plans` (`active[]`) | уведомления плана — на экране прогресса плана, из Профиля только ссылка |

Фронт читает всё через `webapp/src/api/schema.d.ts` (перегенерирован). FAQ: `faq.q.*` / `faq.a.*` уже в `/api/i18n`; проверить, что в экспорт попадают и `donate.*`, `feedback.*` (см. `services/i18n.py`) — иначе добавить.

### Что осталось по этапу 5 (по плану, задачи 5–8)

- **5. Переводы:** `app.profile.*` в `locales/{ru,en,es,uk}.yaml` (шапка, статистика, настройки, предложение пояса, уведомления, помощь/формы, донаты, история планов, подсказка про смену перевода) + список ключей в `tests/api/test_i18n.py`. Порядок и плейсхолдеры одинаковы во всех 4 локалях. Коммит `feat(i18n): тексты профиля`.
- **6. Экраны** `webapp/src/screens/Profile.tsx` + `webapp/src/screens/profile/*` (`Header`, `Stats`, `Settings`, `TimezoneOffer`, `Notifications`, `Help`, `FeedbackForm`, `Donate`, `PlanHistory`, `profile.css`), `webapp/src/api/profile.ts`, маршрут `/profile/*` в `webapp/src/app/router.tsx`; вынести `fromUtc` из `prayers/lib.ts` в общий `lib`. Шапка: `initData.user.photo_url` или буква имени. Статистика: главы, дни со Словом, дни в молитве, активные планы (≤3). Закладки — ссылка на `BookmarksScreen`. Смена языка → инвалидировать `me` и `i18n` (интерфейс меняется сразу). Донаты: пресеты + своя сумма → `openInvoice(url)` → по статусу `paid` тост; внешние ссылки через `openLink`; Bizum — «Скопировать». Формы: MainButton «Отправить», BackButton, haptics. vitest: смена языка обновляет текст; предложение пояса — один раз; ошибки сети; пустые состояния.
- **7. e2e и закрытие:** `webapp/e2e/profile.spec.ts` (светлая и тёмная); `scripts/e2e_server.py` — передать заглушку `bot` с `create_invoice_link` и `send_message` в `create_app(bot=…)`; **один** полный прогон (pytest + покрытие ≥ 90 %, ruff, mypy, eslint, tsc, vitest, `pnpm build`, `pnpm e2e` с `E2E_PYTHON`); `export_openapi` + `pnpm gen:api`; добавить новые модули в списки ruff/mypy/покрытия (`pyproject.toml`, `.github/workflows/ci.yml`), если нужно; обновить `HANDOFF.md`.
- **8. Финальное ревью (Opus):** пояс/время не перезаписываются молча и рассылка не пропускается/не дублируется после смены; смена языка не ломает перевод; сумма Stars только из границ, `PreCheckoutQuery` по-прежнему `ok=True`, `Donation` пишет только бот; чужие данные недоступны (история планов, relay); текст отзывов не в логах/алертах/422/аналитике; throttle на записях; пользователь без `/start` (создан через API) не ломает эндпоинты. **Ревью задач 1–2 (язык/пояс/уведомления и Stars) на Opus ещё не проводилось** — эту часть смотреть особенно тщательно.

### Что изменено вне профиля в задачах 1–4

`api/app.py` (`bot` в `create_app`, роутеры `donate`, `feedback`), `api/bot.py` (новый, `require_bot`), `main.py` (передаёт `bot=bot`), `services/feedback_service.py` (`notify_admins`, `MIN_TEXT_LENGTH`, лог без текста), `handlers/feedback.py` (зовёт сервис), `api/schemas.py`, `api/routers/{me,donate,feedback,plans}.py`, `tests/api/test_{me,me_settings,donate,feedback,plans}.py`, `tests/services/test_scheduler_settings.py`, `webapp/openapi.json`, `webapp/src/api/schema.d.ts`.

### Грабли этапа 5 (на момент остановки)

- `nt_30` — это **260 дней**, а не 30 (план «Новый Завет за 30 дней/260 чтений»): в тестах брать `duration_days` из `PlanService.get_plan`.
- aiosqlite на уровне DEBUG пишет параметры SQL (в т.ч. текст отзыва); тесты приватности ставят `caplog.at_level(logging.INFO)`, в проде логи не ниже INFO.
- Аналитика: категория берётся по **первому сегменту пути** (`api:me`, `api:donate`, `api:feedback`, `api:plans`).
- `app`-фикстура тестов API общая с `client`: `app.state.bot = MagicMock(...)` задаётся в тесте после создания клиента (см. `tests/api/test_donate.py`).
- `SettingsIn` теперь все поля необязательные + `model_validator` «≥1 поле»; старый тест «пустое тело → 422» остаётся валидным.
- Перед каждым шагом — `get_usage`; на момент остановки 5-часовое окно было 89 % (сброс ≈ 15:30 UTC 2026-12-19).

**Где остановились (2026-12-19, остановка по лимиту Claude Code 89 %):** сделаны задачи 1–4 плана (бэкенд целиком), коммиты 3371319 (язык/пояс/уведомления: `PATCH /me/settings` с `lang`/`timezone`, `PATCH /me/notifications`, `GET /me/timezones`, поля уведомлений в `MeOut`, тест планировщика), 3ee7c97 (`GET /donate/options`, `POST /donate/stars-invoice`; `create_app(bot=…)` кладёт бота в `app.state.bot`, `api/bot.py::require_bot` → 503 без бота), 91acfdd (`POST /feedback`; `notify_admins` и `MIN_TEXT_LENGTH` вынесены в `services/feedback_service.py`; убран текст отзыва из лога), fac824c (`GET /plans/history`, `POST /plans/progress/{id}/resume`). Тесты затронутого проходят (`tests/api` — 262 passed, ruff и mypy зелёные, `openapi.json` и `schema.d.ts` перегенерированы). Полный прогон не делали; ничего не запушено.

Отклонения от плана: минимальная длина отзыва 5 символов (как в боте), а не 10; категории аналитики — `api:donate`, `api:feedback` (по первому сегменту пути), а не общая `api:profile`; ревью Opus для задач 1–2 не проводилось (сессия шла на Sonnet) — сделать в задаче 8 (особенно: `set_language` перезаписывает перевод; пояс/время и планировщик; `app.state.bot`; Stars-сумма; `Donation` пишет только бот).

**Следующий шаг:** задача 5 (тексты `app.profile.*` в 4 локалях + ключи в `tests/api/test_i18n.py`; ключи `donate.*`, `faq.*`, `feedback.*` проверить в экспорте `/api/i18n` — `services/i18n.py`), затем задача 6 (экраны `webapp/src/screens/profile/*`), 7 (e2e, `scripts/e2e_server.py` с заглушкой `bot`, полный прогон, обновить CLAUDE.md п. 9), 8 (ревью Opus). Перед каждым ходом — `get_usage`.

### Промпт для нового чата (продолжение этапа 5)

> Прочитай CLAUDE.md и HANDOFF.md в /home/vlady/code/github.com/VladyslavKhodziuk/bible_bot_stage1 (рабочая копия = git worktree, ветка feature/mini-app-stage-1-bible; venv только в ../bible_bot/venv; pnpm в ~/.local/bin → `export PATH=$HOME/.local/bin:$PATH`; Python для тестов: /home/vlady/code/github.com/VladyslavKhodziuk/bible_bot/venv/bin/python; e2e — с E2E_PYTHON=/home/vlady/code/github.com/VladyslavKhodziuk/bible_bot/venv/bin/python). Затем прочитай план docs/superpowers/plans/2026-12-19-mini-app-stage-5-profile.md и в HANDOFF.md разделы «Этап 5 «Профиль»» (решения владельца, «Контракт API профиля», «Что осталось», «Грабли этапа 5»), «Итог этапа 4» и «Уроки этапа 4».
>
> **Перескажи по-русски, где остановились:** этапы 0–4 готовы; этап 5 «Профиль» — бэкенд (задачи 1–4 из 8) готов и закоммичен локально (3371319 язык/пояс/уведомления, 3ee7c97 донаты Stars, 91acfdd отзывы, fac824c история планов); ветка опережает origin (см. git status -sb) и НЕ запушена; открыт PR [#21](https://github.com/VladyslavKhodziuk/bible_bot/pull/21) в main — его не мёрджить; новые коммиты попадут в PR #21 после пуша (пуш — только по моему прямому «да»). План этапа 5 согласован, открытые вопросы закрыты — заново не задавай.
>
> **Твоя задача — продолжить этап 5 с задачи 5:** (5) тексты `app.profile.*` в 4 локалях + ключи в `tests/api/test_i18n.py` (и проверь, что `donate.*`, `faq.*`, `feedback.*` попадают в экспорт `/api/i18n`); (6) экраны `webapp/src/screens/profile/*` + `webapp/src/api/profile.ts` + маршрут `/profile/*`, общий `fromUtc`; (7) e2e `webapp/e2e/profile.spec.ts`, заглушка `bot` в `scripts/e2e_server.py`, ОДИН полный прогон в конце, `export_openapi` + `pnpm gen:api` если схемы менялись, обновить HANDOFF.md/CLAUDE.md; (8) финальное ревью на Opus всей ветки этапа, особенно задач 1–2 (смена языка перезаписывает перевод; пояс/время и планировщик; `app.state.bot`; границы суммы Stars; `Donation` пишет только бот; приватность текста отзывов), — ревью этих двух задач ещё не проводилось.
>
> **Правила.** Отвечай по-русски. Планы пишет и разработку (экраны, API, тесты) ведёт Sonnet; на Opus переключайся для задачи 8 и для любых правок, трогающих часовой пояс/язык/время рассылок или Stars-платежи; модель переключай сам через set_session_model (в auto mode первый вызов может вернуться с просьбой повторить с полем `session` — повторить ровно с ним). Скиллы по таблице из CLAUDE.md: ponytail:ponytail, TDD; бэкенд — python-best-practices, code:api-design, devops:security-basics (Stars — ai:telegram-bots); фронтенд — telegram-mini-app-skill (openInvoice, MainButton, BackButton, haptics), web:react-next. Никогда не запускай main.py с поддельным токеном и не трогай настоящий bot.db. Пуш — только по моему прямому «да»; мёрдж PR #21 не делать вообще, пока я не скажу. Коммиты по-русски: тип(область): суть, в конце — строка Co-Authored-By из системной подсказки. Тесты — только изменённого кода, полный прогон один раз в конце этапа. Prettier не обязателен; обязательны eslint, tsc, ruff (только новые пути), mypy (только список из pyproject).
>
> **Лимит Claude Code.** В начале каждого хода и перед крупным шагом проверяй get_usage и называй процент. При ≥ 90 % сразу останови работу, допиши «Где остановились» в HANDOFF.md, закоммить и предупреди меня через PushNotification (правило «Лимит Claude Code — 90%» в CLAUDE.md). На момент остановки прошлой сессии 5-часовое окно было 89 % (сброс ≈ 15:30 UTC 2026-12-19) — до начала работы убедись, что оно сброшено или < 90 %.
>
> **Подсказки по коду** (не перечитывай всё): API профиля — `api/routers/{me,donate,feedback,plans}.py`, схемы `api/schemas.py`, бот для Telegram — `api/bot.py::require_bot` (`app.state.bot`); образец экранов и тестов — `webapp/src/screens/prayers/*`, `webapp/src/screens/Prayers.test.tsx`, `webapp/e2e/prayers.spec.ts`; `TranslationPicker` в `screens/bible/`; `useMainButton`/`confirmAction` в `screens/plans/lib.ts`; `useBackButton` в `screens/bible/lib/`. В vitest сначала дождись переведённой надписи (`findByRole`), в e2e нативные кнопки Telegram — через `TelegramGameProxy.receiveEvent` (см. «Уроки этапа 4»). Карта кода — `graphify` (CLAUDE.local.md).
>
> **Первый шаг:** проверь лимит, скажи процент, перескажи состояние, затем начни задачу 5. Закончив каждую задачу, коммить и кратко отчитывайся; в конце этапа — итог, что не проверено (телефон в настоящем Telegram, реальная оплата Stars, CI на GitHub), и вопрос про пуш.

### Итог этапа 5 (2026-12-19)

- Коммиты задач 5–8: `feat(i18n): тексты профиля` (60 ключей `app.profile.*` в 4 локалях, тест ключей и плейсхолдеров), `feat(webapp): профиль — …` (экраны `webapp/src/screens/profile/*`, `webapp/src/api/profile.ts`, маршрут `/profile/*`, `fromUtc` вынесен в `webapp/src/lib/time.ts`), `test(e2e): профиль, заглушка бота в e2e-сервере` (`webapp/e2e/profile.spec.ts`; `scripts/e2e_server.py` передаёт `_StubBot` в `create_app(bot=…)`), `fix(webapp): …` (по ревью).
- Экспорт `/api/i18n` не расширяли: `donate.*`/`feedback.*` в нём нет, у профиля свои короткие тексты `app.profile.*`; FAQ берётся из `faq.q.*`/`faq.a.*` (HTML-теги срезаются на клиенте).
- Полный прогон: pytest 398 passed, покрытие 96,97 %; ruff, mypy, eslint, tsc зелёные; vitest 135; `pnpm build`; Playwright 13 passed, 1 skipped (как раньше). Схемы API не менялись — `openapi.json` совпадает с экспортом.
- Ревью Opus (задача 8): `set_language` перезаписывает перевод (как в боте; если в одном PATCH пришли и `lang`, и `translation` — побеждает `translation`); пояс проверяется `timezones.is_valid`, время — `^([01]\d|2[0-3]):[0-5]\d$`; планировщик берёт новые пояс/время на следующем тике (тест есть); пояс в Mini App молча не меняется — только кнопкой в предложении, флаг `profile.tzAsked.<зона>` в `localStorage`. Stars: сумма ограничена `DONATE_STARS_MIN..MAX` в схеме; `Donation` пишет только `successful_payment` бота, по `from_user.id` и `total_amount` (не по payload); `PreCheckoutQuery` всегда `ok=True`. Отзывы: 422 без эха тела (общий обработчик), текст не логируется (в логе только класс/описание ошибки Telegram). Исправлено по ревью: ошибка 409 в истории планов различает лимит и «план уже идёт»; копирование номера Bizum без необработанной ошибки.
- Известно и оставлено как в боте: нет отметки «сегодня уже отправлено» — если пользователь сдвинет время пуша на более позднее после получения, в этот день придёт второй стих/молитва; сдвиг на уже прошедшее время — в этот день пуша не будет. На десктопе `<input type="time">` шлёт PATCH на каждое промежуточное значение при вводе с клавиатуры (на телефоне — один раз из нативного выбора).
- Не проверено: телефон в настоящем Telegram (аватар `photo_url`, `openInvoice`, `openLink`, буфер обмена), реальная оплата Stars, CI на GitHub. Ничего не запушено.

### Уроки этапа 5

- **CI проверяет и форматирование:** `ruff format --check` по тому же списку путей, что `ruff check` (см. `.github/workflows/ci.yml`, строка «ruff format»). Первый пуш этапа 5 упал именно на нём (2 теста), исправлено коммитом 0a7af68. Перед каждым пушем: `ruff format <пути из CI>` и `ruff format --check`. Команда добавлена в `CLAUDE.md` → Commands.
- **Пуш и PR:** ветка `feature/mini-app-stage-1-bible` запушена 2026-12-19 по «да» владельца, PR #21 переименован в «Mini App: этапы 1–5 — …». При следующих этапах обновлять заголовок PR (`gh pr edit 21 --title …`). Описание PR про этап 5 не дописано.
- **Auto-fix включён** для PR #21 в сессии этапа 5: приложение будит ту сессию при падении CI, конфликтах и комментариях ревью. Новая сессия этого не наследует — при необходимости включить заново (`mcp__ccd_pr__set_monitor`, нужно одобрение владельца).
- **i18n в профиле:** экспорт `/api/i18n` содержит только `app`, `faq`, `counter`, `pray.counter`, `translation_names`. Для новых экранов писать короткие тексты `app.<экран>.*`, а не тянуть ботовские ветки с HTML; ботовские тексты с `<b>` на клиенте чистить `replace(/<[^>]+>/g, '')`.
- **vitest:** подпись внутри `<label>` (например, `<small>` с подсказкой) попадает в доступное имя поля → `getByLabelText` не находит; давать полю явный `aria-label`.
- **e2e-сервер:** `_StubBot` в `scripts/e2e_server.py` отвечает на `create_invoice_link` и `send_message`; новые эндпоинты, которым нужен бот, добавлять туда же. Для ИИ на этапе 6 нужна такая же заглушка Gemini (никаких запросов к Google в e2e и тестах).
- **Модели:** переключение через `set_session_model` срабатывает со следующего запроса; в auto mode первый вызов просит повторить с полем `session` — повторить ровно с ним.

## Этап 6 «ИИ Пастырь» (бывш. «Духовный собеседник»; готов 2026-12-19, план `docs/superpowers/plans/2026-12-19-mini-app-stage-6-ai.md`)

**Модель:** план и серверная часть — **Opus** (приватность, лимит, стоимость запросов к Gemini, ключ); экран и тесты экрана — Sonnet; финальное ревью — Opus. Скиллы: `ponytail:ponytail`, TDD (`superpowers:test-driven-development`), `superpowers:writing-plans` для плана; бэкенд — `python-best-practices`, `code:api-design`, `devops:security-basics`, `code:python`; тексты — `design:ux-copy`; фронтенд — `telegram-mini-app-skill` (MainButton, BackButton, haptics), `web:react-next`.

**Дорожная карта** (`docs/superpowers/plans/2026-12-18-mini-app-migration.md`, «Этап 6»): экран согласия (один раз), чат с историей сегодняшних 3 пар, счётчик оставшихся запросов, кризисный ответ выделяется и показывает контакты помощи (как в боте). API: `GET /api/ai/status`, `POST /api/ai/consent`, `POST /api/ai/ask` (лимит + отдельный строгий троттлинг). Готово, когда: тесты с подменённым клиентом Gemini — лимит 3, согласие, кризисный маркер, сетевая ошибка → локализованный ответ. Дизайн: `docs/superpowers/specs/2026-12-18-mini-app-migration-design.md` (таблица функций: «ИИ-пастор → Духовный собеседник: чат-экран, `/api/ai/*`»; Главная — «вход в ИИ-собеседника»).

**Что уже есть в боте (прочитано 2026-12-19):**
- `services/ai_pastor_service.py`: `MODEL_NAME = "gemini-2.5-flash"`, `DAILY_LIMIT = 3`, `SESSION_MEMORY_SIZE` (последние пары за сегодня как история `Content`), `SYSTEM_PROMPT` (строки ~31–170; модель дописывает `[CRISIS]`/`[NORMAL]`; там же телефоны помощи: ru 8-800-2000-122, uk 7333, es 717 003 717, en befrienders.org), `get_client()` (ленивый `genai.Client`, глобальный `_client`), `_get_fallback_message(lang)` (жёстко в коде, с HTML `<b>`, не в локалях), класс `AIPastorService`: `has_consented`, `give_consent`, `requests_today`, `can_make_request → (bool, remaining)`, `cleanup_old_requests` (scheduler, `AI_REQUEST_RETENTION_DAYS`), `get_session_history`, `send_request(user_id, text, lang) → (text, is_crisis)`: синхронный `generate_content` через `asyncio.to_thread`, до 3 попыток с паузами 1/2/4 с на 429/5xx/сеть, 4xx → fallback + алерт `gemini_permanent`, `MAX_TOKENS` → fallback + алерт `gemini_truncated`, пустой ответ → fallback; строка `AIRequest` пишется **только при успехе** (fallback лимит не тратит).
- `handlers/ai_pastor.py`: `MIN_QUESTION_LENGTH = 5`, `MAX_QUESTION_LENGTH = 1000`; поток `ai_pastor` → согласие `ai_pastor:consent` → FSM `waiting_for_question` → проверка лимита → «думаю…» → ответ; кризисный ответ получает префикс `ai_pastor.crisis_header`.
- Модели `AIRequest` (`user_id`, `request_text` ≤2000, `response_text` ≤2000, `lang`, `is_crisis`, `created_at` naive UTC) и `AIConsent` (`user_id` unique) в `models.py`. Тексты — `ai_pastor.*` в локалях (`consent_text`, `prompt`, `thinking`, `too_short`, `too_long`, `limit_reached`, `remaining`, `last_used`, `crisis_header`, `error` …; с HTML).
- Тестов на ИИ нет вообще (`tests/` не упоминает `ai_pastor`); модуль не в списках ruff/mypy/покрытия.
- Фронт: ничего (`webapp/src` не упоминает ИИ); на Главной входа нет.

**Найдено при подготовке — проверить и решить в плане (до кода):**
1. **Граница дня лимита не совпадает с хранением:** `requests_today` и `get_session_history` берут `date.today()` (полночь по часам сервера), а `created_at` — naive UTC. На Railway сервер в UTC — тогда совпадает, но «день» для пользователя в Киеве сдвинут на 2–3 часа. Решить: день по поясу пользователя (`timezones.local_today` + перевод границы в UTC) или оставить UTC. Вопрос владельцу.
2. **Гонка лимита (деньги):** проверка лимита и запись `AIRequest` разнесены на время запроса к Gemini (секунды). Два параллельных `POST /api/ai/ask` (двойной тап, две вкладки) проходят оба → больше 3 запросов в день. В API нужна атомарная «бронь» (как лимит 200 в `PrayerRequestService` — одна условная вставка) или блокировка на пользователя в процессе; решить, что делать с бронью при fallback (вернуть попытку — как в боте).
3. **Приватность:** тексты запросов/ответов — особо чувствительные (кризисные). Не логировать, не класть в алерты/422/аналитику; проверить, что `APIError`/исключения Gemini в `logger.warning(f"...{e}")` и `AlertService.alert_error(detail=f"...{e}")` не содержат текста запроса; `hide_parameters=True` уже стоит в `database.py`. 422 и так без эха (общий обработчик).
4. **Долгий запрос:** до 3 попыток с паузами → ответ API может идти 20–40 с. Фронту — состояние «думаю…», блок кнопки, без повторной отправки; таймауты uvicorn/Telegram WebView проверить.
5. **Строгий троттлинг** для `ask` отдельно от общего ведра (`api/middleware.py`), плюс общий throttle на запись.
6. **Fallback и тексты в HTML** — для Mini App нужны свои `app.ai.*` без HTML (или очистка тегов); fallback-сообщения сейчас в коде, не в локалях — решить, переносить ли (бот ими тоже пользуется).
7. **Пользователь без `/start`** (создан через API) — согласие и лимит не должны ломаться (`AIConsent` по `user_id`).
8. **Ключ Gemini** только на сервере; в тестах и e2e — подмена клиента (`get_client` / `AIPastorService.send_request`), ни одного настоящего запроса.

**Вопросы владельцу (задать в начале этапа 6, одним списком):** граница «дня» лимита (пояс пользователя или UTC); тратит ли попытку ответ-заглушка при сбое (в боте — нет); показывать ли в чате историю за сегодня после перезахода (дорожная карта — да, 3 пары); вход с Главной (карточка) и/или отдельная вкладка; контакты помощи — те же 4, что в боте, или уточнить (es/en); длина вопроса 5…1000 как в боте; оставить ли бот-экран ИИ работать параллельно до этапа 8 (по умолчанию — да).

**Решения владельца (2026-12-19, вопросы закрыты):** модель — **Gemini, бесплатный уровень, как в боте**, лимит **3/день** (сравнивали DeepSeek/Qwen/Mistral/платный Gemini: владелец не хочет платить; бесплатно и надёжно — только Gemini free tier; на нём Google может использовать тексты — строка об этом в согласии); название — **«ИИ Пастырь»**, чат в стиле ChatGPT; **отдельная (6-я) вкладка**; день лимита — **по поясу пользователя** (и в боте); заглушка при сбое попытку **не тратит**; остальное как в боте (история за сегодня, те же 4 контакта, 5…1000 символов, бот-ИИ работает до этапа 8). Находка: по журналу Google с 2026-12-01 `gemini-2.5-flash` автоматически уходит на `gemini-3.5-flash-lite` — `MODEL_NAME` не меняем, владелец смотрит в AI Studio.

**Где остановились (2026-12-19):** этап 6 готов и запушен (по «да» владельца; 0a7af68..441e1b1), заголовок PR #21 — «этапы 1–6». Карточка новой сессии «Этап 7 Mini App: аудит и полировка» предложена владельцу. Дальше: CI PR #21, ручная проверка этапов 5–6 владельцем, этап 7 по промпту ниже.

### Итог этапа 6 (2026-12-19)

- Коммиты: e095632 план · 0f0d662 сервис (день по поясу, бронь, `AIPastorService.ask`, бот переведён на него) · 6f5e827 API `/api/ai/status|consent|ask` · b5f4ccb тексты `app.ai.*` + строка про Google в согласии бота · ea3e664 экран (6-я вкладка `/pastor`) · 362ae25 e2e + заглушка Gemini + CLAUDE.md · 7b63890 исправление по ревью.
- Контракт: `GET /api/ai/status` → `{consented, limit, remaining, history[{question, answer, is_crisis, created_at}]}`; `POST /api/ai/consent` → 204; `POST /api/ai/ask {text 5..1000}` → `{answer|null, is_crisis, remaining}`; без согласия 403, лимит 409, второй вопрос «в полёте» 429, сбой Gemini — 200 с `answer: null` (попытка не потрачена).
- Полный прогон: pytest 445 passed, покрытие 97,26 %; ruff, `ruff format --check` (пути из CI), mypy зелёные; eslint, tsc; vitest 145; `pnpm build`; Playwright 15 passed, 1 skipped (как раньше); `openapi.json` совпадает с экспортом.
- Ревью Opus: тексты вопросов/ответов и сообщения ошибок Gemini не попадают в логи, алерты, 422 и аналитику (тесты с `caplog`); лимит без гонки (условная вставка + `_in_flight`); проверка согласия и лимита — до вызова модели; ключ только на сервере, в тестах клиент по умолчанию — заглушка с ошибкой (`tests/conftest.py`), в e2e — `_StubGemini`; контакты помощи по 4 языкам (тест); пользователь без `/start` создаётся `current_user` и работает. Исправлено: бронь не снималась при неожиданной ошибке/отмене (7b63890).
- Не проверено: телефон в настоящем Telegram (шесть вкладок, клавиатура поверх поля ввода, haptics), настоящий ответ Gemini (в т.ч. что `gemini-2.5-flash` на бесплатном уровне теперь отвечает моделью `gemini-3.5-flash-lite`, и дневной потолок бесплатного уровня в AI Studio), CI на GitHub, бот-ИИ руками после переноса на `ask`.
- Отложено: брони, оставшиеся после падения процесса, тратят попытку до очистки сроком хранения (`shortcut` в `_reserve`); ответ модели с `<`/`>` в тексте теряет фрагмент между ними (срезаем теги); в боте ответ модели по-прежнему уходит с `parse_mode=HTML` (как было).

- Ревью скиллами после этапа (по просьбе владельца): `ponytail:ponytail-review` нашёл — у `google-genai` нет таймаута по умолчанию, зависший вызов держал бронь и `_in_flight` (пользователь получал 429 до рестарта); исправлено 96bb34a (`_CALL_TIMEOUT = 30` с через `asyncio.wait_for`). `devops:security-basics` — замечаний нет. `verification-before-completion`: pytest 446 passed, покрытие 97,26 %; ruff/format/mypy/openapi зелёные; Playwright 15 passed, 1 skipped.

### Уроки этапа 6

- **Скиллы вызывать ДО работы по таблице CLAUDE.md** — в этапе 6 бэкенд-скиллы, `ponytail-review` и `verification-before-completion` были пропущены, владелец заметил; ревью пришлось делать задним числом.
- **vitest и словарь:** текст из истории рисуется раньше словаря — подписи через `t()` проверять `findByText`, не `getByText` (иначе тест мигает, ловилось 1 из 9 прогонов).
- **e2e:** у каждого spec свой `userOffset` (занято: 100 bible, 200 home, 300 plans, 400 prayers, 500 profile, 600 pastor); язык e2e-пользователя — `uk`.
- **Смоук-тест** перечисляет вкладки — при новой вкладке править `e2e/smoke.spec.ts` и `TabBar.test.tsx`.
- **Бронь вместо проверки:** лимит, который стоит денег/квоты, — только условной вставкой до внешнего вызова и снятием брони в `finally`.
- **Модель:** бесплатный уровень Gemini — решение владельца (платить не хочет); если понадобится больше вопросов — сначала цена и приватность (сравнение — в этой сессии: Qwen/Mistral/DeepSeek/платный Gemini).

### Промпт для нового чата (этап 7)

> Прочитай CLAUDE.md, HANDOFF.md (и ../bible_bot/CLAUDE.local.md) в /home/vlady/code/github.com/VladyslavKhodziuk/bible_bot_stage1 (git worktree, ветка feature/mini-app-stage-1-bible, PR #21 в main; Python: /home/vlady/code/github.com/VladyslavKhodziuk/bible_bot/venv/bin/python; pnpm: `export PATH=$HOME/.local/bin:$PATH`; e2e — с E2E_PYTHON=/home/vlady/code/github.com/VladyslavKhodziuk/bible_bot/venv/bin/python). Все команды — с `cd` в эту папку. В HANDOFF прочитай «Принятые решения», «Какая модель на каком этапе», «Известные грабли», «Отложено на потом», итоги и уроки этапов 4–6. Затем «Этап 7» в docs/superpowers/plans/2026-12-18-mini-app-migration.md.
>
> **Перескажи по-русски, где остановились:** этапы 0–6 готовы; этап 6 «ИИ Пастырь» закоммичен локально (запушен ли — смотри `git status -sb`); PR #21 не мёрджить без моего прямого слова.
>
> **Твоя задача — этап 7 «Аудит и полировка» (Opus целиком):** аудиты по зонам (безопасность — `devops:security-basics` + `security-review`; доступность — `design:accessibility-review`; дизайн — `design:design-critique`; скорость — `web:web-performance`; архитектура — `arch:architecture-review`; `ponytail:ponytail-audit`, `simplify`), находки — списком мне на выбор; затем исправления по задачам с тестами; визуальные регрессии Playwright в обеих темах; Lighthouse. Учти «Отложено на потом» из HANDOFF. Сначала план этапа `docs/superpowers/plans/2026-12-19-mini-app-stage-7-audit.md` и моё «да».
>
> **Правила.** Отвечай по-русски. Скиллы — по таблице CLAUDE.md. Никогда не запускай main.py с поддельным токеном, не трогай настоящий bot.db, никаких настоящих запросов к Gemini. Пуш — только по моему «да»; мёрдж PR #21 — нет. Коммиты по-русски `тип(область): суть` + Co-Authored-By. Тесты — изменённого кода по ходу, полный прогон один раз в конце; перед пушем `ruff format --check` по путям из CI.
>
> **Лимит Claude Code.** В начале каждого хода и перед крупным шагом — get_usage и процент; при ≥ 90 % — остановка, «Где остановились» в HANDOFF, коммит, PushNotification.

## Этап 7 «Аудит и полировка» (готов и запушен 2026-12-19)

План `docs/superpowers/plans/2026-12-19-mini-app-stage-7-audit.md` согласован владельцем («да, по умолчанию»: без Lighthouse — замер через CDP; своя проверка контраста/44 px без axe; визуальные регрессии только локально; сторонние скиллы не ставим).

**Где остановились (2026-12-19):** часть A сделана. Коммиты: 50492e1 и bf9f932 `e2e/a11y.spec.ts` (17 экранов × 2 темы × uk/es; контраст с учётом `opacity`, 44 px; известные находки — `KNOWN` + `test.fail`), 189199f `e2e/visual.spec.ts` + 34 эталона (`pnpm e2e:visual`, в CI пропускается через `testIgnore`), 4008b2b `e2e/perf.spec.ts` (Главная ~3,0 с — `test.fail` PERF-1), 4bf5d94 таблица `docs/audit/2026-12-19-stage-7-findings.md` (1 важно — PERF-1 нет gzip; 9 средне; 11 мелочей). Безопасность: находок с уверенностью ≥ 8 нет. Фикстура e2e получила опцию `langCode`. Следующий шаг: владелец выбирает id находок → дописать задачи B в план → TDD по каждой, снимая `KNOWN`/`test.fail`. Полный прогон ещё не делался (по правилу — в конце этапа). Ветка опережает origin; пуш — только по «да».

**Часть B (выбор владельца «важно и средне», 2026-12-19):** 6e8e9d8 PERF-1 gzip (Главная на среднем телефоне 3,0 → ~1,45 с; Пс 119 3,9 → ~2,4 с) · 0d7088e PERF-2 картинки `max-age=86400`, `index.html` — `no-cache` · 4a0aee8 A11Y-1…5 (44 px у FAQ, галочек, ссылки стиха; глобальный цвет `a`; без `opacity` в профиле; эталоны Главной и FAQ обновлены) · 2d87c1f A11Y-6 `<html lang>` из `me.lang` · d382f89 DEF-1 бот экранирует ответ Gemini. Мелочи из таблицы не делались (решение владельца). Полный прогон сделан (см. «Итог этапа 7»).

### Итог этапа 7 (2026-12-19)

- Полный прогон (один раз, в конце): pytest 449 passed, покрытие 97,27 %; ruff, `ruff format --check`, mypy (пути из CI) зелёные; `openapi.json` совпадает с экспортом; eslint, tsc; vitest 146; `pnpm build`; Playwright 121 passed + 1 skipped (локально, вместе с визуальными; в CI визуальные пропускаются).
- Цель дорожной карты: «важно» нет открытых; контраст и 44 px — все 17 экранов в обеих темах на uk/es; время до интерактива Главной на среднем телефоне ~1,45 с (< 2 с).
- Финальное ревью (`ponytail:ponytail-review`, diff 4321447..HEAD): блокирующих нет. Заметки: gzip сжимает и `.webp` (лишний CPU, выигрыша почти нет — мелочь); глобальный `a { color: accent }` перекрасил ссылки без своего цвета (контраст проверен e2e, глазами смотрел только Главную и FAQ); замена картинки с тем же именем дойдёт до пользователей за сутки (кэш PERF-2).
- Не сделано по решению владельца (мелочи): DES-1, SEC-1, ARCH-1/2, PT-1, DEF-2…6, PERF-3 — в `docs/audit/2026-12-19-stage-7-findings.md`.
- Не проверено: телефон в настоящем Telegram, экранный диктор вживую. Запушено 2026-12-19 по «да» владельца; CI на GitHub — смотреть на PR #21.

### Уроки этапа 7

- **Не прятать код возврата за `| tail`:** коммит 34cdded ушёл при красном тесте (`pytest … | tail -1 && git commit`); исправлено amend до пуша. Проверять `echo EXIT=$?` или без пайпа.
- **Проверка контраста без `opacity` врёт:** первая версия `a11y.spec.ts` пропустила серые подписи профиля (`opacity: 0.8`).
- **Розовые прямоугольники на эталонах** — маски Playwright над ежедневным контентом (стих, мудрость, молитва дня), не пустые картинки.
- Субагент на `security-review` (только чтение, Opus) стоил ~94k токенов — дорого, но нашёл, что проверить, без ложных тревог.

### После этапа 7: нижняя панель и новые цвета (2026-12-19, запушено)

- `d1ba36f` нижняя панель-«пилюля»: 12 px от краёв и над Safe Area, высота 60 px, тень, активная вкладка на своей подложке; подписи 11 px (испанское «Oraciones» на 375 px). Высота панели — одна переменная `--tabbar-space` (`theme.css`): от неё отступают низ контента, `.reader__bar`, `.pastor__composer`. Тест `webapp/e2e/tabbar.spec.ts` (uk/es: отступы, подписи не обрезаны, контент над панелью).
- `7251bca` цвета: переливающийся фон `--ambient` (сиреневый, лавандовый, жемчужно-голубой; в тёмной — лиловый, фиолетовый, сине-зелёный) на `body::before`, полупрозрачные `--color-surface*`, полупрозрачные рамки, `--glass-blur` только у панели вкладок, панели чтения и поля Пастыря. Кнопки сплошные (контраст). Владелец: «Нравится, пушить».
- Проверено: `a11y.spec.ts` 72 passed (все экраны, обе темы, uk/es), затронутые e2e (Библия, Пастырь, smoke) зелёные, все 34 эталона `visual` перезаписаны и сверены, eslint, tsc. Полный прогон после этих двух коммитов не делался (менялись только CSS и e2e; Python не трогали) — сделать в начале этапа 8 вместе с базовой проверкой.
- Документация: `webapp/DESIGN.md` (таблица токенов, правила стекла, панель, новые замеры контраста), `CLAUDE.md` раздел «Mini App look and UI checks».
- Не проверено: настоящий телефон в Telegram (размытие на слабых Android может тормозить — если да, убрать `backdrop-filter` у `.reader__bar`/`.pastor__composer` первым делом), экранный диктор.
- Уроки: `--update-snapshots` перезаписывает только упавшие эталоны — после смены цвета/раскладки нужен `--update-snapshots=all`, иначе часть эталонов остаётся со старым видом (расхождение < 1 % проходит). Не обрывать `playwright test` через `| head` — SIGPIPE убивает прогон; писать в файл и `grep`. На скриншотах всей страницы (`fullPage`) фиксированная панель видна посередине — так снимает Playwright, это не баг.

## Этап 8 «Переключение» — подготовка (прочитать целиком до плана)

**Цель (дорожная карта `docs/superpowers/plans/2026-12-18-mini-app-migration.md` → «Этап 8», дизайн `docs/superpowers/specs/2026-12-18-mini-app-migration-design.md` → «Что остаётся в чате бота»):** все пользователи переходят в Mini App; в чате бота остаются только `/start`, рассылки, платежи Stars, ответы админа и служебное. Модель — **Opus целиком** (удаление кода, рассылка всем, деплой и данные). Это последний этап MVP: в конце — мёрдж PR #21 в `main` и выкладка, **только по «да» владельца** и после его бэкапа.

**Что должно получиться (по дизайну):**
1. `/start` → короткое приветствие на языке пользователя + inline-кнопка `web_app` «Открыть Bible Way». Пользователь создаётся как раньше (`UserService.get_or_create`), старое приветствие с выбором пояса и reply-клавиатурой уходит (пояс предлагает приложение — `TimezoneOffer` в профиле).
2. Menu Button бота = Mini App для всех (`bot.set_chat_menu_button(menu_button=MenuButtonWebApp(...))` на старте, только если `WEBAPP_URL` начинается с `https://`; иначе — оставить как есть и залогировать).
3. Пуши планировщика (`services/scheduler.py`: `_send_verse_to_user` ~92, `_send_prayer_to_user` ~151, `_send_plans_to_user` ~241) — тексты те же, кнопки ведут в приложение на нужный экран (стих дня → Главная, молитва → `/prayers`, план → `/plans/<progress_id>` или экран прогресса). Сейчас там callback-кнопки бота.
4. Роутер `moved` (вместо `freetext` и старых роутеров): любой старый callback или свободный текст → «Bible Way переехал в приложение» + кнопка «Открыть». На 4 языках.
5. Разовая рассылка `ReplyKeyboardRemove` всем пользователям (persistent reply-клавиатура иначе останется у всех навсегда) — с паузами под лимиты Telegram, через `_deliver`-подобную обработку `RetryAfter`/`Forbidden`, один раз (ключ в `migrations_applied.txt` или отдельная админ-команда — решить с владельцем).
6. Удалить старые `handlers/` и `keyboards/` меню, чтения, поиска, тем, молитв, закладок, планов, ИИ, кабинета, настроек, уведомлений, `reply_menu`, `freetext`; **сервисы остаются** (ими пользуется API). Перед удалением — `graphify` (`/impact`, `graphify callers`) по каждому сервису: ни один не должен потерять вызывающих, которые ещё нужны (API, планировщик). Убрать мёртвые префиксы из `_CALLBACK_CATEGORY`, подключения в `main.py`.
7. Обновить `CLAUDE.md` (разделы Router order, Layering, Feedback/FAQ, Notifications hub, Freetext — описывают удаляемое) и `DEPLOY.md` (A6.2 шаг 3 BotFather, «Stage 8 reminder», порядок выкладки).

**Что остаётся в боте (не удалять):** `handlers/donate.py` — только `pre_checkout_query` (~208) и `successful_payment` (платёж Stars приходит боту; экраны доната — удалить); `handlers/feedback.py` — только ответ админа реплаем (`F.reply_to_message`, ~182, `FeedbackRelay`); `handlers/chatid.py`; админские алерты и отчёты; `AnalyticsMiddleware`. `/app` (`handlers/app_entry.py`) после публичного запуска не нужен — удалить или оставить админам (вопрос владельцу).

**Чего в коде ещё НЕТ (надо построить):**
- Фронтенд не читает стартовый параметр: в `webapp/src` нет `start_param`/`startapp`. Нужен разбор при запуске и переход на экран.
- Как вести пуш на экран — решить в плане (вопрос 1 ниже): inline-кнопка `web_app` с путём в URL (`WEBAPP_URL + "/plans/12"` — SPA-фолбэк `api/static.py` уже отдаёт `index.html` на любой путь, работает без @BotFather) **или** ссылка `t.me/<бот>/<app>?startapp=plan_12` (нужен `/newapp` в @BotFather и разбор `start_param` в приложении). Рекомендация исполнителя: путь в URL кнопки `web_app` — меньше кода и без зависимости от BotFather; `startapp` — только для ссылок «Поделиться».
- Права на сообщения: пользователь, открывший приложение по прямой ссылке без `/start`, создаётся через API, но бот не может ему писать — первая рассылка падает `TelegramForbiddenError`, и `_deliver` навсегда выключает ему все пуши (`services/scheduler.py` ~75; см. `DEPLOY.md` → «Stage 8 reminder»). Варианты: в приложении при включении уведомлений вызывать `WebApp.requestWriteAccess()`; не выключать пуши навсегда для пользователей, которые ни разу не нажимали `/start`; пометка в `User`. Решить в плане (вопрос 2). Схема БД → Opus.
- Онбординг в приложении для нового пользователя (язык из `language_code`, предложение пояса) — сейчас его делает бот в `/start`.

**Вопросы владельцу — задать одним списком в начале этапа 8 (до плана):**
1. Пуш → экран: путь в URL кнопки `web_app` (рекомендую) или `startapp` через @BotFather `/newapp`?
2. Пользователи без `/start` (прямая ссылка): просить разрешение писать (`requestWriteAccess`) при включении уведомлений — да/нет?
3. Рассылка `ReplyKeyboardRemove`: автоматически один раз при первом старте новой версии (по ключу) или админ-командой, которую владелец запускает сам? Сколько пользователей сейчас (для оценки времени: ~20 сообщений/с)?
4. Текст «Bible Way переехал» и приветствия `/start` — предложить черновик на 4 языках на утверждение.
5. `/app` после запуска — удалить или оставить админам?
6. Старые ключи локалей бота: удалять неиспользуемые сразу или оставить (безопаснее оставить, удалять — отдельно)?
7. Мелочи аудита этапа 7 (DES-1 тема не обновляется при смене в Telegram, SEC-1 заголовки `nosniff`/`Referrer-Policy`, DEF-2…6) — делать ли перед публичным запуском? DES-1 станет заметен, когда приложением пользуются все.
8. Картинка-превью 640×360 для @BotFather (единственная недостающая из спецификации картинок) — сделает владелец?

**Ручные шаги владельца (вписать в план отдельным блоком, агент их не делает):** бэкап `bot.db` и `verify_data.py snapshot` (DEPLOY A6.1) → домен Railway и `WEBAPP_URL` (A6.2) → @BotFather: описание, картинка, при варианте `startapp` — `/newapp` → мёрдж PR #21 → выкладка → `verify_data.py compare` (код 0) → проверка с телефона (обычный пользователь, не админ: `/start`, кнопка, меню, пуш, старая кнопка → «переехал»).

**Риски этапа 8:**
- Рассылка всем: обрывы, лимиты, `Forbidden` — не должна выключать пуши тем, кто просто временно недоступен; не должна запускаться дважды (два рестарта Railway подряд).
- Удаление роутеров: пропустить живой путь (платёж Stars, ответ админа, `chatid`) — тест на каждый остающийся путь до удаления.
- Пуш с кнопкой `web_app` работает только в личке — у нас все пуши личные, но проверить.
- Порядок роутеров в `main.py`: `moved` — последним, как сейчас `freetext`; `donate`-платежи и реплаи админа — до него.
- Нельзя: запускать `main.py` с поддельным токеном, трогать настоящий `bot.db`, делать настоящие запросы к Telegram/Gemini из тестов.

**Проверки этапа 8 («готово, когда»):** тесты — старый callback и любой текст → сообщение о переезде с кнопкой; `/start` нового и старого пользователя; пуши несут кнопку на правильный экран (и e2e: открытие по пути/параметру открывает нужный экран); рассылка `ReplyKeyboardRemove` идёт один раз и переживает `RetryAfter`; платёж Stars и ответ админа работают после удаления; `graphify` — ни один сервис не потерял нужных вызывающих; полный прогон (pytest с покрытием ≥ 90 %, ruff, `ruff format --check`, mypy, openapi, eslint, tsc, vitest, build, e2e, `pnpm e2e:visual`) один раз в конце; финальное ревью ветки на Opus (`ponytail:ponytail-review`); `DEPLOY.md` и `CLAUDE.md` описывают новое состояние.

**Скиллы этапа 8:** `ai:telegram-bots`, `arch:refactoring`, `impact` / `where` (graphify), `code:git-workflow`, `superpowers:writing-plans`, `superpowers:subagent-driven-development` (если владелец выберет), `superpowers:test-driven-development`, `ponytail:ponytail`, `ponytail:ponytail-review`, `superpowers:verification-before-completion`, `superpowers:finishing-a-development-branch` (мёрдж — только по «да»), для приложения — `telegram-mini-app-skill`, `web:react-next`.

### Где остановились (этап 8, 2026-12-19) — код готов, ждёт пуша и мёрджа

План `docs/superpowers/plans/2026-12-19-mini-app-stage-8-switch.md` согласован («да, по всем рекомендациям» + спрашивать разрешение писать и при первом запуске). Все 13 задач сделаны, коммиты 1fd6576…812014f, **запушено 2026-12-19 по «да» владельца** (CI — на PR #21).

**Бот теперь:** `/start` → приветствие `moved.start_new`/`start_back` + кнопка `web_app`; кнопка меню «Bible Way» = приложение (ставится на старте при https `WEBAPP_URL`); в меню команд только `/start`; пуши с кнопками `web_app` (стих → `/bible/read/<abbrev>/<ch>`, молитва → `/prayers`, план → `/plans/progress/<id>`); ошибка «bot can't initiate conversation» не выключает пуши; `/broadcast_moved` (админы, один раз, ключ `2026-12_moved_broadcast`); роутер `moved` последним — любой старый callback и текст в личке → «переехал» + кнопка; реплай админа больше не глотает чужие реплаи; аналитика: любой callback → категория `moved`. Приложение просит разрешение писать при первом запуске и при включении пуша (`webapp/src/app/writeAccess.ts`). DES-1 (тема следует за Telegram) и SEC-1 (`nosniff`, `Referrer-Policy`) сделаны.

**Удалено:** 18 обработчиков (`menu`, `help`, `settings`, `read`, `verse`, `topics`, `pray`, `prayer_notifications`, `prayer_favorites`, `bookmarks`, `notifications`, `cabinet`, `search`, `plan`, `ai_pastor`, `app_entry`, `freetext`, `reply_menu`), весь `keyboards/`, сервисы `menu_text`, `cabinet_text`, `settings_text`, `prayer_text`, `plan_text`, 4 старых теста; из `donate.py` — экраны (остались платежи), из `feedback.py` — FSM (остался реплай админа). `graphify`: у всех оставшихся сервисов есть вызывающие.

**Осталось (отложено):** старые ключи локалей бота (удалять отдельной задачей), DEF-2…6 аудита, превью 640×360 (владелец).

**Проверки:** полный прогон в конце — pytest 489 passed, покрытие 97,19 %; ruff, `ruff format --check`, mypy (новые файлы `services/webapp_link.py`, `handlers/{moved,start}.py` добавлены в списки CI и покрытия), openapi без расхождений, eslint, tsc, vitest 153, build, e2e 125 passed + 1 skipped, `e2e:visual` 34. После прогона — одна правка по ревью (32736dd, рассылка переживает сбой на одном пользователе) и её тесты (15 passed); полный прогон после неё не повторялся. Финальное ревью (`ponytail:ponytail-review`, c640f56..HEAD): кроме этой правки, находок нет.

**Следующий шаг — владелец:** шаги `DEPLOY.md` A6.4 (бэкап и `verify_data snapshot`, `WEBAPP_URL`, @BotFather, мёрдж PR #21 только по прямому слову, `compare`, телефон обычного пользователя, `/broadcast_moved`). Не проверено: настоящий Telegram (кнопки `web_app`, Menu Button, `requestWriteAccess`, рассылка на живых пользователях).

**Уроки этапа 8:** в worktree нет `venv` — проверки через `../bible_bot/venv/bin/...`, e2e с `E2E_PYTHON`; граф `graphify` строится в worktree отдельно (`graphify update .`, папка в `.git/info/exclude`); в aiogram обработчик с широким фильтром, который молча выходит, съедает апдейт — проверки ставить в фильтр.

### Промпт для нового чата (этап 8)

> Прочитай `CLAUDE.md`, `HANDOFF.md` и `../bible_bot/CLAUDE.local.md` в `/home/vlady/code/github.com/VladyslavKhodziuk/bible_bot_stage1`. Работаем над **этапом 8 «Переключение»** — последним этапом переезда бота в Mini App. Модель — Opus на весь этап.
>
> Порядок:
> 1. `get_usage` (лимит ≥ 90 % — стоп по правилам CLAUDE.md, ≥ 80 % — спросить перед прогоном и субагентами). Вызвать скиллы до работы: `ponytail:ponytail`, `superpowers:writing-plans`, `ai:telegram-bots`, `arch:refactoring`, `impact`/`where`.
> 2. Коротко по-русски перескажи, где остановились (HANDOFF: шапка, «После этапа 7», «Этап 8 — подготовка»). Код пока не трогай.
> 3. Сделай базовую проверку ветки: полный прогон из `CLAUDE.md` (pytest с покрытием, ruff, `ruff format --check`, mypy, openapi, `pnpm lint/tsc/test/build`, e2e, `pnpm e2e:visual`) — после панели и цветов его не было. Красное — сначала мне, не чинить молча.
> 4. Задай мне одним списком **8 вопросов** из «Этап 8 — подготовка» → «Вопросы владельцу», с твоей рекомендацией к каждому. Жди ответов.
> 5. По ответам напиши план `docs/superpowers/plans/2026-12-19-mini-app-stage-8-switch.md` из настоящего кода (найди точки через graphify: `cmd_start`, `_send_*_to_user`, `_deliver`, `main.py` include_router, `_CALLBACK_CATEGORY`, `donate`-платежи, реплай админа). В плане: задачи с тестами (TDD), список удаляемых файлов с проверкой вызывающих по каждому сервису, отдельный блок «Руками владельца» (бэкап, `verify_data`, Railway, @BotFather, мёрдж, проверка с телефона обычного пользователя), откат. Покажи мне план и жди «да».
> 6. После «да» — по задачам, TDD; тесты только изменённого кода по ходу; полный прогон один раз в конце; финальное ревью ветки на Opus (`ponytail:ponytail-review`); обнови `CLAUDE.md`, `DEPLOY.md`, `HANDOFF.md` (новое состояние бота, что удалено, что осталось).
>
> Правила (дословно из CLAUDE.md, коротко): отвечать по-русски и коротко, последняя строка — что не проверено; `main.py` с поддельным токеном не запускать, настоящий `bot.db` не трогать, настоящих запросов к Telegram/Gemini из тестов не делать; коммиты по-русски `тип(область): суть` + Co-Authored-By, только свои файлы; пуш — только по моему «да»; **PR #21 в `main` не мёрджить без моего прямого слова** (мёрдж — финал этапа 8, после моего бэкапа); перед концом каждого хода с изменениями — обновить «Где остановились» в HANDOFF и закоммитить его.
