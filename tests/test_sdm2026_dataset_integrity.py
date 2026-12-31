"""Integrity tests for compiled SDM-2026 datasets (sections.json & index_lexicon.json)."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from pravopys import get_section_map, load_index_lexicon, load_sections, lookup_index
from pravopys.data import strip_stress

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DATA_DIR = _REPO_ROOT / "src" / "pravopys" / "data"
_COMPILER_PATH = _REPO_ROOT / "scripts" / "compile_sdm_2026.py"

_RE_LATIN_ACUTE = re.compile(r"[áéíóúýÁÉÍÓÚÝ]")
_RE_BAD_INDEX_START = re.compile(r"^(?:§|ч\.|п\.|пп\.|прим\.)")
_RE_STRESS_SPACE_LOWER = re.compile(r"(\S+\u0301) ([а-яіїєґ]\S*)")

# Complete Ukrainian words legitimately ending in a stressed vowel before a following lowercase word
# (e.g. "або́ ж", "коли́ б", "тому́ що", "одна́ дру́га", "«Лісова́ пі́сня»", "міська́ ра́да").
_VALID_STRESSED_FINAL_WORDS: frozenset[str] = frozenset(
    {
        "аби́",
        "або́",
        "адже́",
        "але́",
        "вели́ка",
        "гора́",
        "дарма́",
        "де́",
        "доба́",
        "за́",
        "іди́",
        "її́",
        "його́",
        "коли́",
        "листа́",
        "лісова́",
        "міська́",
        "на́",
        "одна́",
        "одну́",
        "перейти́",
        "піти́",
        "п’ятдесяти́",
        "ра́да",
        "руде́",
        "руже́",
        "свята́",
        "се́",
        "сімдесяти́",
        "слуга́",
        "страсна́",
        "сюди́",
        "таке́",
        "тоді́",
        "тому́",
        "трава́",
        "трьома́",
        "усе́",
        "хіба́",
        "ходи́",
        "хоті́ла",
        "хоча́",
        "шасі́",
        "що́",
        "якщо́",
        "давно́",
        "восьми́",
        "золота́",
    }
)

_EXPECTED_BOUNDARIES: dict[int, str] = {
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


def _strip_leading_punct(token: str) -> str:
    return token.lstrip("(«„“\"'").lower()


def test_sections_count_schema_and_boundaries() -> None:
    raw = json.loads((_DATA_DIR / "sections.json").read_text(encoding="utf-8"))
    assert isinstance(raw, list)
    assert len(raw) == 168

    sections = load_sections()
    sec_map = get_section_map()
    assert len(sections) == 168
    assert [int(s["section"]) for s in sections] == list(range(1, 169))
    assert set(sec_map.keys()) == set(range(1, 169))

    for sec_num, expected_prefix in _EXPECTED_BOUNDARIES.items():
        part = str(sec_map[sec_num]["part"])
        assert part.startswith(f"{expected_prefix}."), f"§ {sec_num}: expected {expected_prefix}., got {part!r}"


def test_sections_titles_and_summaries_clean() -> None:
    sec_map = get_section_map()

    # Former footnote-polluted and ALL-CAPS titles must be clean
    assert sec_map[7]["title"] == "Апостроф"
    assert sec_map[19]["title"] == "Зміни приголосних перед -СЬК-(-ИЙ), -СТВ-(-О)"
    assert sec_map[37]["title"] == "Прикладка"
    assert sec_map[49]["title"] == "Імена людей, міфологічних осіб, клички тварин"
    assert sec_map[56]["title"] == "Назви посад, звання, титули"
    assert sec_map[118]["title"] == "Неозначена форма дієслова (інфінітив)"
    assert sec_map[155]["title"] == "Крапка (.)"
    assert sec_map[159]["title"] == "Крапка з комою (;)"
    assert sec_map[161]["title"] == "Тире (–)"
    assert sec_map[163]["title"] == "Дужки ( ), [ ], < >"
    assert sec_map[164]["title"] == "Лапки (« », “ ”, „ “, „ ”)"
    assert sec_map[165]["title"] == "Скісна риска (/)"
    assert sec_map[167]["title"] == "Розділові знаки для оформлення прямої мови та цитат"

    # Former stubbed sections must have full human-readable rule summaries
    for sec_num in (7, 19, 37, 49, 56, 118, 155, 159, 161, 162, 163, 167):
        assert len(sec_map[sec_num]["summary"]) >= 120
        assert sec_map[sec_num]["title"] != sec_map[sec_num]["summary"]

    # Former split multi-line title sections must start cleanly with rule body "1. "
    for sec_num in (20, 22, 28, 31, 32, 33, 34, 48, 52, 54, 55, 124, 125, 136, 153, 168):
        assert str(sec_map[sec_num]["summary"]).startswith("1. "), f"§ {sec_num} summary did not start cleanly"

    # Former stress-space victims in summaries must be intact single words
    assert "ви́соко" in sec_map[1]["summary"]
    assert "я́кість" in sec_map[4]["summary"]
    assert "аби́хто" in sec_map[39]["summary"]
    assert "сходи́ли" in sec_map[65]["summary"]
    assert "(= 1⁄2)" in sec_map[107]["summary"]
    assert "М. Рильський" in sec_map[164]["summary"]

    for sec_num, item in sec_map.items():
        title = str(item["title"])
        summary = str(item["summary"])
        part = str(item["part"])

        assert title and summary and part
        assert title != summary, f"Stubbed § {sec_num}: title == summary"
        assert len(summary) <= 420, f"§ {sec_num} summary exceeds 420 chars: {len(summary)}"
        assert not re.search(r"\d+$", title), f"Footnote digit glued to § {sec_num} title: {title!r}"
        assert not _RE_LATIN_ACUTE.search(title), f"Latin acute in § {sec_num} title: {title!r}"
        assert not _RE_LATIN_ACUTE.search(summary), f"Latin acute in § {sec_num} summary: {summary!r}"
        assert not _RE_LATIN_ACUTE.search(part), f"Latin acute in § {sec_num} part: {part!r}"
        assert "Однина" not in summary and "Множина" not in summary, f"Table garbage in § {sec_num} summary"
        if sec_num != 145:
            assert not re.search(r"\b4\.\d+", summary), f"Leaked part heading in § {sec_num} summary: {summary!r}"
        assert unicodedata.normalize("NFC", title) == title
        assert unicodedata.normalize("NFC", summary) == summary
        assert int(item["char_count"]) > 0
        assert int(item["notes_count"]) >= 0

        # Zero intra-word stress spaces in summaries
        for match in _RE_STRESS_SPACE_LOWER.finditer(summary):
            left_word = _strip_leading_punct(match.group(1))
            assert left_word in _VALID_STRESSED_FINAL_WORDS, (
                f"Unexpected stress-space in § {sec_num} summary: {match.group(0)!r}"
            )


def test_index_lexicon_integrity_and_normalization() -> None:
    lex = load_index_lexicon()
    assert len(lex) >= 8500

    for idx, entry in enumerate(lex):
        head = entry["head"]
        plain = entry["plain"]
        ref = entry["ref"]

        assert head and plain and ref, f"Empty field in entry #{idx}: {entry!r}"
        assert "\u0306" not in plain and "\u0308" not in plain, f"Decomposed NFD mark in plain #{idx}: {plain!r}"
        assert "\u0301" not in plain and "\u0300" not in plain, f"Stress mark left in plain #{idx}: {plain!r}"
        assert unicodedata.normalize("NFC", plain) == plain, f"Non-NFC plain #{idx}: {plain!r}"
        assert plain == plain.lower(), f"Uppercase character in plain #{idx}: {plain!r}"
        assert plain == strip_stress(head).lower(), f"plain mismatch in entry #{idx}: {head!r} -> {plain!r}"

        assert "§" not in head, f"'§' leaked into head #{idx}: {head!r}"
        assert not _RE_BAD_INDEX_START.match(head), f"Bad head start #{idx}: {head!r}"
        assert head.count("(") == head.count(")"), f"Unbalanced parens in head #{idx}: {head!r}"
        assert ref.count("(") == ref.count(")"), f"Unbalanced parens in ref #{idx}: {ref!r}"
        assert not ref.endswith(",") and not ref.endswith(";"), f"Dangling punctuation in ref #{idx}: {ref!r}"
        assert "§" in ref, f"Missing '§' in ref #{idx}: {ref!r}"

        assert not _RE_LATIN_ACUTE.search(head), f"Latin acute in head #{idx}: {head!r}"
        assert not _RE_LATIN_ACUTE.search(plain), f"Latin acute in plain #{idx}: {plain!r}"
        assert not _RE_LATIN_ACUTE.search(ref), f"Latin acute in ref #{idx}: {ref!r}"

        # Zero intra-word stress spaces in head (only genuine multi-word boundaries allowed)
        for match in _RE_STRESS_SPACE_LOWER.finditer(head):
            left_word = _strip_leading_punct(match.group(1))
            assert left_word in _VALID_STRESSED_FINAL_WORDS, (
                f"Intra-word stress-space in head #{idx}: {match.group(0)!r} ({head!r})"
            )

    # Explicitly confirm legacy broken stress-space entries are now clean
    by_plain = {e["plain"]: e for e in lex}
    assert "абсолютно сухий" in by_plain and by_plain["абсолютно сухий"]["head"] == "абсолю́тно сухи́й"
    assert "ад’юнкт" in by_plain and by_plain["ад’юнкт"]["head"] == "ад’ю́нкт"
    assert "анна київська" in by_plain and by_plain["анна київська"]["head"] == "А́нна Ки́ївська"
    assert "пліч-о-пліч" in by_plain and by_plain["пліч-о-пліч"]["head"] == "пліч-о́-пліч"
    assert any("Е́сслінген-на-Нека́рі" in e["head"] for e in lex)


def test_index_lexicon_canonical_lookups() -> None:
    expected_queries = (
        ("Київ", "київ", "§ 9"),
        ("автомобіль", "автомобіль", "§ 121"),
        ("проєкт", "проєкт", "§ 126"),
        ("контрадмірал", "контрадмірал", "§ 35"),
        ("індик", "індик", "§ 2"),
        ("пів Києва", "пів києва", "§ 36"),
        ("півострів", "півострів", "§ 36"),
    )
    for query, expected_plain, expected_ref_fragment in expected_queries:
        hits = lookup_index(query, limit=10)
        assert hits, f"lookup_index({query!r}) returned no results"
        assert hits[0]["plain"] == expected_plain, f"Top hit for {query!r} was {hits[0]!r}"
        assert expected_ref_fragment in hits[0]["ref"], f"Expected {expected_ref_fragment!r} in {hits[0]['ref']!r}"

    # Existing normative check compatibility
    assert any("106" in item["ref"] for item in lookup_index("сторінка", limit=10))


def test_compiler_source_hygiene() -> None:
    source = _COMPILER_PATH.read_text(encoding="utf-8")
    assert "shell=True" not in source
    assert "Path.home()" not in source
    assert not re.search(r"/(?:Users|[h]ome)/", source)
    assert "PRAVOPYS_SDM_PDF" in source
    assert "e593956bfba6737d991a76fa86970db9c10a5cd7fd8895bae67f2b9a950c3a92" in source
