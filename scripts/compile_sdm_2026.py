#!/usr/bin/env python3
"""Deterministic compiler from reconstructed SDM-2026 Markdown to sections.json & index_lexicon.json."""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
SDM_MD = Path(
    os.environ.get(
        "PRAVOPYS_SDM_MD",
        str(Path.home() / "src/vue/content_plain_text/requirements/sdm-ukrayinskii-pravopis-vidannia.md"),
    )
)
OUT_DIR = Path(
    os.environ.get(
        "PRAVOPYS_DATA_DIR",
        str(_REPO_ROOT / "src/pravopys/data"),
    )
)

_RE_SEC_HEADING = re.compile(r"^#{1,4}\s*§\s*(\d+)\.\s*(.+)$")
_RE_PART_HEADING = re.compile(r"^#{1,3}\s*(4\.\d+(?:\.\d+)*)\.\s*(.+)$")
_RE_INDEX_LINE = re.compile(r"^(.+?)\s+(§\s*\d+(?:,\s*(?:ч\.|п\.|пп\.|прим\.)[^§\n]*)?)$")


def strip_stress(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if ch not in ("\u0301", "\u0300"))


def main() -> None:
    if not SDM_MD.is_file():
        raise FileNotFoundError(f"Missing reconstructed SDM Markdown: {SDM_MD}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    lines = SDM_MD.read_text(encoding="utf-8").splitlines()

    # Locate body start ("4. Український правопис") and index start (after § 168)
    body_start = 0
    index_start = len(lines)
    seen_168 = False
    for idx, ln in enumerate(lines):
        if ln.strip() in {"4. Український правопис", "## 4. Український правопис"} and idx > 400:
            body_start = idx
        if "§ 168." in ln and idx > 1000:
            seen_168 = True
        if seen_168 and (
            ln.strip() in {"# Покажчик", "Покажчик", "ПОКАЖЧИК"} or (idx > body_start + 5000 and ln.strip() == "А")
        ):
            index_start = idx
            break

    sections: dict[int, dict[str, object]] = {}
    current_part = "4. Український правопис"
    current_sec: int | None = None
    buf: list[str] = []

    def _flush() -> None:
        nonlocal current_sec, buf
        if current_sec is None:
            return
        raw_body = "\n".join(buf).strip()
        summary_lines = [line.strip() for line in buf if line.strip() and not line.strip().startswith("#")]
        summary = " ".join(summary_lines[:3])[:420]
        notes = [line.strip() for line in buf if line.strip().startswith("Примітка")]
        sections[current_sec] = {
            "section": current_sec,
            "part": current_part,
            "title": sections[current_sec]["title"],
            "summary": summary,
            "notes_count": len(notes),
            "char_count": len(raw_body),
        }
        buf = []

    for ln in lines[body_start:index_start]:
        s = ln.strip()
        pm = _RE_PART_HEADING.match(s)
        if pm:
            current_part = f"{pm.group(1)}. {pm.group(2).strip()}"
            continue
        sm = _RE_SEC_HEADING.match(s)
        if sm:
            sec_num = int(sm.group(1))
            if 1 <= sec_num <= 168:
                _flush()
                current_sec = sec_num
                sections[sec_num] = {
                    "section": sec_num,
                    "part": current_part,
                    "title": sm.group(2).strip(),
                    "summary": "",
                    "notes_count": 0,
                    "char_count": 0,
                }
                continue
        if current_sec is not None:
            buf.append(ln)
    _flush()

    # Fallback: ensure all 1..168 exist even if a § heading wrapped across lines
    for num in range(1, 169):
        if num not in sections:
            for ln in lines[body_start:index_start]:
                m = re.match(rf"^(?:#{{1,4}}\s*)?§\s*{num}\.\s*(.+)$", ln.strip())
                if m:
                    sections[num] = {
                        "section": num,
                        "part": "4. Український правопис",
                        "title": m.group(1).strip(),
                        "summary": m.group(1).strip(),
                        "notes_count": 0,
                        "char_count": len(m.group(1)),
                    }
                    break

    ordered_sections = [sections[i] for i in sorted(sections)]
    (OUT_DIR / "sections.json").write_text(
        json.dumps(ordered_sections, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Parse Покажчик
    index_entries: list[dict[str, str]] = []
    for ln in lines[index_start + 1 :]:
        s = ln.strip()
        if not s or len(s) <= 2:
            continue
        m = _RE_INDEX_LINE.match(s)
        if m:
            head = m.group(1).strip()
            ref = m.group(2).strip()
            index_entries.append(
                {
                    "head": head,
                    "plain": strip_stress(head).lower(),
                    "ref": ref,
                }
            )

    (OUT_DIR / "index_lexicon.json").write_text(
        json.dumps(index_entries, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Compiled {len(ordered_sections)} sections and {len(index_entries)} index entries into {OUT_DIR}")


if __name__ == "__main__":
    main()
