"""Idempotent, span-safe Ukrainian orthography & typography formatter modeled after Ruff."""

from __future__ import annotations

import re

from .config import PravopysConfig
from .rust_bridge import scan_text_fast
from .suppression import extract_fmt_skip_ranges

_RE_SPACED_HYPHEN = re.compile(r"(?<=\S) - (?=\S)")
_RE_NUM_RANGE = re.compile(r"(?<![\d\-–])(\d+)-(\d+)(?![\d\-–])")
_RE_ROMAN_RANGE = re.compile(r"\b([IVXLCDM]{1,6})-([IVXLCDM]{1,6})\b")
_RE_CYR_APOS = re.compile(r"(?<=[А-ЯІЇЄҐа-яіїєґ\u0301\u0300])['`´‘ʼ](?=[А-ЯІЇЄҐа-яіїєґ\u0301\u0300])")
_RE_SPACE_BEFORE_PUNCT = re.compile(r"(?<=\S)[ \t]+([,;:\!\?])|(?<=\S)(?<!\.)[ \t]+\.(?![\.A-Za-z0-9А-ЯІЇЄҐа-яіїєґ_])")
_RE_DSTU_CITY_BEFORE_COLON = re.compile(r"(?:Київ|Харків|Львів|Одеса|Дніпро|[КХЛОД]\.)$")
_RE_DSTU_BIBLIO_LINE = re.compile(r"(?:\s/\s|\bURL:|\bISBN\b|дата звернення|\b\d+\s*с\.|№\s*\d+|від\s+\d{2}\.\d{2}\.\d{4})")
_RE_BIDI_INVISIBLE = re.compile(r"[\u202A-\u202E\u2066-\u2069\u200B-\u200D\uFEFF\u00AD]+")
_RE_DOUBLE_SPACE = re.compile(r"(?<=\S) {2,}(?=\S)")
_RE_INITIALS_POST = re.compile(r"([А-ЯІЇЄҐ][а-яіїєґ\u0301]+)\s+([А-ЯІЇЄҐ]\.)\s*([А-ЯІЇЄҐ]\.)")
_RE_INITIALS_PRE = re.compile(r"([А-ЯІЇЄҐ]\.)\s*([А-ЯІЇЄҐ]\.)\s+([А-ЯІЇЄҐ][а-яіїєґ\u0301]+)")
_RE_PERCENT_SPACE = re.compile(r"(\d)\s+%")


def parse_range_spec(range_spec: str, text: str) -> tuple[int, int]:
    """Parse Ruff-style `<start_line>:<start_col>-<end_line>:<end_col>` into char offsets."""
    lines = text.splitlines(keepends=True)
    line_starts: list[int] = [0]
    for ln in lines:
        line_starts.append(line_starts[-1] + len(ln))

    def _to_offset(part: str, is_end: bool) -> int:
        if not part:
            return len(text) if is_end else 0
        if ":" in part:
            l_str, c_str = part.split(":", 1)
            l_idx = max(1, int(l_str)) - 1
            c_idx = max(1, int(c_str)) - 1
        else:
            l_idx = max(1, int(part)) - 1
            c_idx = 0
        l_idx = min(l_idx, max(0, len(lines) - 1))
        base = line_starts[l_idx] if l_idx < len(line_starts) else len(text)
        return min(len(text), base + c_idx)

    if "-" in range_spec:
        start_p, end_p = range_spec.split("-", 1)
        s_off = _to_offset(start_p.strip(), False)
        e_off = _to_offset(end_p.strip(), True)
    else:
        s_off = _to_offset(range_spec.strip(), False)
        e_off = len(text)
    return min(s_off, e_off), max(s_off, e_off)


def _strip_bidi_safe(segment: str) -> str:
    def _sub(m: re.Match[str]) -> str:
        s, e = m.start(), m.end()
        if (
            segment[s:e] == "\u200d"
            and s > 0
            and e < len(segment)
            and ord(segment[s - 1]) > 0x2600
            and ord(segment[e]) > 0x2600
        ):
            return "\u200d"
        return ""

    return _RE_BIDI_INVISIBLE.sub(_sub, segment)


def _fix_space_before_punct(segment: str) -> str:
    def _sub(m: re.Match[str]) -> str:
        punct = m.group(1) or "."
        if punct == ":":
            s, e = m.start(), m.end()
            if e < len(segment) and segment[e : e + 1] == " ":
                line_start = segment.rfind("\n", 0, s) + 1
                line_end = segment.find("\n", e)
                if line_end == -1:
                    line_end = len(segment)
                if _RE_DSTU_CITY_BEFORE_COLON.search(segment[line_start:s]) or _RE_DSTU_BIBLIO_LINE.search(
                    segment[line_start:line_end]
                ):
                    return m.group(0)
        return punct

    return _RE_SPACE_BEFORE_PUNCT.sub(_sub, segment)


