# PROJECT_MAP — Bible Way bot

Compact architecture map. Source: `graphify-out/` (graph refreshed at `45435b7`, 2026-12-18)
plus targeted `graphify def/callees/outline` lookups. Details live in `CLAUDE.md`; this file is the index.

## 1. Entry points & routing

**Process start — `main.py:main()`**
`init_db()` → `run_migrations()` → `verify_persistence()` → `*Service.load()` (Bible, Topic, Plan, Prayer
into class-level caches) → `AlertService.init(bot)` → `dp.update.outer_middleware(AnalyticsMiddleware())`
(`main.py:72`) → 21× `dp.include_router(...)` → `setup_scheduler(bot)` → `dp.start_polling(drop_pending_updates=True)`.

**Router order (first match wins):**
1. `reply_menu` — exact-label text of the persistent reply keyboard; global FSM escape.
2. `feedback`, `donate` — own FSM text input, must precede catch-alls.
3. `start, menu, help, settings, read, verse, topics, pray, prayer_notifications, prayer_favorites,
   bookmarks, notifications, cabinet, search, plan, ai_pastor`.
4. `chatid` — `F.forward_origin`, before freetext.
5. `freetext` — last; strike-escalating catch-all (`handle_freetext`, `reset_strikes`).

**Commands** — `set_bot_commands()` in `main.py`; handlers `cmd_start` (`handlers/start.py`), `cmd_menu`,
`cmd_help`, `cmd_chatid`.

**Callback queries** — `router.callback_query(F.data.startswith("<prefix>:..."))` per handler module;
shapes built in `keyboards/<feature>.py`. Prefix → analytics category in `_CALLBACK_CATEGORY`
(`services/analytics_service.py`). New prefix = edit keyboard + handler + that dict.

**FSM states** (all in `MemoryStorage`, lost on restart):
| StatesGroup | File | Purpose |
|---|---|---|
| `FeedbackState` | `handlers/feedback.py:22` | idea / bug / review / question text |
| `DonateState` | `handlers/donate.py:30` | custom Stars amount |
| `SearchState` | `handlers/search.py:33` | query → scope → results |
| `AIPastorState` | `handlers/ai_pastor.py:24` | question to Gemini |

**Background entry — `services/scheduler.py`** (two APScheduler cron jobs, every minute, `misfire_grace_time=30`):
`send_daily_verses()` (:301) only selects recipients (verse, plan, prayer) and hands them to a background
task `_send_all()` (:424); each push goes through `_deliver()` (one retry on RetryAfter, unsubscribe on Forbidden).
`_maintenance()` (:397): `AnalyticsService.flush()` → `_health_check()` → reports, cleanups.

## 2. Data flow

```
Telegram update
  → AnalyticsMiddleware (outer): throttle (in-mem) · record category · UserService.start_update_cache()
                                 · exception → AlertService.alert_error() · reset_strikes()
  → Router (first match) → handler (thin)
      → UserService.get(tg_id)            # per-update cache, 1st call hits SQLite
      → Service(s):
          BibleService   — in-memory list[Book] from data/bibles/*.json (no DB)
          PlanService    — YAML plans in memory + PlanProgress rows (SQLite)
          BookmarkService / PrayerFavoriteService — Bookmark / PrayerFavorite rows
          CounterService / PrayerCounterService  — User counter columns
          AIPastorService — Gemini + AIRequest/AIConsent rows
      → keyboards/<f>.py (InlineKeyboardMarkup) + t("key", lang) (locales/*.yaml)
  → message.answer / callback.message.edit_text → Telegram
```

- **Bible texts**: read-only, never in SQLite. Books aligned by index via `_book_order` from `data/books.yaml`;
  always `abbrev → get_book_index`. Search = linear scan of one translation in RAM (`BibleService.search`,
  capped at 200 hits).
- **Users**: `UserService.get_or_create` (`services/user_service.py:81`) on `/start`; every writer must call
  `UserService.forget(tg_id)`. `User.lang` (UI) ≠ `User.translation` (Bible).
- **Reading plans**: `PlanService` mixes YAML content (memory) and `PlanProgress` (DB). Push path:
  scheduler → `_send_plan_to_user()`; interactive path: `handlers/plan.py` (`activate_plan`, `mark_done`, ...).
