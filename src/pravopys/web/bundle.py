"""Compact browser payload compiler and standalone JS bundle builder for pravopys."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Final

from .._version import __version__
from ..data import load_index_lexicon, load_sections, strip_stress
from ..data.orthography_tables import (
    APOSTROPHE_CORRECTIONS,
    COLLOCATION_REPLACEMENTS,
    CONSONANT_PREFIXOIDS_APOSTROPHE,
    DSTU_ABBREVIATION_ERRORS,
    ENC_BANNED_ENCYCLOPEDIAS,
    ENC_CITY_ABBREVS,
    ENC_PANEGYRICS,
    ENC_PLEONASMS,
    ENC_TEMPORAL_DEIXIS,
    G_WITH_UPTURN_REPLACEMENTS,
    GEMINATION_CORRECTIONS,
    IMPERATIVE_SYNTHETIC_MAP,
    LOANWORD_CORRECTIONS,
    PARALLEL_VARIANTS,
    PIV_FUSED_NOUNS,
    PIV_FUSED_STEMS,
    PREFIX_CORRECTIONS,
    PREFIXOIDS_TOGETHER,
    SIMPLIFICATION_CORRECTIONS,
    SOFT_SIGN_CORRECTIONS,
    STEM_REPLACEMENTS,
)
from ..rules.catalog import RULE_REGISTRY

_WEB_DIR = Path(__file__).resolve().parent
_ENGINE_JS_PATH = _WEB_DIR / "engine.js"
_EMBED_MARKER = "/*__PRAVOPYS_EMBEDDED_DATA__*/null"

STANDARD_META: Final[dict[str, Any]] = {
    "effectiveDate": "2026-03-28",
    "decisionNo": "47",
    "decisionDate": "2026-03-01",
    "vruResolution": "4764-IX",
    "vruDate": "2026-01-15",
    "cmuResolution": "398",
    "cmuDate": "2026-03-27",
    "pages": 426,
    "pdfSha256": "e593956bfba6737d991a76fa86970db9c10a5cd7fd8895bae67f2b9a950c3a92",
}

_SECTION_4_1_ALPHABET: Final[list[Any]] = [
    "4.1",
    "4.1. Український алфавіт",
    "Український алфавіт",
    (
        "Український алфавіт складається з 33 букв: А, Б, В, Г, Ґ, Д, Е, Є, Ж, З, И, І, Ї, Й, "
        "К, Л, М, Н, О, П, Р, С, Т, У, Ф, Х, Ц, Ч, Ш, Щ, Ь, Ю, Я. "
        "Апостроф (’) до алфавіту не належить і є надрядковим знаком."
    ),
    0,
]


def _serialize_js_json(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def compile_web_payload(*, include_lexicon: bool = True, include_sections: bool = True) -> dict[str, Any]:
    """Compile compact JSON payload for engine.js (drops unused sdm-sec-* duplicates & redundant lexicon plain keys)."""
    rules_meta: dict[str, list[Any]] = {}
    for code, spec in RULE_REGISTRY.items():
        if spec.name.startswith("sdm-sec-"):
            continue
        rules_meta[code] = [
            spec.prefix,
            spec.name,
            spec.section_ref,
            list(spec.section_nums),
            spec.rationale,
            spec.fix_safety.value,
        ]

    tables: dict[str, Any] = {
        "g_upturn": dict(G_WITH_UPTURN_REPLACEMENTS),
        "apostrophe": dict(APOSTROPHE_CORRECTIONS),
        "soft_sign": dict(SOFT_SIGN_CORRECTIONS),
        "simplification": dict(SIMPLIFICATION_CORRECTIONS),
        "gemination": dict(GEMINATION_CORRECTIONS),
        "prefix": dict(PREFIX_CORRECTIONS),
        "loanword": dict(LOANWORD_CORRECTIONS),
        "stem_replacements": [[bad, good, whole] for bad, good, whole in STEM_REPLACEMENTS],
        "collocations": [list(item) for item in COLLOCATION_REPLACEMENTS],
        "prefixoids_together": list(PREFIXOIDS_TOGETHER),
        "consonant_prefixoids": sorted(CONSONANT_PREFIXOIDS_APOSTROPHE),
        "piv_fused_nouns": sorted(PIV_FUSED_NOUNS),
        "piv_fused_stems": list(PIV_FUSED_STEMS),
        "parallel_variants": [[a, b] for a, b in PARALLEL_VARIANTS],
        "imperative_map": dict(IMPERATIVE_SYNTHETIC_MAP),
        "dstu_abbrevs": dict(DSTU_ABBREVIATION_ERRORS),
        "enc_temporal_deixis": list(ENC_TEMPORAL_DEIXIS),
        "enc_panegyrics": list(ENC_PANEGYRICS),
        "enc_pleonasms": dict(ENC_PLEONASMS),
        "enc_banned_encyclopedias": list(ENC_BANNED_ENCYCLOPEDIAS),
        "enc_city_abbrevs": dict(ENC_CITY_ABBREVS),
    }

    payload: dict[str, Any] = {
        "version": __version__,
        "standardMeta": dict(STANDARD_META),
        "rulesMeta": rules_meta,
        "tables": tables,
    }

    if include_sections:
        packed_sections: list[list[Any]] = [list(_SECTION_4_1_ALPHABET)]
        for sec in load_sections():
            packed_sections.append(
                [
                    int(sec["section"]),
                    str(sec.get("part", "")),
                    str(sec.get("title", "")),
                    str(sec.get("summary", "")),
                    int(sec.get("notes_count", 0)),
                ]
            )
        payload["sections"] = packed_sections

    if include_lexicon:
        # Compact newline-delimited "head\tref" packing: engine.js derives NFC plain lazily on search.
        lex_lines: list[str] = []
        for entry in load_index_lexicon():
            head = str(entry.get("head", "")).replace("\t", " ").replace("\n", " ").strip()
            ref = str(entry.get("ref", "")).replace("\t", " ").replace("\n", " ").strip()
            if not head:
                continue
            # Ensure stress marks and NFC are clean in packed heads
            _ = strip_stress(head)
            lex_lines.append(f"{head}\t{ref}")
        payload["lexiconPacked"] = "\n".join(lex_lines)

    return payload


def build_standalone_js(ui_js_code: str = "", *, include_lexicon: bool = True) -> str:
    """Build a single self-contained JS asset embedding window.Pravopys2026, dataset, and optional UI code."""
    engine_src = _ENGINE_JS_PATH.read_text(encoding="utf-8")
    if _EMBED_MARKER not in engine_src:
        raise RuntimeError(f"Expected embed marker {_EMBED_MARKER!r} in {_ENGINE_JS_PATH}")

    payload = compile_web_payload(include_lexicon=include_lexicon, include_sections=True)
    embedded_json = _serialize_js_json(payload)
    assembled = engine_src.replace(_EMBED_MARKER, embedded_json, 1)

    if ui_js_code and ui_js_code.strip():
        assembled = assembled.rstrip() + "\n" + ui_js_code.strip() + "\n"
    return assembled
