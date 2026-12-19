"""Роутер moved: любой старый callback или текст в личке → «Bible Way переехал» + кнопка."""

from unittest.mock import AsyncMock, MagicMock

import pytest

import config
from handlers import moved
from services.i18n import t
from services.user_service import UserService


@pytest.fixture(autouse=True)
def _url(monkeypatch):
    monkeypatch.setattr(config, "WEBAPP_URL", "https://app.example.com")


def _message(tg_id: int = 7) -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = tg_id
    msg.chat.type = "private"
    msg.answer = AsyncMock()
    return msg


def _assert_moved(answer: AsyncMock, lang: str) -> None:
    answer.assert_awaited_once()
    assert answer.await_args.kwargs["text"] == t("moved.text", lang)
    button = answer.await_args.kwargs["reply_markup"].inline_keyboard[0][0]
    assert button.text == t("moved.open", lang)
    assert button.web_app.url == "https://app.example.com/"


async def test_text_in_private_gets_moved_in_user_language():
    await UserService.get_or_create(7, username=None, first_name="A", language_code="es")
    msg = _message()
    await moved.any_message(msg)
    _assert_moved(msg.answer, "es")


async def test_unknown_user_gets_default_language():
    msg = _message(tg_id=8)
    await moved.any_message(msg)
    _assert_moved(msg.answer, config.DEFAULT_LANG)


@pytest.mark.parametrize("data", ["read:ch:GEN:1", "open_menu", "xyz", None])
async def test_any_old_callback_gets_answer_and_moved(data):
    cb = MagicMock()
    cb.from_user.id = 7
    cb.data = data
    cb.answer = AsyncMock()
    bot = MagicMock()
    bot.send_message = AsyncMock()
    await moved.any_callback(cb, bot)
    cb.answer.assert_awaited_once()
    _assert_moved(bot.send_message, config.DEFAULT_LANG)
    assert bot.send_message.await_args.kwargs["chat_id"] == 7


@pytest.mark.parametrize(
    ("chat_type", "expected"), [("private", True), ("group", False), ("supergroup", False)]
)
async def test_messages_handled_only_in_private_chats(chat_type, expected):
    msg = _message()
    msg.chat.type = chat_type
    handler = next(h for h in moved.router.message.handlers if h.callback is moved.any_message)
    passed, _ = await handler.check(msg)
    assert passed is expected


@pytest.mark.parametrize(
    ("status", "word"), [("started", "запущена"), ("running", "идёт"), ("done", "уже была")]
)
async def test_broadcast_command_reports_status(monkeypatch, status, word):
    start = MagicMock(return_value=status)
    monkeypatch.setattr(moved.scheduler, "start_moved_broadcast", start)
    msg = _message(tg_id=1)
    bot = MagicMock()
    await moved.cmd_broadcast_moved(msg, bot)
    start.assert_called_once_with(bot, 1)
    assert word in msg.answer.await_args.args[0]


@pytest.mark.parametrize(("tg_id", "expected"), [(1, True), (7, False)])
async def test_broadcast_command_is_admin_only(monkeypatch, tg_id, expected):
    monkeypatch.setattr(config, "ADMIN_IDS", [1])
    assert moved.is_admin(_message(tg_id=tg_id)) is expected
