# Mini App, этап 1 «Библия»: план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Вкладка «Библия» Mini App: книги, глава, смена перевода, поиск, темы, закладки; честный счёт «глава открыта» (`ChapterRead`, `ReadingPosition`, `CounterService.touch`).

**Architecture:** Тонкие эндпоинты `api/routers/bible.py`, `topics.py`, `bookmarks.py` над существующими `BibleService`, `TopicService`, `BookmarkService`, `CounterService`. Новая логика (запись отметки главы, выбор `kind` карточки счётчика, пересчёт номера стиха между переводами) живёт в сервисах и покрыта юнит-тестами. Фронтенд — новые экраны в `webapp/src/screens/bible/` на TanStack Query; тексты только из `locales/` (ключи `app.bible.*`).

**Tech Stack:** FastAPI + Pydantic v2, SQLAlchemy 2 async + aiosqlite, pytest; React 19 + TS + Vite 8, TanStack Query, react-router 7, Vitest, Playwright.

**Spec:** [docs/superpowers/specs/2026-12-18-mini-app-stage-1-bible-design.md](../specs/2026-12-18-mini-app-stage-1-bible-design.md) (прав он, если расходится с дорожной картой этапа 1 в [плане этапа 0](2026-12-18-mini-app-migration.md)). Общий дизайн: [2026-12-18-mini-app-migration-design.md](../specs/2026-12-18-mini-app-migration-design.md).

**Ветка исполнения:** `feature/mini-app-stage-1-bible` от свежего `main`. Модели: задачи с пометкой **[OPUS]** исполняет и ревьюит Opus 5.5 (схема БД, миграция, счётчики, закладки с версификацией); остальные — Sonnet; финальное ревью всей ветки — Opus 5.5 (отдельно: чтение больших текстов и поиск из памяти).

## Global Constraints

- Один процесс; схему БД только дополняем: `chapter_reads`, `reading_positions` — `create_all`; `bookmarks.translation` — блок в `run_migrations()` с датированным ключом `2026-12_bookmarks_translation`; ничего не удаляем и не переименовываем.
- `tg_id` только из подписи `initData`; ни один эндпоинт не принимает его параметром; чужая закладка → 404.
- Сервисы не импортируют `fastapi` и схемы API. Любая запись в `User` — через сервисы, которые вызывают `UserService.forget`.
- Счётчики «дней со Словом» только растут; `ChapterRead` — одна строка на `(user_id, abbrev, chapter)` независимо от перевода (`INSERT … ON CONFLICT DO NOTHING`).
- `GET` главы без побочных эффектов; засчитывает только `POST /api/bible/read`.
- `MAX_BOOKMARKS = 200` (и в боте); заметка ≤ 500 символов; поиск: `q` 2–100 символов, не больше 200 результатов; поведение бота не меняется, кроме лимита закладок.
- Все строки — через `locales/{ru,en,es,uk}.yaml`, ключи Mini App с префиксом `app.`; новый ключ сразу во все 4 файла. Названия книг — `books.yaml` на языке интерфейса.
- Минимальная кликабельная зона 44 px, проверка на 375 px, обе темы.
- TDD; покрытие `api/*` и изменённых сервисов ≥ 90 %: новые/изменённые сервисы добавить в `[tool.coverage.report] include` (`pyproject.toml`); ruff и mypy-strict на `api`, новых сервисах и тестах.
- После изменения схем API — `venv/bin/python scripts/export_openapi.py > webapp/openapi.json` и `pnpm gen:api` в `webapp/`.
- Коммиты по-русски (conventional commits), подпись по модели сессии; не пушить и не мёрджить без «да» владельца. Настоящий `bot.db` не трогать, `main.py` с поддельным токеном не запускать.

## Review Focus

1. **Повторные и параллельные `POST /api/bible/read`** (двойной тап, повтор запроса, два перевода одной главы) → одна строка `ChapterRead`, один день в счётчике, 200. Тест — Задача 2, 7.
2. **Закладка, поставленная в одном переводе, открыта в другом** (Псалмы, `ru_nrt`/`uk_khomenko`/`uk_turkoniak`) → тот же стих, а не соседний; старая закладка (`translation IS NULL`) без пересчёта. Тест — Задача 4, 9.
3. **Мусор на входе** (неизвестный перевод/книга, глава 0 или за пределом, `q` из 1 или 101 символа, заметка 501 символ, чужой/несуществующий `id`) → 404/422, не 500. Тест — Задачи 6–9.
4. **Частое слово в поиске** («и») с фильтром «Ветхий»: ровно 200 результатов ВЗ, `truncated=true`, event loop не блокируется. Тест — Задача 5, 8.
5. **Перевод без целого завета / без книги** (`ru_desp` — только НЗ; смена перевода на экране чтения книги, которой нет) → экран не падает, переход к списку книг с подсказкой. Тест — Задача 6, 14.

---

## Структура файлов

