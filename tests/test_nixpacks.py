import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_nixpacks_toml_builds_frontend_and_starts_bot():
    cfg = tomllib.loads((ROOT / "nixpacks.toml").read_text())
    pkgs = set(cfg["phases"]["setup"]["nixPkgs"])
    assert {"...", "nodejs_22"} <= pkgs
    assert "pnpm_10" not in pkgs  # нет в nixpkgs Railway: сборка падала с undefined variable
    build = " ".join(cfg["phases"]["build"]["cmds"])
    pinned = json.loads((ROOT / "webapp" / "package.json").read_text())["packageManager"]
    assert f"npx --yes {pinned} install --frozen-lockfile" in build
    assert f"npx --yes {pinned} build" in build
    # Node из nixpkgs Railway (22.10) ниже, чем нужно Vite 8 (>=22.12): pnpm качает свой
    assert "npm_config_use_node_version=22." in build
    assert cfg["start"]["cmd"] == "python main.py"


def test_frozen_lockfile_exists():
    assert (ROOT / "webapp" / "pnpm-lock.yaml").is_file()
