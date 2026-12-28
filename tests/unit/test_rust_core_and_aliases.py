"""Unit tests for pravopys exports, CLI aliases, and Rust/Python frontmatter parity."""

from __future__ import annotations

import gc
import subprocess
import weakref
from unittest.mock import MagicMock, call

import pytest

from pravopys import check_docx
from pravopys.cli import main
from pravopys.rust_bridge import scan_text_fast
from pravopys.rust_core import worker as rust_worker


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


def test_worker_weakref_finalize_no_strong_ref() -> None:
    proc = MagicMock()
    proc.poll.return_value = None
    proc.stdin = MagicMock()
    proc.stdout = MagicMock()

    managed = rust_worker._RustWorker(proc)
    ref = weakref.ref(managed)
    del managed
    gc.collect()

    assert ref() is None
    assert not hasattr(rust_worker, "atexit")
    proc.stdin.close.assert_called_once_with()
    proc.stdout.close.assert_called_once_with()
    proc.terminate.assert_called_once_with()
    proc.wait.assert_called_once_with(timeout=1.0)
    proc.kill.assert_not_called()


def test_worker_kill_fallback_on_timeout() -> None:
    proc = MagicMock()
    proc.poll.return_value = None
    proc.stdin = MagicMock()
    proc.stdout = MagicMock()
    proc.wait.side_effect = [
        subprocess.TimeoutExpired(cmd="pravopys-rs", timeout=1.0),
        0,
    ]

    managed = rust_worker._RustWorker(proc)
    managed.close()
    managed.close()

    proc.terminate.assert_called_once_with()
    proc.kill.assert_called_once_with()
    assert proc.wait.call_args_list == [call(timeout=1.0), call(timeout=1.0)]
