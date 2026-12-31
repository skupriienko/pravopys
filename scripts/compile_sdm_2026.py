#!/usr/bin/env python3
"""Deterministic compiler from the official SDM-2026 PDF to sections.json & index_lexicon.json."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess  # nosec B404
import sys
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent
EXPECTED_PDF_SHA256 = "e593956bfba6737d991a76fa86970db9c10a5cd7fd8895bae67f2b9a950c3a92"
EXPECTED_PDF_PAGES = 426
MAX_SUMMARY_CHARS = 420

_LATIN_ACUTE_TO_CYR_STRESSED: dict[str, str] = {
    "á": "а\u0301",
    "é": "е\u0301",
    "í": "і\u0301",
    "ó": "о\u0301",
    "ú": "у\u0301",
    "ý": "у\u0301",
    "Á": "А\u0301",
    "É": "Е\u0301",
    "Í": "І\u0301",
    "Ó": "О\u0301",
    "Ú": "У\u0301",
    "Ý": "У\u0301",
}

_LATIN_ACUTE_TO_CYR_PLAIN = str.maketrans(
    {
        "á": "а",
        "à": "а",
        "é": "е",
        "è": "е",
        "í": "і",
        "ì": "і",
        "ó": "о",
        "ò": "о",
        "ú": "у",
        "ù": "у",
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
        "Ú": "У",
        "Ù": "У",
        "Ý": "У",
        "Ỳ": "У",
    }
)

_CYR = r"[А-Яа-яІіЇїЄєҐґ]"
_RE_LATIN_ACUTE_IN_CYR = re.compile(
    rf"(?<={_CYR})[áéíóúýÁÉÍÓÚÝ]|[áéíóúýÁÉÍÓÚÝ](?={_CYR})"
    rf"|(?<={_CYR}[-’'])[áéíóúýÁÉÍÓÚÝ]|[áéíóúýÁÉÍÓÚÝ](?=[-’']{_CYR})"
)
_RE_ANY_LATIN_ACUTE = re.compile(r"[áéíóúýÁÉÍÓÚÝ]")
_RE_TOC_END = re.compile(r"(?:…|\.{2,})[.…]*\s*(\d+)\s*$")
_RE_PART_LINE = re.compile(r"^\s*4(?:\.\d+)+\.\s+.+$")
_RE_SEC_LINE = re.compile(r"^\s*§\s*(\d+)\.\s*(.*)$")
_RE_TABLE_HEADER = re.compile(
    r"^\s*(?:Однина|Множина|Тверда група|М’яка група|Мішана група|"
    r"Чол\.\s*рід|Середн\.\s*рід|Жін\.\s*рід|І+\s*дієвідміна|Інфінітив\s+1\s*ос\.)\b"
)
_RE_TABLE_START_ROW = re.compile(r"^\s*(?:Н\.\s+(?:[–—-]|[а-яіїєґ]|.+ {3,})|1\s*ос\.\s+)")
_RE_TABLE_ROW = re.compile(r"^\s*(?:Н\.|Р\.|Д\.|Зн\.|Ор\.|М\.|Кл\.|[123]\s*ос\.)\s+")
_RE_PROSE_START = re.compile(r"^\s*(?:\d+[.)]\s+|Примітка\b|[а-яіїєґ]\)\s+)")
_RE_BAD_INDEX_HEAD_START = re.compile(r"^(?:§|ч\.|п\.|пп\.|прим\.)")

_BOUNDARY_PART_PREFIXES: dict[int, str] = {
    4: "4.2.1",
    7: "4.2.2",
    11: "4.2.3",
    26: "4.2.6",
    34: "4.2.10",
    35: "4.2.11",
    61: "4.2.12",
    62: "4.2.13",
    64: "4.2.14",
    65: "4.2.15",
    120: "4.3.5",
    122: "4.4.1",
    154: "4.5.3",
    155: "4.6",
}

_REQUIRED_INDEX_QUERIES: tuple[str, ...] = (
    "київ",
    "автомобіль",
    "проєкт",
    "контрадмірал",
    "індик",
    "пів києва",
    "півострів",
    "сторінка",
)

# Broken intra-word stress-space stems observed in legacy extractors and PDF typos
_RE_BROKEN_STRESS_SPACE = re.compile(
    r"(?:(?<=^)|(?<=[\s(«]))[АЕЄИІЇОУЮЯ]\u0301 [а-яіїєґ]{2,}"
    r"|(?:абсолю|ви|я|сходи|ад’ю|гуся|теля|лю|оди|календаря|Саарбрю|Ковалю|Барбю|блю|бою|Брю|Б’ю|Бю|валю|жадню|волелю|В’ю|Вю|Ю|гіпю|Гнатю|горю|Револю)\u0301 [а-яіїєґ]+"
)


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_cyrillic_acutes(text: str) -> str:
    """Convert precomposed Latin acute vowels inside Cyrillic words to Cyrillic + U+0301."""
    return _RE_LATIN_ACUTE_IN_CYR.sub(lambda m: _LATIN_ACUTE_TO_CYR_STRESSED[m.group(0)], text)


def fix_intra_word_stress_spaces(text: str) -> str:
    """Remove spurious intra-word spaces immediately after combining acute U+0301."""
    return re.sub(r"(?:(?<=^)|(?<=[\s(«]))([АЕЄИІЇОУЮЯ]\u0301) ([а-яіїєґ]{2,})", r"\1\2", text)


def strip_stress(text: str) -> str:
    """Convert Latin acute vowels to Cyrillic, strip stress marks, and normalize to NFC."""
    mapped = text.translate(_LATIN_ACUTE_TO_CYR_PLAIN)
    cleaned = "".join(ch for ch in unicodedata.normalize("NFD", mapped) if ch not in ("\u0301", "\u0300"))
    return unicodedata.normalize("NFC", cleaned)


def extract_pdf_pages(pdf_path: Path) -> list[str]:
    """Extract layout-preserving UTF-8 text per page via Poppler pdftotext."""
    pdftotext_bin = shutil.which("pdftotext") or "pdftotext"
    proc = subprocess.run(  # nosec B603  # noqa: S603
        [pdftotext_bin, "-layout", str(pdf_path), "-"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
        timeout=60,
    )
    raw = proc.stdout.decode("utf-8")
    pages = raw.split("\f")
    # pdftotext emits a trailing form-feed producing one empty trailing element
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    if len(pages) != EXPECTED_PDF_PAGES:
        raise ValueError(f"Expected {EXPECTED_PDF_PAGES} PDF pages, extracted {len(pages)}")
    return pages


def extract_alphabet_metadata(pages: list[str]) -> dict[str, Any]:
    """Extract section 4.1 (Український алфавіт) metadata from page 17."""
    page_17 = pages[16].splitlines()
    letters: list[dict[str, Any]] = []
    for ln in page_17:
        m = re.match(r"^\s*(\d{1,2})\s+([А-ЯІЇЄҐЬ])\s+([а-яіїєґь])\s+(.+?)\s*$", ln)
        if m:
            letters.append(
                {
                    "order": int(m.group(1)),
                    "upper": m.group(2),
                    "lower": m.group(3),
                    "name": unicodedata.normalize("NFC", m.group(4).strip()),
                }
            )
    return {
        "part": "4.1. Український алфавіт",
        "page": 17,
        "letter_count": len(letters),
        "letters": letters,
    }


def _clean_toc_title(sec_num: int, title: str) -> str:
    cleaned = normalize_cyrillic_acutes(re.sub(r"\s+", " ", title).strip())
    # Strip any trailing footnote superscript digits glued to titles
    cleaned = re.sub(r"(?<=\D)\s*\d{1,2}$", "", cleaned).strip()
    if sec_num == 164:
        return "Лапки (« », “ ”, „ “, „ ”)"
    if sec_num == 165:
        return "Скісна риска (/)"
    return unicodedata.normalize("NFC", cleaned)


def parse_toc(pages: list[str]) -> dict[int, dict[str, Any]]:
    """Parse authoritative Table of Contents (pages 2-7) for §§ 1-168 parts and titles."""
    toc_lines: list[str] = []
    for pno in range(2, 8):
        for ln in pages[pno - 1].splitlines():
            s = ln.strip()
            if not s or s == str(pno) or s == "ЗМІСТ":
                continue
            toc_lines.append(s)

    entries: list[str] = []
    cur = ""
    for s in toc_lines:
        cur = f"{cur} {s}".strip() if cur else s
        if _RE_TOC_END.search(cur):
            entries.append(cur)
            cur = ""
    if cur:
        raise ValueError(f"Unclosed TOC entry: {cur!r}")

    toc_sections: dict[int, dict[str, Any]] = {}
    current_part = ""
    for entry in entries:
        label = re.sub(r"\s+", " ", _RE_TOC_END.sub("", entry).strip())
        pm = re.match(r"^(4(?:\.\d+)+)\.\s*(.+)$", label)
        sm = re.match(r"^§\s*(\d+)\.\s*(.+)$", label)
        if pm:
            current_part = unicodedata.normalize(
                "NFC", f"{pm.group(1)}. {normalize_cyrillic_acutes(pm.group(2).strip())}"
            )
        elif sm:
            sec_num = int(sm.group(1))
            if not current_part:
                raise ValueError(f"Section § {sec_num} appeared before any 4.x part heading in TOC")
            toc_sections[sec_num] = {
                "section": sec_num,
                "part": current_part,
                "title": _clean_toc_title(sec_num, sm.group(2)),
            }

    if sorted(toc_sections) != list(range(1, 169)):
        missing = sorted(set(range(1, 169)) - set(toc_sections))
        raise ValueError(f"TOC parse incomplete; missing sections: {missing}")
    return toc_sections


def _is_table_start(ln: str) -> bool:
    return bool(_RE_TABLE_HEADER.match(ln) or _RE_TABLE_START_ROW.match(ln))


def _is_table_continuation(ln: str) -> bool:
    s = ln.strip()
    if not s:
        return False
    if _RE_PROSE_START.match(ln):
        return False
    if _RE_TABLE_ROW.match(ln) or _RE_TABLE_HEADER.match(ln):
        return True
    lead = len(ln) - len(ln.lstrip(" "))
    # Table cell continuations are deeply indented, multi-column, or parenthesized variant endings
    if lead >= 10 or re.search(r"\S {4,}\S", s) or s.startswith("(") or s.startswith("…"):
        return True
    # Single-word or hyphen-segmented paradigm cell like "га́рн-ий"
    return bool(len(s.split()) <= 2 and "-" in s)


def _merge_superscript_fraction_lines(lines: list[str]) -> list[str]:
    """Merge standalone superscript numerator lines (e.g. '1   1   1') into following bare '⁄' fractions."""
    merged: list[str] = []
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if (
            i + 1 < len(lines)
            and re.fullmatch(r"\d+(?:\s+\d+)*", s)
            and "\u2044" in lines[i + 1]
            and re.search(r"(?<!\d)\u2044", lines[i + 1])
        ):
            nums = s.split()
            nxt = lines[i + 1]
            num_iter = iter(nums)

            def _fill(_m: re.Match[str], it: Iterator[str] = num_iter) -> str:
                n = next(it, "")
                return f"{n}\u2044"

            merged.append(re.sub(r"(?<!\d)\u2044", _fill, nxt))
            i += 2
            continue
        merged.append(lines[i])
        i += 1
    return merged


def _format_paradigm_summary(title: str, lines: list[str], existing_prose: str) -> str:
    """Format a paradigm-only section's declension rows into clean readable Ukrainian prose."""
    has_two_cols = any("Однина" in ln and "Множина" in ln for ln in lines)
    rows: list[tuple[str, str, str]] = []
    for ln in lines:
        m = re.match(r"^\s*(Н\.|Р\.|Д\.|Зн\.|Ор\.|М\.|Кл\.)\s+(.+)$", ln)
        if not m:
            continue
        case = m.group(1)
        rest = m.group(2).strip()
        if has_two_cols:
            cols = re.split(r" {3,}", rest)
            if len(cols) >= 2:
                rows.append((case, cols[0].strip(), cols[1].strip()))
            else:
                rows.append((case, rest, ""))
        else:
            rows.append((case, re.sub(r"\s+", " ", rest), ""))

    if has_two_cols and rows:
        sg = ", ".join(f"{c} {a}" for c, a, _ in rows if a)
        pl = ", ".join(f"{c} {b}" for c, _, b in rows if b)
        return re.sub(r"\s+", " ", f"{title}: однина — {sg}; множина — {pl}.").strip()
    if rows:
        forms = "; ".join(f"{c} {a}" for c, a, _ in rows if a)
        prefix = existing_prose.rstrip(":").strip()
        text = f"{prefix}: {forms}." if prefix else f"{title}: {forms}."
        return re.sub(r"\s+", " ", text).strip()
    return existing_prose


