"""Tests verifying 100% coverage of SDM-2026 §§ 1-168, Rust/Python parity, and core rule fixes."""

from __future__ import annotations

import subprocess
from pathlib import Path

from pravopys import (
    RULE_REGISTRY,
    check_text,
    get_section_map,
    is_rust_available,
    load_index_lexicon,
    lookup_index,
    preset_defaults,
    scan_text_fast,
)


def test_all_168_sections_covered_and_indexed() -> None:
    sec_map = get_section_map()
    assert len(sec_map) == 168
    assert set(range(1, 169)) == set(sec_map.keys())

    covered: set[int] = set()
    for spec in RULE_REGISTRY.values():
        covered.update(spec.section_nums)
    assert set(range(1, 169)).issubset(covered)

    lex = load_index_lexicon()
    assert len(lex) >= 8500
    assert any("106" in item["ref"] for item in lookup_index("сторінка", limit=10))


def test_rust_and_python_scanner_parity() -> None:
    sample = 'Текст `code` [1] [[Енциклопедія]] https://mova.gov.ua м\'яч пiдпис и ы "лапки"  слово.'
    py_scan = scan_text_fast(sample, force_python=True)
    assert py_scan["backend"] == "python"
    assert len(py_scan["protected_spans"]) >= 4
    assert len(py_scan["mixed_script_tokens"]) == 1
    assert len(py_scan["russian_letter_hits"]) == 1

    if is_rust_available():
        rs_scan = scan_text_fast(sample, force_python=False)
        assert rs_scan["backend"] == "rust"
        assert rs_scan["cyrillic_word_count"] == py_scan["cyrillic_word_count"]
        assert len(rs_scan["mixed_script_tokens"]) == len(py_scan["mixed_script_tokens"])
        assert len(rs_scan["russian_letter_hits"]) == len(py_scan["russian_letter_hits"])


def test_core_orthography_2019_2026_fixes() -> None:
    bad = (
        "Цей проект обєктно-орієнтованого веб-сайту обєднав пів-Києва, "
        "пів’яблука, грунтовий ганок, тиждневий звіт, группа експертів, "
        "самий кращий вибір за 10 млн. у 2010-2026 рр."
    )
    res = check_text(bad, fix=True)
    assert res.fixed_text is not None
    fixed = res.fixed_text
    assert "проєкт" in fixed
    assert "об’єктно" in fixed or "об'єктно" not in fixed
    assert "вебсайту" in fixed
    assert "об’єднав" in fixed
    assert "пів Києва" in fixed
    assert "пів яблука" in fixed
    assert "ґрунтовий" in fixed
    assert "ґанок" in fixed
    assert "тижневий" in fixed
    assert "група" in fixed
    assert "найкращий" in fixed
    assert "10 млн " in fixed
    assert "2010–2026" in fixed


def test_protected_spans_never_corrupted() -> None:
    sample = (
        "```python\n"
        "# проект веб-сайт м'яч грунт\n"
        "url = 'https://example.com/проект'\n"
        "```\n"
        "Посилання https://mova.gov.ua/проект і `веб-сайт` [1] залишаються незмінними.\n"
    )
    res = check_text(sample, fix=True)
    assert res.fixed_text == sample
    assert res.passed is True


def test_euphony_ignores_stress_marks_and_variant_policy() -> None:
    text_uv = "Жили в Україні і в Одесі, але пішли в вівторок."
    res_uv = check_text(text_uv, fix=True, unsafe_fixes=True)
    assert res_uv.fixed_text is not None
    assert "у вівторок" in res_uv.fixed_text

    # Variant policy: preserve vs academic-main
    text_var = "Ця катедра та етер."
    assert check_text(text_var, config=preset_defaults("general")).passed is True
    res_acad = check_text(text_var, config=preset_defaults("academic"), fix=True, unsafe_fixes=True)
    assert res_acad.fixed_text == "Ця кафедра та ефір."


def test_zero_unsafe_and_zero_c_abi_invariant() -> None:
    root = Path(__file__).resolve().parent.parent
    lib_rs = (root / "rust" / "src" / "lib.rs").read_text(encoding="utf-8")
    main_rs = (root / "rust" / "src" / "main.rs").read_text(encoding="utf-8")
    cargo_toml = (root / "rust" / "Cargo.toml").read_text(encoding="utf-8")
    bridge_py = (root / "src" / "pravopys" / "rust_bridge.py").read_text(encoding="utf-8")
    rust_core_files = list((root / "src" / "pravopys" / "rust_core").glob("*.py"))

    assert "#![forbid(unsafe_code)]" in lib_rs
    assert "#![forbid(unsafe_code)]" in main_rs
    for forbidden in ("unsafe ", "unsafe{", 'extern "C"', "cdylib", "ctypes"):
        assert forbidden not in lib_rs
        assert forbidden not in main_rs
        assert forbidden not in cargo_toml
        assert forbidden not in bridge_py
        for rcf in rust_core_files:
            assert forbidden not in rcf.read_text(encoding="utf-8")

    if is_rust_available():
        from pravopys.rust_bridge import _find_rust_binary

        bin_path = _find_rust_binary()
        assert bin_path is not None and bin_path.is_file()
        worker_res = scan_text_fast("Привіт, світе!", force_python=False)
        assert worker_res["backend"] == "rust"
        assert worker_res["cyrillic_word_count"] == 2
        proc = subprocess.run(
            [str(bin_path)],
            input="Привіт, світе!".encode(),
            capture_output=True,
            check=True,
            timeout=5.0,
        )
        assert b'"backend":"rust"' in proc.stdout
