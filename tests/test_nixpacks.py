import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_nixpacks_toml_builds_frontend_and_starts_bot():
    cfg = tomllib.loads((ROOT / "nixpacks.toml").read_text())
    assert {"...", "nodejs_22", "pnpm_10"} <= set(cfg["phases"]["setup"]["nixPkgs"])
    build = " ".join(cfg["phases"]["build"]["cmds"])
    assert "pnpm install --frozen-lockfile" in build and "pnpm build" in build
    assert cfg["start"]["cmd"] == "python main.py"


def test_frozen_lockfile_exists():
    assert (ROOT / "webapp" / "pnpm-lock.yaml").is_file()
