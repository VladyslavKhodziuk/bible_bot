# Этап 3 «Планы» — подробный план

Ветка: `feature/mini-app-stage-1-bible`. **План и ревью — Opus, разработка — Sonnet** (решение владельца 2026-12-19). Ревью на Opus — сразу после задач 1 и 3 (схема/миграция и рассылка, самое рискованное по данным) и в конце по всей ветке этапа.

Скиллы: `ponytail:ponytail`, TDD; бэкенд — `python-best-practices`, `code:sql`, `ai:telegram-bots` (рассылка); фронтенд — `telegram-mini-app-skill` (MainButton, popup, haptics), `web:react-next`. Тесты — только изменённого кода; полный прогон один раз в конце.

## Решения владельца (2026-12-19)

- Отметка дня плана в Mini App **засчитывает «день со Словом»**, как в боте (`CounterService.touch`, +1 в сутки максимум).
- День можно отметить **сразу**, без открытия глав (как в боте).
- История и «Пройти снова» — **не на этапе 3**, позже в Профиле (этап 5).
- Лимит — 3 активных плана (дизайн).

## Решения исполнителя (Opus, проверить при ревью)

- **Фильтры «Короткие ≤ 14 дней»** из дизайна дают пустой список: самый короткий план — 31 день (`proverbs_31` 31, `life_of_jesus` 40, `psalms_30` 150, `nt_30` 260, `bible_year` 365). Граница — **≤ 45 дней** = «Короткие».
- **Бот до этапа 8 работает с «текущим» планом** = активный, тронутый последним (`updated_at` desc, `id` desc). Бот больше **не бросает остальные планы** при запуске нового (иначе запуск плана в боте молча завершил бы планы из Mini App).
- **Объединённый пуш:** если у пользователя ≥ 2 плана в одну минуту — одно сообщение: блок на каждый план (название, день, чтения), кнопки `📖 <план>` → `plan:open:<progress_id>` (делает план текущим и открывает экран плана в боте). Пуш с одним планом — как сейчас, кнопки `plan:read:<idx>` без изменений.

## Главный риск: бот рассчитан на один активный план

`PlanService.get_active` и 9 методов делают `scalar_one_or_none()` по `status == "active"`. При двух активных строках бот падает с `MultipleResultsFound` на любом экране плана, в центре уведомлений и в `_unsubscribe` планировщика. `activate` переводит все прочие в `abandoned`. Задача 2 закрывает это до появления API.

## Задача 1 — схема и миграция (Sonnet → ревью Opus сразу)

Файлы: `models.py`, `database.py` (`run_migrations`), `tests/test_migrations.py` (или существующий тест миграций — найти `grep -rn run_migrations tests`).

- `PlanProgress.updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)` — «последнее касание» (запуск, отметка дня, смена уведомления, чтение в режиме плана, `plan:open`).
- Частичный уникальный индекс «один активный экземпляр плана»: в `__table_args__` `Index("uq_plan_progress_active", "user_id", "plan_id", unique=True, sqlite_where=text("status = 'active'"))` — свежая БД получит его из `create_all`.
- Миграция `2026-12_plan_progress_updated_at` по образцу `2026-12_bookmarks_translation` (PRAGMA → `ALTER TABLE plan_progress ADD COLUMN updated_at DATETIME`), бэкфилл `UPDATE plan_progress SET updated_at = COALESCE(last_completion_date, started_at) WHERE updated_at IS NULL`.
- Миграция `2026-12_plan_progress_active_unique`: сначала `SELECT user_id, plan_id FROM plan_progress WHERE status='active' GROUP BY 1,2 HAVING COUNT(*) > 1`; если дубли есть — **индекс не создавать, данные не трогать**, `AlertService.alert_error("migration_plan_dupes", …)` и лог, ключ миграции не записывать (повторит при следующем старте). Иначе `CREATE UNIQUE INDEX IF NOT EXISTS … WHERE status = 'active'`.
- Тесты: старая схема без колонки → после `run_migrations` колонка есть и заполнена; повторный запуск — no-op; дубли → индекса нет, строки целы, алерт вызван; `verify_data.py snapshot/compare` не ломается (метрики планов те же).
- Коммит: `feat(db): plan_progress.updated_at и уникальный активный план`.

## Задача 2 — `PlanService` под несколько планов (Sonnet)

Файлы: `services/plan_service.py`, `tests/services/test_plan_service.py` (новые тесты; существующие тесты бота не ломать), вызовы в `handlers/plan.py`, `handlers/notifications.py`, `services/scheduler.py`.

