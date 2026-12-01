"""Inline suppression directives (noqa, fmt: off/on/skip) modeled after Ruff."""

from __future__ import annotations

import re
from collections import defaultdict

from .models import Diagnostic

_RE_NOQA = re.compile(
    r"(?:<!--\s*pravopys:\s*noqa(?::\s*([A-Z0-9,\s]+))?\s*-->|#\s*noqa(?::\s*([A-Z0-9,\s]+))?)",
    re.IGNORECASE,
)
_RE_DISABLE_FILE = re.compile(r"<!--\s*pravopys:\s*disable-file\s*-->", re.IGNORECASE)
_RE_FMT_OFF = re.compile(r"(?:<!--\s*fmt:\s*off\s*-->|#\s*fmt:\s*off\b)", re.IGNORECASE)
_RE_FMT_ON = re.compile(r"(?:<!--\s*fmt:\s*on\s*-->|#\s*fmt:\s*on\b)", re.IGNORECASE)
_RE_FMT_SKIP = re.compile(r"(?:<!--\s*fmt:\s*skip\s*-->|#\s*fmt:\s*skip\b)", re.IGNORECASE)


def is_file_disabled(text: str) -> bool:
    """Return True if the file contains a file-level disable directive."""
    return bool(_RE_DISABLE_FILE.search(text))


def extract_line_noqa(text: str) -> dict[int, set[str] | None]:
    """Map 1-based line numbers to suppressed rule codes (None means suppress all)."""
    suppressed: dict[int, set[str] | None] = {}
    for line_no, line in enumerate(text.splitlines(), start=1):
        m = _RE_NOQA.search(line)
        if not m:
            continue
        codes_raw = m.group(1) or m.group(2)
        if not codes_raw or not codes_raw.strip():
            suppressed[line_no] = None
        else:
            codes = {c.strip().upper() for c in codes_raw.split(",") if c.strip()}
            suppressed[line_no] = codes
    return suppressed


def filter_noqa(text: str, diagnostics: list[Diagnostic]) -> list[Diagnostic]:
    """Filter out diagnostics suppressed by inline noqa or file-level disable."""
    if is_file_disabled(text):
        return []
    line_map = extract_line_noqa(text)
    if not line_map:
        return diagnostics
    kept: list[Diagnostic] = []
    for diag in diagnostics:
        if diag.line in line_map:
            codes = line_map[diag.line]
            if codes is None or diag.code.upper() in codes:
                continue
        kept.append(diag)
    return kept


def extract_fmt_skip_ranges(text: str) -> list[tuple[int, int]]:
    """Return (start_char, end_char) ranges where formatting is disabled via fmt: off/on/skip."""
    ranges: list[tuple[int, int]] = []
    off_start: int | None = None
    offset = 0
    for line in text.splitlines(keepends=True):
        line_len = len(line)
        if off_start is None:
            if _RE_FMT_OFF.search(line):
                off_start = offset
            elif _RE_FMT_SKIP.search(line):
                ranges.append((offset, offset + line_len))
        else:
            if _RE_FMT_ON.search(line):
                ranges.append((off_start, offset + line_len))
                off_start = None
        offset += line_len
    if off_start is not None:
        ranges.append((off_start, len(text)))
    return ranges


def add_noqa_directives(text: str, diagnostics: list[Diagnostic]) -> str:
    """Append `<!-- pravopys: noqa: CODE1, CODE2 -->` to lines with diagnostics."""
    if not diagnostics:
        return text
    by_line: dict[int, list[str]] = defaultdict(list)
    for d in diagnostics:
        if d.code not in by_line[d.line]:
            by_line[d.line].append(d.code)

    lines = text.splitlines(keepends=True)
    out: list[str] = []
    for idx, line in enumerate(lines, start=1):
        codes = by_line.get(idx)
        if codes:
            ending = "\n" if line.endswith("\n") else ""
            body = line[:-1] if ending else line
            tag = f" <!-- pravopys: noqa: {', '.join(sorted(codes))} -->"
            out.append(f"{body}{tag}{ending}")
        else:
            out.append(line)
    return "".join(out)