```
models.py                          # + ChapterRead, ReadingPosition, Bookmark.translation
database.py                        # + блок миграции 2026-12_bookmarks_translation
scripts/verify_data.py             # + метрики chapter_reads, reading_positions
services/reading_service.py        # новый: отметка «глава открыта», позиция, счёт глав
services/counter_display.py        # + counter_kind(); build_counter_extra использует его
services/bible_service.py          # + search(testament=), convert_ref()
services/bookmark_service.py       # MAX 200, translation, update_note
services/i18n.py                   # export_app_strings: + ветка counter
api/schemas.py                     # + схемы Bible/Topics/Bookmarks/Read
api/routers/bible.py               # translations, books, chapter, read, search
api/routers/topics.py              # темы
api/routers/bookmarks.py           # CRUD закладок
api/routers/me.py                  # + chapters_read, PATCH /me/settings, POST /me/counter/explained
api/app.py                         # подключить роутеры
locales/{ru,en,es,uk}.yaml         # app.bible.*, bookmarks.* {max}
tests/services/test_reading_service.py  test_counter_kind.py  test_bookmark_service.py
                 test_bible_convert_ref.py  test_bible_search.py  test_migration_bookmarks.py
tests/api/test_bible.py  test_read.py  test_search.py  test_topics.py  test_bookmarks.py  test_me_settings.py
webapp/src/api/{bible,bookmarks,topics}.ts
webapp/src/screens/bible/            # BibleHome, BookGrid, Reader, VerseSheet, SearchScreen,
                                     # TopicScreen, BookmarksScreen, CounterCard + lib/
webapp/e2e/bible.spec.ts
```

---

### Task 1: [OPUS] Схема БД и миграция

**Files:**
- Modify: `models.py`, `database.py`, `scripts/verify_data.py`
- Test: `tests/services/test_migration_bookmarks.py`, `tests/scripts/test_verify_data.py`

**Interfaces:**
- Produces: `models.ChapterRead(id, user_id BigInteger idx, abbrev String(10), chapter int, first_read_at DateTime default utcnow)` с `UniqueConstraint("user_id","abbrev","chapter")`, `__tablename__ = "chapter_reads"`; `models.ReadingPosition(id, user_id BigInteger unique, abbrev, chapter, verse int default 1, translation String(20), updated_at DateTime default utcnow)`, `__tablename__ = "reading_positions"`; `Bookmark.translation: Mapped[str | None] = mapped_column(String(20), nullable=True)`.

- [ ] **Step 1: Тесты миграции** (`test_migration_bookmarks.py`): на временной SQLite-базе со **старой** схемой `bookmarks` (без `translation`) и тремя строками вызвать `run_migrations()` (монкипатчем указать sentinel-файл `migrations_applied.txt` во временную папку, как в существующих тестах `database`; если таких нет — подменить `_applied_migrations`/`_mark_migration`). Assert: колонка `translation` есть, три старые закладки читаются с `translation IS NULL`; второй вызов `run_migrations()` не падает и не дублирует колонку; ключ `2026-12_bookmarks_translation` записан в sentinel.
- [ ] **Step 2:** `pytest tests/services/test_migration_bookmarks.py -v` → FAIL.
- [ ] **Step 3: Модели** — добавить `ChapterRead`, `ReadingPosition`, `Bookmark.translation` в `models.py` (docstring с «зачем»; уникальные ограничения именованные).
- [ ] **Step 4: Миграция** — в конец `run_migrations()` блок `key = "2026-12_bookmarks_translation"`: если колонки нет (`PRAGMA table_info(bookmarks)`), `ALTER TABLE bookmarks ADD COLUMN translation VARCHAR(20)`; затем `_mark_migration(key)`; лог как у соседних блоков. Бэкфилла нет. Старые блоки не трогать.
- [ ] **Step 5: `verify_data.py`** — в `_METRICS` добавить `chapter_reads` и `reading_positions` (`COUNT(*)`), в `TOLERANT_METRICS` не класть: это допускающие рост метрики из «ни одна не должна уменьшиться» → добавить в `STRICT_METRICS`. Тест в `tests/scripts/test_verify_data.py`: снимок БД без этих таблиц их пропускает; с таблицами — считает; уменьшение → расхождение.
- [ ] **Step 6:** `pytest tests/services/test_migration_bookmarks.py tests/scripts -v` и `ruff check tests` → PASS.
- [ ] **Step 7: Commit** — `feat(db): chapter_reads, reading_positions, bookmarks.translation + миграция`.

---

### Task 2: [OPUS] Сервис отметки «глава открыта»

**Files:**
- Create: `services/reading_service.py`
- Test: `tests/services/test_reading_service.py`
- Modify: `pyproject.toml` (coverage include `services/reading_service.py`)

**Interfaces:**
- Consumes: Task 1 модели; `CounterService.touch(tg_id) -> CounterResult`.
- Produces:
  - `ReadingService.mark_opened(tg_id: int, translation: str, abbrev: str, chapter: int, verse: int = 1) -> CounterResult` — (1) `INSERT … ON CONFLICT DO NOTHING` в `chapter_reads` (`sqlalchemy.dialects.sqlite.insert`), (2) upsert `reading_positions` по `user_id`, (3) `CounterService.touch(tg_id)`; возвращает его `CounterResult`.
  - `ReadingService.chapters_read(tg_id: int) -> int`
  - `ReadingService.read_chapters(tg_id: int, abbrev: str) -> set[int]` (для пометки в сетке глав).

- [ ] **Step 1: Тесты** (пользователь создаётся `UserService.get_or_create`): `test_mark_opened_counts_chapter_once` (3 вызова подряд и 2 через `asyncio.gather` из `tests/helpers/race.py` → `chapters_read == 1`); `test_same_chapter_other_translation_counts_once`; `test_position_upsert` (вторая глава заменяет первую, одна строка на пользователя, `translation`/`verse` обновились); `test_touch_called_each_time` (первый вызов: `streak_grew`; второй в тот же день: `same_day`, дней всё ещё 1); `test_read_chapters_per_book`; `test_unknown_user_returns_empty_result` (touch для несуществующего пользователя не падает, ничего не пишется — `ChapterRead` у несуществующего `tg_id` не создаём).
- [ ] **Step 2:** `pytest tests/services/test_reading_service.py -v` → FAIL.
- [ ] **Step 3:** Реализовать три метода по сигнатурам выше в `services/reading_service.py` (сервис статический, как соседние; без `fastapi`).
- [ ] **Step 4:** тесты → PASS; `ruff check`, `mypy` на файле.
- [ ] **Step 5: Commit** — `feat(reading): ReadingService — отметка главы, позиция, счёт`.

