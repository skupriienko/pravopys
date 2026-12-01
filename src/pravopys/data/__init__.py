"""Compiled normative data loader for SDM-2026 (§§ 1-168 + Покажчик) and VUE canon."""

from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA_DIR = Path(__file__).resolve().parent


def strip_stress(text: str) -> str:
    """Strip combining acute/grave stress marks while preserving NFC letters (й, ї)."""
    cleaned = "".join(ch for ch in unicodedata.normalize("NFD", text) if ch not in ("\u0301", "\u0300"))
    return unicodedata.normalize("NFC", cleaned)


@lru_cache(maxsize=1)
def load_sections() -> tuple[dict[str, Any], ...]:
    path = _DATA_DIR / "sections.json"
    if not path.is_file():
        return ()
    data = json.loads(path.read_text(encoding="utf-8"))
    return tuple(data)


@lru_cache(maxsize=1)
def get_section_map() -> dict[int, dict[str, Any]]:
    return {int(item["section"]): item for item in load_sections()}


@lru_cache(maxsize=1)
def load_index_lexicon() -> tuple[dict[str, str], ...]:
    path = _DATA_DIR / "index_lexicon.json"
    if not path.is_file():
        return ()
    data = json.loads(path.read_text(encoding="utf-8"))
    return tuple(data)


def lookup_index(query: str, *, limit: int = 20) -> list[dict[str, str]]:
    """Lookup words/morphemes in the compiled SDM-2026 Покажчик."""
    q = strip_stress(query.strip()).lower()
    if not q:
        return []
    exact: list[dict[str, str]] = []
    prefix: list[dict[str, str]] = []
    substr: list[dict[str, str]] = []
    for entry in load_index_lexicon():
        plain = entry["plain"]
        if plain == q:
            exact.append(entry)
        elif plain.startswith(q):
            prefix.append(entry)
        elif q in plain:
            substr.append(entry)
    return (exact + prefix + substr)[: max(1, min(limit, 100))]
