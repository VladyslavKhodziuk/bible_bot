# Этап 7 «Аудит и полировка» — подробный план

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Статус (2026-12-19):** черновик, ждёт «да» владельца. Задачи части B (исправления) появятся после того, как владелец выберет находки.

**Goal:** найти и исправить проблемы Mini App (этапы 0–6) по семи зонам — безопасность, доступность, дизайн, скорость, архитектура, ponytail-аудит, упрощение — и закрепить результат автоматическими проверками (доступность, визуальные регрессии, скорость) в обеих темах.

**Architecture:** три части. **A — инструменты и аудиты** (только чтение кода + три новых e2e-проверки); все находки — в одну таблицу `docs/audit/2026-12-19-stage-7-findings.md`. **Контрольная точка:** владелец выбирает находки → в этот план дописываются задачи части **B** (каждая — TDD: падающий тест → правка → тест зелёный → коммит). **C — финал:** один полный прогон, финальное ревью ветки на Opus, HANDOFF.

**Tech Stack:** FastAPI, SQLAlchemy 2 async, React 19 + Vite 8, vitest, Playwright 1.66 (Chromium headless shell, CDP), pytest.

**Spec:** `docs/superpowers/plans/2026-12-18-mini-app-migration.md` → «Этап 7»; `HANDOFF.md` → «Отложено на потом», итоги этапов 1–6 (пункты «Отложено»); `webapp/DESIGN.md` (палитра, контраст).

