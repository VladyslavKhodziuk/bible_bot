# Этап 7 — находки аудита (2026-12-19)

Уровни: **важно** — ломает данные, безопасность, приватность или цель этапа; **средне** — заметно пользователю, есть обход; **мелочь**. Оценка: S ≤ 30 мин, M ≤ 2 ч, L — больше.
Статус: открыто, пока владелец не выбрал; после правки — коммит.

## Что проверено и чем

| Зона | Чем | Итог |
|---|---|---|
| SEC | `devops:security-basics` + `security-review` (субагент Opus, только чтение) | Находок с уверенностью ≥ 8/10 нет. Проверено: подпись и срок `initData`; чужие id у закладок, просьб, планов и истории ИИ (везде фильтр по `user_id`, тесты есть); Stars (`Donation` пишется только из `successful_payment` по `total_amount`); обход пути в статике; SQL только выражениями SQLAlchemy; тексты отзывов, просьб и ИИ не попадают в логи и алерты; `dangerouslySetInnerHTML` нет. |
| A11Y | `e2e/a11y.spec.ts` (17 экранов × 2 темы × uk/es) + `design:accessibility-review` вручную | 6 находок ниже. `aria-live` в чате ИИ есть, у кнопок-иконок подписи есть. |
| DES | `design:design-critique` по скриншотам `e2e/visual.spec.ts` (обе темы) | Раскладка единая на всех вкладках, обе темы читаются; 1 находка. |
| PERF | `e2e/perf.spec.ts` (CPU ×4, сеть ~1,6 Мбит/с, 150 мс, холодный кэш) + `web:web-performance` + нагрузка API (10 параллельных) | Главная ~3,0 с при цели < 2 с; Пс 119 ~3,9 с. API под нагрузкой в норме: глава Пс 119 p50 152 мс / max 164 мс, поиск «не» (65 КБ) p50 64 мс / max 79 мс. |
| ARCH | `arch:architecture-review` (по коду) | Слои соблюдены, кроме 1 места; общие хелперы фронта живут в папке Библии. |
| PT | `ponytail:ponytail-audit` | Защита от двойного тапа на всех кнопках записи есть (кроме удаления закладки из списка). |
| DEF | «Отложено на потом» из HANDOFF, перепроверено в коде | Закрыто: мигание языка в `useT` (словарь грузится после `me`), `apiFetch` (204, офлайн, не-JSON), одинаковые цвета muted/accent. Остальное — ниже. |

## Находки

