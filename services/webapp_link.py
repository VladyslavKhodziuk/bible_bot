"""Ссылки бота в Mini App: inline-кнопка web_app на нужный экран приложения."""

from urllib.parse import urlparse

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

import config


def app_url(path: str = "/") -> str | None:
    """`WEBAPP_URL` + путь экрана; None, если адрес не https (Telegram отверг бы кнопку)."""
    base = config.WEBAPP_URL.strip().rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or not parsed.netloc:
        return None
    return base + "/" + path.lstrip("/")


def app_button(text: str, path: str = "/") -> InlineKeyboardButton | None:
    url = app_url(path)
    return InlineKeyboardButton(text=text, web_app=WebAppInfo(url=url)) if url else None


def app_markup(text: str, path: str = "/") -> InlineKeyboardMarkup | None:
    button = app_button(text, path)
    return InlineKeyboardMarkup(inline_keyboard=[[button]]) if button else None
