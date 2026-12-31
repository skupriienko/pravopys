"""Deterministic, span-safe evaluators for Ukrainian Orthography 2026 & Encyclopedic Canon."""

from __future__ import annotations

import bisect
import re
from typing import Any

from ..config import PravopysConfig
from ..data import strip_stress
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
    MORPHOLOGY_CALQUES,
    PARALLEL_VARIANTS,
    PIV_FUSED_NOUNS,
    PIV_FUSED_STEMS,
    PREFIX_CORRECTIONS,
    PREFIXOID_HYPHEN_EXCEPTIONS,
    PREFIXOIDS_TOGETHER,
    SIMPLIFICATION_CORRECTIONS,
    SOFT_SIGN_CORRECTIONS,
    STEM_REPLACEMENTS,
    WORD_BOUNDARY_LEFT,
    WORD_BOUNDARY_RIGHT,
)
from ..models import Diagnostic, Fix, FixSafety, Severity, TextEdit
from .catalog import RULE_REGISTRY, resolve_selected_codes

_CYR_TO_LAT_CONFUSABLES = str.maketrans(
    {
        "a": "а",
        "e": "е",
        "i": "і",
        "o": "о",
        "p": "р",
        "c": "с",
        "x": "х",
        "y": "у",
        "A": "А",
        "B": "В",
        "E": "Е",
        "H": "Н",
        "I": "І",
        "K": "К",
        "M": "М",
        "O": "О",
        "P": "Р",
        "C": "С",
        "T": "Т",
        "X": "Х",
    }
)
_CONFUSABLE_APOS_TABLE = str.maketrans({"'": "’", "`": "’", "´": "’", "‘": "’", "ʼ": "’"})
_RE_WORD = re.compile(r"[А-ЯІЇЄҐа-яіїєґA-Za-z\u0301\u0300’'ʼ´‘`\-]+")
_VOWELS = frozenset("аеєиіїоуюяАЕЄИІЇОУЮЯ")
_VOWELS_LOWER = frozenset("аеєиіїоуюя")
_IOTATED = frozenset("яюєїЯЮЄЇ")
_IOTATED_OR_Y = frozenset("яюєїй")
_CYR_CONSONANTS_LOWER = frozenset("бвгґджзйклмнпрстфхцчшщь")
_SIBILANTS_LOWER = frozenset("зсцжшч")
_PREFIXOIDS_SET = frozenset(PREFIXOIDS_TOGETHER)
_RE_CYR_STEM = re.compile(r"^[А-ЯІЇЄҐа-яіїєґ\u0301\u0300’'ʼ]+(?:-[А-ЯІЇЄҐа-яіїєґ\u0301\u0300’'ʼ]+)?$")
_RE_HEADING_DOT = re.compile(r"(?m)^(#{1,6}\s+[^\n.?!:]{2,})\.$")
_RE_NUM_RANGE = re.compile(r"(?<![\d\-–])(\d+)-(\d+)(?![\d\-–])")
_RE_PIV_SEP = re.compile(r"^(пі[\u0301\u0300]?в)[-’'ʼ`´‘]([А-ЯІЇЄҐа-яіїєґ\u0301\u0300’'ʼ]{2,})$", re.IGNORECASE)
_RE_PIV_IOTATED = re.compile(r"^(пі[\u0301\u0300]?в)([яюєїЯЮЄЇ][а-яіїєґ\u0301\u0300]{2,})$", re.IGNORECASE)
_RE_PIV_FUSED = re.compile(r"^(пі[\u0301\u0300]?в)([А-ЯІЇЄҐа-яіїєґ\u0301\u0300]{3,})$", re.IGNORECASE)
_RE_EUP_UV = re.compile(r"(?<=[\s,;(])([увУВ])(?=\s+[А-ЯІЇЄҐа-яіїєґ\u0301\u0300’']+)")
_RE_EUP_IY = re.compile(
    r"([А-ЯІЇЄҐа-яіїєґ\u0301\u0300’']+)[ \t]+([ій])[ \t]+([А-ЯІЇЄҐа-яіїєґ\u0301\u0300’']+)"
)
_RE_EUP_Z = re.compile(
    r"(?:^|(?<=[\s,;(—–]))(з|З|зі|Зі|ЗІ)[ \t]+([А-ЯІЇЄҐа-яіїєґ\u0301\u0300’']+)"
)
_RE_SPACE_BEFORE_PUNCT = re.compile(r"(?<=\S)[ \t]+([,;:\!\?])|(?<=\S)(?<!\.)[ \t]+\.(?![\.A-Za-z0-9А-ЯІЇЄҐа-яіїєґ_])")
_RE_BIDI_INVISIBLE = re.compile(r"[\u202A-\u202E\u2066-\u2069\u200B-\u200D\uFEFF\u00AD]+")
_RE_DSTU_CITY_BEFORE_COLON = re.compile(
    r"(?:Київ|Харків|Львів|Одеса|Дніпро|[КХЛОД]\.)$"
)
_RE_DSTU_BIBLIO_LINE = re.compile(r"(?:\s/\s|\bURL:|\bISBN\b|дата звернення|\b\d+\s*с\.|№\s*\d+|від\s+\d{2}\.\d{2}\.\d{4})")
_RE_CONFUSABLE_APOS_IN_CYR = re.compile(r"(?<=[А-ЯІЇЄҐа-яіїєґ\u0301\u0300])['`´‘ʼ](?=[А-ЯІЇЄҐа-яіїєґ\u0301\u0300])")