Ветка: `feature/mini-app-stage-1-bible` (PR #21, **не мёрджить**; пуш — только по «да» владельца). **Модель — Opus целиком** (таблица HANDOFF). Исполнение — в этой сессии по задачам, без субагентов, пока лимит < 80 % (иначе — спросить).

## Вопросы владельцу (ответить вместе с «да»)

1. **Lighthouse.** Пакета нет, его надо скачать (`pnpm add -D lighthouse`, ~30 МБ, чужой код). Мой вариант: **без новых пакетов** — замер в Playwright через CDP (процессор ×4 медленнее, сеть «быстрый 3G»), порог «Главная интерактивна < 2 с». Lighthouse — только если скажешь.
2. **Проверка доступности.** Вариант 1: `@axe-core/playwright` (новый dev-пакет, стандарт WCAG, ловит больше). Вариант 2 (мой по умолчанию): своя проверка без пакетов — только контраст текста ≥ 4,5:1 и кнопки ≥ 44×44 px; остальное (подписи, фокус, порядок) — глазами по скиллу `design:accessibility-review`.
3. **Визуальные регрессии в CI.** Эталонные скриншоты зависят от шрифтов машины; мой вариант — снимать и сверять **только локально** (`pnpm e2e:visual`), в CI не гонять. Иначе — в CI с допуском 1 % и эталонами, снятыми в Docker-образе Playwright.
4. Сторонние `Impeccable` / `UI UX Pro Max` — **не ставлю** (не просмотрены тобой).

## Global Constraints

- Настоящий `bot.db` не трогать, `main.py` не запускать, ни одного запроса к Gemini/Telegram (e2e: `_StubBot`, `_StubGemini`).
- Схема БД не меняется (если находка требует — отдельный вопрос владельцу).
- Старый код бота линтером не чистить; аудит старого кода — только там, где его зовёт API или где он трогает данные/безопасность.
- Шкала находок: **важно** (ломает данные, безопасность, приватность, деньги/квоту или основной сценарий) / **средне** (заметно пользователю, есть обход) / **мелочь**. «Готово» этапа = нет открытых «важно» (дорожная карта).
- Каждая находка: `id` (`SEC-1`, `A11Y-1`, `DES-1`, `PERF-1`, `ARCH-1`, `PT-1`, `DEF-1`), уровень, `файл:строка`, что ломается для человека, предлагаемая правка, оценка (S/M/L), чем проверить.
- Тексты пользователей (отзывы, «Мои молитвы», вопросы ИИ) — не логировать, не класть в находки и скриншоты.
- Новые e2e-спеки — свой `userOffset`: 700 a11y, 800 visual, 900 perf (занято 100…600).
- Тесты — только изменённого кода по ходу; полный прогон — один раз в задаче C1.
- Скиллы вызывать **до** работы задачи (урок этапа 6): у каждой задачи строка «Скиллы».
- Лимит Claude Code: `get_usage` перед каждой задачей; ≥ 80 % — спросить; ≥ 90 % — стоп по CLAUDE.md.

## Review Focus

1. **Чужие данные по id** (закладки, просьбы, планы, прогресс): чужой id везде 404, не 403 и не данные — SEC проверяет каждый роутер списком, недостающий тест → находка.
2. **Просроченный/поддельный `initData`** на каждом эндпоинте, включая `/api/i18n` и статику: 401 без утечки причины; статика `/assets/..%2f..` не отдаёт файлы вне `webapp/dist`.
3. **Маленький экран и крупный шрифт Telegram** (375×812, длинные строки `es`): ничего не обрезано, кнопки ≥ 44 px — проверка A1 идёт на языке `uk` и `es`.
4. **Медленная сеть / офлайн:** экран не «висит» без индикатора, повторный тап не шлёт запись дважды (закладка, «Аминь», «Отметить день», вопрос ИИ).
5. **Тёмная тема Telegram с нестандартным фоном:** бренд-цвета читаются (контраст ≥ 4,5:1) — A1 в обеих темах.

---

## Часть A. Инструменты и аудиты

### Task A1: Проверка доступности в e2e (контраст и 44 px)

**Скиллы:** `ponytail:ponytail`, `superpowers:test-driven-development`, `telegram-mini-app-skill`, `design:accessibility-review`.

**Files:**
- Create: `webapp/e2e/a11y.spec.ts`
- Modify (если вариант 1 вопроса 2): `webapp/package.json`, `webapp/pnpm-lock.yaml`

**Interfaces:**
- Produces: `SCREENS: { name: string; path: string; ready: string }[]` — экспорт из `webapp/e2e/screens.ts` (Create), список экранов для A1/A2/A3: `/`, `/bible`, `/bible/book/gn`, `/bible/read/gn/1`, `/bible/search`, `/bible/bookmarks`, `/bible/topic/<первая тема>`, `/plans`, `/plans/<первый план>`, `/prayers`, `/prayers/topics`, `/pastor` (согласие и чат), `/profile`, `/profile/faq`, `/profile/donate`, `/profile/history`, `/profile/feedback/idea`. `ready` — текст или роль, после которых экран загружен.

- [ ] **Step 1:** тест `each screen: touch targets >= 44px and text contrast >= 4.5` для каждого `SCREENS` в обоих проектах (`mobile-light`, `mobile-dark`): все видимые `button, a, [role=button], input, select, textarea` — `getBoundingClientRect` ≥ 44×44 (исключения — список с причиной прямо в спеке, например текстовые ссылки внутри абзаца, WCAG 2.5.8 «inline»); контраст — своя функция WCAG (относительная яркость, фон = первый непрозрачный предок) или `AxeBuilder.withTags(['wcag2aa'])` по варианту 2.
- [ ] **Step 2:** `cd webapp && pnpm build && pnpm exec playwright test e2e/a11y.spec.ts` — ожидание: падения = находки. **Код экранов в этой задаче не правится**: каждое падение → строка `A11Y-n` в таблице находок, тест помечается `test.fail()` со ссылкой на id (снимается в части B).
- [ ] **Step 3:** коммит `test(e2e): проверка контраста и 44 px на всех экранах`.

### Task A2: Визуальные регрессии в обеих темах

**Скиллы:** `ponytail:ponytail`, `superpowers:test-driven-development`.

**Files:**
- Create: `webapp/e2e/visual.spec.ts`, эталоны `webapp/e2e/visual.spec.ts-snapshots/*.png`
- Modify: `webapp/package.json` (скрипт `"e2e:visual": "playwright test e2e/visual.spec.ts"`), `webapp/playwright.config.ts` (`testIgnore` для visual при `CI`, по варианту вопроса 3)

**Interfaces:** Consumes `SCREENS` из A1.

- [ ] **Step 1:** тест `visual: <name>` на каждый экран: `expect(page).toHaveScreenshot(\`${name}.png\`, { fullPage: true, animations: 'disabled', maxDiffPixelRatio: 0.01, mask: [<стих дня>, <дата/время>, <приветствие>] })` — всё, что зависит от даты, маскируется.
- [ ] **Step 2:** `pnpm exec playwright test e2e/visual.spec.ts --update-snapshots`, затем без флага дважды подряд — оба прогона зелёные (нет мигания).
- [ ] **Step 3:** скриншоты просмотреть глазами (они же — материал для A4); коммит `test(e2e): визуальные регрессии всех экранов, светлая и тёмная`.

### Task A3: Замер скорости (время до интерактива < 2 с)

**Скиллы:** `ponytail:ponytail`, `web:web-performance`.

**Files:**
- Create: `webapp/e2e/perf.spec.ts`

- [ ] **Step 1:** тест `home is interactive under 2s on a mid phone`: CDP `Emulation.setCPUThrottlingRate {rate: 4}` и `Network.emulateNetworkConditions {latency: 150, downloadThroughput: 1.6e6/8, uploadThroughput: 750e3/8}`; кэш выключен (первый заход); время от `goto('/')` до видимой вкладки «Главная» с загруженным стихом дня и кликабельной нижней панелью; `expect(ms).toBeLessThan(2000)`; то же для `/bible/read/ps/119` (самая длинная глава; номер в переводе `uk` проверить — у Псалмов нумерация разная) с порогом из результата — записать число в находки, а не придумывать.
- [ ] **Step 2:** `pnpm build` — размеры чанков из вывода Vite записать в находки (`PERF-*`), если главный JS > 200 КБ gzip или нет разбиения по вкладкам.
- [ ] **Step 3:** нагрузка API (из HANDOFF этапа 1, не проверялось): скрипт в scratchpad, 10 параллельных `GET /api/bible/{translation}/ps/{118,119}` и `GET /api/bible/search?q=не` на e2e-сервере, p95 — в находки. Скрипт в репозиторий не кладётся.
- [ ] **Step 4:** если порог не держится — `test.fail()` + `PERF-n`; коммит `test(e2e): замер времени до интерактива`.

### Task A4: Аудиты по зонам (только чтение, без правок кода)

Каждая зона — отдельный запуск (скилл `audit`: одна зона за запуск), `get_usage` перед каждой. Область — `git diff main...HEAD` (280 файлов) + старый код, который зовёт API. Итог каждой зоны — строки в `docs/audit/2026-12-19-stage-7-findings.md`.

- [ ] **SEC — безопасность.** Скиллы: `devops:security-basics`, затем `security-review`. Чек-лист: подпись `initData` и срок, все роутеры через `current_user`; чужие id (Review Focus 1); троттлинг записи; тела 422/500 без эха; логи/алерты/аналитика без текстов отзывов, просьб, вопросов ИИ; статика (обход пути, `/api/*` не уходит в SPA); заголовки ответа SPA (CSP, `X-Content-Type-Options`, `Referrer-Policy`, кэш `index.html`); секреты в бандле (`VITE_*`, `dist/`); Stars (сумма в схеме, `Donation` только из `successful_payment`); ключ Gemini; зависимости (`pip-audit`/`pnpm audit` — только если уже установлены, иначе вопрос владельцу).
- [ ] **A11Y — доступность.** Скилл `design:accessibility-review`: результаты A1 + глазами по скриншотам A2: подписи полей и иконок-кнопок (`aria-label`), видимый фокус, порядок табуляции в листах (VerseSheet, редактор просьбы), `prefers-reduced-motion`, объявление ошибок и «думаю…» в чате ИИ (`aria-live`), язык документа `lang`.
- [ ] **DES — дизайн.** Скилл `design:design-critique` (+ `telegram-mini-app-skill`): скриншоты A2 против `webapp/DESIGN.md` и прототипа (раскладка), единообразие отступов/заголовков/пустых состояний/ошибок между шестью вкладками, `BackButton`/`MainButton`/haptics, Safe Area, `ready()`.
- [ ] **PERF — скорость.** Скилл `web:web-performance`: результаты A3, картинки (`webp`, размеры против показа), шрифты, кэш-заголовки `/assets` и `index.html`, лишние запросы при старте (двойной `/api/i18n` — «Отложено»), `staleTime` TanStack Query, предзагрузка соседней главы.
- [ ] **ARCH — архитектура.** Скилл `arch:architecture-review` (+ `python-best-practices`): слои handlers → services → models; роутеры API не лезут в БД мимо сервисов; дубли логики бот/API; глобальное состояние процесса против списка в CLAUDE.md «Single process only»; фронт: дубли хуков/компонентов между `screens/*`.
- [ ] **PT — ponytail-аудит.** Скилл `ponytail:ponytail-audit`: баги, поведение под нагрузкой, рискованный код без тестов, что удалить/слить.
- [ ] **DEF — «Отложено на потом».** Каждый пункт из HANDOFF («Отложено на потом» и «Отложено» этапов 2, 3, 5, 6) перепроверить в коде: закрыт / открыт (с `файл:строка`). Уже видно: `assert isinstance` в `api/app.py:48,69`; общий HTTP-обработчик (`api/app.py`, `_http_error`) — проверить потерю `headers`; нет `WWW-Authenticate`; Chromium в CI не кэшируется (`.github/workflows/ci.yml:89`); 204 в `apiFetch` уже обработан (`webapp/src/api/client.ts:30`) — закрыто.
- [ ] Коммит `docs(audit): находки этапа 7`.

### Контрольная точка (владелец)

- [ ] Показать владельцу таблицу: сначала «важно», потом «средне», «мелочь»; по каждой — одна строка «что ломается» и оценка. Отдельной строкой — запуск `simplify` (он сам правит код, поэтому только по выбору).
- [ ] Владелец выбирает id. Дописать в этот план задачи **B1…Bn** (одна задача = одна находка или группа в одном файле; формат: Files / падающий тест с именем и проверками / правка / тест / коммит `fix(<область>): …`). Исполнять после «да» на список.

## Часть B. Исправления (выбор владельца 2026-12-19: «важно и средне»)

Правила для каждой задачи: TDD (тест падает до правки); бэкенд — `python-best-practices`, фронт — `telegram-mini-app-skill` + `web:react-next`; снять `KNOWN`/`test.fail` в e2e, если задача закрывает id; изменился вид экрана — обновить эталон `pnpm e2e:visual --update-snapshots` и посмотреть глазами. Мелочи (DES-1, SEC-1, ARCH-1/2, PT-1, DEF-2…6, PERF-3) — не делаем, остаются в таблице.

- [ ] **B1 · PERF-1 gzip.** `api/app.py::create_app` — `app.add_middleware(GZipMiddleware, minimum_size=1000)` (Starlette). Тест `tests/api/test_server.py::test_responses_are_gzipped`: `/api/i18n/uk` и файл из `/assets/` с `Accept-Encoding: gzip` → `content-encoding == "gzip"`. Снять `test.fail` в `e2e/perf.spec.ts`, замер < 2 с. Коммит `perf(api): сжатие ответов gzip`.
- [ ] **B2 · PERF-2 кэш картинок.** `api/static.py::spa_fallback`: найденный файл, кроме `index.html`, — `Cache-Control: public, max-age=86400`; `index.html` — `no-cache`. Тест там же: `/img/x.webp` → `max-age=86400`, `/` и неизвестный путь → `no-cache`. Коммит `perf(api): кэш картинок на сутки`.
- [ ] **B3 · A11Y-1…5 (CSS).** FAQ `summary`, `label` галочек настроек, `.home-verse__ref` — `min-height: 44px` (флекс по центру); `a { color: var(--color-accent) }` в `theme.css`; убрать `opacity: 0.8` у `.profile__muted`. Тест — `e2e/a11y.spec.ts` (убрать строки `KNOWN`). Эталоны A2 обновить. Коммит `fix(webapp): контраст ссылок и подписей, цели 44 px`.
- [ ] **B4 · A11Y-6 lang.** При загрузке `me` — `document.documentElement.lang = me.lang` (в `useMe` или корне `App`). vitest: после ответа `/api/me` с `lang: 'es'` у `<html>` `lang="es"`. Коммит `fix(webapp): язык документа по языку пользователя`.
- [ ] **B5 · DEF-1 бот-ИИ.** `handlers/ai_pastor.py`: экранировать `html.escape(result.answer)` (заглушка `fallback_message` уже HTML — её не трогать). Тест `tests/handlers/test_ai_pastor_handler.py::test_answer_with_angle_brackets_is_escaped`: ответ `a < b & c` уходит как `a &lt; b &amp; c`. Коммит `fix(ai): ответ модели в боте экранируется`.

## Часть C. Финал

### Task C1: Полный прогон и финальное ревью

**Скиллы:** `ponytail:ponytail-review`, `superpowers:verification-before-completion`.

- [ ] `get_usage` (≥ 80 % — спросить перед прогоном).
- [ ] Один полный прогон: `venv/bin/python -m pytest -q --cov --cov-fail-under=90`; `ruff check` / `ruff format --check` / `mypy` по путям из `.github/workflows/ci.yml`; `cd webapp && pnpm lint && pnpm exec tsc --noEmit && pnpm test && pnpm build && pnpm e2e` (+ `pnpm e2e:visual` локально); `export_openapi.py` совпадает с `webapp/openapi.json`.
- [ ] Финальное ревью всей ветки на Opus (`ponytail:ponytail-review` по `git diff 4321447..HEAD`); «важно» — исправить и перепроверить.
- [ ] В таблице находок у каждой строки статус: исправлено (коммит) / оставлено (решение владельца).
- [ ] `HANDOFF.md`: «Итог этапа 7», «Уроки», «Где остановились», промпт этапа 8; коммит `docs: HANDOFF — итог этапа 7`.
- [ ] Вопрос владельцу про пуш (мёрдж PR #21 — нет).

**Не проверяется на этом этапе:** телефон в настоящем Telegram, настоящий Gemini и Stars, CI на GitHub до пуша.
