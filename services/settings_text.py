"""Текст главного экрана настроек — общий для inline-меню и reply-кнопки «Настройки»."""
from services.i18n import t
from services.timezones import label as tz_label


def settings_text(user, lang: str) -> str:
    """Текст главного экрана настроек."""
    language_name = t(f"settings.language_names.{lang}", lang)

    if user.notifications_enabled:
        notif_status = t("settings.notifications_on", lang, time=user.notification_time)
    else:
        notif_status = t("settings.notifications_off", lang)

    lines = [
        t("settings.title", lang),
        t("settings.subtitle", lang),
        "",
        t("settings.current_language", lang, language=language_name),
        t("settings.notifications", lang, status=notif_status),
        t("settings.timezone", lang, timezone=tz_label(user.timezone, lang)),
        "",
        t("settings.feedback_section", lang),
    ]

    return "\n".join(lines)