---

### Task 3: [OPUS] `kind` карточки счётчика

**Files:**
- Modify: `services/counter_display.py`
- Test: `tests/services/test_counter_kind.py`

**Interfaces:**
- Produces: `CounterKind = Literal["onboarding", "milestone", "progress"]`; `counter_kind(result: CounterResult, lang: str) -> CounterKind | None` — тот же порядок условий, что в `build_counter_extra`: `not already_explained` → `"onboarding"`; `milestone_reached` с существующим текстом `get_milestone_message(...)` → `"milestone"` (текста нет → `None`, как в боте); `streak_grew` → `"progress"`; иначе `None`. `build_counter_extra` переписать так, чтобы ветки решал `counter_kind` (поведение бота не меняется).

- [ ] **Step 1: Тесты:** таблица случаев `CounterResult` → `kind` (онбординг приоритетнее вехи; веха с известным числом 7 → `"milestone"`; веха с числом без текста, напр. 5 → `None`; рост без вехи → `"progress"`; `same_day` → `None`); `test_build_counter_extra_unchanged` — для тех же входов `build_counter_extra` возвращает прежние `(text, markup, is_onboarding)` (снимок значений до рефакторинга зафиксировать в тесте).
- [ ] **Step 2:** FAIL → **Step 3:** реализовать `counter_kind`, переиспользовать в `build_counter_extra` → **Step 4:** `pytest tests/services -v` PASS.
- [ ] **Step 5: Commit** — `refactor(counter): counter_kind для API и бота`.

---

### Task 4: [OPUS] Закладки: лимит 200, перевод, пересчёт между переводами

**Files:**
- Modify: `services/bookmark_service.py`, `services/bible_service.py`, `locales/{ru,en,es,uk}.yaml`, `handlers/bookmarks.py`, `handlers/search.py` (только если им нужен `max`), `keyboards/bookmarks.py` (только при необходимости)
- Test: `tests/services/test_bookmark_service.py`, `tests/services/test_bible_convert_ref.py`, `tests/handlers/test_bookmark_texts.py`

**Interfaces:**
- Produces:
  - `MAX_BOOKMARKS = 200`.
  - `BookmarkService.add(user_id, abbrev, chapter, verse, translation: str | None = None) -> Bookmark | None` (бот не передаёт → `NULL`; лимит → `None`; существующая — возвращается как есть).
  - `BookmarkService.update_note(user_id: int, bookmark_id: int, note: str | None) -> Bookmark | None` (чужая/несуществующая → `None`).
  - `BibleService.convert_ref(abbrev: str, chapter: int, verse: int, src: str, dst: str) -> tuple[int, int]`: номер в `src` → канонический (обратный поиск по `_versification_map[src]`: ключ `"abbrev ch:v"` → `[ch, v]`; запись, у которой фактический номер совпал, даёт канонический; если несколько канонических указывают на один фактический — неоднозначность, номер как есть) → фактический в `dst` через `_versification_map[dst]`. Нет записи → как есть. `src == dst` → без изменений.
  - Тексты `bookmarks.empty`, `bookmarks.title`, `bookmarks.limit_reached` во всех 4 локалях: «10» → плейсхолдер `{max}`; вызовы `t(...)` в `handlers/bookmarks.py` и `handlers/search.py` передают `max=MAX_BOOKMARKS`.

- [ ] **Step 1: Тесты закладок:** `test_add_stores_translation`; `test_add_without_translation_is_null`; `test_add_duplicate_returns_existing`; `test_limit_200` (200 добавлено, 201-я → `None`; 200-я проходит); `test_update_note_own_and_foreign` (чужой `id` → `None`, заметка не изменилась); `test_max_bookmarks_is_200`.
- [ ] **Step 2: Тесты `convert_ref`** (реальные записи берутся из `data/versification_map.json`; найти скриптом одну запись Псалтири и одну `mt 22:37`/`en_asv`): `src == dst` → без изменений; `en_asv`→перевод без записи возвращает канонический номер; канонический → `dst` с записью даёт её значение; обратная к прямой: `convert_ref(*direct(dst), dst, "en_kjv") == канонический`; неоднозначный обратный случай (найти в карте два ключа с одинаковым значением, если есть; иначе искусственно подменить `BibleService._versification_map` в тесте) → номер как есть; нет записи → как есть.
- [ ] **Step 3: Тест текстов бота:** для каждого из 4 языков `t("bookmarks.title", lang, count=3, max=MAX_BOOKMARKS)` содержит `200` и не содержит `из 10`/`of 10`/`з 10`; то же для `empty` и `limit_reached`; в `handlers/` нет вызова этих ключей без `max` (grep-тест по исходникам).
- [ ] **Step 4:** FAIL → **Step 5:** реализовать (`update_note` — `UPDATE … WHERE id AND user_id`, `rowcount`; затем `get_by_id`); **Step 6:** PASS, `pytest tests/handlers tests/services -v`.
- [ ] **Step 7: Commit** — `feat(bookmarks): лимит 200, перевод закладки, пересчёт номера между переводами`.

---

### Task 5: Поиск с фильтром завета до лимита

**Files:**
- Modify: `services/bible_service.py` (метод `search`)
- Test: `tests/services/test_bible_search.py`

**Interfaces:**
- Produces: `BibleService.search(query: str, translation: str, max_results: int = 200, testament: str | None = None) -> list[dict]` — завет применяется в цикле **до** учёта лимита (книга пропускается, если `_books_meta[abbrev]["testament"] != testament`). Без `testament` — поведение прежнее.

