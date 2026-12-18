"""Утилиты для кнопок/ссылок «Поделиться» через Telegram t.me/share/url."""
import html
import urllib.parse

from services.i18n import t


def build_share_url(text: str, link_url: str) -> str:
    """Ссылка t.me/share/url с заданным текстом и вложенным url.

    quote (а не quote_plus): пробел -> %20, не "+". t.me/share/url декодирует
    только %xx и оставляет "+" буквально — иначе в части клиентов вылезают плюсы.
    """
    params = urllib.parse.urlencode(
        {"url": link_url, "text": text}, quote_via=urllib.parse.quote
    )
    return f"https://t.me/share/url?{params}"


def build_prayer_share_url(
    prayer: dict, lang: str, bot_username: str, header: str | None = None
) -> str:
    """t.me/share/url с plain-text молитвой.

    header — заголовок шара; по умолчанию «Молитва на сегодня». Случайная и
    сохранённая молитвы передают нейтральный заголовок, чтобы получатель не
    увидел «на сегодня» у не-сегодняшней молитвы.
    """
    lines = [
        header or t("pray.share_header", lang),
        "",
        prayer["title"],
        "",
        f"«{prayer['text']}»",
    ]
    ref = prayer.get("ref")
    if ref:
        lines.append("")
        lines.append(f"«{ref['text']}»")
        lines.append(f"— {ref['book']} {ref['chapter']}:{ref['verse']}")
    lines.append("")
    lines.append(t("pray.share_footer", lang))
    return build_share_url("\n".join(lines), f"https://t.me/{bot_username}")


def prayer_share_link_html(
    prayer: dict, lang: str, bot_username: str | None, header: str | None = None
) -> str | None:
    """HTML-анкор «📤 Поделиться» — встраивается в текст сообщения.

    None, если username бота недоступен (сетевой сбой) — тогда ссылка просто
    не добавляется, а карточка молитвы показывается без неё."""
    if not bot_username:
        return None
    url = build_prayer_share_url(prayer, lang, bot_username, header)
    href = html.escape(url, quote=True)
    return f'<a href="{href}">{t("pray.share_link", lang)}</a>'
