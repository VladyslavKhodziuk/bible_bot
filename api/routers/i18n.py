from fastapi import APIRouter, Response

from services.i18n import export_app_strings

router = APIRouter()


@router.get("/i18n/{lang}")
async def get_strings(lang: str, response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "public, max-age=3600"
    return export_app_strings(lang)