| id | Уровень | Где | Что ломается для человека | Правка | Оценка | Чем проверить |
|---|---|---|---|---|---|---|
| PERF-1 | **важно** | `api/app.py` (`create_app`) | Сервер ничего не сжимает: 411 КБ JS, JSON глав и словаря идут без gzip. На среднем телефоне Главная открывается ~3,0 с (цель этапа < 2 с). | `app.add_middleware(GZipMiddleware, minimum_size=1000)` из Starlette, одна строка. | S | pytest: ответ `/assets/*.js` и `/api/i18n/uk` с `Accept-Encoding: gzip` → `content-encoding: gzip`; снять `test.fail` в `e2e/perf.spec.ts`. |
| PERF-2 | средне | `api/static.py:45` | Картинки (`/img/*.webp`, ~1 МБ на обложки и фоны) отдаются с `no-cache`: при каждом открытии — запрос на проверку. | Для файлов вне `index.html` — `max-age=86400` (имена без хеша, поэтому не immutable). | S | pytest на заголовок `/img/...` и `index.html` (остаётся `no-cache`). |
| PERF-3 | мелочь | `webapp/src/app/router.tsx` | Один JS-файл на всё приложение (125 КБ gzip): ИИ, профиль и планы грузятся даже при открытии Главной. | `React.lazy` для вкладок кроме Главной. После PERF-1 может быть не нужно — решить по замеру. | M | `pnpm build` (чанки), `e2e/perf.spec.ts`. |
| A11Y-1 | средне | `webapp/src/screens/profile/Help.tsx` (`<summary>` FAQ) | Строки вопросов FAQ 24 px в высоту — трудно попасть пальцем. | `min-height: 44px; display: flex; align-items: center` у `summary`. | S | `e2e/a11y.spec.ts` (снять из `KNOWN`). |
| A11Y-2 | средне | `webapp/src/screens/profile/Settings.tsx:57` | Галочки уведомлений (стих, молитва) с подписью — 24 px в высоту. | `min-height: 44px` у `label` строки. | S | то же. |
| A11Y-3 | средне | `webapp/src/screens/home/home.css:71` (`.home-verse__ref`) | Ссылка на стих дня («Йоіл 2:13») — 24 px в высоту. | `min-height: 44px` / `padding-block`. | S | то же. |
| A11Y-4 | средне | `webapp/src/app/theme.css` (нет правила для `a`) | Ссылки без своего класса берут синий цвет браузера: в тёмной теме ссылка в карточке молитвы — контраст 1,40:1, почти не видна. | `a { color: var(--color-accent) }` в `theme.css`. | S | то же (тёмная тема). |
| A11Y-5 | средне | `webapp/src/screens/profile/profile.css:39` | Серые подписи профиля (`opacity: 0.8` поверх muted-цвета) в светлой теме — 3,72:1, ниже 4,5:1. | Убрать `opacity: 0.8`. | S | то же. |
| A11Y-6 | средне | `webapp/index.html:2` | `<html lang="uk">` у всех: экранный диктор читает русский/испанский/английский текст с украинским произношением. | `document.documentElement.lang = me.lang` при загрузке `me`. | S | vitest: после `useMe` у `<html>` нужный `lang`. |
| DES-1 | мелочь | `webapp/src/app/telegramTheme.ts` | Тема (`data-theme`) читается один раз: если сменить тему Telegram при открытом приложении, бренд-цвета останутся от старой до перезапуска. (DEF из этапа 0.) | Подписка на `themeParams.isDark` / событие `theme_changed` → обновить `data-theme`. | S | vitest с подменой SDK. |
| SEC-1 | мелочь | `api/static.py` | Нет заголовков `X-Content-Type-Options: nosniff`, `Referrer-Policy`; `X-Frame-Options` ставить нельзя (сломает Telegram Web), допустим только CSP `frame-ancestors`. Не уязвимость, а укрепление. | `nosniff` + `Referrer-Policy: strict-origin-when-cross-origin` на ответы статики. | S | pytest на заголовки. |
| ARCH-1 | мелочь | `api/routers/home.py:47-49` | Роутер сам ходит в БД за `ReadingPosition` мимо сервиса (везде остальное — через сервисы). | `ReadingService.get_position(tg_id)`; роутер зовёт его. | S | существующие `tests/api/test_home.py` + тест сервиса. |
| ARCH-2 | мелочь | `webapp/src/screens/bible/{Loading,ScreenError}.tsx`, `bible/lib/useBackButton.ts`, `plans/lib.ts` (`useMainButton`, `confirmAction`) | Общие хелперы лежат в папках Библии и Планов; их импортируют 16 файлов других вкладок. Поменять «Библию» — задеть всё. | Перенести в `src/components/` и `src/lib/` (механически, без смены кода). | M | `tsc`, vitest. |
| PT-1 | мелочь | `webapp/src/screens/bible/BookmarksScreen.tsx:25` | Двойной тап «Удалить» в списке закладок: второй запрос получает 404, на экране — «Что-то пошло не так». | `disabled={remove.isPending}` у кнопки. | S | vitest. |
| DEF-1 | средне | `handlers/ai_pastor.py:243-260` | Бот (до этапа 8) шлёт ответ Gemini с HTML-разметкой по умолчанию (`main.py:56`): символ `<` или `&` в ответе → ошибка Telegram; «думаю…» уже удалено, человек не получает ничего, попытка потрачена. | `html.escape(response_text)` перед сборкой сообщения (курсив подписи остаётся). Бот-ИИ уйдёт на этапе 8. | S | тест хендлера с ответом, содержащим `<`. |
| DEF-2 | мелочь | `api/app.py:48,69` | `assert isinstance` в обработчиках ошибок (при `python -O` проверка исчезнет; поведение не ломается). | Убрать `assert`, указать тип в сигнатуре через `cast`. | S | mypy. |
| DEF-3 | мелочь | `api/app.py:72-82` | 405 без заголовка `Allow`, 401 без `WWW-Authenticate` (клиенты их не используют). | Передать `exc.headers`; `WWW-Authenticate: tma`. | S | pytest. |
| DEF-4 | мелочь | `.github/workflows/ci.yml:89` | CI каждый раз скачивает Chromium (~1–2 мин). | `actions/cache` на `~/.cache/ms-playwright` по версии Playwright. | S | прогон CI после пуша. |
| DEF-5 | мелочь | `main.py:127` | Без `webapp/dist` API молча работает без фронтенда. | Лог уровня `error` + алерт админам, если `WEBAPP_URL` задан, а `dist` нет. | S | pytest. |
| DEF-6 | мелочь | `handlers/app_entry.py:18` | `/app` — текст только по-русски (команда для админов). | Оставить до этапа 8 (там `/start` и так переписывается). | — | — |

**Оставлено как есть по прежним решениям владельца (не переоткрываю):** «Продолжить» открывает главу в текущем переводе; старые кнопки пуша планов действуют на текущий план; мягкий лимит 3 плана при гонке; второй пуш в день при сдвиге времени; `<input type="time">` на десктопе шлёт PATCH на каждое изменение; брони ИИ после падения процесса; `<`/`>` в ответе ИИ в Mini App срезаются; `openapi.json` без описания ошибок; `/assets` без слэша → 307; `capture_signals` в тестах.

**Не проверено:** телефон в настоящем Telegram (Safe Area, клавиатура, haptics), экранный диктор вживую, Lighthouse (решение владельца — без него), CI на GitHub.