- [ ] **Step 1: Тесты** (нужны загруженные тексты: фикстура `BibleService.load()` один раз на модуль, как в других тестах; если медленно — `scope="module"`): `test_search_min_length` (1 символ → `[]`); `test_search_limit_200` для «и» в `ru_synodal`; `test_testament_applied_before_limit` («и», `testament="ot"`) → ровно 200 и все `abbrev` из ВЗ; `test_testament_nt_small_query` («любовь», `"nt"`) — все из НЗ, число = числу НЗ-стихов в полном поиске без лимита (`max_results=10**6`); `test_no_testament_unchanged` (результат без параметра == прежнему порядку).
- [ ] **Step 2:** FAIL → **Step 3:** реализовать → **Step 4:** PASS, `pytest tests/handlers -v` (бот не сломан).
- [ ] **Step 5: Commit** — `feat(search): фильтр завета до лимита результатов`.

---

### Task 6: API чтения — переводы, книги, глава, настройка перевода

**Files:**
- Create: `api/routers/bible.py`
- Modify: `api/schemas.py`, `api/routers/me.py`, `api/app.py`, `locales/*.yaml` (по необходимости ключи ошибок нет — ошибки кодами), `pyproject.toml`
- Test: `tests/api/test_bible.py`, `tests/api/test_me_settings.py`

**Interfaces:**
- Consumes: `current_user`, `throttle`, `BibleService`, `BookmarkService`, `convert_ref` (Task 4).
- Produces (все под `Depends(throttle)`, префикс `/api`):
  - `GET /bible/translations` → `TranslationsOut{current: str, items: list[TranslationOut{code, name_key}]}`: `BibleService.get_translations_for_lang(user.lang)`, плюс `user.translation`, если из другого языка, — первым. Название — ключ `translation_names.<code>` (фронтенд берёт из локалей: добавить ветку `translation_names` в `export_app_strings`, Task 10).
  - `GET /bible/{translation}/books` → `BooksOut{items: list[BookOut{abbrev, name, testament: "ot"|"nt"|"dc", chapters: int}]}`: `get_books_for_translation`, имя через `get_book_name(abbrev, user.lang)`.
  - `GET /bible/{translation}/{abbrev}/{chapter}` → `ChapterOut{translation, abbrev, book_name, chapter, chapters_in_book, verses: list[str], prev: ChapterRefOut | None, next: ChapterRefOut | None, bookmarks: dict[int, int]}` (`bookmarks`: номер стиха в этой главе → id закладки; закладка с другим `translation` пересчитывается `convert_ref(…, bookmark.translation, translation)`; `NULL` — без пересчёта). `prev/next` — соседние главы в **этом** переводе через границу книги по порядку `get_books_for_translation`; на краях `None`. Заголовок `Cache-Control: private, max-age=300`. **Никаких записей в БД.**
  - `PATCH /me/settings` тело `SettingsIn{translation: str}` → `MeOut`; код из `TRANSLATIONS`, иначе 422; `UserService.set_translation`.
  - Ошибки: перевод вне `TRANSLATIONS`, книга не в переводе, глава вне `1..N` → `NotFound` (404); `chapter` и `abbrev` валидируются (`abbrev` — `Path(max_length=10)`).

- [ ] **Step 1: Тесты API** (фикстуры из `tests/api/conftest.py`, подпись `tests/helpers/signing.py`): translations — список языка пользователя + «чужой» текущий первым; books — `ru_synodal` 66 книг, `ru_desp` только НЗ, `uk_turkoniak` содержит `dc`; chapter — `gn 1` 31 стих, `prev is None`, `next == gn 2`; `gn 50 → next == ex 1`; последняя глава Откровения `next is None`; `test_get_chapter_does_not_write` (счёт строк `chapter_reads`, `reading_positions` и `users.current_streak` до и после = без изменений); закладка в `ru_synodal` на `ps 51:3` показывается в `ru_nrt` на стихе, который даёт `convert_ref`; `NULL`-закладка — без пересчёта; 401 без подписи на каждом эндпоинте; 404 на `xx`/`gn 51`/`gn 0`/`zz_xx` перевод; 422 на нечисловую главу; PATCH settings — смена и сохранение, неизвестный код → 422.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать роутер и схемы (Pydantic-модели в `api/schemas.py`, без `assert isinstance`), подключить в `create_app` с `dependencies=[Depends(throttle)]`; `chapters_read` в `MeOut` добавляется в Task 7.
- [ ] **Step 4:** `pytest tests/api -v --cov` ≥ 90 % `api/*`; `ruff`, `mypy api`.
- [ ] **Step 5: Commit** — `feat(api): переводы, книги, глава, смена перевода`.

---

### Task 7: [OPUS] API: отметка главы, `chapters_read`, онбординг счётчика

**Files:**
- Modify: `api/routers/bible.py`, `api/routers/me.py`, `api/schemas.py`
- Test: `tests/api/test_read.py`

**Interfaces:**
- Consumes: `ReadingService` (Task 2), `counter_kind` (Task 3), `CounterService.mark_explained`.
- Produces:
  - `POST /bible/read` тело `ReadIn{translation, abbrev, chapter: int, verse: int = 1}` → `ReadOut{reading_days: int, kind: "onboarding"|"milestone"|"progress"|None, milestone: int | None, chapters_read: int}`; валидация как у `GET` главы (404 на неизвестное; `verse` ≥ 1 — иначе 422).
  - `MeOut.chapters_read: int` (`ReadingService.chapters_read`), заполняется в `GET /me` и `PATCH /me/settings`.
  - `POST /me/counter/explained` → 204; `CounterService.mark_explained(tg_id)`.

