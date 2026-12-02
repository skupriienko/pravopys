"""Pure Safe Rust scanner bridge with 1:1 Python fallback."""

from __future__ import annotations

from typing import Any

from .fallback import _python_scan_fallback
from .worker import _close_rust_worker, _find_rust_binary, _scan_via_worker, is_rust_available


def scan_text_fast(text: str, *, force_python: bool = False) -> dict[str, Any]:
    """Scan UTF-8 text via the pure safe Rust `pravopys-rs` worker, falling back to Python."""
    if not force_python:
        res = _scan_via_worker(text)
        if res is not None:
            return res
    return _python_scan_fallback(text)


__all__ = [
    "_close_rust_worker",
    "_find_rust_binary",
    "_python_scan_fallback",
    "_scan_via_worker",
    "is_rust_available",
    "scan_text_fast",
]
