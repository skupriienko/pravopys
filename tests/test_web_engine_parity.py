"""Linguistic hardening, bundle hygiene, and Python/JS 1:1 parity tests for pravopys v1.1.1."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from pravopys import __version__, check_text, format_text, lookup_index
from pravopys.data import strip_stress
from pravopys.data.orthography_tables import (
    APOSTROPHE_CORRECTIONS,
    G_WITH_UPTURN_REPLACEMENTS,
    GEMINATION_CORRECTIONS,
    INITIAL_Y_CANONICAL,
    LOANWORD_CORRECTIONS,
    PREFIX_CORRECTIONS,
    PREFIXOID_HYPHEN_EXCEPTIONS,
    SIMPLIFICATION_CORRECTIONS,
    SOFT_SIGN_CORRECTIONS,
)
from pravopys.web import build_standalone_js, compile_web_payload

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_version_unified_to_1_1_1() -> None:
    from pravopys.cli import __version__ as cli_ver
    from pravopys.linter import format_diagnostics
    from pravopys.lsp_server import PravopysLSPServer
    from pravopys.mcp_server import PravopysMCPServer
    from pravopys.pipeline import run_pravopys_chain
    from pravopys.svg import render_scorecard_svg

    assert __version__ == "1.1.1"
    assert cli_ver == __version__
    assert f"v{__version__}" in render_scorecard_svg(run_pravopys_chain("Тест."))
    sarif = json.loads(format_diagnostics([check_text("Цей проект.")], "sarif"))
    assert sarif["runs"][0]["tool"]["driver"]["version"] == __version__
    mcp_init = PravopysMCPServer().handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert mcp_init is not None
    assert mcp_init["result"]["serverInfo"]["version"] == __version__
    lsp_init = PravopysLSPServer().handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})[0]
    assert lsp_init["result"]["serverInfo"]["version"] == __version__


def test_zero_dead_identity_entries_and_homograph_safety() -> None:
    all_tables = (
        G_WITH_UPTURN_REPLACEMENTS,
        APOSTROPHE_CORRECTIONS,
        SOFT_SIGN_CORRECTIONS,
        SIMPLIFICATION_CORRECTIONS,
        GEMINATION_CORRECTIONS,
        PREFIX_CORRECTIONS,
        LOANWORD_CORRECTIONS,
    )
    for table in all_tables:
        identities = [k for k, v in table.items() if k == v]
        assert identities == [], f"Dead identity entries found: {identities}"

    for homograph in ("біля", "пені", "тона", "мула", "бона", "мана"):
        assert homograph not in GEMINATION_CORRECTIONS
    for homograph in ("грати", "гніт", "гуля"):
        assert homograph not in G_WITH_UPTURN_REPLACEMENTS

    assert "контр-адмірал" not in PREFIXOID_HYPHEN_EXCEPTIONS
    assert "индик" not in INITIAL_Y_CANONICAL

    safe_phrases = (
        "Ми живемо біля Києва.",
        "Актор буде грати роль у театрі.",
        "Нарахування пені за прострочення платежу.",
        "Соціальний гніт посилився у XIX столітті.",
        "Узбережжя Кримського півострова простягається на кілометри.",
        "Мана, бона, мула та гуля без контексту не змінюються.",
    )
    for phrase in safe_phrases:
        res = check_text(phrase, fix=True, unsafe_fixes=True)
        assert res.fixed_text == phrase, f"Corrupted safe homograph phrase: {phrase!r} -> {res.fixed_text!r}"
        assert res.passed is True


def test_unambiguous_collocations_and_stems() -> None:
    res = check_text("Він опинився за гратами, а згодом під гратами та за грати.", fix=True)
    assert res.fixed_text == "Він опинився за ґратами, а згодом під ґратами та за ґрати."
    # Zero duplicate diagnostics on 'за гратами'
    diags = check_text("за гратами").diagnostics
    assert len(diags) == 1
    assert diags[0].code == "CON006"

    stems = (
        "Цей законопроекту, спецпроектів, інвестпроект, проекції, проектуванням, "
        "траекторії, фойє, лойяльність і фейєрверків."
    )
    fixed = check_text(stems, fix=True).fixed_text or ""
    assert "законопроєкту" in fixed
    assert "спецпроєктів" in fixed
    assert "інвестпроєкт" in fixed
    assert "проєкції" in fixed
    assert "проєктуванням" in fixed
    assert "траєкторії" in fixed
    assert "фоє" in fixed
    assert "лояльність" in fixed
    assert "феєрверків" in fixed


def test_cmp035_cmp036_typ001_typ004_typ006_typ007_and_calques() -> None:
    # CMP035
    assert check_text("контр-адмірал", fix=True).fixed_text == "контрадмірал"
    assert check_text("пан-європейський і супер-яхта", fix=True).fixed_text == "пан’європейський і супер’яхта"
    for kept in ("екс-Югославія", "екс-НДР", "анти-АВН"):
        res = check_text(kept, fix=True)
        assert res.fixed_text == kept and res.passed is True

    # CMP036 stress-safe + deduplicated APO007 vs CMP036 + fused stems
    assert check_text("пі́в-Ки́єва", fix=True).fixed_text == "пі́в Ки́єва"
    for piv_word in ("пів’яблука", "півяблука"):
        diags = check_text(piv_word).diagnostics
        assert [d.code for d in diags] == ["CMP036"]
        assert check_text(piv_word, fix=True).fixed_text == "пів яблука"
    for fused in ("півріччя", "півстоліття", "півсторіччя", "півфіналу", "півзахисту", "півмісяця", "півкулі", "півтіні", "півоберту", "півовалу", "піваркуша", "півлітра", "півострова"):
        res_f = check_text(fused, fix=True, unsafe_fixes=True)
        assert res_f.fixed_text == fused and res_f.passed is True

    # TYP001 legal Latin-Cyrillic § 35 compounds + 'H' -> 'Н'
    for compound in ("IT-сектор", "VIP-клієнт", "COVID-сертифікат", "SIM-картка", "IP-адреса", "PR-кампанія", "SMS-повідомлення"):
        res_c = check_text(compound, fix=True)
        assert res_c.fixed_text == compound and res_c.passed is True
    assert check_text("Hовина та пiдпис", fix=True).fixed_text == "Новина та підпис"

    # INF116 synthetic imperative preserving capitalization + DISPLAY_ONLY 'відноситися до'
    assert check_text("Давайте перевіримо це.", fix=True, unsafe_fixes=True).fixed_text == "Перевірмо це."
    assert check_text("давайте зробимо, давайте підемо, давайте розглянемо, давайте почнемо, давайте створимо.", fix=True, unsafe_fixes=True).fixed_text == "зробімо, підімо, розгляньмо, почнімо, створімо."
    rel_res = check_text("Це може відноситися до справи.", fix=True, unsafe_fixes=True)
    assert rel_res.fixed_text == "Це може відноситися до справи."
    assert len(rel_res.diagnostics) == 1
    assert rel_res.diagnostics[0].fix is None
    assert "/" in rel_res.diagnostics[0].suggestion

    # TYP004 inch-mark guard, TYP006, TYP007, confusable apostrophes
    inch = 'Монітор 15" і екран 27".'
    assert check_text(inch, fix=True).fixed_text == inch
    assert format_text(inch) == inch
    assert check_text('Сказав "рік 2026" і 15" екран.', fix=True).fixed_text == 'Сказав «рік 2026» і 15" екран.'
    assert (
        check_text('Відзначив: "екран 15" працює без збоїв".', fix=True).fixed_text
        == 'Відзначив: «екран 15" працює без збоїв».'
    )
    assert format_text('Відзначив: "екран 15" працює без збоїв".') == 'Відзначив: «екран 15" працює без збоїв».'
    assert check_text("Слово , слово .", fix=True).fixed_text == "Слово, слово."
    # Dotfiles, file extensions, and leading decimals must never be corrupted by TYP006 or formatter
    dotfile_sample = "Підтримуються лише файли .txt та .md, а також .json, .well-known і .5."
    assert check_text(dotfile_sample, fix=True).fixed_text == dotfile_sample
    assert check_text(dotfile_sample).passed is True
    assert format_text(dotfile_sample) == dotfile_sample
    assert check_text("Київ : Наукова думка, 2019.").passed is True
    assert check_text("Сло\u00adво\u202eтест\u200b.", fix=True).fixed_text == "Словотест."
    assert check_text("м`яч м´яч м‘яч мʼяч м'яч", fix=True).fixed_text == "м’яч м’яч м’яч м’яч м’яч"

    # EUP024 & EUP025
    assert check_text("книги і журнали", fix=True, unsafe_fixes=True).fixed_text == "книги й журнали"
    assert check_text("ліс й поле", fix=True, unsafe_fixes=True).fixed_text == "ліс і поле"
    assert check_text("з школи", fix=True, unsafe_fixes=True).fixed_text == "зі школи"

    # Piped wikilink vs unpiped wikilink
    assert check_text("[[Проект (значення)|проект]] і [[Проект]]", fix=True).fixed_text == "[[Проект (значення)|проєкт]] і [[Проект]]"

    # Hardened strip_stress with Latin acutes + NFC
    assert strip_stress("бáтько і краі\u0308\u0301на") == "батько і країна"
    assert "\u0306" not in strip_stress("Ки́ївський")
    assert "\u0308" not in strip_stress("Ки́ївський")
    assert len(lookup_index("Ки́їв", limit=5)) >= 1


def test_web_bundle_hygiene_size_and_js_parity() -> None:
    payload = compile_web_payload(include_lexicon=True, include_sections=True)
    assert payload["version"] == "1.1.1"
    assert all(not meta[1].startswith("sdm-sec-") for meta in payload["rulesMeta"].values())
    assert len(payload["sections"]) == 169  # 4.1 + 1..168
    assert payload["sections"][0][0] == "4.1"

    js_bundle = build_standalone_js(include_lexicon=True)
    gzipped = gzip.compress(js_bundle.encode("utf-8"), compresslevel=9)
    assert len(gzipped) < 220_000, f"Unexpectedly large gzipped bundle: {len(gzipped)} bytes"

    # Strict Zero-XSS / security-gate.yml JS hygiene + OPSEC check
    for forbidden in (".innerHTML", ".outerHTML", ".insertAdjacentHTML", ".style", "document.write(", "eval(", "Function(", ".exec("):
        assert forbidden not in js_bundle, f"Forbidden JS sink found in bundle: {forbidden}"
    blocked_tok = "".join(("v", "u", "e"))
    assert not re.search(blocked_tok, js_bundle, re.IGNORECASE), "OPSEC leak found in JS bundle"
    assert f"/home/{Path.home().name}" not in js_bundle

    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node not installed")

    parity_cases = [
        ("Цей законопроект обєднав пі́в-Ки́єва, пів’яблука, контр-адмірал, пан-європейський, супер-яхта.", False),
        ("екс-Югославія, екс-НДР, анти-АВН, IT-сектор, VIP-клієнт, Кримського півострова.", False),
        ("біля Києва, грати роль, нарахування пені, соціальний гніт, за гратами, під гратами.", False),
        ('Монітор 15" і "лапки", слово , слово . Сло\u00adво\u202eтест.', False),
        ("Підтримуються лише файли .txt та .md, каталог .well-known і .5.", False),
        ("Давайте перевіримо книги і журнали з школи; це може відноситися до справи.", True),
        ("[[Проект (значення)|проект]] і [[Проект]] `проект` https://mova.gov.ua/проект [1].", False),
    ]

    node_script = (
        "const fs = require('node:fs');"
        "const vm = require('node:vm');"
        "const src = fs.readFileSync(process.argv[1], 'utf8');"
        "const sandbox = { console, Uint32Array, Int32Array, Object, Array, String, RegExp, Math, WeakMap, Map, Set, Boolean, Number, Date };"
        "sandbox.globalThis = sandbox; sandbox.window = sandbox;"
        "vm.runInNewContext(src, sandbox);"
        "const eng = sandbox.Pravopys2026;"
        "const cases = JSON.parse(process.argv[2]);"
        "const out = cases.map(([txt, uns]) => ({"
        "  fixed: eng.applyFixes(txt, { includeUnsafe: uns }).text,"
        "  codes: eng.evaluate(txt, {}).map(d => d.code),"
        "  sha: eng.sha256Hex(txt)"
        "}));"
        "process.stdout.write(JSON.stringify(out));"
    )
    bundle_tmp = REPO_ROOT / ".pytest_cache" / "pravopys_parity_bundle.js"
    bundle_tmp.parent.mkdir(parents=True, exist_ok=True)
    bundle_tmp.write_text(js_bundle, encoding="utf-8")
    try:
        proc = subprocess.run(
            [node_bin, "-e", node_script, str(bundle_tmp), json.dumps(parity_cases, ensure_ascii=False)],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
    finally:
        bundle_tmp.unlink(missing_ok=True)

    js_results = json.loads(proc.stdout)
    for (txt, uns), js_res in zip(parity_cases, js_results, strict=True):
        py_res = check_text(txt, fix=True, unsafe_fixes=uns)
        py_codes = [d.code for d in check_text(txt).diagnostics]
        assert js_res["fixed"] == py_res.fixed_text, f"Parity fix mismatch on {txt!r}: JS={js_res['fixed']!r} vs PY={py_res.fixed_text!r}"
        assert sorted(js_res["codes"]) == sorted(py_codes), f"Parity codes mismatch on {txt!r}: JS={js_res['codes']} vs PY={py_codes}"
        assert js_res["sha"] == hashlib.sha256(txt.encode("utf-8")).hexdigest()
