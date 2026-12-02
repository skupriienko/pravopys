"""Compatibility shim re-exporting `pravopys.rust_core`."""

from __future__ import annotations

from .rust_core import (
    _close_rust_worker,
    _find_rust_binary,
    _python_scan_fallback,
    is_rust_available,
    scan_text_fast,
)

__all__ = [
    "_close_rust_worker",
    "_find_rust_binary",
    "_python_scan_fallback",
    "is_rust_available",
    "scan_text_fast",
]