- **Bookmarks**: `handlers/bookmarks.py` → `BookmarkService` (count / list paginated / toggle) → `Bookmark`.
- **Writes**: `async_session` from `database.py`; SQLite in WAL, `busy_timeout=5000`.

## 3. God nodes (highest blast radius)

| # | Node | Degree | Why it is risky |
|---|---|---|---|
| 1 | `t()` — `services/i18n.py` | 247 | Bridges 34 communities (betweenness 0.43). Signature/format change hits every screen; missing key shows `[key]` silently. |
| 2 | `UserService` — `services/user_service.py` | 78 | Touched by every handler + middleware + scheduler. Cache/forget contract: a write without `forget()` = stale data in the same update. |
| 3 | `BibleService` — `services/bible_service.py` | 54 | Owns index alignment of 7 translations; read, search, verse-of-day, bookmarks, plans, keyboards all depend on it. |
| 4 | `PlanService` — `services/plan_service.py` | 33 | Shared by handlers/plan, notifications hub, scheduler pushes, menu/cabinet text. |
| 5 | `build_menu_text()` — `services/menu_text.py` | 25 | Main-menu screen reached from start, menu, reply_menu, freetext, many "back" buttons. |

Runners-up: `get_bot_username()` (23), `AnalyticsService` (22), `User` model (21), `BookmarkService` (20).
Before changing any of these: `graphify affected <name>`.

## 4. Risk zones & duplication

**Duplication (verified in code)**
- ~~Share URL built 3×~~ — fixed: `handlers/verse.py` and `services/menu_text.py` `_build_share_url`
  now only compose text and delegate encoding to `services/share.build_share_url`.
- **`_refresh_source_screen` ×2** — `handlers/bookmarks.py:154` and `handlers/prayer_favorites.py:163`,
  same "re-render the screen I came from" idea with `return_to` string switches.
- **Pagination ×2** — `_show_bookmarks_page` (`bookmarks.py:33`) vs `_show_favorites_page`
  (`prayer_favorites.py:38`): same count → empty → list(limit/offset) → edit_text shape.
- **User/lang fallback boilerplate** — `user.lang if user else DEFAULT_LANG` appears **80×** in
  handlers/services, often followed by the translation fallback. Candidate for one `UserService` helper.

**Layering violations (against CLAUDE.md rules)**
- `handlers/bookmarks.py:179` imports private `_build_verse_keyboard`, `_build_share_text`,
  `_build_share_url`, `_strip_html` from `handlers.verse` (function-local import to dodge a cycle).
- Handler → handler imports: `bookmarks → verse` (`show_verse_of_day`, ...), `prayer_favorites → pray`
  (`render_topic_prayer`, `show_pray`), `reply_menu → freetext` (`reset_strikes`). No import cycles detected
  by the graph, only because of the deferred imports.

**Heavy / risky paths**
- **Scheduler sends** (`scheduler.py:424 _send_all`): skipped-tick risk fixed in PR #14 (sending is now a
  background task). Sends are still sequential with no pacing; Telegram's ~30 msg/s limit is handled only
  reactively via one `TelegramRetryAfter` retry.
- **Search** (`bible_service.py:517`): full scan of ~31k verses per query with `.lower()` per verse;
  `_compute_counts` then filters results twice by testament. Fine for one process, CPU-bound in the event loop.
- **Reports** (`analytics_service.py:239 _build_report`): several separate `COUNT` queries per report;
  daily only, acceptable.
- **In-process state** (single replica only): FSM, throttle, analytics buffer, alert dedup, freetext strikes,
  user cache. A second replica double-sends every push.

**Low-cohesion modules (split candidates per graph)**
- `handlers/search.py` (cohesion 0.07, 18 handlers + helpers), `handlers/feedback.py` (0.07),
  `handlers/notifications.py` (0.06, 27 nodes incl. time pickers for 3 features).

**Not checked**: `UserService` has 42 INFERRED graph edges (mostly from `handlers/ai_pastor.py`); they look
right but were not verified one by one. No tests exist, so every item above is unguarded by CI.
