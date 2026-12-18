"""Карточки молитвы — общие для «Помолиться» и «Сохранённых молитв»."""
from services.i18n import t
from services.share import prayer_share_link_html


def prayer_card_block(prayer: dict, lang: str, header: str) -> list[str]:
    """Сама карточка молитвы (<blockquote> с заголовком, текстом и стихом).

    Возвращает список строк — вызывающий склеит их с собственным заголовком.
    """
    parts = [
        f"<blockquote><b>{header}</b>",
        "",
        f"<b>{prayer['title']}</b>",
        f"<i>«{prayer['text']}»</i>",
    ]

    ref = prayer.get("ref")
    if ref:
        parts.append("")
        parts.append(t(
            "pray.verse_line",
            lang,
            book=ref["book"],
            chapter=ref["chapter"],
            verse=ref["verse"],
            verse_text=ref["text"],
        ))
    parts.append("</blockquote>")
    return parts


def random_prayer_text(prayer: dict, lang: str, bot_username: str) -> str:
    """Карточка случайной молитвы с собственным заголовком и share-ссылкой."""
    parts = [t("pray.title", lang), ""]
    parts.extend(prayer_card_block(prayer, lang, t("pray.random_card_title", lang)))
    share = prayer_share_link_html(
        prayer, lang, bot_username, header=t("pray.share_header_generic", lang)
    )
    if share:
        parts.append("")
        parts.append(share)
    return "\n".join(parts)