- [ ] **Step 1: Тесты:** первый `POST` → `kind == "onboarding"`, `reading_days == 1`, `chapters_read == 1`; без `explained` повторный `POST` другой главы в тот же день снова `kind == "onboarding"` (флаг ещё не сброшен — так в боте) и `reading_days == 1`; после `POST /me/counter/explained` → `kind == null`; два `POST` одной главы подряд и `asyncio.gather` из двух → `chapters_read == 1`, `reading_days == 1`, оба 200; вехи: выставить `users.current_streak = 6`, `last_activity_date = вчера`, `streak_explained = True` → `kind == "milestone"`, `milestone == 7`; рост без вехи → `"progress"`; `ReadingPosition` обновлена (`abbrev/chapter/translation`); 404/422 на мусор; 401; `GET /api/me` отдаёт `chapters_read`.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать; **Step 4:** PASS.
- [ ] **Step 5: Commit** — `feat(api): POST /bible/read, chapters_read, онбординг счётчика`.

---

### Task 8: API поиска и тем

**Files:**
- Modify: `api/routers/bible.py`, `api/schemas.py`, `api/app.py`
- Create: `api/routers/topics.py`
- Test: `tests/api/test_search.py`, `tests/api/test_topics.py`

**Interfaces:**
- Produces:
  - `GET /bible/search?q=&translation=&testament=` → `SearchOut{total: int, truncated: bool, items: list[SearchHitOut{abbrev, book_name, chapter, verse, text, match_start: int, match_len: int}]}`; `q` 2–100 символов (после `strip`), `testament ∈ {ot, nt}` или пусто; `translation` по умолчанию — перевод пользователя; `truncated = total >= 200`; вызов `await asyncio.to_thread(BibleService.search, q, translation, 200, testament)`; `match_start` — позиция первого вхождения в `text.lower()`; HTML не отдаётся.
  - `GET /topics` → `list[TopicOut{id, emoji, name}]` (`TopicService.get_topics(user.lang)`).
  - `GET /topics/{id}` → `TopicDetailOut{id, emoji, name, intro, verses: list[TopicVerseOut{abbrev, book_name, chapter, verse, text}]}` в переводе пользователя; неизвестная тема → 404.

- [ ] **Step 1: Тесты:** «любовь» в `ru_synodal` → результаты содержат подстроку регистронезависимо, `match_start` указывает на неё; `q` из 1 символа и из 101 → 422; «и» → `total == 200`, `truncated`; «и» + `testament=ot` → 200 результатов, все из ВЗ; перевод `ru_desp` + `testament=ot` → пусто, не ошибка; неизвестный перевод → 404; поиск не блокирует цикл: тест подменяет `BibleService.search` функцией с `time.sleep(0.3)` и параллельно получает `GET /api/health` за < 0.2 с; темы: 12 тем, язык берётся от пользователя; `GET /topics/anxiety` — стихи в его переводе, для `ru_nrt` номер псалма идёт через карту (сравнить с `TopicService.get_topic` напрямую); 404 на неизвестный `id`; 401.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать → **Step 4:** PASS, покрытие ≥ 90 %.
- [ ] **Step 5: Commit** — `feat(api): поиск и темы`.

---

### Task 9: [OPUS] API закладок

**Files:**
- Create: `api/routers/bookmarks.py`
- Modify: `api/schemas.py`, `api/app.py`
- Test: `tests/api/test_bookmarks.py`

**Interfaces:**
- Consumes: `BookmarkService` (Task 4), `BibleService.convert_ref`, `get_verse`.
- Produces: `BookmarkOut{id, abbrev, book_name, chapter, verse, translation: str | None, note: str | None, text: str | None, created_at}` — номер и текст в **текущем переводе пользователя** (пересчёт `convert_ref(…, b.translation, user.translation)` только если `b.translation` не `NULL` и отличается; `text = None`, если стиха нет).
  - `GET /bookmarks` → `{items: list[BookmarkOut], total: int, max: int}` (`list_for_user(limit=MAX_BOOKMARKS)`, свежие сверху).
  - `POST /bookmarks` тело `BookmarkIn{translation, abbrev, chapter, verse, note: str | None (≤ 500)}` → 201 `BookmarkOut`; стих должен существовать в `translation` (иначе 404); дубль → 200 с существующей; лимит → `LimitExceeded(MAX_BOOKMARKS)` (409 `limit_exceeded`); заметка при создании сохраняется через `update_note`.
  - `PATCH /bookmarks/{id}` тело `{note: str | None}` (≤ 500, иначе 422) → `BookmarkOut`; чужая → 404.
  - `DELETE /bookmarks/{id}` → 204; чужая → 404.

- [ ] **Step 1: Тесты:** создать/получить/изменить заметку/удалить; дубль не создаёт вторую строку; 201-я закладка → 409 `limit_exceeded`, `detail == "200"`; заметка 501 символ → 422; закладка пользователя A: GET/PATCH/DELETE от B → список пуст/404/404 и запись цела; закладка, созданная в `ru_synodal` (Псалом), в списке при `user.translation = ru_nrt` имеет пересчитанные номер и текст (сверить с `convert_ref` и `get_verse`); старая (`translation NULL`, вставлена напрямую в БД) — номер как есть; стих вне главы (`gn 1:999`) → 404; `translation` вне `TRANSLATIONS` → 422/404; `Cache-Control` не нужен.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать → **Step 4:** PASS; `ruff`, `mypy`.
- [ ] **Step 5: Commit** — `feat(api): закладки CRUD`.

