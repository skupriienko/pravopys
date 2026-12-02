"""Integration tests for the full pravopys orthographic pipeline."""

from __future__ import annotations

from pravopys import check_text, format_text, render_scorecard_svg, run_pravopys_chain


def test_end_to_end_chain_and_svg() -> None:
    raw = 'Цей проект обєднав `inline` [1] та "лапки".'
    checked = check_text(raw, fix=True)
    formatted = format_text(checked.fixed_text or raw)
    assert "`inline`" in formatted
    assert "[1]" in formatted
    assert "«лапки»" in formatted
    chain = run_pravopys_chain(formatted, profile="general")
    svg = render_scorecard_svg(chain)
    assert "<svg" in svg
