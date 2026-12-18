from services.user_service import UserService


async def test_get_or_create_creates_user_with_lang_from_telegram():
    user, is_new = await UserService.get_or_create(
        42, username="u", first_name="Ann", language_code="es"
    )
    assert is_new is True
    assert user.lang == "es"
    again, is_new2 = await UserService.get_or_create(
        42, username="u", first_name="Ann", language_code="es"
    )
    assert is_new2 is False and again.id == user.id
