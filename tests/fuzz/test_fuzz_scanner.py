"""Fuzz tests for the Rust/Python text scanner."""

from __future__ import annotations

import pytest

from pravopys.rust_core import scan_text_fast


def test_scanner_fuzz_corpus() -> None:
    corpus = [
        "",
        "---\na: 1\n---\n",
        "```python\nx = 'y'\n```\nПривіт!",
        "`code` [[Вікі]] {{Шаблон}} [12] $a+b$ <b>tag</b>",
        "ы э ъ ё " + "а" * 512,
    ]
    for item in corpus:
        py_res = scan_text_fast(item, force_python=True)
        rs_res = scan_text_fast(item, force_python=False)
        assert py_res["line_count"] == rs_res["line_count"]
        assert py_res["char_count"] == rs_res["char_count"]


@pytest.mark.fuzz_long
def test_atheris_entrypoint_importable() -> None:
    pytest.importorskip("atheris")

    def _one_input(data: bytes) -> None:
        text = data.decode("utf-8", errors="ignore")
        scan_text_fast(text, force_python=True)

    _one_input(b"test")
