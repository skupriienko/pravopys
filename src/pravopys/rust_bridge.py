"""Safe subprocess bridge to the #![forbid(unsafe_code)] `pravopys-rs` binary with 1:1 Python fallback."""

from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import subprocess  # noqa: S404
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_WORKER: subprocess.Popen[bytes] | None = None

_RE_URL = re.compile(r"https?://[^\s)\]}>\"']+")
_RE_MEDIAWIKI = re.compile(r"\[\[[^\]]*\]\]|\{\{[^}]*\}\}")
_RE_CITATION = re.compile(r"\[\d+\]")
_RE_HTML = re.compile(r"<[A-Za-z/!][^>\n]*>")
_RE_LATEX = re.compile(r"(?<!\$)\$(?!\$)[^\n$]+\$(?!\$)")
_RE_WORD = re.compile(r"[A-Za-z\u0400-\u04FF\u0301\u0300’']+")
_RUSSIAN_ONLY = frozenset("ыэъёЫЭЪЁ")


def _find_rust_binary() -> Path | None:
    pkg_dir = Path(__file__).resolve().parent
    repo_root = pkg_dir.parent.parent
    bin_name = "pravopys-rs.exe" if os.name == "nt" else "pravopys-rs"
    candidates = [
        pkg_dir / bin_name,
        repo_root / "rust" / "target" / "release" / bin_name,
        repo_root / "rust" / "target" / "debug" / bin_name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    found = shutil.which(bin_name)
    return Path(found) if found else None


def _close_rust_worker() -> None:
    global _WORKER
    proc = _WORKER
    _WORKER = None
    if proc is None:
        return
    try:
        if proc.stdin is not None:
            proc.stdin.close()
    except OSError:
        pass
    try:
        if proc.stdout is not None:
            proc.stdout.close()
    except OSError:
        pass
    try:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=1.0)
    except (OSError, subprocess.SubprocessError):
        pass


atexit.register(_close_rust_worker)


def is_rust_available() -> bool:
    """Return True when the pure safe Rust `pravopys-rs` binary is available."""
    return _find_rust_binary() is not None


def _ensure_worker(bin_path: Path) -> subprocess.Popen[bytes] | None:
    global _WORKER
    if _WORKER is not None and _WORKER.poll() is None:
        return _WORKER
    _close_rust_worker()
    try:
        _WORKER = subprocess.Popen(  # noqa: S603
            [str(bin_path), "--worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        return _WORKER
    except OSError:
        _WORKER = None
        return None


def _read_exact(stream: Any, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        part = stream.read(remaining)
        if not part:
            break
        chunks.append(part)
        remaining -= len(part)
    return b"".join(chunks)


def _scan_via_worker(text: str) -> dict[str, Any] | None:
    bin_path = _find_rust_binary()
    if bin_path is None:
        return None
    raw_bytes = text.encode("utf-8")
    header = f"{len(raw_bytes)}\n".encode("ascii")
    with _LOCK:
        proc = _ensure_worker(bin_path)
        if proc is None or proc.stdin is None or proc.stdout is None:
            return None
        try:
            proc.stdin.write(header)
            proc.stdin.write(raw_bytes)
            proc.stdin.flush()
            resp_header = proc.stdout.readline()
            if not resp_header:
                _close_rust_worker()
                return None
            resp_len = int(resp_header.decode("ascii").strip())
            payload = _read_exact(proc.stdout, resp_len)
            if len(payload) != resp_len:
                _close_rust_worker()
                return None
            parsed = json.loads(payload.decode("utf-8"))
            if isinstance(parsed, dict) and "error" not in parsed:
                return parsed
        except (OSError, ValueError, json.JSONDecodeError):
            _close_rust_worker()
    return None


def _python_scan_fallback(text: str) -> dict[str, Any]:
    """Pure-Python 1:1 fallback matching the pure safe Rust JSON schema."""
    n = len(text)
    line_count = 0 if not text else text.count("\n") + 1
    protected: list[list[Any]] = []
    occupied = bytearray(n)

    def _mark(start: int, end: int, kind: str) -> None:
        if any(occupied[start:end]):
            return
        for idx in range(start, end):
            occupied[idx] = 1
        protected.append([start, end, kind])

    # Frontmatter
    if text.startswith("---\n") or text.startswith("---\r\n"):
        pos = text.find("\n---", 3)
        if pos != -1:
            end_pos = pos + 4
            _mark(0, end_pos, "frontmatter")

    # Fenced code blocks
    for m in re.finditer(r"(?m)^(?:```|~~~)[^\n]*\n[\s\S]*?\n(?:```|~~~)[^\n]*", text):
        _mark(m.start(), m.end(), "code_fence")

    # Inline backticks
    for m in re.finditer(r"`[^`\n]*`", text):
        _mark(m.start(), m.end(), "inline_code")

    for pat, kind in (
        (_RE_URL, "url"),
        (_RE_MEDIAWIKI, "mediawiki"),
        (_RE_CITATION, "citation"),
        (_RE_LATEX, "latex"),
        (_RE_HTML, "html_tag"),
    ):
        for m in pat.finditer(text):
            _mark(m.start(), m.end(), kind)

    protected.sort(key=lambda x: x[0])

    mixed_tokens: list[list[Any]] = []
    russian_hits: list[list[Any]] = []
    typo_hits: list[list[Any]] = []

    for m in re.finditer(r" {2,}", text):
        if not any(occupied[m.start():m.end()]):
            typo_hits.append([m.start(), m.end(), "double_space"])
    for m in re.finditer(r" - ", text):
        if not any(occupied[m.start():m.end()]):
            typo_hits.append([m.start(), m.end(), "spaced_hyphen"])
    for idx, ch in enumerate(text):
        if ch == '"' and not occupied[idx]:
            typo_hits.append([idx, idx + 1, "straight_quote"])

    word_count = 0
    cyr_word_count = 0
    for m in _RE_WORD.finditer(text):
        s, e = m.start(), m.end()
        if any(occupied[s:e]):
            continue
        tok = m.group(0)
        word_count += 1
        has_cyr = any("\u0400" <= c <= "\u052F" for c in tok)
        has_lat = any("A" <= c <= "Z" or "a" <= c <= "z" for c in tok)
        if has_cyr:
            cyr_word_count += 1
            for offset, c in enumerate(tok):
                if c in _RUSSIAN_ONLY:
                    russian_hits.append([s + offset, c])
            if "'" in tok:
                typo_hits.append([s, e, "ascii_apostrophe"])
        if has_cyr and has_lat:
            mixed_tokens.append([s, e, tok])

    return {
        "backend": "python",
        "char_count": n,
        "line_count": line_count,
        "word_count": word_count,
        "cyrillic_word_count": cyr_word_count,
        "protected_spans": protected,
        "mixed_script_tokens": mixed_tokens,
        "russian_letter_hits": russian_hits,
        "typography_hits": typo_hits,
    }


def scan_text_fast(text: str, *, force_python: bool = False) -> dict[str, Any]:
    """Scan UTF-8 text via the pure safe Rust `pravopys-rs` worker, falling back to Python."""
    if not force_python:
        res = _scan_via_worker(text)
        if res is not None:
            return res
    return _python_scan_fallback(text)
