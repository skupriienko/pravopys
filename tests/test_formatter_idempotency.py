"""Tests for formatter idempotency, range formatting, and suppression directives."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from pravopys import check_text, format_text, preset_defaults


def test_formatter_basic_and_fmt_skip() -> None:
    raw = (
        'Він сказав "Привіт" - і пішов до м\'яча  у 2010-2026 рр.\n'
        "<!-- fmt: off -->\n"
        'Не чіпати "лапки" - 2010-2026\n'
        "<!-- fmt: on -->\n"
        "Шевченко Т. Г. отримав 20 % премії.\n"
    )
    formatted = format_text(raw)
    assert "«Привіт» — і пішов до м’яча у 2010–2026" in formatted
    assert 'Не чіпати "лапки" - 2010-2026' in formatted
    assert "Шевченко\u00a0Т.\u00a0Г. отримав 20\u00a0% премії." in formatted
    assert format_text(formatted) == formatted


def test_formatter_range_and_noqa() -> None:
    raw = 'Рядок 1 "тест"\nРядок 2 "тест"\n'
    ranged = format_text(raw, range_spec="2:1-2:16")
    assert 'Рядок 1 "тест"' in ranged
    assert "Рядок 2 «тест»" in ranged

    suppressed = "Цей проект <!-- pravopys: noqa: LOAN126 -->"
    assert check_text(suppressed).passed is True


def test_encyclopedic_portal_nbsp_entity() -> None:
    cfg = preset_defaults("encyclopedic-portal")
    out = format_text("Шевченко Т. Г.", cfg)
    assert out == "Шевченко&nbsp;Т.&nbsp;Г."


@given(
    st.text(alphabet="абвгдежзиійклмнопрстуфхцчшщьюяАБВГДЕЖЗИІЙКЛМНОПРСТУФХЦЧШЩЬЮЯ0123456789 -\"'.,\n`[]", max_size=120)
)
def test_formatter_is_idempotent_hypothesis(sample: str) -> None:
    once = format_text(sample)
    twice = format_text(once)
    assert twice == once
