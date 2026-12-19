import asyncio
import logging
import os
from contextlib import suppress

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

from api.app import create_app
from api.server import build_server
from config import API_PORT, BOT_TOKEN, DATA_DIR, WEBAPP_DIST
from database import PersistenceStatus, init_db, run_migrations, verify_persistence
from handlers import start, menu, settings, read, verse, topics, pray, prayer_notifications, prayer_favorites, bookmarks, notifications, cabinet, feedback, search, plan, donate, ai_pastor, app_entry, chatid, freetext, reply_menu
from handlers import help as help_cmd
from services.plan_service import PlanService
from services.scheduler import setup_scheduler
from services.bible_service import BibleService
from services.topic_service import TopicService
from services.prayer_service import PrayerService
from services.alert_service import AlertService
from services.analytics_service import AnalyticsService
from services import bot_meta
from services.webapp_link import app_url
from middlewares.analytics import AnalyticsMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger(__name__)


async def set_bot_commands(bot: Bot):
    """Устанавливает список команд, отображаемых в меню Telegram (синяя кнопка)."""
    commands = [BotCommand(command="start", description="Iniciar / Почати / Начать")]
    await bot.set_my_commands(commands)


async def setup_menu_button(bot: Bot) -> None:
    """Кнопка меню слева от поля ввода открывает Mini App у всех пользователей."""
    url = app_url("/")
    if url is None:
        logger.warning("WEBAPP_URL не https — кнопку меню не меняем, у /start и пушей не будет кнопок")
        return
    await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Bible Way", web_app=WebAppInfo(url=url)))


async def main():
    # Логируем путь к БД самым первым — чтобы при инциденте сразу было видно
    # в Railway Logs, куда бот пишет (эфемерная CWD или Volume).
    logger.info(
        "DATA_DIR=%s (BOT_DATA_DIR=%r, RAILWAY_ENVIRONMENT=%r)",
        DATA_DIR, os.getenv("BOT_DATA_DIR"), os.getenv("RAILWAY_ENVIRONMENT"),
    )

    # Bot создаётся без сетевых запросов. AlertService получает его до миграций,
    # чтобы алерт миграции (например, дубли активных планов) дошёл до админов.
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    AlertService.init(bot)

    await init_db()
    await run_migrations()
    logger.info("База данных готова")

    BibleService.load()
    TopicService.load()
    PlanService.load()
    PrayerService.load()

    dp = Dispatcher()

    # Сверка с прошлым стартом: алерт в админ-чат, если БД пуста после рестарта
    # (Volume отвалился). Вызываем после AlertService.init, чтобы алерт ушёл.
    persistence = await verify_persistence()

    # Аналитика + throttling: один middleware видит каждое обновление
    dp.update.outer_middleware(AnalyticsMiddleware())

    # Подключаем роутеры
    # reply_menu — первым: постоянные reply-кнопки работают как глобальный
    # «escape» даже изнутри FSM (точный матч ярлыка не перехватывает обычный ввод).
    dp.include_router(reply_menu.router)
    dp.include_router(feedback.router)
    dp.include_router(donate.router)
    dp.include_router(start.router)
    dp.include_router(menu.router)
    dp.include_router(help_cmd.router)
    dp.include_router(settings.router)
    dp.include_router(read.router)
    dp.include_router(verse.router)
    dp.include_router(topics.router)
    dp.include_router(pray.router)
    dp.include_router(prayer_notifications.router)
    dp.include_router(prayer_favorites.router)
    dp.include_router(bookmarks.router)
    dp.include_router(notifications.router)
    dp.include_router(cabinet.router)
    dp.include_router(search.router)
    dp.include_router(plan.router)
    dp.include_router(ai_pastor.router)
    dp.include_router(app_entry.router)
    # chatid — перед freetext, чтобы первым ловить пересылки (F.forward_origin)
    dp.include_router(chatid.router)
    # freetext — самым последним: ловит весь необработанный ввод (catch-all)
    dp.include_router(freetext.router)

    # Команды и username — best-effort: кратковременный сетевой обрыв на старте
    # не должен мешать боту подняться (start_polling сам переподключится).
    try:
        await set_bot_commands(bot)
        await setup_menu_button(bot)
        logger.info("Команды и кнопка меню бота установлены")
    except Exception as e:
        logger.warning(f"Не удалось установить команды бота (сеть?): {type(e).__name__}: {e}")

    # Прогреваем кэш username для share-ссылок (не бросает при сбое).
    await bot_meta.prewarm(bot)

    # Запускаем планировщик ДО старта polling
    scheduler = setup_scheduler(bot)
    logger.info("Планировщик запущен")

    # API стартует только здесь — после init_db, миграций, load() и
    # verify_persistence, и только если проверка вернула OK. При «было N юзеров,
    # стало 0» бот работает как раньше (алерт уже ушёл), а API не поднимается.
    server = None
    if persistence is PersistenceStatus.OK:
        server = build_server(
            create_app(static_dir=WEBAPP_DIST if WEBAPP_DIST.is_dir() else None, bot=bot),
            port=API_PORT,
        )
    else:
        logger.critical(
            "Mini App API НЕ запущен: БД пуста после непустого sentinel (%s). "
            "Бот продолжает работу; проверь Volume.",
            persistence.value,
        )

    logger.info("Бот запускается...")
    # drop_pending_updates: после простоя/рестарта отбрасываем накопившуюся
    # очередь апдейтов, чтобы бот не «оживал» пачкой устаревших нажатий.
    polling = asyncio.create_task(dp.start_polling(bot, drop_pending_updates=True))
    tasks = {polling}
    if server is not None:
        tasks.add(asyncio.create_task(server.serve()))
    try:
        # Падение или выход любой из двух половин останавливает другую.
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        if server is not None:
            server.should_exit = True
        with suppress(RuntimeError):  # polling мог уже не работать
            await dp.stop_polling()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        # Чистое завершение: останавливаем планировщик, дописываем накопленную
        # в памяти аналитику текущего часа и закрываем HTTP-сессию бота.
        logger.info("Останавливаем бот...")
        scheduler.shutdown(wait=False)
        try:
            await AnalyticsService.flush()
        except Exception as e:
            logger.warning(f"Не удалось дописать аналитику при остановке: {e}")
        await bot.session.close()
        logger.info("Бот остановлен корректно")
    for result in results:
        if isinstance(result, BaseException) and not isinstance(result, asyncio.CancelledError):
            raise result


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен")