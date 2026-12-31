"""Canonical browser/Node engine package for Ukrainian Orthography 2026 (`window.Pravopys2026`)."""

from __future__ import annotations

from .bundle import STANDARD_META, build_standalone_js, compile_web_payload

__all__ = [
    "STANDARD_META",
    "build_standalone_js",
    "compile_web_payload",
]