- `MAX_ACTIVE_PLANS = 3`.
- `list_active(user_id) -> list[PlanProgress]` — `updated_at` desc, `id` desc.
- `get_active(user_id)` — **первый из `list_active`** (не падает при нескольких). Комментарий: «бот до этапа 8 работает с текущим планом».
- `get_progress(user_id, progress_id) -> PlanProgress | None` — с проверкой владельца (`user_id` в WHERE; чужой → `None` → в API 404, не 403, чтобы не раскрывать существование).
- `activate(user_id, plan_id)`: неизвестный `plan_id` → `NotFound`; тот же план уже активен → `Conflict`; активных ≥ 3 → `LimitExceeded(3)`; иначе новая строка. **Остальные не бросает.** `IntegrityError` от уникального индекса (гонка двух запусков) → `Conflict`.
- Методы бота с `scalar_one_or_none()` по активному (`abandon`, `mark_day_complete`, `set_notification_time`, `toggle_notification`, `advance_reading_index`, `reset_reading_index`, `set_reading_index`, `can_complete_today`, проверка в `resume`) получают необязательный `progress_id: int | None = None`: `None` → текущий план (`get_active`), число → `get_progress` с проверкой владельца. Общий приватный хелпер выборки — один, не копировать запрос 9 раз.
- `resume` (бот): вместо «нет ли активного» — лимит и дубль плана, как в `activate`.
- `disable_all_notifications(user_id)` — выключить пуши **всех** планов; `_unsubscribe` в `scheduler.py` зовёт его вместо `toggle_notification(tg_id, False)`.
- Каждая запись в строку плана ставит `updated_at = utcnow()`; `touch(user_id, progress_id)` — только `updated_at` (для `plan:open` и «Продолжить чтение»).
- Бот: `handlers/plan.py` при запуске нового плана (`plan:activate:`) ловит `LimitExceeded`/`Conflict` и показывает алерт (новые ключи `plan.limit_alert`, `plan.already_active_alert` в 4 локали). Экран «сменить план» (`plan:change_yes`) бросает **текущий** план и запускает новый — как раньше.
- Тесты: лимит 3 и 4-й → `LimitExceeded`; повтор плана → `Conflict`; бот-методы при двух активных работают с тронутым последним; `progress_id` чужого → `None`/без изменений; отметка дня дважды за день → `already_today` на конкретный `progress_id`, другой план в тот же день отмечается; `disable_all_notifications` гасит все; `get_active` без активных → `None`.
- Коммит: `refactor(plans): несколько активных планов, бот — текущий план`.

## Задача 3 — рассылка: объединение пушей (Sonnet → ревью Opus сразу)

Файлы: `services/scheduler.py`, `handlers/plan.py` (`plan:open:<id>`), `tests/test_scheduler*.py` (найти существующий).

- `_send_all`: `plan_rows` сгруппировать по `user.tg_id` (порядок — как пришли). Одна строка → `_send_plan_to_user` без изменений. ≥ 2 → `_send_plans_to_user(bot, user, progresses)`: блоки `plan.push_title` + nudge + `plan.push_today` + `plan.push_reading` на каждый план через пустую строку; кнопки `📖 {plan_name}` → `plan:open:{progress.id}`, затем `plan.menu_button`. Один `_deliver` → одна попытка доставки, одна отписка при блокировке.
- `plan:open:<id>`: `PlanService.touch(user, id)` (чужой/неактивный → алерт «план не найден»), потом показать экран плана как `F.data == "plan"`. Префикс `plan` уже в `_CALLBACK_CATEGORY`.
- Длина сообщения: 3 плана × чтения `bible_year` (до ~4 глав) — далеко от 4096, проверить тестом на худший план.
- Тесты (подменённый `Bot`, как в существующих тестах планировщика): 2 плана в одну минуту → 1 `send_message`, в тексте оба названия, кнопки с обоими `progress_id`; 2 плана в разные минуты → по одному пушу; план, отмеченный сегодня, не входит в объединённый; `TelegramForbiddenError` → все планы `notification_enabled=False`.
- Коммит: `feat(scheduler): один пуш на несколько планов в одну минуту`.

## Задача 4 — API планов (Sonnet)

Файлы: `api/routers/plans.py`, `api/schemas.py`, `api/app.py` (роутер без `throttle`, кроме `complete-day`/`start` — уточнить у владельца), `tests/api/test_plans.py`, затем `scripts/export_openapi.py` + `pnpm gen:api`.

| Метод | Путь | Ответ |
|---|---|---|
| GET | `/api/plans` | `{active: [ProgressOut], catalog: [PlanOut], max_active: 3}` |
| GET | `/api/plans/{plan_id}` | `PlanOut` + `description`, `first_days` (чтения первых 3 дней) |
| POST | `/api/plans/{plan_id}/start` | 201 `ProgressOut`; 409 `conflict` / `limit_exceeded`; 404 |
| GET | `/api/plans/progress/{id}` | `ProgressOut` |
| POST | `/api/plans/progress/{id}/complete-day` | `{result, day, total_days, milestone, progress: ProgressOut, reading_days, kind, counter_milestone}` |
| POST | `/api/plans/progress/{id}/abandon` | 204 |
| PATCH | `/api/plans/progress/{id}/notification` | `{enabled?: bool, time?: "HH:MM"}` → `ProgressOut` |