_WORD_DICT_RULES: list[tuple[str, dict[str, str], str]] = [
    ("CON006", G_WITH_UPTURN_REPLACEMENTS, "§ 6"),
    ("APO007", APOSTROPHE_CORRECTIONS, "§ 7"),
    ("SFT026", SOFT_SIGN_CORRECTIONS, "§§ 26–27"),
    ("SMP028", SIMPLIFICATION_CORRECTIONS, "§ 28"),
    ("SMP029", GEMINATION_CORRECTIONS, "§§ 29–30, 128"),
    ("PFX031", PREFIX_CORRECTIONS, "§ 31"),
    ("LOAN126", LOANWORD_CORRECTIONS, "§ 126"),
]


def _build_line_index(text: str) -> list[int]:
    starts = [0]
    for idx, ch in enumerate(text):
        if ch == "\n":
            starts.append(idx + 1)
    return starts


def _offset_to_lc(line_starts: list[int], offset: int) -> tuple[int, int]:
    row = bisect.bisect_right(line_starts, offset)
    col = offset - line_starts[row - 1] + 1
    return row, col


def _is_protected(spans: list[tuple[int, int]], start: int, end: int) -> bool:
    for s, e in spans:
        if start < e and end > s:
            return True
        if s >= end:
            break
    return False


def _match_case(original: str, replacement: str) -> str:
    letters = [c for c in original if c.isalpha()]
    if letters and all(c.isupper() for c in letters):
        return replacement.upper()
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def _split_stress_units(word: str) -> list[str]:
    units: list[str] = []
    for ch in word:
        if ch in ("\u0301", "\u0300") and units:
            units[-1] += ch
        else:
            units.append(ch)
    return units


def _apply_stem_replacement(word: str) -> str | None:
    units = _split_stress_units(word)
    plain_chars = [strip_stress(u).lower() for u in units]
    plain = "".join(plain_chars)
    for bad_stem, good_stem, whole_only in STEM_REPLACEMENTS:
        if whole_only:
            if plain != bad_stem:
                continue
            pos = 0
        else:
            pos = plain.find(bad_stem)
            if pos == -1:
                continue
        matched = units[pos : pos + len(bad_stem)]
        matched_base = "".join(strip_stress(u) for u in matched)
        cased = _match_case(matched_base, good_stem)
        rebuilt: list[str] = []
        if len(bad_stem) == len(good_stem):
            for idx, ch in enumerate(cased):
                stress = matched[idx][1:] if len(matched[idx]) > 1 else ""
                rebuilt.append(ch + stress)
        else:
            # 1-char deletion of 'й' in фойє/лойяльн/фейєрверк/конвейєр: keep stress on non-'й' units
            kept_units = [u for u in matched if strip_stress(u).lower() != "й"]
            for idx, ch in enumerate(cased):
                stress = kept_units[idx][1:] if idx < len(kept_units) and len(kept_units[idx]) > 1 else ""
                rebuilt.append(ch + stress)
        candidate = "".join(units[:pos]) + "".join(rebuilt) + "".join(units[pos + len(bad_stem) :])
        if candidate != word:
            return candidate
    return None


