import logging
from typing import Annotated, get_args

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import LabeledPrice
from fastapi import APIRouter, Depends, HTTPException, Request

import config
from api.auth import current_user
from api.middleware import throttle
from api.schemas import (
    DonateMethodOut,
    DonateOptionsOut,
    InvoiceOut,
    MeOut,
    StarPresetOut,
    StarsInvoiceIn,
)
from models import User
from services.i18n import t
from services.timezones import SPAIN_ZONES

router = APIRouter(prefix="/donate")

_LANGS = get_args(MeOut.model_fields["lang"].annotation)
logger = logging.getLogger(__name__)


def _methods(lang: str, tz: str) -> list[DonateMethodOut]:
    """Те же правила, что в keyboards/donate.py; кнопка — только при заданной переменной."""
    out: list[DonateMethodOut] = []
    if lang in ("uk", "ru") and config.DONATE_MONOBANK_URL:
        out.append(DonateMethodOut(kind="monobank", url=config.DONATE_MONOBANK_URL))
    if tz in SPAIN_ZONES and config.DONATE_BIZUM_PHONE:
        out.append(DonateMethodOut(kind="bizum", phone=config.DONATE_BIZUM_PHONE))
    for kind, url in (
        ("revolut", config.DONATE_REVOLUT_URL),
        ("paypal", config.DONATE_PAYPAL_URL),
        ("crypto", config.DONATE_CRYPTO_URL),
    ):
        if url:
            out.append(DonateMethodOut(kind=kind, url=url))  # type: ignore[arg-type]
    return out


@router.get("/options")
async def get_options(user: Annotated[User, Depends(current_user)]) -> DonateOptionsOut:
    return DonateOptionsOut(
        presets=[StarPresetOut(stars=s, usd=u) for s, u in config.DONATE_STAR_PRESETS],
        min_stars=config.DONATE_STARS_MIN,
        max_stars=config.DONATE_STARS_MAX,
        methods=_methods(user.lang, user.timezone),
    )


@router.post("/stars-invoice", dependencies=[Depends(throttle)])
async def stars_invoice(
    body: StarsInvoiceIn, request: Request, user: Annotated[User, Depends(current_user)]
) -> InvoiceOut:
    bot: Bot | None = request.app.state.bot
    if bot is None:
        raise HTTPException(status_code=503)
    lang = user.lang if user.lang in _LANGS else config.DEFAULT_LANG
    try:
        url = await bot.create_invoice_link(
            title=t("donate.invoice_title", lang),
            description=t("donate.invoice_description", lang, amount=body.amount),
            payload=f"donate_{user.tg_id}_{body.amount}",
            currency="XTR",
            prices=[LabeledPrice(label="Stars", amount=body.amount)],
            provider_token="",
        )
    except TelegramAPIError as exc:
        logger.warning("create_invoice_link failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502) from None
    return InvoiceOut(url=url)
