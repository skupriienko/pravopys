"""Pure-Python 1:1 fallback matching the pure safe Rust JSON schema."""

from __future__ import annotations

import re
from typing import Any

_RE_URL = re.compile(r"https?://[^\s)\]}>\"']+")
_RE_MEDIAWIKI = re.compile(r"\[\[[^\]]*\]\]|\{\{[^}]*\}\}")
_RE_CITATION = re.compile(r"\[\d+\]")
_RE_HTML = re.compile(r"<[A-Za-z/!][^>\n]*>")
_RE_LATEX = re.compile(r"(?<!\$)\$(?!\$)[^\n$]+\$(?!\$)")
_RE_WORD = re.compile(r"[A-Za-z\u0400-\u04FF\u0301\u0300’']+")
_RUSSIAN_ONLY = frozenset("ыэъёЫЭЪЁ")


def _python_scan_fallback(text: str) -> dict[str, Any]:
    """Pure-Python 1:1 fallback matching the pure safe Rust JSON schema."""
    n = len(text)
    line_count = 0 if not text else text.count("\n") + 1
    protected: list[list[Any]] = []
    occupied = bytearray(n)

    def _mark(start: int, end: int, kind: str) -> None:
        if any(occupied[start:end]):
            return
        for idx in range(start, end):
            occupied[idx] = 1
        protected.append([start, end, kind])

    # Frontmatter
    if text.startswith("---\n") or text.startswith("---\r\n"):
        pos = text.find("\n---", 3)
        if pos != -1:
            end_pos = pos + 4
            _mark(0, end_pos, "frontmatter")

    # Fenced code blocks
    for m in re.finditer(r"(?m)^(?:```|~~~)[^\n]*\n[\s\S]*?\n(?:```|~~~)[^\n]*", text):
        _mark(m.start(), m.end(), "code_fence")

    # Inline backticks
    for m in re.finditer(r"`[^`\n]*`", text):
        _mark(m.start(), m.end(), "inline_code")

    for pat, kind in (
        (_RE_URL, "url"),
        (_RE_MEDIAWIKI, "mediawiki"),
        (_RE_CITATION, "citation"),
        (_RE_LATEX, "latex"),
        (_RE_HTML, "html_tag"),
    ):
        for m in pat.finditer(text):
            _mark(m.start(), m.end(), kind)

    protected.sort(key=lambda x: x[0])

    mixed_tokens: list[list[Any]] = []
    russian_hits: list[list[Any]] = []
    typo_hits: list[list[Any]] = []

    for m in re.finditer(r" {2,}", text):
        if not any(occupied[m.start() : m.end()]):
            typo_hits.append([m.start(), m.end(), "double_space"])
    for m in re.finditer(r" - ", text):
        if not any(occupied[m.start() : m.end()]):
            typo_hits.append([m.start(), m.end(), "spaced_hyphen"])
    for idx, ch in enumerate(text):
        if ch == '"' and not occupied[idx]:
            typo_hits.append([idx, idx + 1, "straight_quote"])

    word_count = 0
    cyr_word_count = 0
    for m in _RE_WORD.finditer(text):
        s, e = m.start(), m.end()
        if any(occupied[s:e]):
            continue
        tok = m.group(0)
        word_count += 1
        has_cyr = any("\u0400" <= c <= "\u052f" for c in tok)
        has_lat = any("A" <= c <= "Z" or "a" <= c <= "z" for c in tok)
        if has_cyr:
            cyr_word_count += 1
            for offset, c in enumerate(tok):
                if c in _RUSSIAN_ONLY:
                    russian_hits.append([s + offset, c])
            if "'" in tok:
                typo_hits.append([s, e, "ascii_apostrophe"])
        if has_cyr and has_lat:
            mixed_tokens.append([s, e, tok])

    return {
        "backend": "python",
        "char_count": n,
        "line_count": line_count,
        "word_count": word_count,
        "cyrillic_word_count": cyr_word_count,
        "protected_spans": protected,
        "mixed_script_tokens": mixed_tokens,
        "russian_letter_hits": russian_hits,
        "typography_hits": typo_hits,
    }