def _is_piv_fused(plain_low: str) -> bool:
    if plain_low in PIV_FUSED_NOUNS:
        return True
    return any(plain_low.startswith(stem) for stem in PIV_FUSED_STEMS)


def _is_dstu_biblio_colon(text: str, space_start: int, colon_end: int) -> bool:
    if colon_end < len(text) and text[colon_end : colon_end + 1] != " ":
        return False
    line_start = text.rfind("\n", 0, space_start) + 1
    line_end = text.find("\n", colon_end)
    if line_end == -1:
        line_end = len(text)
    before_colon = text[line_start:space_start]
    if _RE_DSTU_CITY_BEFORE_COLON.search(before_colon):
        return True
    line = text[line_start:line_end]
    return bool(_RE_DSTU_BIBLIO_LINE.search(line))


def _find_cyrillic_quote_pairs(text: str) -> list[tuple[int, int]]:
    """Find (start, end) spans of paired straight quotes enclosing Cyrillic while guarding inch marks (e.g. 15\")."""
    if '"' not in text:
        return []
    pairs: list[tuple[int, int]] = []
    pos = 0
    for line in text.splitlines(keepends=True):
        q_indices = [idx for idx, ch in enumerate(line) if ch == '"']
        if len(q_indices) >= 2:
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
                        pairs.append((pos + open_qi, pos + close_qi + 1))
                    k = found_close + 1
                else:
                    k += 1
        pos += len(line)
    return pairs


def _is_emoji_zwj(text: str, start: int, end: int) -> bool:
    if text[start:end] != "\u200d":
        return False
    if start <= 0 or end >= len(text):
        return False
    prev_cp = ord(text[start - 1])
    next_cp = ord(text[end])
    return prev_cp > 0x2600 and next_cp > 0x2600