- `PlanOut`: `id, name, emoji, days, cover` (`/img/plan-<id>.webp`), `active_progress_id: int | None`.
- `ProgressOut`: `id, plan_id, name, emoji, cover, day, total_days, percent, completed_today, today_readings: [{abbrev, book_name, chapter}], finish_estimate (date), notification_enabled, notification_time`.
- `completed_today` и отметка дня — по `local_today(user.timezone)`, никогда не по дате сервера.
- `complete-day`: `PlanService.mark_day_complete(user, today=local_today(tz), progress_id=id)`; при `completed`/`plan_finished` → `CounterService.touch` и `counter_kind` (как `POST /api/bible/read`); `already_today` → 200 с `result="already_today"`, без touch.
- `time` валидировать `^([01]\d|2[0-3]):[0-5]\d$` (схема Pydantic), иначе 422. Сохранять как в боте (`set_notification_time`).
- Чужой `progress_id` → 404 на всех методах (тест на каждый метод).
- «Продолжить чтение» на Главной уже берёт `get_active` → после задачи 2 это план, тронутый последним; тест в `tests/api/test_home.py`: из двух планов выигрывает тронутый последним.
- Коммит: `feat(api): планы — список, запуск, прогресс, отметка дня, уведомления`.

## Задача 5 — переводы (Sonnet)

`app.plans.*` в 4 локали + тест ключей в `tests/api/test_i18n.py` (по образцу `app.home.*`): заголовки «Мои планы», «Рекомендуем», фильтры «Все / Короткие / Длинные», «Начать план», «День {day} из {total}», «Отметить день», «День отмечен», «Сегодня уже отмечено», «Уведомление», «Бросить план», подтверждение, «Лимит: {max} активных плана», «План уже идёт», формы `days_*` для длительности. Тексты брать у бота (`plan.*`), не выдумывать. Ключи бота `plan.limit_alert`, `plan.already_active_alert` — из задачи 2.

## Задача 6 — экраны (Sonnet)

Файлы: `webapp/src/api/plans.ts`, `webapp/src/screens/Plans.tsx` (маршруты как у `Bible.tsx`), `webapp/src/screens/plans/` (`PlansHome`, `PlanDetail`, `ProgressScreen`, `plans.css`), тесты рядом; обложки `webapp/public/img/plan-<id>.webp` из `~/Pictures/bible-bot/plan-*.jpeg` (1600×1200 → WebP, как фоны стиха; исходники в `webapp/assets-src/`), градиент, если файла нет.

- `/plans`: «Мои планы» (карточки с обложкой и прогресс-баром → `/plans/progress/:id`), «Рекомендуем» с фильтром (≤ 45 дней), у активных — «Идёт». При 3 активных кнопка «Начать» в деталях выключена с подписью о лимите.
- `/plans/:planId`: обложка, описание, длительность, первые дни, «Начать план» → POST → переход на прогресс.
- `/plans/progress/:id`: день N из M, прогресс-бар, чтения дня ссылками в читалку `/bible/read/:abbrev/:chapter`, **MainButton** «Отметить день» (через `@telegram-apps/sdk-react`, вне Telegram — обычная кнопка внизу; выключена при `completed_today`), карточка счётчика из `screens/bible/CounterCard.tsx` по ответу, веха плана; время уведомления (`<input type="time">` + переключатель); «Бросить план» с подтверждением (`popup` SDK, вне Telegram — `confirm`). BackButton — `useBackButton` из `screens/bible/lib`.
- Инвалидация после мутаций: `plans`, `home`, `me`.
- Тесты: список с двумя активными; фильтр; лимит; запуск; отметка дня (MainButton вызывает POST, после — выключена); `already_today`; бросить план; ошибка сети.
- Коммиты по экранам.

## Задача 7 — e2e и закрытие (Sonnet)

- `webapp/e2e/plans.spec.ts`: запустить 2 плана, отметить день в каждом, счётчик +1 один раз; 4-й план упирается в лимит; Главная «Продолжить» ведёт в план, отмеченный последним. `scripts/e2e_server.py` — добавить `PlanService.load()`.
- Полный прогон по `CLAUDE.md`. `HANDOFF.md`, `CLAUDE.md` (раздел про бот и несколько планов, `plan:open`).

## Задача 8 — финальное ревью (Opus)

По diff этапа: чужие `progress_id`, гонки запуска (индекс + `IntegrityError`), бот при 2–3 активных планах (все экраны `handlers/plan.py`, центр уведомлений), отписка при блокировке, дата «сегодня» по поясу, миграция на копии реальной схемы (`scripts/anonymize_db.py` → временная БД, **не `bot.db`**), `verify_data.py compare`.

## Не делаем на этапе 3

История и «Пройти снова» (этап 5), активные планы в Профиле (этап 5), `web_app`-кнопки в пушах (этап 8), удаление старых экранов бота (этап 8).
