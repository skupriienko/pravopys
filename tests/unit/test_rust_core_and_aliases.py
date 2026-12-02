"""Unit tests for pravopys exports, CLI aliases, and Rust/Python frontmatter parity."""

from __future__ import annotations

import pytest

from pravopys import check_docx
from pravopys.cli import main
from pravopys.rust_bridge import scan_text_fast


def test_check_docx_exported() -> None:
    assert callable(check_docx)


def test_cli_index_and_section_aliases(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["index", "пів", "--limit", "2"]) == 0
    assert "пів" in capsys.readouterr().out
    assert main(["section", "36"]) == 0
    assert "36" in capsys.readouterr().out


def test_frontmatter_line_count_parity() -> None:
    sample = "---\ntitle: Тест\ndate: 2026-01-01\n---\nПерший рядок.\nДругий рядок."
    py_res = scan_text_fast(sample, force_python=True)
    rust_res = scan_text_fast(sample, force_python=False)
    assert py_res["line_count"] == 6
    assert rust_res["line_count"] == py_res["line_count"]
