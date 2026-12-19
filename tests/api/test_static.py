from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from api.app import create_app
from api.static import _safe_file

INDEX = "<html>INDEX</html>"
SECRET = "TOP-SECRET-OUTSIDE"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    root = tmp_path / "outer"
    d = root / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text(INDEX)
    (d / "assets" / "app-abc.js").write_text("console.log(1)")
    (d / "favicon.svg").write_text("<svg/>")
    (root / "secret.txt").write_text(SECRET)
    return d


@pytest.fixture
async def static_client(dist: Path) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=create_app(static_dir=dist), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_spa_fallback(static_client: httpx.AsyncClient) -> None:
    for path in ("/", "/plans", "/read/gen/1"):
        r = await static_client.get(path)
        assert r.status_code == 200
        assert r.text == INDEX
        assert r.headers["cache-control"] == "no-cache"


async def test_unknown_api_is_json_404(static_client: httpx.AsyncClient) -> None:
    r = await static_client.get("/api/nope")
    assert r.status_code == 404
    assert r.json() == {"error": "not_found"}


async def test_wrong_method_on_api_is_json_405(static_client: httpx.AsyncClient) -> None:
    r = await static_client.post("/api/health")
    assert r.status_code == 405
    assert r.json() == {"error": "method_not_allowed"}


async def test_post_unknown_api_is_json_404(static_client: httpx.AsyncClient) -> None:
    r = await static_client.post("/api/nope")
    assert r.status_code == 404
    assert r.json()["error"] == "not_found"


async def test_api_root_is_json_404(static_client: httpx.AsyncClient) -> None:
    r = await static_client.get("/api")
    assert r.status_code == 404
    assert r.json()["error"] == "not_found"


async def test_assets_are_immutable(static_client: httpx.AsyncClient) -> None:
    r = await static_client.get("/assets/app-abc.js")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"


async def test_missing_asset_is_404_not_index(static_client: httpx.AsyncClient) -> None:
    r = await static_client.get("/assets/missing.js")
    assert r.status_code == 404
    assert INDEX not in r.text


async def test_root_file_is_served_with_day_cache(static_client: httpx.AsyncClient) -> None:
    r = await static_client.get("/favicon.svg")
    assert r.status_code == 200
    assert r.text == "<svg/>"
    assert r.headers["cache-control"] == "public, max-age=86400"


@pytest.mark.parametrize(
    "path",
    [
        "/..%2fsecret.txt",
        "/..%2f..%2fetc%2fpasswd",
        "/%2e%2e/secret.txt",
        "/assets/..%2f..%2fsecret.txt",
    ],
)
async def test_path_traversal_never_leaks(static_client: httpx.AsyncClient, path: str) -> None:
    r = await static_client.get(path)
    assert SECRET not in r.text
    assert "root:" not in r.text
    assert r.status_code in (200, 404)
    if r.status_code == 200:
        assert r.text == INDEX


def test_safe_file_unit(dist: Path) -> None:
    assert _safe_file(dist, "favicon.svg") == (dist / "favicon.svg").resolve()
    assert _safe_file(dist, "../secret.txt") is None
    assert _safe_file(dist, "assets/../../secret.txt") is None
    assert _safe_file(dist, str(dist.parent / "secret.txt")) is None  # абсолютный путь
    assert _safe_file(dist, "favicon.svg\0") is None  # NUL
    assert _safe_file(dist, "..\\secret.txt") is None  # обратный слэш
    assert _safe_file(dist, "missing.txt") is None
    assert _safe_file(dist, "assets") is None  # каталог


async def test_symlink_escape_is_not_served(static_client: httpx.AsyncClient, dist: Path) -> None:
    outside = dist.parent / "secret.txt"
    (dist / "leak.txt").symlink_to(outside)
    (dist / "assets" / "leak.js").symlink_to(outside)
    for path in ("/leak.txt", "/assets/leak.js"):
        r = await static_client.get(path)
        assert SECRET not in r.text, path
    assert (await static_client.get("/assets/leak.js")).status_code == 404
    assert (await static_client.get("/leak.txt")).text == INDEX  # SPA-фолбэк, не файл


async def test_without_static_dir_unknown_is_json_404() -> None:
    transport = httpx.ASGITransport(app=create_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.get("/plans")
    assert r.status_code == 404
    assert r.json() == {"error": "not_found"}


async def test_static_dir_not_a_directory_is_ignored(tmp_path: Path) -> None:
    transport = httpx.ASGITransport(app=create_app(static_dir=tmp_path / "nope"))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.get("/plans")
    assert r.status_code == 404


async def test_responses_are_gzipped(dist: Path, static_client: httpx.AsyncClient) -> None:
    (dist / "assets" / "big-abc.js").write_text("console.log('bible way');\n" * 400)
    r = await static_client.get("/assets/big-abc.js", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers["content-encoding"] == "gzip"
    assert r.text.startswith("console.log")  # httpx распаковывает сам


async def test_public_files_are_cached_for_a_day(
    dist: Path, static_client: httpx.AsyncClient
) -> None:
    r = await static_client.get("/favicon.svg")
    assert r.headers["cache-control"] == "public, max-age=86400"
    for path in ("/", "/index.html", "/plans"):
        r = await static_client.get(path)
        assert r.headers["cache-control"] == "no-cache"


async def test_static_responses_carry_hardening_headers(static_client: httpx.AsyncClient) -> None:
    for path in ("/", "/plans/progress/3", "/assets/app-abc.js", "/favicon.svg"):
        r = await static_client.get(path)
        assert r.status_code == 200
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "x-frame-options" not in r.headers  # сломал бы Telegram Web (приложение в iframe)