---

### Task 10: Локали, контракт типов, документация API

**Files:**
- Modify: `locales/{ru,en,es,uk}.yaml`, `services/i18n.py`, `webapp/openapi.json`, `webapp/src/api/schema.d.ts`
- Test: `tests/api/test_i18n.py` (существующий паритет ключей), `tests/api/test_openapi_contract.py`

**Interfaces:**
- Produces: ветка `app.bible.*` во всех 4 локалях (минимум: `title`, `search_placeholder`, `topics`, `bookmarks_row` (`{count}`), `ot`, `nt`, `dc_title`, `chapters_one/few/many/other` (`{count}`; en/es — `one`/`other`), `choose_chapter`, `translation`, `font_size`, `prev`, `next`, `verse_add_bookmark`, `verse_remove_bookmark`, `verse_copy`, `verse_share`, `note_placeholder`, `note_save`, `copied`, `bookmark_saved`, `bookmark_limit` (`{max}`), `bookmarks_empty_hint`, `search_found` (`{count}`), `search_truncated`, `search_empty`, `search_min`, `translation_missing_book`, `counter_progress_toast`); `export_app_strings` дополнительно отдаёт ветки `counter` и `translation_names` (фронтенд строит карточку счётчика по тем же ключам, что бот).

- [ ] **Step 1:** Дописать ключи во все 4 локали (русский — эталон; `uk` — основной язык по умолчанию). Тест `test_i18n.py` уже падает при расхождении наборов ключей — расширить: `counter.*` и `translation_names.*` присутствуют в ответе `/api/i18n/{lang}`.
- [ ] **Step 2:** `export_app_strings`: `for root in ("app", "faq", "counter", "translation_names")`; убедиться, что `/api/i18n/*` ответ не раздувается (тест на размер < 60 КБ).
- [ ] **Step 3:** `venv/bin/python scripts/export_openapi.py > webapp/openapi.json && (cd webapp && pnpm gen:api)`; `pytest tests/api/test_openapi_contract.py -v` → PASS.
- [ ] **Step 4: Commit** — `feat(i18n,api): ключи app.bible.*, ветки counter и translation_names, контракт типов`.

---

### Task 11: Фронтенд — долги этапа 0

**Files:**
- Modify: `webapp/src/api/client.ts`, `webapp/src/i18n/useT.ts`, `webapp/src/app/theme.css` / `tokens.css`, `docs`: `HANDOFF.md`, `DEPLOY.md`
- Test: `webapp/src/api/client.test.ts`, `webapp/src/i18n/useT.test.tsx`

- [ ] **Step 1: Тесты:** `apiFetch` — 204 возвращает `undefined` без исключения; не-JSON тело 200 → `ApiError(…, 'invalid_response')`; `fetch` бросает `TypeError` (офлайн) → `ApiError(0, 'network')`; `useT` — до загрузки `me` словарь не запрашивается (нет запроса `uk`, нет мигания): `t()` возвращает пустую строку, а не `[key]`, пока `me` не загружен; затем один запрос словаря на язык пользователя.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать (`useQuery` словаря с `enabled: !!me`; `ready` для экранов). Светлая тема: `--color-text-muted` отличается от `--color-accent` (пара с контрастом ≥ 4,5:1 к фону, записать в `webapp/DESIGN.md`).
- [ ] **Step 4:** В `HANDOFF.md` и `DEPLOY.md` задокументировать особенность sentinel (после первого нового пользователя рестарт перезаписывает sentinel — тревога «база опустела» теряется); `verify_persistence` не менять.
- [ ] **Step 5:** `pnpm lint && pnpm exec tsc --noEmit && pnpm test` → PASS. **Commit** — `fix(webapp): 204/офлайн в apiFetch, мигание языка, контраст muted; docs: sentinel`.

---

### Task 12: Фронтенд — данные и чистая логика

**Files:**
- Create: `webapp/src/api/{bible,topics,bookmarks}.ts`, `webapp/src/screens/bible/lib/{plural.ts,highlight.ts,nav.ts,counterText.ts,fontSize.ts}` и `.test.ts` для каждого
- Modify: `webapp/src/api/me.ts` (`useUpdateTranslation`)

**Interfaces:**
- Produces (хуки поверх `apiFetch` с типами из `schema.d.ts`): `useTranslations()`, `useBooks(translation)`, `useChapter(translation, abbrev, chapter)` (`staleTime` 5 мин), `prefetchChapter(qc, …)`, `useMarkRead()` (мутация `POST /api/bible/read`), `useSearch(q, translation, testament)` (с `enabled: q.length >= 2`), `useTopics()`, `useTopic(id)`, `useBookmarks()`, `useAddBookmark()`, `useUpdateNote()`, `useRemoveBookmark()`, `useExplainCounter()`, `useUpdateTranslation()` (инвалидирует `['me']`, главы, закладки).
- Чистые функции: `pluralKey(lang: string, n: number): 'one'|'few'|'many'|'other'` (`Intl.PluralRules`), `splitHighlight(text: string, start: number, len: number): [string, string, string]`, `adjacentChapter(books: Book[], abbrev: string, chapter: number, dir: 1 | -1): {abbrev: string; chapter: number} | null` (через границу книги, на краях `null`), `counterCardText(t: TFn, kind, days, milestone): string` (по ключам `counter.onboarding`, `counter.milestones.<n>`, `counter.donate_addendum`, `counter.daily_progress`; HTML-теги `<b>` убираются), `FONT_STEPS = [15, 17, 19, 22]` и `loadFontStep()/saveFontStep()` (`localStorage`).

