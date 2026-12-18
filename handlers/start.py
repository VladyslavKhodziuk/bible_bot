from config import DEFAULT_LANG
import html

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery

from services.user_service import UserService
from services.menu_text import build_menu_text
from services.i18n import t
from keyboards.menu import welcome_keyboard, main_menu_keyboard
from keyboards.reply import main_reply_keyboard
from keyboards.notifications import onboarding_timezone_keyboard
from services.timezones import is_valid, label as tz_label

router = Router()


def _verse_line(user, lang: str) -> str:
    """Строка-плашка о стихе дня для приветствия.

    Если уведомления включены (по умолчанию они вкл) — показываем время и
    часовой пояс, чтобы юзер сразу знал, когда придёт стих и в каком поясе.
    """
    if user.notifications_enabled:
        return t(
            "welcome.verse_time",
            lang,
            time=user.notification_time,
            timezone=tz_label(user.timezone, lang),
        )
    return t("welcome.verse_off", lang)


def _welcome_text(user, lang: str) -> str:
    """Текст приветствия с плашкой про стих дня."""
    name = html.escape(user.first_name or "друг")
    return t("welcome.text", lang, name=name, verse_line=_verse_line(user, lang))


@router.message(CommandStart())
async def cmd_start(message: Message):
    """Обработка /start: новому юзеру — приветствие на языке Telegram, старому — welcome_back."""
    user, is_new = await UserService.get_or_create(
        message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        language_code=message.from_user.language_code,
    )
    lang = user.lang

    if is_new:
        # Приветствие нового юзера с inline-кнопками (часовой пояс / открыть меню).
        await message.answer(
            _welcome_text(user, lang),
            reply_markup=welcome_keyboard(lang),
        )
        # Отдельным сообщением активируем постоянную reply-клавиатуру: на одном
        # сообщении inline + reply разметки одновременно не уживаются.
        await message.answer(
            t("reply.intro", lang),
            reply_markup=main_reply_keyboard(lang),
        )
        return

    # Вернувшийся пользователь — короткое приветствие и сразу меню.
    # К приветствию прикрепляем постоянную reply-клавиатуру (раньше была без
    # разметки) — дальше она держится весь сеанс, меню остаётся inline.
    name = html.escape(user.first_name or "друг")
    await message.answer(
        t("welcome_back", lang, name=name),
        reply_markup=main_reply_keyboard(lang),
    )
    await message.answer(
        await build_menu_text(user, lang, message.bot),
        reply_markup=main_menu_keyboard(lang),
    )


@router.callback_query(F.data == "onboard:tz")
async def onboarding_open_timezone(callback: CallbackQuery):
    """С экрана приветствия открыть выбор часового пояса."""
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    await callback.message.edit_text(
        t("onboarding.choose_timezone", lang),
        reply_markup=onboarding_timezone_keyboard(lang, current_tz=user.timezone if user else None),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("onboard:settz:"))
async def onboarding_set_timezone(callback: CallbackQuery):
    """Сохранить выбранный пояс и вернуть на приветствие с обновлённым временем."""
    tz_name = callback.data.split(":", 2)[2]  # IANA-имя (может содержать '/')

    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    if not is_valid(tz_name):
        await callback.answer("⚠️", show_alert=True)
        return

    await UserService.set_timezone(callback.from_user.id, tz_name)
    await callback.answer(
        t("notifications.timezone_changed", lang, timezone=tz_label(tz_name, lang)),
        show_alert=False
    )

    user = await UserService.get(callback.from_user.id)
    await callback.message.edit_text(
        _welcome_text(user, lang),
        reply_markup=welcome_keyboard(lang),
    )


@router.callback_query(F.data == "onboard:welcome")
async def onboarding_back_to_welcome(callback: CallbackQuery):
    """Вернуться из выбора пояса на приветствие без изменений."""
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    await callback.message.edit_text(
        _welcome_text(user, lang),
        reply_markup=welcome_keyboard(lang),
    )
    await callback.answer()


@router.callback_query(F.data == "open_menu")
async def open_menu(callback: CallbackQuery):
    """Переход из приветствия или другого экрана в главное меню."""
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    await callback.message.edit_text(
        await build_menu_text(user, lang, callback.bot),
        reply_markup=main_menu_keyboard(lang),
    )
    await callback.answer()
