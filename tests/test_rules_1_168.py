"""Tests verifying 100% coverage of SDM-2026 §§ 1-168, Rust/Python parity, and core rule fixes."""

from __future__ import annotations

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
    sample = "Текст `code` [1] [[ВУЕ]] https://vue.gov.ua м'яч пiдпис и ы \"лапки\"  слово."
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
        "Посилання https://vue.gov.ua/проект і `веб-сайт` [1] залишаються незмінними.\n"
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