- [ ] **Step 1: Тесты (vitest):** склонение «глав» для `ru` (1, 2, 5, 11, 21, 22, 25), `uk` (то же), `en`/`es` (1 и 2); `splitHighlight` — совпадение в начале, середине, конце, пустое (`len 0`); `adjacentChapter` — Бытие 50 → Исход 1, Исход 1 → Бытие 50, первая глава первой книги `prev = null`, последняя `next = null`, перевод без ВЗ (`books` начинается с `mt`) → `mt 1`, `prev = null`; `counterCardText` — `onboarding` убирает теги, `milestone` содержит `donate_addendum`; font step по умолчанию 1 и сохраняется.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать; **Step 4:** `pnpm test` PASS. **Commit** — `feat(webapp): хуки Библии и чистая логика (склонение, подсветка, соседние главы)`.

---

### Task 13: Фронтенд — главный экран «Библия»

**Files:**
- Create: `webapp/src/screens/bible/BibleHome.tsx` (+ `.test.tsx`), стили рядом
- Modify: `webapp/src/screens/Bible.tsx` (становится роутером вложенных экранов), `webapp/src/app/router.tsx` (`/bible/*`)

**Interfaces:**
- Consumes: хуки Task 12. Маршруты: `/bible` (главный), `/bible/book/:abbrev`, `/bible/read/:abbrev/:chapter` (query `v` — стих для подсветки), `/bible/search`, `/bible/topic/:id`, `/bible/bookmarks`.

- [ ] **Step 1: Тест RTL (MSW):** порядок сверху вниз — заголовок, поле поиска, лента тем (12 карточек, эмодзи), строка «Мои закладки (N)», переключатель ВЗ/НЗ, список книг (номер, название, «N глав» с правильным склонением); `dc`-книги — в конце ВЗ под подзаголовком, только когда они есть; в переводе без ВЗ сегмент «Ветхий» неактивен, выбран «Новый»; тап по книге → `/bible/book/gn`; тап по полю поиска → `/bible/search`; тап по теме → `/bible/topic/<id>`; зоны ≥ 44 px (проверка `min-height` через стиль).
- [ ] **Step 2:** FAIL → **Step 3:** реализовать по макету (палитра и токены из `tokens.css`, без картинок: градиент + эмодзи); **Step 4:** PASS, `pnpm lint`.
- [ ] **Step 5: Commit** — `feat(webapp): главный экран Библии`.

---

### Task 14: Фронтенд — сетка глав и экран чтения

**Files:**
- Create: `webapp/src/screens/bible/{BookGrid.tsx,Reader.tsx,ReaderBar.tsx,TranslationPicker.tsx,CounterCard.tsx}` и тесты
- Modify: `webapp/src/screens/Bible.tsx`

**Interfaces:**
- Consumes: `useChapter`, `prefetchChapter`, `useMarkRead`, `adjacentChapter`/`prev`/`next` из ответа, `useUpdateTranslation`, Telegram `BackButton` и `HapticFeedback` из SDK (с безопасным фолбэком вне Telegram, как в `telegramTheme.ts`).

- [ ] **Step 1: Тесты:** сетка — N кнопок по числу глав; прочитанные отмечены, если получение отметок реализовано дёшево (иначе не делать и убрать из тестов — решение исполнителя из дизайна); экран чтения — каждый стих отдельной строкой, номер слева; нижняя панель «‹ Бытие 1 ▴ ›»; стрелка «›» на `gn 50` ведёт на `ex 1`; на первой главе первой книги «‹» неактивна; **`POST /api/bible/read` уходит ровно один раз на показ главы** (перерисовки и переключение шрифта не повторяют; смена главы — новый запрос; при ошибке запроса экран продолжает читаться); при показе подгружается следующая глава (`GET`), без `POST`; переход с `?v=16` прокручивает к стиху 16 и подсвечивает; «Aa» меняет размер и сохраняет шаг; смена перевода вызывает `PATCH /me/settings`, перерисовывает главу, а если книги нет в новом переводе — переход на `/bible` с подсказкой `translation_missing_book`; карточка счётчика: `kind: "onboarding"` → карточка и после закрытия `POST /me/counter/explained`; `milestone` → карточка без кнопки доната; `progress` → короткое уведомление; `null` → ничего.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать (отметку шлёт эффект с зависимостью `[translation, abbrev, chapter]` и защитой от двойного вызова StrictMode по ключу главы); `BackButton` — назад к сетке/списку. **Step 4:** PASS.
- [ ] **Step 5: Commit** — `feat(webapp): сетка глав, чтение, отметка «глава открыта», карточка счётчика`.

---

### Task 15: Фронтенд — шторка стиха и закладки

**Files:**
- Create: `webapp/src/screens/bible/{VerseSheet.tsx,BookmarksScreen.tsx}` и тесты
- Modify: `webapp/src/screens/bible/Reader.tsx`

**Interfaces:**
- Consumes: `useAddBookmark`, `useUpdateNote`, `useRemoveBookmark`, `useBookmarks`, `build_share_url`-эквивалент `https://t.me/share/url?url=<ссылка на бота>&text=<текст>` с `encodeURIComponent` (пробелы `%20`, `+` сохраняется), `HapticFeedback.notificationOccurred('success')`.

