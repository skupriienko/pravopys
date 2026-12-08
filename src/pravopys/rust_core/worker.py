"""Safe subprocess worker management for the #![forbid(unsafe_code)] `pravopys-rs` binary."""

from __future__ import annotations

import json
import os
import shutil
import subprocess  # noqa: S404  # nosec B404
import threading
import weakref
from pathlib import Path
from typing import Any


def _terminate_proc(proc: subprocess.Popen[bytes]) -> None:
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
            try:
                proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=1.0)
    except (OSError, subprocess.SubprocessError):
        pass


class _RustWorker:
    """Managed worker subprocess with non-pinning `weakref.finalize` cleanup."""

    def __init__(self, proc: subprocess.Popen[bytes]) -> None:
        self.proc = proc
        self._finalizer = weakref.finalize(self, _terminate_proc, proc)

    def close(self) -> None:
        self._finalizer()


_LOCK = threading.Lock()
_WORKER: _RustWorker | None = None


def _find_rust_binary() -> Path | None:
    pkg_dir = Path(__file__).resolve().parent.parent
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
    worker = _WORKER
    _WORKER = None
    if worker is not None:
        worker.close()


def is_rust_available() -> bool:
    """Return True when the pure safe Rust `pravopys-rs` binary is available."""
    return _find_rust_binary() is not None


def _ensure_worker(bin_path: Path) -> subprocess.Popen[bytes] | None:
    global _WORKER
    if _WORKER is not None and _WORKER.proc.poll() is None:
        return _WORKER.proc
    _close_rust_worker()
    try:
        proc = subprocess.Popen(  # noqa: S603  # nosec B603
            [str(bin_path), "--worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        _WORKER = _RustWorker(proc)
        return proc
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
