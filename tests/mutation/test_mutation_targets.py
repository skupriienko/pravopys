"""Targeted mutation-killing tests for formatter and suppression modules."""

from __future__ import annotations

from pravopys.config import preset_defaults
from pravopys.formatter import format_text
from pravopys.suppression import extract_line_noqa, is_file_disabled


def test_formatter_exact_boundaries() -> None:
    cfg = preset_defaults("general")
    assert format_text('Слово - слово "тест"  тут.', cfg) == "Слово — слово «тест» тут."
    assert format_text("2010-2026 рр.", cfg) == "2010–2026 рр."


def test_suppression_directives_exact() -> None:
    text = "Текст # noqa: TYP001\nДалі"
    sup = extract_line_noqa(text)
    assert sup == {1: {"TYP001"}}
    assert is_file_disabled("<!-- pravopys: disable-file -->") is True
    assert is_file_disabled("Звичайний текст") is False
