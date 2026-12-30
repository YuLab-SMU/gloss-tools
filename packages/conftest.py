"""Immutable demo snapshots, with a separate writable workspace for each test."""
from pathlib import Path
from zipfile import ZipFile

import pytest


def _project(tmp_path: Path, name: str) -> Path:
    root = tmp_path / name
    with ZipFile(Path(__file__).parent / "testdata" / f"{name}.zip") as archive:
        archive.extractall(root)
    return root


@pytest.fixture
def coffee_project(tmp_path: Path) -> Path:
    return _project(tmp_path, "coffee")


@pytest.fixture
def graph_project(tmp_path: Path) -> Path:
    return _project(tmp_path, "graph")
