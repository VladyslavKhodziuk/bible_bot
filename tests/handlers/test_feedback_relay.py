"""Реплай админа на уведомление о фидбеке доставляется автору; чужие реплаи идут дальше."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from handlers import feedback
from services.feedback_service import FeedbackService

ADMIN = 1
USER = 555


def _reply(from_id: int, chat_id: int, text: str = "Спасибо!") -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = from_id
    msg.chat.id = chat_id
    msg.chat.type = "private"
    msg.text = text
    msg.caption = None
    msg.reply_to_message.message_id = 100
    msg.reply_to_message.from_user.is_bot = True
    msg.reply = AsyncMock()
    return msg


@pytest.fixture(autouse=True)
def _admins(monkeypatch):
    monkeypatch.setattr(feedback, "ADMIN_IDS", [ADMIN])


def _handler():
    return next(
        h for h in feedback.router.message.handlers if h.callback is feedback.relay_admin_reply
    )


@pytest.mark.parametrize(("from_id", "expected"), [(ADMIN, True), (USER, False)])
async def test_only_admin_replies_are_caught(from_id, expected):
    passed, _ = await _handler().check(_reply(from_id, from_id))
    assert passed is expected


async def test_admin_reply_in_dm_is_delivered_to_author():
    await FeedbackService.save_relay(ADMIN, 100, USER, "question")
    bot = MagicMock()
    bot.send_message = AsyncMock()
    await feedback.relay_admin_reply(_reply(ADMIN, ADMIN), bot)
    bot.send_message.assert_awaited_once()
    assert bot.send_message.await_args.args[0] == USER
    assert "Спасибо!" in bot.send_message.await_args.args[1]
