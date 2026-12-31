"""Compiled normative data loader for SDM-2026 (§§ 1-168 + Покажчик) and encyclopedic style."""

from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA_DIR = Path(__file__).resolve().parent

_LATIN_ACUTE_TO_CYR = str.maketrans(
    {
        "á": "а",
        "à": "а",
        "é": "е",
        "è": "е",
        "í": "і",
        "ì": "і",
        "ó": "о",
        "ò": "о",
        "ý": "у",
        "ỳ": "у",
        "Á": "А",
        "À": "А",
        "É": "Е",
        "È": "Е",
        "Í": "І",
        "Ì": "І",
        "Ó": "О",
        "Ò": "О",
        "Ý": "У",
        "Ỳ": "У",
    }
)


def strip_stress(text: str) -> str:
    """Convert PDF Latin-acute vowels to Cyrillic, strip stress marks, and normalize to NFC."""
    mapped = text.translate(_LATIN_ACUTE_TO_CYR)
    cleaned = "".join(ch for ch in unicodedata.normalize("NFD", mapped) if ch not in ("\u0301", "\u0300"))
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


@lru_cache(maxsize=1)
def _normalized_lexicon() -> tuple[tuple[str, dict[str, str]], ...]:
    return tuple((strip_stress(entry.get("plain") or entry.get("head", "")).lower(), entry) for entry in load_index_lexicon())


def lookup_index(query: str, *, limit: int = 20) -> list[dict[str, str]]:
    """Lookup words/morphemes in the compiled SDM-2026 Покажчик (NFC, stress-insensitive)."""
    q = strip_stress(query.strip()).lower()
    if not q:
        return []
    exact: list[dict[str, str]] = []
    prefix: list[dict[str, str]] = []
    substr: list[dict[str, str]] = []
    for plain, entry in _normalized_lexicon():
        if plain == q:
            exact.append(entry)
        elif plain.startswith(q):
            prefix.append(entry)
        elif q in plain:
            substr.append(entry)
    return (exact + prefix + substr)[: max(1, min(limit, 100))]
