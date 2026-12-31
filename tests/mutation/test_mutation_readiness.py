"""Verify mutmut configuration and mutation-testing readiness."""

from __future__ import annotations

import importlib
import pathlib
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _load_toml(text: str) -> dict[str, Any]:
    mod = importlib.import_module("tomllib" if sys.version_info >= (3, 11) else "tomli")
    return dict(mod.loads(text))


def test_mutmut_configuration_readiness() -> None:
    pyproject = _load_toml((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    mut = pyproject["tool"]["mutmut"]

    paths = mut["paths_to_mutate"]
    assert isinstance(paths, list) and len(paths) >= 1
    for rel_path in paths:
        assert isinstance(rel_path, str)
        target = REPO_ROOT / rel_path
        assert target.exists(), f"Missing mutation target: {rel_path}"

    also_copy = mut["also_copy"]
    assert isinstance(also_copy, list)
    for rel_item in also_copy:
        assert isinstance(rel_item, str)
        assert (REPO_ROOT / rel_item).exists(), f"Missing also_copy entry: {rel_item}"
