"""Zero-leakage, license parity, Rust safety, and packaging invariants for pravopys."""

from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path
from typing import Any

import pravopys
from pravopys.web import compile_web_payload

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_toml(path: Path) -> dict[str, Any]:
    mod = importlib.import_module("tomllib" if sys.version_info >= (3, 11) else "tomli")
    return dict(mod.loads(path.read_text(encoding="utf-8")))


def test_version_and_license_parity() -> None:
    pyproject = _load_toml(REPO_ROOT / "pyproject.toml")
    cargo = _load_toml(REPO_ROOT / "rust" / "Cargo.toml")
    web_payload = compile_web_payload(include_lexicon=False, include_sections=False)

    expected_version = "1.1.1"
    assert pravopys.__version__ == expected_version
    assert pyproject["project"]["version"] == expected_version
    assert cargo["package"]["version"] == expected_version
    assert web_payload["version"] == expected_version

    assert pyproject["project"]["license"] == "Apache-2.0"
    assert cargo["package"]["license"] == "Apache-2.0"

    assert len(pyproject["project"]["description"]) <= 200
    assert pyproject["project"]["urls"]["Homepage"] == "https://skupriienko.github.io/pravopys/"
    assert cargo["package"]["homepage"] == "https://skupriienko.github.io/pravopys/"
    assert cargo["package"]["repository"] == "https://github.com/skupriienko/pravopys"


def test_rust_forbids_unsafe_code() -> None:
    rust_src_dir = REPO_ROOT / "rust" / "src"
    rs_files = sorted(rust_src_dir.rglob("*.rs"))
    assert rs_files, "Expected Rust source files under rust/src/"

    has_forbid_unsafe = False
    for rs_file in rs_files:
        content = rs_file.read_text(encoding="utf-8")
        if "#![forbid(unsafe_code)]" in content:
            has_forbid_unsafe = True
        assert "unsafe " not in content, f"Found unsafe block in {rs_file.relative_to(REPO_ROOT)}"

    assert has_forbid_unsafe, "Expected #![forbid(unsafe_code)] in rust/src/"


def test_web_engine_zero_unsafe_sinks_and_zero_leakage() -> None:
    engine_path = REPO_ROOT / "src" / "pravopys" / "web" / "engine.js"
    engine_src = engine_path.read_text(encoding="utf-8")

    forbidden_sinks = (
        ".innerHTML",
        ".outerHTML",
        ".insertAdjacentHTML",
        ".style",
        "FileReader",
        "createObjectURL",
        "showOpenFilePicker",
        "showSaveFilePicker",
        "eval(",
        "Function(",
    )
    for sink in forbidden_sinks:
        assert sink not in engine_src, f"Forbidden DOM/filesystem/eval sink found in engine.js: {sink}"

    blocked_org_token = "".join(("v", "u", "e"))
    blocked_home_prefix = "/" + "home" + "/"
    assert not re.search(blocked_org_token, engine_src, re.IGNORECASE), "Private token leaked into engine.js"
    assert blocked_home_prefix not in engine_src, "Local home path leaked into engine.js"