def _append_body_line(cur_lines: list[str], line_text: str) -> None:
    if cur_lines:
        prev = cur_lines[-1]
        last_tok = prev.split()[-1] if prev.split() else prev
        first_tok = line_text.split()[0] if line_text.split() else line_text
        if (
            prev.endswith("-")
            and not prev.endswith(" -")
            and not last_tok.startswith("-")
            and first_tok.lower() not in {"та", "і", "й"}
            and re.match(r"^[А-Яа-яІіЇїЄєҐґA-Za-z]", first_tok)
        ):
            cur_lines[-1] = prev + line_text
            return
    cur_lines.append(line_text)


def parse_sections(pages: list[str], toc_sections: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract clean rule bodies, summaries, notes_count, and char_count for §§ 1-168 (pages 17-213)."""
    body_lines: list[tuple[int, str]] = []
    for pno in range(17, 214):
        raw_lines = pages[pno - 1].splitlines()
        if raw_lines and raw_lines[0].strip() == str(pno):
            raw_lines = raw_lines[1:]
        # Strip bottom footnotes (standalone footnote number 1..25 followed by "Про ..." / "Правопис ...")
        cut_at = len(raw_lines)
        for i in range(max(0, len(raw_lines) - 12), len(raw_lines)):
            s = raw_lines[i].strip()
            if (
                pno != 17
                and re.fullmatch(r"\d{1,2}", s)
                and 1 <= int(s) <= 25
                and i + 1 < len(raw_lines)
                and re.match(r"^\s*(?:Про |Правопис )", raw_lines[i + 1])
            ):
                cut_at = i
                break
        page_clean = _merge_superscript_fraction_lines(raw_lines[:cut_at])
        for ln in page_clean:
            if re.match(r"^\s*_{5,}\s*$", ln):
                continue
            body_lines.append((pno, ln))

    sec_starts: list[tuple[int, int, int]] = []
    for i, (pno, ln) in enumerate(body_lines):
        m = _RE_SEC_LINE.match(ln)
        if m:
            sec_starts.append((i, int(m.group(1)), pno))

    if [x[1] for x in sec_starts] != list(range(1, 169)):
        raise ValueError(f"Body § headings mismatch: found {len(sec_starts)} headings")

    sections_out: list[dict[str, Any]] = []
    for idx, (start_i, sec_num, _pno) in enumerate(sec_starts):
        end_i = sec_starts[idx + 1][0] if idx + 1 < len(sec_starts) else len(body_lines)
        slice_lines = [ln for _, ln in body_lines[start_i:end_i]]

        # Trim trailing 4.x part/subpart headings that introduce the next section
        non_empty = [k for k, ln in enumerate(slice_lines) if ln.strip()]
        trim_end = len(slice_lines)
        for k in non_empty[-12:]:
            if _RE_PART_LINE.match(slice_lines[k]):
                tail = [slice_lines[j].strip() for j in range(k + 1, len(slice_lines)) if slice_lines[j].strip()]
                if all(
                    _RE_PART_LINE.match(t) or not re.match(r"^(?:\d+\.|Примітка|\d+\))", t)
                    for t in tail
                ):
                    trim_end = k
                    break
        slice_lines = slice_lines[:trim_end]

        # Skip the section's own single- or multi-line § heading
        body_offset = 1
        for j in range(1, min(len(slice_lines), 10)):
            s = slice_lines[j].strip()
            if not s:
                body_offset = j + 1
                break
            if re.match(r"^1\.\s*[А-ЯІЇЄҐA-Z«(]", s):
                body_offset = j
                break
            if _is_table_start(slice_lines[j]):
                body_offset = j
                break
            body_offset = j + 1

        sec_body_lines: list[str] = []
        for ln in slice_lines[body_offset:]:
            ln2 = normalize_cyrillic_acutes(ln)
            ln2 = fix_intra_word_stress_spaces(ln2)
            ln2 = re.sub(r"^(\s*\d+\.)([А-ЯІЇЄҐ])", r"\1 \2", ln2)
            sec_body_lines.append(unicodedata.normalize("NFC", ln2))

        raw_body = "\n".join(sec_body_lines).strip()
        notes_count = sum(1 for ln in sec_body_lines if ln.strip().startswith("Примітка"))

        # Assemble clean prose paragraphs excluding declension/conjugation tables (stateful)
        paras: list[str] = []
        cur_p: list[str] = []
        in_table = False
        for ln in sec_body_lines:
            s = ln.strip()
            if not s:
                if cur_p:
                    paras.append(" ".join(cur_p))
                    cur_p = []
                continue
            if _is_table_start(ln):
                in_table = True
                if cur_p:
                    paras.append(" ".join(cur_p))
                    cur_p = []
                continue
            if in_table:
                if _is_table_continuation(ln):
                    continue
                in_table = False
            lead = len(ln) - len(ln.lstrip(" "))
            if lead >= 3 and cur_p:
                paras.append(" ".join(cur_p))
                cur_p = [s]
            else:
                _append_body_line(cur_p, s)
        if cur_p:
            paras.append(" ".join(cur_p))

        prose = re.sub(r"\s+", " ", " ".join(paras)).strip()
        # Strip inline footnote superscript digits (1..18) embedded in prose
        prose = re.sub(r"(?<=[а-яіїєґА-ЯІЇЄҐ])\s+(?:1[0-8]|[1-9])\s+(?=[а-яіїєґ])", " ", prose)
        prose = re.sub(r"(?<=\))\s+(?:1[0-8]|[1-9])(?=\s+[а-яіїєґ]|[:.,;])", "", prose)
        prose = re.sub(r"(?<=[а-яіїєґ])(?:1[0-8]|[1-9])(?=[:.,;])", "", prose)

        title = toc_sections[sec_num]["title"]
        if len(prose) < 60:
            prose = _format_paradigm_summary(title, sec_body_lines, prose)

        if len(prose) > MAX_SUMMARY_CHARS:
            summary = prose[: MAX_SUMMARY_CHARS - 1].rsplit(" ", 1)[0].rstrip(",;:…") + "…"
        else:
            summary = prose

        sections_out.append(
            {
                "section": sec_num,
                "part": toc_sections[sec_num]["part"],
                "title": title,
                "summary": summary,
                "notes_count": notes_count,
                "char_count": len(raw_body),
            }
        )

    return sections_out


def _split_index_entry(raw_entry: str) -> tuple[str, str]:
    """Split an index entry cleanly before the first § (or before '(' enclosing the first §)."""
    s = normalize_cyrillic_acutes(raw_entry)
    s = fix_intra_word_stress_spaces(s)
    s = unicodedata.normalize("NFC", re.sub(r"\s+", " ", s).strip())

    pos = s.find("§")
    if pos == -1:
        return s, ""

    # If the first § sits inside unclosed parentheses (e.g. "Ки́ївський (... § 53, ч. 6; ...)"),
    # split before the outermost unclosed '(' so head has balanced parens and zero '§'.
    open_stack: list[int] = []
    for i in range(pos):
        ch = s[i]
        if ch == "(":
            open_stack.append(i)
        elif ch == ")" and open_stack:
            open_stack.pop()

    split_at = open_stack[0] if open_stack else pos
    head = s[:split_at].strip()
    ref = s[split_at:].strip().rstrip(",; ")
    # Close a single unclosed outer parenthesis caused by a PDF typo (e.g. "польови́й")
    if ref.startswith("(") and ref.count("(") == ref.count(")") + 1:
        ref = ref + ")"
    return head, ref


def parse_index(pages: list[str]) -> list[dict[str, str]]:
    """Parse Покажчик + Буквено-цифрові позначення (pages 214-426) with hanging-indent joining."""
    raw_entries: list[str] = []
    cur_entry = ""

    def _flush_entry() -> None:
        nonlocal cur_entry
        if cur_entry:
            raw_entries.append(cur_entry)
            cur_entry = ""

    for pno in range(214, 427):
        for ln in pages[pno - 1].splitlines():
            s = ln.strip()
            if not s or s == str(pno):
                continue
            if s in {"ПОКАЖЧИК", "БУКВЕНО-ЦИФРОВІ ПОЗНАЧЕННЯ"} or re.match(r"^_{5,}$", s):
                _flush_entry()
                continue
            lead = len(ln) - len(ln.lstrip(" "))
            # Centered single-letter Cyrillic section divider (А .. Я)
            if lead >= 20 and len(s) == 1 and re.match(r"^[А-ЯІЇЄҐ]$", s):
                _flush_entry()
                continue
            # Superscript fraction numerator on previous line joined with '⁄denom ...' (p. 425)
            if cur_entry and re.fullmatch(r"\d+", cur_entry) and s.startswith("\u2044"):
                cur_entry = cur_entry + s
                continue
            # Hanging-indented continuation line (including across page breaks)
            if lead >= 2:
                if cur_entry:
                    if (
                        cur_entry.endswith("-")
                        and not cur_entry.endswith(" -")
                        and re.match(r"^[А-Яа-яІіЇїЄєҐґA-Za-z]", s)
                    ):
                        cur_entry = cur_entry + s
                    else:
                        cur_entry = cur_entry + " " + s
                else:
                    cur_entry = s
            else:
                _flush_entry()
                cur_entry = s
    _flush_entry()

    entries: list[dict[str, str]] = []
    for raw in raw_entries:
        head, ref = _split_index_entry(raw)
        if not head or not ref:
            raise ValueError(f"Malformed index entry without head/ref split: {raw!r}")
        entries.append(
            {
                "head": head,
                "plain": strip_stress(head).lower(),
                "ref": ref,
            }
        )
    return entries


def validate_compiled_dataset(
    sections: list[dict[str, Any]],
    index_entries: list[dict[str, str]],
    alphabet: dict[str, Any],
) -> None:
    """Enforce strict post-compile data integrity invariants before writing artifacts."""
    if alphabet.get("letter_count") != 33:
        raise ValueError(f"Section 4.1 alphabet invariant failed: got {alphabet.get('letter_count')} letters")

    if len(sections) != 168:
        raise ValueError(f"Expected 168 sections, got {len(sections)}")
    if [s["section"] for s in sections] != list(range(1, 169)):
        raise ValueError("Sections are not strictly numbered 1..168")

    sec_map = {int(s["section"]): s for s in sections}
    for sec_num, expected_prefix in _BOUNDARY_PART_PREFIXES.items():
        part = str(sec_map[sec_num]["part"])
        if not part.startswith(f"{expected_prefix}."):
            raise ValueError(f"Boundary invariant failed for § {sec_num}: expected {expected_prefix}., got {part!r}")

    for s in sections:
        sec_num = s["section"]
        title = str(s["title"])
        summary = str(s["summary"])
        part = str(s["part"])
        if not title or not summary:
            raise ValueError(f"Empty title/summary in § {sec_num}")
        if title == summary:
            raise ValueError(f"Stubbed section where title == summary in § {sec_num}")
        if len(summary) > MAX_SUMMARY_CHARS:
            raise ValueError(f"Summary exceeds {MAX_SUMMARY_CHARS} chars in § {sec_num}: {len(summary)}")
        if re.search(r"\d+$", title):
            raise ValueError(f"Trailing footnote digit in § {sec_num} title: {title!r}")
        if _RE_ANY_LATIN_ACUTE.search(title) or _RE_ANY_LATIN_ACUTE.search(summary) or _RE_ANY_LATIN_ACUTE.search(part):
            raise ValueError(f"Unnormalized Latin acute vowel in § {sec_num}")
        if _RE_BROKEN_STRESS_SPACE.search(summary):
            raise ValueError(f"Broken intra-word stress-space in § {sec_num} summary: {summary!r}")
        if "Однина" in summary or "Множина" in summary:
            raise ValueError(f"Collapsed declension table in § {sec_num} summary: {summary!r}")
        if sec_num != 145 and re.search(r"\b4\.\d+", summary):
            raise ValueError(f"Leaked part heading in § {sec_num} summary: {summary!r}")

    if len(index_entries) < 8500:
        raise ValueError(f"Expected >= 8500 index entries, got {len(index_entries)}")

    plain_set: set[str] = set()
    for idx, entry in enumerate(index_entries):
        head = entry["head"]
        plain = entry["plain"]
        ref = entry["ref"]
        if not head or not plain or not ref:
            raise ValueError(f"Empty field in index entry #{idx}: {entry!r}")
        if "§" in head:
            raise ValueError(f"Section sign '§' leaked into head #{idx}: {head!r}")
        if _RE_BAD_INDEX_HEAD_START.match(head):
            raise ValueError(f"Invalid head prefix in entry #{idx}: {head!r}")
        if head.count("(") != head.count(")"):
            raise ValueError(f"Unbalanced parentheses in head #{idx}: {head!r}")
        if ref.endswith(",") or ref.endswith(";"):
            raise ValueError(f"Dangling punctuation in ref #{idx}: {ref!r}")
        if "\u0306" in plain or "\u0308" in plain or "\u0301" in plain or "\u0300" in plain:
            raise ValueError(f"Decomposed/stressed mark in plain #{idx}: {plain!r}")
        if _RE_ANY_LATIN_ACUTE.search(head) or _RE_ANY_LATIN_ACUTE.search(plain) or _RE_ANY_LATIN_ACUTE.search(ref):
            raise ValueError(f"Latin acute vowel leaked into index entry #{idx}: {entry!r}")
        if _RE_BROKEN_STRESS_SPACE.search(head):
            raise ValueError(f"Broken intra-word stress-space in head #{idx}: {head!r}")
        plain_set.add(plain)

    for q in _REQUIRED_INDEX_QUERIES:
        if not any(q == p or q in p for p in plain_set):
            raise ValueError(f"Required index lookup missing: {q!r}")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compile official SDM-2026 PDF into sections.json and index_lexicon.json."
    )
    parser.add_argument(
        "--pdf",
        type=Path,
        default=Path(os.environ["PRAVOPYS_SDM_PDF"]) if os.environ.get("PRAVOPYS_SDM_PDF") else None,
        help="Path to the official SDM-2026 PDF (or set PRAVOPYS_SDM_PDF).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(os.environ.get("PRAVOPYS_DATA_DIR", str(_REPO_ROOT / "src/pravopys/data"))),
        help="Output directory for sections.json and index_lexicon.json.",
    )
    parser.add_argument(
        "--skip-sha256",
        action="store_true",
        help="Skip verifying the official SDM-2026 PDF SHA-256 digest.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.pdf is None:
        parser.error("Provide the official SDM-2026 PDF via --pdf or PRAVOPYS_SDM_PDF.")
    pdf_path: Path = args.pdf.expanduser().resolve()
    if not pdf_path.is_file():
        raise FileNotFoundError(f"SDM-2026 PDF not found: {pdf_path}")

    if not args.skip_sha256:
        actual_sha = compute_sha256(pdf_path)
        if actual_sha != EXPECTED_PDF_SHA256:
            raise ValueError(
                f"SDM-2026 PDF SHA-256 mismatch: expected {EXPECTED_PDF_SHA256}, got {actual_sha}"
            )

    pages = extract_pdf_pages(pdf_path)
    alphabet = extract_alphabet_metadata(pages)
    toc_sections = parse_toc(pages)
    sections = parse_sections(pages, toc_sections)
    index_entries = parse_index(pages)

    validate_compiled_dataset(sections, index_entries, alphabet)

    out_dir: Path = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "sections.json").write_text(
        json.dumps(sections, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "index_lexicon.json").write_text(
        json.dumps(index_entries, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"Compiled {len(sections)} sections (plus 4.1 alphabet: {alphabet['letter_count']} letters) "
        f"and {len(index_entries)} index entries into {out_dir}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
