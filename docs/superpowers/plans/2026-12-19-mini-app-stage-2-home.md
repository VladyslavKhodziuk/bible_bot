# Этап 2 «Главная» — подробный план

Ветка: `feature/mini-app-stage-1-bible` (одна ветка на всю миграцию). Модель: **Sonnet** для плана и всех задач; **Opus** — финальное ревью ветки и любая задача, которая окажется внутри счётчиков (`CounterService`, `touch`). По плану счётчиков эта задача не трогает.

Скиллы (вызывать до работы): `ponytail:ponytail`, `superpowers:test-driven-development`, `python-best-practices` (бэкенд), `telegram-mini-app-skill` + `web:react-next` (фронтенд), перед «готово» — `superpowers:verification-before-completion`. Тесты — только изменённого кода; полный прогон один раз в конце.

## Решения владельца (2026-12-19)

- **Счётчик дней — только за открытую главу.** Главная ничего не засчитывает, только показывает `reading_days` из `/api/me`. Тест: `GET /api/home` не меняет `User.current_streak`.
- **Кнопка «Духовный собеседник» скрыта до этапа 6** (вместе с экраном появится вход).
- **Фоны стиха дня готовы:** `webapp/public/img/verse-bg-1..7.webp` (1500×1000, 1 = понедельник), исходники в `webapp/assets-src/` (в git не входят).
- Кнопка «Поделиться» — как в этапе 1: `VITE_BOT_URL`, без значения скрыта (`screens/bible/lib/shareUrl.ts`).

## Что уже есть (не писать заново)

- Стих и мудрость дня: `BibleService.get_verse_of_day(translation)` и `get_wisdom_of_day(translation, lang)` (`services/bible_service.py:397`, `:430`). Дата по умолчанию — `date.today()` сервера, ровно как в рассылке (`scheduler.py:98`) и в боте → **API вызывает их без даты**, тогда «стих дня совпадает с пушем» выполняется сам собой. Ключ `reflection` — размышление на языке UI.
- Позиция чтения: `ReadingPosition` (одна строка на юзера, пишется в `ReadingService.mark_opened`).
- План: `PlanService.get_active(tg_id)` (пока один активный), `calculate_progress`, `get_day_readings(plan_id, day)` → `[{"abbrev","chapter"}]`, `get_plan_name(plan_id, lang)`.
- Закладки: `BookmarkService.get(..., translation)`; на фронте `useAddBookmark`, `useBookmarks` (`api/bookmarks.ts`).
- Фронт: `useMe` (`reading_days`, `timezone`, `first_name`), `dayPart/hourIn` (`app/greeting.ts`), `shareUrl`, экран-заглушка `screens/Home.tsx`, стили `app/tokens.css`.
- Счётчик на Главной: индикатор из `reading_days` (число + подпись). Карточки онбординга/вех остаются в читалке.

## Задача 1 — `GET /api/home` (бэкенд, Sonnet)

Файлы: `api/routers/home.py` (новый), `api/schemas.py` (+ `HomeOut` и вложенные), `api/app.py` (подключить роутер, как `me`), `tests/api/test_home.py`.

Ответ (только чтение, без записи в БД):
```
HomeOut {
  verse:   {abbrev, book_name, chapter, verse, text, translation, bookmark_id: int|None}
  wisdom:  {abbrev, book_name, chapter, verse, text, translation, theme, reflection} | None
  resume:  {kind: "plan", plan_id, plan_name, day, total_days, percent,
            abbrev, chapter}             # первое чтение сегодняшнего дня плана
         | {kind: "position", abbrev, book_name, chapter, verse, translation}
         | None
}
```
Правила:
- `verse` в переводе пользователя (`user.translation`); если `get_verse_of_day` вернул `None` → `NotFound`-подобный 503 не нужен: пул есть всегда, при `None` отдаём 404 `NotFound`.
- `bookmark_id`: `BookmarkService.get(user, abbrev, chapter, verse, translation)` → id или `None`.
- `wisdom` может быть `None` (пустой пул) — фронт скрывает карточку.
- `resume`: активный план → `kind=plan` (если у дня нет чтений — падаем на `position`); иначе `ReadingPosition`; иначе `None`. «Последний тронутый план» на этапе 2 = единственный активный (несколько планов — этап 3, переделать там).
- `book_name` — `BibleService.get_book_name(abbrev, user.lang)`.
- Лимит API — общий `throttle`, как у `/me` (владелец снял лимит только с роутера Библии).

Тесты (TDD, по одному падающему за раз): стих = `get_verse_of_day(translation)` для пользователя с другим переводом; `bookmark_id` есть/нет, и закладка другого перевода не считается; wisdom со `reflection` на языке юзера; resume: нет данных → `None`, только позиция → `position`, активный план → `plan` (и план побеждает позицию); `current_streak` и `ChapterRead` не меняются после запроса; 401 без подписи; чужие данные не видны.

После: `venv/bin/python scripts/export_openapi.py > webapp/openapi.json`, `pnpm gen:api` в `webapp/` (тест `test_openapi_contract` иначе красный). Коммит: `feat(api): GET /api/home`.

## Задача 2 — переводы (Sonnet)

Файлы: `locales/{ru,en,es,uk}.yaml`, ключи в `app.home.*`; тест i18n уже сверяет наборы ключей.
Ключи: `app.home.continue_title`, `continue_plan` («{plan}, день {day}»), `continue_position` («{book} {chapter}»), `continue_cta`, `verse_title`, `verse_bookmark`, `verse_bookmarked`, `verse_share`, `wisdom_title`, `days_with_word` («{count} дн. со Словом» с формами), `loading`/`error` взять из `app.bible.*`, если подходят (не дублировать). Тексты брать у бота (`menu.*`, `verse.*`), не выдумывать. Коммит: `feat(i18n): тексты Главной`.

## Задача 3 — экран Главной (фронтенд, Sonnet)

Файлы: `webapp/src/api/home.ts` (`useHome`, тип из `schema.d.ts`), `webapp/src/screens/home/` (`Home.tsx` в `screens/Home.tsx` остаётся точкой входа; компоненты `ContinueCard`, `VerseCard`, `WisdomCard`, `DaysChip`, `home.css`), тесты рядом.

- Порядок: приветствие (есть) + `DaysChip` (из `useMe().reading_days`) → «Продолжить чтение» (скрыта при `resume=null`) → стих дня на фоне → размышление дня (скрыта при `wisdom=null`).
- `ContinueCard`: `kind=plan` → переход в читалку на `abbrev/chapter` из плана (экрана плана ещё нет), `kind=position` → читалка на сохранённой позиции и её переводе. Маршруты читалки — смотреть `app/router.tsx`, не придумывать.
- `VerseCard`: фон `/img/verse-bg-{n}.webp`, `n` — день недели **в часовом поясе пользователя** (`me.timezone`; пн=1…вс=7); поверх тёмный градиент и белый текст; кнопки «В закладки» (`useAddBookmark`; при `bookmark_id` — состояние «в закладках», повторно не добавлять, haptic из `telegram-mini-app-skill`) и «Поделиться» (`shareUrl`, только если задан `VITE_BOT_URL`). Нажатие на ссылку стиха → читалка на этой главе.
- Загрузка/ошибка: готовые `Loading`/`ScreenError` из `screens/bible/`. Не мигать: ждать `useMe` (грабли «мигание языка» уже в отложенном — не чинить здесь).
- Контраст белого текста на 7 фонах проверить глазами в Playwright-скриншоте (олива, `verse-bg-3`, самая пёстрая — градиент усилить при необходимости).
- AI-вход не рендерить.

Тесты (vitest, как у `BibleHome.test.tsx`): карточка продолжения для plan/position/null; стих + кнопка закладки вызывает POST и меняется на «в закладках»; «Поделиться» скрыта без `VITE_BOT_URL`; фон по часовому поясу (граница недели: `Pacific/Kiritimati` против `Pacific/Pago_Pago`); отсутствие кнопки ИИ. Коммиты по компонентам: `feat(webapp): …`.

## Задача 4 — e2e и закрытие этапа (Sonnet)

- `webapp/e2e/home.spec.ts`: пользователь без позиции видит стих без «Продолжить»; после открытия главы в Библии «Продолжить чтение» ведёт на неё; закладка со стиха дня; светлая и тёмная темы, скриншот стиха дня на фоне (проверить читаемость). `e2e_server.py` уже грузит Библию — добавить `wisdom_of_day`, если не грузится.
- Один полный прогон по списку из `CLAUDE.md` (pytest+cov, ruff, mypy, `pnpm lint/tsc/test/build`, e2e с `E2E_PYTHON`).
- `HANDOFF.md` («Где остановились», этап 2), `CLAUDE.md` — если появились правила.

## Задача 5 — финальное ревью (Opus)

`code-review` / `ponytail:ponytail-review` по diff этапа 2: утечка чужих данных в `/api/home`, что запрос ничего не пишет и не засчитывает день, часовой пояс и граница дня, согласованность стиха с рассылкой, ресурсы (одна выборка на запрос). Правки — отдельным коммитом, потом один короткий перепрогон изменённых тестов.

## Не делаем на этапе 2

Вход в ИИ (этап 6), несколько планов и экран плана (этап 3), молитвы на Главной (этап 4), «Аминь»/счётчик молитв (этап 4), имя бота из API (решение владельца: `VITE_BOT_URL`).