def evaluate_rules(
    text: str,
    scan: dict[str, Any],
    config: PravopysConfig,
    *,
    filename: str = "<stdin>",
) -> list[Diagnostic]:
    """Evaluate all enabled rules over unprotected prose spans."""
    selected = resolve_selected_codes(config, filename=filename)
    protected: list[tuple[int, int]] = sorted((int(s), int(e)) for s, e, _ in scan.get("protected_spans", []))
    line_starts = _build_line_index(text)
    diagnostics: list[Diagnostic] = []

    def _add(
        code: str,
        start: int,
        end: int,
        message: str,
        *,
        suggestion: str = "",
        replacement: str | None = None,
        safety: FixSafety | None = None,
        severity: Severity = Severity.WARNING,
    ) -> None:
        if code not in selected or _is_protected(protected, start, end):
            return
        spec = RULE_REGISTRY.get(code)
        if spec is None:
            return
        snippet = text[start:end]
        if strip_stress(snippet).lower() in config.allowed_words or snippet in config.protected_terms:
            return
        r1, c1 = _offset_to_lc(line_starts, start)
        r2, c2 = _offset_to_lc(line_starts, end)
        fix: Fix | None = None
        eff_safety = safety or spec.fix_safety
        if replacement is not None and eff_safety != FixSafety.DISPLAY_ONLY:
            fix = Fix(
                edits=(TextEdit(start, end, replacement),), safety=eff_safety, message=f"Замінити на «{replacement}»"
            )
        diagnostics.append(
            Diagnostic(
                code=code,
                rule_name=spec.name,
                section=spec.section_ref,
                message=message,
                start=start,
                end=end,
                line=r1,
                column=c1,
                end_line=r2,
                end_column=c2,
                snippet=snippet,
                suggestion=suggestion or replacement or "",
                severity=severity,
                fix=fix,
                filename=filename,
            )
        )

    # 1. Mixed-script homoglyphs (non-hyphenated sub-atoms only so IT-сектор, VIP-клієнт stay intact)
    for s, _e, tok in scan.get("mixed_script_tokens", []):
        sub_offset = int(s)
        for part in str(tok).split("-"):
            if part:
                cyr_cnt = sum(1 for c in part if "\u0400" <= c <= "\u052f")
                lat_cnt = sum(1 for c in part if "A" <= c <= "Z" or "a" <= c <= "z")
                if cyr_cnt > 0 and lat_cnt > 0 and cyr_cnt >= lat_cnt:
                    fixed_tok = part.translate(_CYR_TO_LAT_CONFUSABLES)
                    if fixed_tok != part:
                        _add(
                            "TYP001",
                            sub_offset,
                            sub_offset + len(part),
                            f"Змішано латинські та кириличні літери у слові «{part}».",
                            suggestion=fixed_tok,
                            replacement=fixed_tok,
                            severity=Severity.ERROR,
                        )
            sub_offset += len(part) + 1

    for pos, ch in scan.get("russian_letter_hits", []):
        _add(
            "TYP002",
            int(pos),
            int(pos) + 1,
            f"Виявлено ненормативну для української абетки літеру «{ch}».",
            severity=Severity.ERROR,
        )

    # Typography hits from scanner (double space, spaced hyphen, confusable apostrophes)
    for s, e, kind in scan.get("typography_hits", []):
        s_i, e_i = int(s), int(e)
        if kind == "ascii_apostrophe":
            frag = text[s_i:e_i]
            # Skip 'пів'яблука' -> handled cleanly by CMP036 without duplicate TYP003
            if _RE_PIV_SEP.fullmatch(frag):
                continue
            fixed_apos = _RE_CONFUSABLE_APOS_IN_CYR.sub(lambda m: m.group(0).translate(_CONFUSABLE_APOS_TABLE), frag)
            if fixed_apos != frag:
                _add(
                    "TYP003",
                    s_i,
                    e_i,
                    "Використано ненормативний апостроф замість типографського ’ (U+2019).",
                    replacement=fixed_apos,
                )
        elif kind == "double_space":
            # Avoid overlapping with TYP006 when double space immediately precedes punctuation
            if e_i < len(text) and text[e_i] in ",.;:!?":
                continue
            if s_i > 0 and text[s_i - 1] != "\n" and e_i < len(text) and text[e_i] != "\n":
                _add("TYP005", s_i, e_i, "Зайвий подвійний пробіл.", replacement=" ")
        elif kind == "spaced_hyphen":
            _add("PNC161", s_i, e_i, "Ужито дефіс із пробілами замість довгого тире « — ».", replacement=" — ")

    # TYP004: paired straight quotes containing Cyrillic (inch marks like 15" / \d" are NEVER flagged!)
    for qs, qe in _find_cyrillic_quote_pairs(text):
        _add(
            "TYP004",
            qs,
            qe,
            "Використано прямі лапки замість кутових « ».",
            replacement=f"«{text[qs + 1 : qe - 1]}»",
            severity=Severity.INFO,
        )

    # TYP006: space before punctuation (. , ; : ! ?) with DSTU 8302:2015 bibliographic ' : ' guard
    for m in _RE_SPACE_BEFORE_PUNCT.finditer(text):
        punct = m.group(1) or "."
        if punct == ":" and _is_dstu_biblio_colon(text, m.start(), m.end()):
            continue
        _add(
            "TYP006",
            m.start(),
            m.end(),
            f"Зайвий пробіл перед розділовим знаком «{punct}».",
            replacement=punct,
        )

    # TYP007: Bidi controls, zero-width chars, soft hyphen
    for m in _RE_BIDI_INVISIBLE.finditer(text):
        if _is_emoji_zwj(text, m.start(), m.end()):
            continue
        _add(
            "TYP007",
            m.start(),
            m.end(),
            "Виявлено прихований символ керування напрямком (Bidi), нульової ширини або м’який перенос.",
            replacement="",
            severity=Severity.ERROR,
        )

    for m in _RE_NUM_RANGE.finditer(text):
        _add(
            "PNC161",
            m.start(),
            m.end(),
            "У числовому діапазоні використовується коротке тире (–) без пробілів.",
            replacement=f"{m.group(1)}–{m.group(2)}",
        )

    for m in _RE_HEADING_DOT.finditer(text):
        _add(
            "PNC155",
            m.start(1),
            m.end(),
            "У кінці заголовка/рубрики крапка не ставиться (§ 155).",
            replacement=m.group(1),
        )

    # 2. Unambiguous collocations for removed homographs (track covered spans to prevent single-word dupes)
    collocation_spans: list[tuple[int, int]] = []
    for bad_phrase, good_phrase, code, _sec, msg in COLLOCATION_REPLACEMENTS:
        escaped_phrase = re.escape(bad_phrase).replace(r"\ ", r"\s+")
        pat = f"{WORD_BOUNDARY_LEFT}{escaped_phrase}{WORD_BOUNDARY_RIGHT}"
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            if _is_protected(protected, m.start(), m.end()):
                continue
            repl = _match_case(m.group(0), good_phrase)
            _add(code, m.start(), m.end(), msg, replacement=repl)
            collocation_spans.append((m.start(), m.end()))

    # 3. Word-level normative dictionary rules + STEM_REPLACEMENTS + CMP035 + CMP036
    for m in _RE_WORD.finditer(text):
        s_i, e_i = m.start(), m.end()
        word = m.group(0)
        # Strip leading/trailing hyphens or apostrophes from word boundaries
        lead = 0
        while lead < len(word) and word[lead] in "-'’ʼ´‘`":
            lead += 1
        trail = len(word)
        while trail > lead and word[trail - 1] in "-'’ʼ´‘`":
            trail -= 1
        if lead >= trail:
            continue
        s_i += lead
        e_i = s_i + (trail - lead)
        word = word[lead:trail]

        if _is_protected(protected, s_i, e_i):
            continue
        plain_low = strip_stress(word).lower()

        matched_dict = False
        matched_loan = False
        in_collocation = any(s_i >= cs and e_i <= ce for cs, ce in collocation_spans)

        for code, table, sec in _WORD_DICT_RULES:
            if plain_low in table:
                if code == "CON006" and in_collocation:
                    matched_dict = True
                    continue
                repl = _match_case(word, table[plain_low])
                if repl != word:
                    _add(
                        code,
                        s_i,
                        e_i,
                        f"Порушення орфографічної норми ({sec}): «{word}» → «{repl}».",
                        replacement=repl,
                    )
                    matched_dict = True
                    if code == "LOAN126":
                        matched_loan = True

        # STEM_REPLACEMENTS (LOAN126) for inflected & prefixed forms
        if not matched_loan:
            stem_repl = _apply_stem_replacement(word)
            if stem_repl is not None and stem_repl != word:
                _add(
                    "LOAN126",
                    s_i,
                    e_i,
                    f"Порушення орфографічної норми (§ 126): «{word}» → «{stem_repl}».",
                    replacement=stem_repl,
                )

        # Prefixoids together (§§ 35, 40) + apostrophe insertion (§ 7, ч. 2, п. 4) + proper noun guard
        if not matched_dict and "-" in word:
            hyphen_idx = word.find("-")
            pfx_orig = word[:hyphen_idx]
            rest_orig = word[hyphen_idx + 1 :]
            pfx_plain = strip_stress(pfx_orig).lower()
            rest_plain = strip_stress(rest_orig)
            if (
                pfx_plain in _PREFIXOIDS_SET
                and plain_low not in PREFIXOID_HYPHEN_EXCEPTIONS
                and len(rest_plain) >= 2
                and _RE_CYR_STEM.fullmatch(rest_orig)
            ):
                # § 35, ч. 6, п. 4, прим. 1: keep hyphen before capitalized proper nouns or ALL-CAPS abbreviations
                pfx_letters = [c for c in pfx_orig if c.isalpha()]
                pfx_is_all_upper = bool(pfx_letters) and all(c.isupper() for c in pfx_letters)
                if not (not pfx_is_all_upper and rest_plain[:1].isupper()):
                    if pfx_plain in CONSONANT_PREFIXOIDS_APOSTROPHE and rest_plain[:1] in _IOTATED:
                        fused = f"{pfx_orig}’{rest_orig}"
                    else:
                        fused = f"{pfx_orig}{rest_orig}"
                    _add(
                        "CMP035",
                        s_i,
                        e_i,
                        f"Іншомовний префіксоїд пишемо разом (§ 35): «{word}» → «{fused}».",
                        replacement=fused,
                    )

        # 'пів' with hyphen/apostrophe or fused (§ 36) — stress-safe slicing!
        piv_m = _RE_PIV_SEP.fullmatch(word)
        if piv_m:
            sep = f"{piv_m.group(1)} {piv_m.group(2)}"
            _add(
                "CMP036",
                s_i,
                e_i,
                f"Невідмінюване «пів» пишемо окремо (§ 36): «{word}» → «{sep}».",
                replacement=sep,
            )
        else:
            piv_iot = _RE_PIV_IOTATED.fullmatch(word)
            if piv_iot and not _is_piv_fused(plain_low):
                sep = f"{piv_iot.group(1)} {piv_iot.group(2)}"
                _add(
                    "CMP036",
                    s_i,
                    e_i,
                    f"Невідмінюване «пів» пишемо окремо (§ 36): «{word}» → «{sep}».",
                    replacement=sep,
                )
            else:
                piv_f = _RE_PIV_FUSED.fullmatch(word)
                if (
                    piv_f
                    and not _is_piv_fused(plain_low)
                    and plain_low.endswith(("а", "я", "у", "ю", "и", "і"))
                ):
                    sep = f"{piv_f.group(1)} {piv_f.group(2)}"
                    _add(
                        "CMP036",
                        s_i,
                        e_i,
                        f"Можливе роздільне написання «пів» із родовим відмінком (§ 36): «{sep}».",
                        suggestion=sep,
                        replacement=sep,
                        safety=FixSafety.UNSAFE,
                    )

    # 4. Euphony у/в (§ 23), і/й (§ 24), з/із/зі (§ 25) ignoring U+0301 stress marks
    for m in _RE_EUP_UV.finditer(text):
        s_i, e_i = m.start(1), m.end(1)
        if _is_protected(protected, s_i, e_i):
            continue
        prep = m.group(1)
        after_slice = strip_stress(text[e_i:].lstrip())
        before_slice = strip_stress(text[:s_i].rstrip())
        if not after_slice or not before_slice:
            continue
        prev_ch = before_slice[-1]
        next_ch = after_slice[0]
        if not (prev_ch.isalpha() and next_ch.isalpha()):
            continue
        prev_is_vowel = prev_ch in _VOWELS
        next_is_vowel = next_ch in _VOWELS
        next_is_v_cluster = next_ch.lower() in ("в", "ф") or (
            len(after_slice) >= 2 and after_slice[:2].lower() in ("ль", "св", "тв", "хв", "цв", "дв", "зв")
        )
        if prep.lower() == "в" and (next_is_v_cluster or (not prev_is_vowel and not next_is_vowel)):
            repl = "У" if prep.isupper() else "у"
            _add(
                "EUP023",
                s_i,
                e_i,
                "Для милозвучності перед збігом приголосних або в/ф уживайте «у» (§ 23).",
                replacement=repl,
                safety=FixSafety.UNSAFE,
            )
        elif prep.lower() == "у" and prev_is_vowel and next_is_vowel:
            repl = "В" if prep.isupper() else "в"
            _add(
                "EUP023",
                s_i,
                e_i,
                "Між голосними для милозвучності уживайте «в» (§ 23).",
                replacement=repl,
                safety=FixSafety.UNSAFE,
            )

    if "EUP024" in selected:
        for m in _RE_EUP_IY.finditer(text):
            s_i, e_i = m.start(2), m.end(2)
            if _is_protected(protected, s_i, e_i) or _is_protected(protected, m.start(1), m.end(1)) or _is_protected(protected, m.start(3), m.end(3)):
                continue
            prev_plain = strip_stress(m.group(1)).lower()
            conj = m.group(2)
            next_plain = strip_stress(m.group(3)).lower()
            if not prev_plain or not next_plain:
                continue
            prev_ch = prev_plain[-1]
            next_ch = next_plain[0]
            if conj == "і":
                if (
                    prev_ch in _VOWELS_LOWER
                    and next_ch in _CYR_CONSONANTS_LOWER
                    and next_ch != "й"
                    and next_plain not in ("в", "у")
                ):
                    _add(
                        "EUP024",
                        s_i,
                        e_i,
                        "Після голосного перед приголосним для милозвучності уживайте «й» (§ 24).",
                        replacement="й",
                        safety=FixSafety.UNSAFE,
                    )
            elif conj == "й" and (prev_ch in _CYR_CONSONANTS_LOWER or next_ch in _IOTATED_OR_Y):
                _add(
                    "EUP024",
                    s_i,
                    e_i,
                    "Після приголосного або перед й, є, ї, ю, я уживайте «і» (§ 24).",
                    replacement="і",
                    safety=FixSafety.UNSAFE,
                )

    if "EUP025" in selected:
        for m in _RE_EUP_Z.finditer(text):
            s_i, e_i = m.start(1), m.end(1)
            if _is_protected(protected, s_i, e_i) or _is_protected(protected, m.start(2), m.end(2)):
                continue
            prep = m.group(1)
            next_plain = strip_stress(m.group(2)).lower()
            if len(next_plain) < 2:
                continue
            prep_low = prep.lower()
            if prep_low == "з":
                needs_zi = (
                    next_plain == "мною"
                    or next_plain.startswith("льв")
                    or (next_plain[0] in _SIBILANTS_LOWER and next_plain[1] in _CYR_CONSONANTS_LOWER)
                )
                if needs_zi:
                    repl = _match_case(prep, "зі")
                    _add(
                        "EUP025",
                        s_i,
                        e_i,
                        "Перед збігом приголосних зі свистячими/шиплячими уживайте «зі» (§ 25).",
                        replacement=repl,
                        safety=FixSafety.UNSAFE,
                    )
            elif prep_low == "зі" and next_plain[0] in _VOWELS_LOWER:
                repl = "З" if prep[:1].isupper() else "з"
                _add(
                    "EUP025",
                    s_i,
                    e_i,
                    "Перед голосним для милозвучності уживайте «з» замість «зі» (§ 25).",
                    replacement=repl,
                    safety=FixSafety.UNSAFE,
                )

    # 5. Morphological calques (explicit Unicode boundaries, INF116 synthetic imperative, DISPLAY_ONLY 'відноситися до')
    for pat, repl_pat, code, sec, msg, safety_str, fixed_suggestion in MORPHOLOGY_CALQUES:
        eff_safety = FixSafety(safety_str)
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            if eff_safety == FixSafety.DISPLAY_ONLY or repl_pat is None:
                _add(
                    code,
                    m.start(),
                    m.end(),
                    f"{msg} ({sec})",
                    suggestion=fixed_suggestion,
                    replacement=None,
                    safety=FixSafety.DISPLAY_ONLY,
                )
            elif repl_pat == "__IMPERATIVE__":
                verb_low = strip_stress(m.group(1)).lower()
                synth = IMPERATIVE_SYNTHETIC_MAP.get(verb_low, verb_low)
                repl = _match_case(m.group(0), synth)
                _add(
                    code,
                    m.start(),
                    m.end(),
                    msg,
                    suggestion=repl,
                    replacement=repl,
                    safety=eff_safety,
                )
            else:
                raw_repl = m.expand(repl_pat) if "\\" in repl_pat else repl_pat
                repl = _match_case(m.group(0), raw_repl)
                _add(
                    code,
                    m.start(),
                    m.end(),
                    f"{msg} ({sec})" if sec not in msg else msg,
                    suggestion=repl,
                    replacement=repl,
                    safety=eff_safety,
                )

    # 6. DSTU 3582:2013 abbreviations
    for bad_abbr, good_abbr in DSTU_ABBREVIATION_ERRORS.items():
        for m in re.finditer(rf"(?<![А-ЯІЇЄҐа-яіїєґ]){re.escape(bad_abbr)}(?=\s|$|[,;)])", text):
            _add(
                "CAP062",
                m.start(),
                m.end(),
                f"Порушення скорочення за ДСТУ 3582:2013 / § 62: «{bad_abbr}» → «{good_abbr}».",
                replacement=good_abbr,
            )

    # 7. Variant policy (academic-main / variant-b / consistent-per-doc)
    if "VAR001" in selected and config.variant_policy != "preserve":
        used_a: list[tuple[int, int, str, str]] = []
        used_b: list[tuple[int, int, str, str]] = []
        for main_v, alt_v in PARALLEL_VARIANTS:
            for m in re.finditer(rf"{WORD_BOUNDARY_LEFT}{re.escape(main_v)}{WORD_BOUNDARY_RIGHT}", text, re.IGNORECASE):
                used_a.append((m.start(), m.end(), m.group(0), _match_case(m.group(0), alt_v)))
            for m in re.finditer(rf"{WORD_BOUNDARY_LEFT}{re.escape(alt_v)}{WORD_BOUNDARY_RIGHT}", text, re.IGNORECASE):
                used_b.append((m.start(), m.end(), m.group(0), _match_case(m.group(0), main_v)))
        if config.variant_policy == "academic-main":
            for s_i, e_i, orig, repl in used_b:
                _add(
                    "VAR001",
                    s_i,
                    e_i,
                    f"Політика «academic-main» рекомендує основний варіант «{repl}» замість «{orig}».",
                    replacement=repl,
                    safety=FixSafety.UNSAFE,
                )
        elif config.variant_policy == "variant-b":
            for s_i, e_i, orig, repl in used_a:
                _add(
                    "VAR001",
                    s_i,
                    e_i,
                    f"Політика «variant-b» рекомендує паралельний варіант «{repl}» замість «{orig}».",
                    replacement=repl,
                    safety=FixSafety.UNSAFE,
                )
        elif config.variant_policy == "consistent-per-doc" and used_a and used_b:
            for s_i, e_i, _orig, repl in used_b:
                _add(
                    "VAR001",
                    s_i,
                    e_i,
                    f"Змішано паралельні варіанти в одному документі; уніфікуйте до «{repl}».",
                    replacement=repl,
                    safety=FixSafety.UNSAFE,
                )

    # 8. Encyclopedic Canon checks (active when ENC* rules are selected)
    if any(c.startswith("ENC") for c in selected):
        first_line = text.lstrip().splitlines()[0] if text.strip() else ""
        if first_line and " — " in first_line and "\u0301" not in first_line.split(" — ", 1)[0]:
            pos0 = text.find(first_line)
            head_end = pos0 + len(first_line.split(" — ", 1)[0])
            _add(
                "ENC001",
                pos0,
                head_end,
                "У заголовковому гаслі енциклопедичної статті бракує знака наголосу (U+0301).",
                severity=Severity.WARNING,
            )

        for phrase in ENC_TEMPORAL_DEIXIS:
            pat = rf"{WORD_BOUNDARY_LEFT}{re.escape(phrase)}{WORD_BOUNDARY_RIGHT}"
            for m in re.finditer(pat, text, re.IGNORECASE):
                _add(
                    "ENC002",
                    m.start(),
                    m.end(),
                    f"Уникайте часового дейктика «{m.group(0)}»; зазначте точний рік або дату.",
                )

        for word in ENC_PANEGYRICS:
            pat = rf"{WORD_BOUNDARY_LEFT}{re.escape(word)}{WORD_BOUNDARY_RIGHT}"
            for m in re.finditer(pat, text, re.IGNORECASE):
                _add(
                    "ENC003",
                    m.start(),
                    m.end(),
                    f"Оцінний епітет «{m.group(0)}» порушує нейтральність енциклопедичного стилю; замініть точним фактом.",
                )

        for bad_pl, good_pl in ENC_PLEONASMS.items():
            pat = rf"{WORD_BOUNDARY_LEFT}{re.escape(bad_pl)}{WORD_BOUNDARY_RIGHT}"
            for m in re.finditer(pat, text, re.IGNORECASE):
                _add(
                    "ENC004",
                    m.start(),
                    m.end(),
                    f"Плеоназм «{m.group(0)}» → «{good_pl}».",
                    replacement=_match_case(m.group(0), good_pl),
                )

        for abbr_city, full_city in ENC_CITY_ABBREVS.items():
            for m in re.finditer(re.escape(abbr_city), text):
                _add(
                    "ENC005",
                    m.start(),
                    m.end(),
                    f"У бібліографії (ДСТУ 8302:2015) місто подається повністю: «{full_city}».",
                    replacement=full_city,
                )

        for enc in ENC_BANNED_ENCYCLOPEDIAS:
            pat = rf"{WORD_BOUNDARY_LEFT}{re.escape(enc)}{WORD_BOUNDARY_RIGHT}"
            for m in re.finditer(pat, text):
                _add(
                    "ENC006",
                    m.start(),
                    m.end(),
                    f"Заборонене посилання на вторинну енциклопедію «{enc}» у списку літератури.",
                    severity=Severity.ERROR,
                )

    diagnostics.sort(key=lambda d: (d.line, d.column, d.code))
    return diagnostics
