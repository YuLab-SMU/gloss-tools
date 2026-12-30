"""Catch release drift across the public packages, CLI, Canvas and Rust lock files."""
import json
from pathlib import Path
import tomllib

from gloss_tools import __version__


ROOT = Path(__file__).resolve().parents[3]


def read(relative):
    return tomllib.loads((ROOT / relative).read_text(encoding="utf-8"))


def test_release_versions_match():
    core = Path("packages/core-rs")
    native = core / "crates/gloss-py"
    for path in [Path("."), Path("packages/engine"), Path("packages/mcp"), native]:
        assert read(path / "pyproject.toml")["project"]["version"] == __version__, path
    assert json.loads((ROOT / "packages/canvas/package.json").read_text())["version"] == __version__
    assert read(core / "Cargo.toml")["workspace"]["package"]["version"] == __version__
    assert read(native / "Cargo.toml")["package"]["version"] == __version__
    for directory in (core, native):
        local = [pkg for pkg in read(directory / "Cargo.lock")["package"] if pkg["name"].startswith("gloss-")]
        assert local and all(pkg["version"] == __version__ for pkg in local), directory
    assert f"gloss-tools>={__version__}" in read("packages/mcp/pyproject.toml")["project"]["dependencies"]


def test_portable_packages_exclude_local_native_builds():
    for path in ("pyproject.toml", "packages/engine/pyproject.toml"):
        assets = read(path)["tool"]["setuptools"]["package-data"]["gloss_tools"]
        assert not any("_native" in pattern for pattern in assets), path
