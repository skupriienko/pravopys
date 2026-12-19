"""Deterministic, span-safe evaluators for Ukrainian Orthography 2026 & VUE Canon."""

from __future__ import annotations

import bisect
import re
from typing import Any

from ..config import PravopysConfig
from ..data import strip_stress
from ..data.orthography_tables import (
    APOSTROPHE_CORRECTIONS,
    DSTU_ABBREVIATION_ERRORS,
    G_WITH_UPTURN_REPLACEMENTS,
    GEMINATION_CORRECTIONS,
    LOANWORD_CORRECTIONS,
    MORPHOLOGY_CALQUES,
    PARALLEL_VARIANTS,
    PIV_FUSED_NOUNS,
    PREFIX_CORRECTIONS,
    PREFIXOID_HYPHEN_EXCEPTIONS,
    PREFIXOIDS_TOGETHER,
    SIMPLIFICATION_CORRECTIONS,
    SOFT_SIGN_CORRECTIONS,
    VUE_BANNED_ENCYCLOPEDIAS,
    VUE_CITY_ABBREVS,
    VUE_PANEGYRICS,
    VUE_PLEONASMS,
    VUE_TEMPORAL_DEIXIS,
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
_RE_WORD = re.compile(r"[А-ЯІЇЄҐа-яіїєґA-Za-z\u0301\u0300’'\-]+")
_VOWELS = frozenset("аеєиіїоуюяАЕЄИІЇОУЮЯ")
_RE_HEADING_DOT = re.compile(r"(?m)^(#{1,6}\s+[^\n.?!:]{2,})\.$")
_RE_SPACED_HYPHEN = re.compile(r"(?<=\S) - (?=\S)")
_RE_NUM_RANGE = re.compile(r"(?<![\d\-–])(\d+)-(\d+)(?![\d\-–])")
_RE_PREFIXOID_HYPHEN = re.compile(
    rf"\b({'|'.join(PREFIXOIDS_TOGETHER)})-([а-яіїєґ’']{{2,}})\b",
    re.IGNORECASE,
)
_RE_PIV_HYPHEN = re.compile(r"\bпів[-’']([А-ЯІЇЄҐа-яіїєґ]{2,})\b", re.IGNORECASE)
_RE_PIV_FUSED = re.compile(r"\bпів([А-ЯІЇЄҐа-яіїєґ]{3,})\b", re.IGNORECASE)
_RE_EUP_UV = re.compile(r"(?<=[\s,;(])([увУВ])(?=\s+[А-ЯІЇЄҐа-яіїєґ\u0301’']+)")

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
    if original.isupper():
        return replacement.upper()
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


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

    # 1. Rust/Python fast scan hits: homoglyphs, Russian letters, typography
    for s, e, tok in scan.get("mixed_script_tokens", []):
        cyr_cnt = sum(1 for c in tok if "\u0400" <= c <= "\u052f")
        lat_cnt = sum(1 for c in tok if "A" <= c <= "Z" or "a" <= c <= "z")
        if cyr_cnt >= lat_cnt:
            fixed_tok = tok.translate(_CYR_TO_LAT_CONFUSABLES)
            _add(
                "TYP001",
                int(s),
                int(e),
                f"Змішано латинські та кириличні літери у слові «{tok}».",
                suggestion=fixed_tok,
                replacement=fixed_tok,
                severity=Severity.ERROR,
            )

    for pos, ch in scan.get("russian_letter_hits", []):
        _add(
            "TYP002",
            int(pos),
            int(pos) + 1,
            f"Виявлено ненормативну для української абетки літеру «{ch}».",
            severity=Severity.ERROR,
        )

    for s, e, kind in scan.get("typography_hits", []):
        s_i, e_i = int(s), int(e)
        if kind == "ascii_apostrophe":
            frag = text[s_i:e_i]
            _add(
                "TYP003",
                s_i,
                e_i,
                "Використано прямий ASCII-апостроф замість ’ (U+2019).",
                replacement=frag.replace("'", "’"),
            )
        elif kind == "double_space":
            _add("TYP005", s_i, e_i, "Зайвий подвійний пробіл.", replacement=" ")
        elif kind == "spaced_hyphen":
            _add("PNC161", s_i, e_i, "Ужито дефіс із пробілами замість довгого тире « — ».", replacement=" — ")
        elif kind == "straight_quote":
            _add("TYP004", s_i, e_i, "Використано прямі лапки замість « ».", severity=Severity.INFO)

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

    # 2. Word-level normative dictionary rules + prefixoids + пів
    for m in _RE_WORD.finditer(text):
        s_i, e_i = m.start(), m.end()
        if _is_protected(protected, s_i, e_i):
            continue
        word = m.group(0)
        plain_low = strip_stress(word).lower()

        for code, table, sec in _WORD_DICT_RULES:
            if plain_low in table:
                repl = _match_case(word, table[plain_low])
                if repl != word:
                    _add(
                        code, s_i, e_i, f"Порушення орфографічної норми ({sec}): «{word}» → «{repl}».", replacement=repl
                    )

        # Prefixoids together (§§ 35, 40)
        pm = _RE_PREFIXOID_HYPHEN.fullmatch(word)
        if pm and plain_low not in PREFIXOID_HYPHEN_EXCEPTIONS:
            fused = f"{pm.group(1)}{pm.group(2)}"
            _add(
                "CMP035",
                s_i,
                e_i,
                f"Іншомовний префіксоїд пишемо разом (§ 35): «{word}» → «{fused}».",
                replacement=fused,
            )

        # 'пів' with hyphen/apostrophe (§ 36)
        piv_m = _RE_PIV_HYPHEN.fullmatch(word)
        if piv_m:
            right = piv_m.group(1)
            sep = f"{word[:3]} {right}"
            _add("CMP036", s_i, e_i, f"Невідмінюване «пів» пишемо окремо (§ 36): «{word}» → «{sep}».", replacement=sep)
        else:
            piv_f = _RE_PIV_FUSED.fullmatch(word)
            if piv_f and plain_low not in PIV_FUSED_NOUNS and plain_low.endswith(("а", "я", "у", "ю", "и", "і")):
                sep = f"{word[:3]} {word[3:]}"
                _add(
                    "CMP036",
                    s_i,
                    e_i,
                    f"Можливе роздільне написання «пів» із родовим відмінком (§ 36): «{sep}».",
                    suggestion=sep,
                    replacement=sep,
                    safety=FixSafety.UNSAFE,
                )

    # 3. Euphony у/в (§ 23) ignoring U+0301 stress marks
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

    # 4. Morphological calques
    for pat, repl_pat, sec, msg in MORPHOLOGY_CALQUES:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            if m.group(0).lower().startswith("давайте "):
                repl = m.group(1)
                _add("INF116", m.start(), m.end(), msg, suggestion=repl, replacement=repl, safety=FixSafety.UNSAFE)
            elif (
                "ігоревич" in m.group(0).lower()
                or "лазаревич" in m.group(0).lower()
                or "кузьмінічна" in m.group(0).lower()
            ):
                _add("PRP143", m.start(), m.end(), msg, replacement=repl_pat)
            else:
                repl = m.expand(repl_pat) if "\\" in repl_pat else repl_pat
                _add(
                    "INF104",
                    m.start(),
                    m.end(),
                    f"{msg} ({sec})",
                    suggestion=repl,
                    replacement=repl,
                    safety=FixSafety.SAFE if "самий" in m.group(0).lower() else FixSafety.UNSAFE,
                )

    # 5. DSTU 3582:2013 abbreviations
    for bad_abbr, good_abbr in DSTU_ABBREVIATION_ERRORS.items():
        for m in re.finditer(rf"(?<![А-ЯІЇЄҐа-яіїєґ]){re.escape(bad_abbr)}(?=\s|$|[,;)])", text):
            _add(
                "CAP062",
                m.start(),
                m.end(),
                f"Порушення скорочення за ДСТУ 3582:2013 / § 62: «{bad_abbr}» → «{good_abbr}».",
                replacement=good_abbr,
            )

    # 6. Variant policy (academic-main / variant-b / consistent-per-doc)
    if "VAR001" in selected and config.variant_policy != "preserve":
        used_a: list[tuple[int, int, str, str]] = []
        used_b: list[tuple[int, int, str, str]] = []
        for main_v, alt_v in PARALLEL_VARIANTS:
            for m in re.finditer(rf"\b{re.escape(main_v)}\b", text, re.IGNORECASE):
                used_a.append((m.start(), m.end(), m.group(0), _match_case(m.group(0), alt_v)))
            for m in re.finditer(rf"\b{re.escape(alt_v)}\b", text, re.IGNORECASE):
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

    # 7. VUE Canon checks (active when VUE* rules are selected)
    if any(c.startswith("VUE") for c in selected):
        first_line = text.lstrip().splitlines()[0] if text.strip() else ""
        if first_line and " — " in first_line and "\u0301" not in first_line.split(" — ", 1)[0]:
            pos0 = text.find(first_line)
            head_end = pos0 + len(first_line.split(" — ", 1)[0])
            _add(
                "VUE001",
                pos0,
                head_end,
                "У заголовковому гаслі ВУЕ бракує знака наголосу (U+0301).",
                severity=Severity.WARNING,
            )

        for phrase in VUE_TEMPORAL_DEIXIS:
            for m in re.finditer(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE):
                _add(
                    "VUE002",
                    m.start(),
                    m.end(),
                    f"Уникайте часового дейктика «{m.group(0)}»; зазначте точний рік або дату.",
                )

        for word in VUE_PANEGYRICS:
            for m in re.finditer(rf"\b{re.escape(word)}\b", text, re.IGNORECASE):
                _add(
                    "VUE003",
                    m.start(),
                    m.end(),
                    f"Оцінний епітет «{m.group(0)}» порушує NPOV ВУЕ; замініть точним фактом.",
                )

        for bad_pl, good_pl in VUE_PLEONASMS.items():
            for m in re.finditer(rf"\b{re.escape(bad_pl)}\b", text, re.IGNORECASE):
                _add(
                    "VUE004",
                    m.start(),
                    m.end(),
                    f"Плеоназм «{m.group(0)}» → «{good_pl}».",
                    replacement=_match_case(m.group(0), good_pl),
                )

        for abbr_city, full_city in VUE_CITY_ABBREVS.items():
            for m in re.finditer(re.escape(abbr_city), text):
                _add(
                    "VUE005",
                    m.start(),
                    m.end(),
                    f"У бібліографії ВУЕ (ДСТУ 8302:2015) місто подається повністю: «{full_city}».",
                    replacement=full_city,
                )

        for enc in VUE_BANNED_ENCYCLOPEDIAS:
            for m in re.finditer(rf"\b{re.escape(enc)}\b", text):
                _add(
                    "VUE006",
                    m.start(),
                    m.end(),
                    f"Заборонене посилання на енциклопедію «{enc}» у списку літератури ВУЕ.",
                    severity=Severity.ERROR,
                )

    diagnostics.sort(key=lambda d: (d.line, d.column, d.code))
    return diagnostics