- [ ] **Step 1: Тесты:** долгое нажатие (≥ 500 мс, без сдвига) на стих открывает шторку и подсвечивает его; обычный тап и скролл шторку не открывают; «В закладки» → `POST /api/bookmarks` с `translation` текущего перевода и номерами стиха, кнопка неактивна, пока запрос идёт (двойной тап — один запрос), у стиха появляется 🔖, вызывается haptic; заметка > 500 символов не отправляется (счётчик `n/500`); «Убрать из закладок» → `DELETE`; «Копировать» → `navigator.clipboard.writeText("<ссылка> — <текст>")` и подсказка `copied`; «Поделиться» → правильно закодированный URL; `409 limit_exceeded` → сообщение `bookmark_limit` с числом 200 из `detail`, не падение; экран «Мои закладки»: ссылка, текст, заметка; открыть → `/bible/read/<abbrev>/<chapter>?v=<verse>`; изменить заметку; удалить; пустой список — подсказка про долгое нажатие.
- [ ] **Step 2:** FAIL → **Step 3:** реализовать; **Step 4:** PASS. **Commit** — `feat(webapp): шторка стиха и закладки`.

---

### Task 16: Фронтенд — поиск и тема

**Files:**
- Create: `webapp/src/screens/bible/{SearchScreen.tsx,TopicScreen.tsx}` и тесты

- [ ] **Step 1: Тесты:** поиск — запрос уходит через ~350 мс после последнего ввода (fake timers; быстрый набор «любовь» даёт один запрос), `< 2` символов — запрос не уходит, подсказка `search_min`; чипы «Вся Библия / Ветхий / Новый» меняют `testament`; результат: «Иоанна 3:16», текст с подсвеченным совпадением (`<mark>` из `splitHighlight`), сверху `search_found`; `truncated` → `search_truncated`; пусто → `search_empty`; тап → `/bible/read/jo/3?v=16`; тема — название, вступление, стихи; тап по стиху → его глава с `?v=`; `ApiError` показывается как сообщение об ошибке с «Повторить».
- [ ] **Step 2:** FAIL → **Step 3:** реализовать; **Step 4:** PASS. **Commit** — `feat(webapp): поиск и экран темы`.

---

### Task 17: E2E, документация, финальные проверки

**Files:**
- Create: `webapp/e2e/bible.spec.ts`
- Modify: `scripts/e2e_server.py` (если нужна подстановка пользователя с языком `ru`/переводом `ru_synodal`), `webapp/e2e/fixtures.ts`, `CLAUDE.md`, `HANDOFF.md`, `DEPLOY.md`, `.env.example` (только если появились переменные — ожидается нет)

- [ ] **Step 1: E2E (светлая и тёмная, 375×812), один сценарий и проверки:** открыть Бытие 1 → прокрутить → долгое нажатие на стих → «В закладки» с заметкой → «Мои закладки» показывает её → вернуться → найти «любовь» → открыть результат → стих подсвечен; **глава засчитана один раз при двух открытиях** (через `GET /api/me` — `chapters_read == 1`, `reading_days == 1`); на Бытие 50 стрелка «›» открывает Исход 1; смена перевода с главой, которой нет; карточка онбординга показана один раз.
- [ ] **Step 2:** Прогнать всё: `venv/bin/python -m pytest -q --cov --cov-fail-under=90`, `ruff check api services/errors.py tests` (+ новые файлы сервисов), `mypy api services/errors.py services/reading_service.py`, `cd webapp && pnpm lint && pnpm exec tsc --noEmit && pnpm test && pnpm build && pnpm e2e`. Все зелёные; фактические числа записать в `HANDOFF.md`.
- [ ] **Step 3: Документы:** `CLAUDE.md` — новые таблицы и колонка, `ReadingService`, `counter_kind`, `convert_ref`, лимит закладок 200 (бот), роутеры `api/routers/{bible,topics,bookmarks}.py`, правило «GET главы без побочных эффектов», структура `webapp/src/screens/bible/`; `HANDOFF.md` — состояние этапа 1, что проверено/нет, следующий шаг (этап 2); `DEPLOY.md` — перед выкладкой этапа 1: бэкап, `verify_data.py snapshot`, после — `compare` (новые таблицы пусты до первого чтения, это норма).
- [ ] **Step 4:** Проверить, что ни один тест и скрипт не трогает настоящий `bot.db` (`git status` чист от `*.db`).
- [ ] **Step 5: Commit** — `test(e2e): сценарий Библии; docs: этап 1`. Затем — финальное ревью всей ветки на **Opus 5.5** (чтение больших текстов: время ответа `GET` главы Псалма 118 и первой загрузки; поиск из памяти: нагрузка при 10 параллельных запросах «и»), `superpowers:requesting-code-review`.

---

## Самопроверка покрытия дизайна

| Пункт дизайна | Задача |
|---|---|
| `chapter_reads`, `reading_positions`, `bookmarks.translation` + миграция, `verify_data` | 1 |
| Отметка главы, `ON CONFLICT DO NOTHING`, позиция, `touch` на каждой отметке | 2, 7 |
| `kind` карточки счётчика, `explained`, `chapters_read` | 3, 7 |
| Закладки: перевод, лимит 200, «10» → `{max}` в 4 локалях, пересчёт между переводами, заметка | 4, 9 |
| Поиск: `to_thread`, фильтр завета до лимита, `truncated` | 5, 8 |
| API: переводы, книги, глава (без побочных эффектов), `PATCH /me/settings`, темы | 6, 8 |
| Контракт типов, ключи `app.bible.*`, ветки `counter`/`translation_names` | 10 |
| Долги этапа 0 (`useT`, контраст, `apiFetch`, sentinel в документах) | 11 |
| Экраны: главная, сетка, чтение, шторка, закладки, поиск, тема, карточка счётчика | 12–16 |
| E2E по сценарию дизайна, документы, финальное ревью Opus | 17 |

Решения исполнителя из дизайна: пометка прочитанных глав в сетке (Task 14, убрать, если усложняет), сегмент без книг (Task 13: неактивен), подсказка при отсутствии книги в переводе (Task 14).
