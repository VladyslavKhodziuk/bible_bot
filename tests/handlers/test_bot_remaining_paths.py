"""Пути, которые остаются в чате бота после переезда: платёж Stars и chatid."""

from unittest.mock import AsyncMock, MagicMock

from sqlalchemy import select

from database import async_session
from handlers import chatid, donate
from models import Donation


async def test_pre_checkout_is_always_ok():
    query = MagicMock()
    query.answer = AsyncMock()
    await donate.process_pre_checkout(query)
    query.answer.assert_awaited_once_with(ok=True)


async def test_successful_payment_is_saved_thanked_and_reported(monkeypatch):
    monkeypatch.setattr(donate, "ADMIN_IDS", [1])
    msg = MagicMock()
    msg.from_user.id = 42
    msg.from_user.username = "ann"
    msg.from_user.first_name = "Ann"
    msg.successful_payment.total_amount = 50
    msg.successful_payment.telegram_payment_charge_id = "tg-charge"
    msg.successful_payment.provider_payment_charge_id = None
    msg.answer = AsyncMock()
    bot = MagicMock()
    bot.send_message = AsyncMock()

    await donate.process_successful_payment(msg, bot)

    async with async_session() as s:
        row = (await s.execute(select(Donation))).scalar_one()
    assert (row.user_id, row.amount, row.telegram_payment_charge_id) == (42, 50, "tg-charge")
    msg.answer.assert_awaited_once()
    assert bot.send_message.await_args.args[0] == 1


async def test_chatid_answers_with_chat_id():
    msg = MagicMock()
    msg.chat.id = -100123
    msg.chat.title = "Group"
    msg.chat.type = "supergroup"
    msg.answer = AsyncMock()
    await chatid.cmd_chatid(msg)
    assert "-100123" in msg.answer.await_args.args[0]
