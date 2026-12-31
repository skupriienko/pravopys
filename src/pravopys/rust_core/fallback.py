"""Pure-Python 1:1 fallback matching the pure safe Rust JSON schema."""

from __future__ import annotations

import re
from typing import Any

_RE_URL = re.compile(r"https?://[^\s)\]}>\"']+")
_RE_EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9_-])")
_RE_PROTECTED_BLOCK_TAG = re.compile(
    r"<(ref|math|code|pre|nowiki|syntaxhighlight)\b[^>]*?(?:/>|>[\s\S]*?</\1\s*>)",
    re.IGNORECASE,
)
_RE_CITATION = re.compile(r"\[\d+\]")
_RE_HTML = re.compile(r"<[A-Za-z/!][^>\n]*>")
_RE_LATEX_BLOCK = re.compile(r"\$\$[\s\S]*?\$\$")
_RE_LATEX = re.compile(r"(?<!\$)\$(?!\$)[^\n$]+\$(?!\$)")
_RE_NOQA_INLINE = re.compile(r"#\s*(?:pravopys:\s*)?(?:noqa(?::[^\n]*)?|fmt:\s*(?:off|on|skip)\b)", re.IGNORECASE)
_RE_WORD = re.compile(r"[A-Za-z\u0400-\u04FF\u0301\u0300’'ʼ´‘`]+")
_RUSSIAN_ONLY = frozenset("ыэъёЫЭЪЁ")
_CONFUSABLE_APOS = frozenset("'´‘ʼ`")
_IOTATED = frozenset("яюєїЯЮЄЇ")


def _is_cyrillic(c: str) -> bool:
    return "\u0400" <= c <= "\u052f"


def _is_backtick_apostrophe(text: str, pos: int) -> bool:
    """Return True when backtick at pos acts as a Ukrainian apostrophe inside a Cyrillic word."""
    if pos <= 0 or pos + 1 >= len(text):
        return False
    prev_ch = text[pos - 1]
    if prev_ch in ("\u0301", "\u0300") and pos >= 2:
        prev_ch = text[pos - 2]
    next_ch = text[pos + 1]
    return _is_cyrillic(prev_ch) and next_ch in _IOTATED


def _find_inline_code_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    n = len(text)
    i = 0
    while i < n:
        if text[i] == "`" and not _is_backtick_apostrophe(text, i):
            j = i + 1
            while j < n and text[j] != "\n":
                if text[j] == "`" and not _is_backtick_apostrophe(text, j):
                    spans.append((i, j + 1))
                    i = j + 1
                    break
                j += 1
            else:
                i += 1
            continue
        i += 1
    return spans


def _find_mediawiki_spans(text: str) -> list[tuple[int, int, str]]:
    """Find [[...]] (exposing display text after '|') and nested {{...}} spans in O(N)."""
    out: list[tuple[int, int, str]] = []
    n = len(text)
    i = 0
    while i < n:
        if text.startswith("[[", i):
            start = i
            j = i + 2
            pipe_pos = -1
            found = False
            while j < n - 1:
                if text[j] == "|" and pipe_pos == -1:
                    pipe_pos = j
                elif text.startswith("]]", j):
                    end = j + 2
                    if pipe_pos != -1:
                        out.append((start, pipe_pos + 1, "mediawiki"))
                        out.append((j, end, "mediawiki"))
                    else:
                        out.append((start, end, "mediawiki"))
                    i = end
                    found = True
                    break
                elif text[j] == "\n":
                    break
                j += 1
            if not found:
                i += 2
            continue
        if text.startswith("{{", i):
            start = i
            depth = 1
            j = i + 2
            while j < n - 1 and depth > 0:
                if text.startswith("{{", j):
                    depth += 1
                    j += 2
                elif text.startswith("}}", j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            if depth == 0:
                out.append((start, j, "mediawiki"))
                i = j
            else:
                out.append((start, n, "mediawiki"))
                i = n
            continue
        i += 1
    return out


def _python_scan_fallback(text: str) -> dict[str, Any]:
    """Pure-Python 1:1 fallback matching the pure safe Rust JSON schema."""
    n = len(text)
    line_count = 0 if not text else text.count("\n") + 1
    protected: list[list[Any]] = []
    occupied = bytearray(n)

    def _mark(start: int, end: int, kind: str) -> None:
        if start >= end or any(occupied[start:end]):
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
    for m in re.finditer(r"(?m)^(?:```|~~~)[^\n]*\n[\s\S]*?(?:\n(?:```|~~~)[^\n]*|\Z)", text):
        _mark(m.start(), m.end(), "code_fence")

    # Inline backticks (excluding Ukrainian backtick apostrophes like м`яч)
    for s, e in _find_inline_code_spans(text):
        _mark(s, e, "inline_code")

    # Protected block tags (<ref>, <math>, <code>, <pre>, <nowiki>, <syntaxhighlight>)
    for m in _RE_PROTECTED_BLOCK_TAG.finditer(text):
        _mark(m.start(), m.end(), "html_tag")

    for pat, kind in (
        (_RE_URL, "url"),
        (_RE_EMAIL, "email"),
        (_RE_LATEX_BLOCK, "latex"),
        (_RE_LATEX, "latex"),
        (_RE_CITATION, "citation"),
        (_RE_HTML, "html_tag"),
        (_RE_NOQA_INLINE, "noqa"),
    ):
        for m in pat.finditer(text):
            _mark(m.start(), m.end(), kind)

    for s, e, kind in _find_mediawiki_spans(text):
        _mark(s, e, kind)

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
        if ch == '"' and not occupied[idx] and not (idx > 0 and text[idx - 1].isdigit()):
            typo_hits.append([idx, idx + 1, "straight_quote"])

    word_count = 0
    cyr_word_count = 0
    for m in _RE_WORD.finditer(text):
        s, e = m.start(), m.end()
        if any(occupied[s:e]):
            continue
        tok = m.group(0)
        # Strip leading/trailing non-letter apostrophes/backticks from word token
        lead = 0
        while lead < len(tok) and tok[lead] in _CONFUSABLE_APOS | {"’"}:
            lead += 1
        trail = len(tok)
        while trail > lead and tok[trail - 1] in _CONFUSABLE_APOS | {"’"}:
            trail -= 1
        if lead >= trail:
            continue
        s += lead
        e = s + (trail - lead)
        tok = tok[lead:trail]

        word_count += 1
        has_cyr = any(_is_cyrillic(c) for c in tok)
        has_lat = any("A" <= c <= "Z" or "a" <= c <= "z" for c in tok)
        if has_cyr:
            cyr_word_count += 1
            for offset, c in enumerate(tok):
                if c in _RUSSIAN_ONLY:
                    russian_hits.append([s + offset, c])
            if any(c in _CONFUSABLE_APOS for c in tok):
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