def _replace_cyrillic_quotes(segment: str) -> str:
    if '"' not in segment:
        return segment
    out_parts: list[str] = []
    for line in segment.splitlines(keepends=True):
        q_indices = [idx for idx, ch in enumerate(line) if ch == '"']
        if len(q_indices) < 2:
            out_parts.append(line)
            continue
        kinds: list[str] = []
        for qi in q_indices:
            prev_ch = line[qi - 1] if qi > 0 else ""
            next_ch = line[qi + 1] if qi + 1 < len(line) else ""
            if prev_ch.isdigit():
                kinds.append("digit")
            elif (not prev_ch or prev_ch in " \t([{:—–-") and next_ch and next_ch not in " \t\r\n":
                kinds.append("open")
            elif prev_ch and prev_ch not in " \t\r\n":
                kinds.append("close")
            else:
                kinds.append("other")
        pairs: list[tuple[int, int]] = []
        k = 0
        while k < len(q_indices):
            if kinds[k] == "digit":
                k += 1
                continue
            open_qi = q_indices[k]
            m_idx = k + 1
            found_close = -1
            while m_idx < len(q_indices):
                if kinds[m_idx] == "digit":
                    has_closer_ahead = False
                    for peek in range(m_idx + 1, len(q_indices)):
                        if kinds[peek] == "close":
                            has_closer_ahead = True
                            break
                        if kinds[peek] == "open":
                            break
                    if has_closer_ahead:
                        m_idx += 1
                        continue
                found_close = m_idx
                break
            if found_close != -1:
                close_qi = q_indices[found_close]
                inner = line[open_qi + 1 : close_qi]
                if any("\u0400" <= c <= "\u052f" for c in inner):
                    pairs.append((open_qi, close_qi + 1))
                k = found_close + 1
            else:
                k += 1
        if not pairs:
            out_parts.append(line)
            continue
        buf: list[str] = []
        cur = 0
        for qs, qe in pairs:
            buf.append(line[cur:qs])
            buf.append(f"«{line[qs + 1 : qe - 1]}»")
            cur = qe
        buf.append(line[cur:])
        out_parts.append("".join(buf))
    return "".join(out_parts)


def _format_prose_segment(segment: str, cfg: PravopysConfig) -> str:
    """Format a single unprotected prose slice idempotently."""
    out = _strip_bidi_safe(segment)
    if cfg.apostrophe_style == "typographic":
        out = _RE_CYR_APOS.sub("’", out)

    if cfg.quote_style == "guillemets":
        out = _replace_cyrillic_quotes(out)

    if cfg.dash_style == "typographic":
        out = _RE_SPACED_HYPHEN.sub(" — ", out)
        out = _RE_NUM_RANGE.sub(r"\1–\2", out)
        out = _RE_ROMAN_RANGE.sub(r"\1–\2", out)

    out = _fix_space_before_punct(out)
    out = _RE_DOUBLE_SPACE.sub(" ", out)

    if cfg.nbsp_style != "preserve":
        nbsp = "&nbsp;" if cfg.nbsp_style == "html-entity" else "\u00a0"
        out = _RE_INITIALS_POST.sub(rf"\1{nbsp}\2{nbsp}\3", out)
        out = _RE_INITIALS_PRE.sub(rf"\1{nbsp}\2{nbsp}\3", out)
        out = _RE_PERCENT_SPACE.sub(rf"\1{nbsp}%", out)

    return out


def format_text(
    text: str,
    config: PravopysConfig | None = None,
    *,
    range_spec: str | None = None,
) -> str:
    """Format Ukrainian text idempotently while preserving protected spans and fmt:off."""
    cfg = config or PravopysConfig()
    if not text:
        return text

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    scan = scan_text_fast(normalized)

    locked: list[tuple[int, int]] = [(int(s), int(e)) for s, e, _ in scan.get("protected_spans", [])]
    locked.extend(extract_fmt_skip_ranges(normalized))

    if range_spec:
        r_start, r_end = parse_range_spec(range_spec, normalized)
        if r_start > 0:
            locked.append((0, r_start))
        if r_end < len(normalized):
            locked.append((r_end, len(normalized)))

    # Merge overlapping locked spans
    locked.sort()
    merged: list[tuple[int, int]] = []
    for s, e in locked:
        if s >= e:
            continue
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    chunks: list[str] = []
    cursor = 0
    for s, e in merged:
        if cursor < s:
            chunks.append(_format_prose_segment(normalized[cursor:s], cfg))
        chunks.append(normalized[s:e])
        cursor = e
    if cursor < len(normalized):
        chunks.append(_format_prose_segment(normalized[cursor:], cfg))

    result = "".join(chunks)
    if not range_spec:
        lines = [ln.rstrip(" \t") for ln in result.splitlines()]
        result = "\n".join(lines)
        result = re.sub(r"\n{3,}", "\n\n", result)
        if text.endswith("\n") and result and not result.endswith("\n"):
            result += "\n"
    return result
