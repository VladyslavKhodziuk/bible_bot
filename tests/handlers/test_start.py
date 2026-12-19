"""/start: приветствие на языке пользователя и одна кнопка web_app в приложение."""

from unittest.mock import AsyncMock, MagicMock

import pytest

import config
from handlers import start
from services.i18n import t
from services.user_service import UserService


def _message(tg_id: int = 42, lang_code: str = "en", name: str = "Ann") -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = tg_id
    msg.from_user.username = "ann"
    msg.from_user.first_name = name
    msg.from_user.language_code = lang_code
    msg.answer = AsyncMock()
    return msg


@pytest.fixture(autouse=True)
def _url(monkeypatch):
    monkeypatch.setattr(config, "WEBAPP_URL", "https://app.example.com")


async def test_new_user_is_created_and_gets_welcome_with_app_button():
    msg = _message(lang_code="en")
    await start.cmd_start(msg)

    user = await UserService.get(42)
    assert user is not None and user.lang == "en"
    msg.answer.assert_awaited_once()
    assert msg.answer.await_args.args[0] == t("moved.start_new", "en", name="Ann")
    button = msg.answer.await_args.kwargs["reply_markup"].inline_keyboard[0][0]
    assert button.text == t("moved.open", "en")
    assert button.web_app.url == "https://app.example.com/"


async def test_returning_user_gets_short_welcome_back():
    await start.cmd_start(_message(lang_code="es"))
    msg = _message(lang_code="es")
    await start.cmd_start(msg)
    msg.answer.assert_awaited_once()
    assert msg.answer.await_args.args[0] == t("moved.start_back", "es", name="Ann")
    assert msg.answer.await_args.kwargs["reply_markup"] is not None


async def test_name_is_escaped():
    msg = _message(name="<b>x</b>")
    await start.cmd_start(msg)
    assert "&lt;b&gt;x&lt;/b&gt;" in msg.answer.await_args.args[0]


async def test_without_webapp_url_text_goes_without_button(monkeypatch):
    monkeypatch.setattr(config, "WEBAPP_URL", "")
    msg = _message()
    await start.cmd_start(msg)
    assert msg.answer.await_args.kwargs["reply_markup"] is None
