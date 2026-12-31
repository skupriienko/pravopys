#!/usr/bin/env python3
"""Unified package lifecycle runner: lint, typecheck, test, build, clean, verify."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess  # nosec B404
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _discover_pkg_dir() -> str:
    src = ROOT / "src"
    if src.is_dir():
        for child in sorted(src.iterdir()):
            if child.is_dir() and not child.name.endswith(".egg-info") and (child / "__init__.py").is_file():
                return f"src/{child.name}"
    return "src"


def _run(cmd: list[str], *, env: dict[str, str] | None = None) -> int:
    print(f"+ {' '.join(cmd)}")
    proc = subprocess.run(  # nosec B603  # noqa: S603
        cmd,
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        timeout=300,
        check=False,
        env=env,
    )
    return proc.returncode


def do_lint() -> int:
    targets = [p for p in ("src", "tests", "scripts") if (ROOT / p).exists()]
    return _run([sys.executable, "-m", "ruff", "check", *targets]) if targets else 0


def do_typecheck() -> int:
    pkg = _discover_pkg_dir()
    return _run([sys.executable, "-m", "mypy", "--strict", pkg])


def do_test() -> int:
    rc = 0
    cargo_bin = shutil.which("cargo")
    if (ROOT / "rust" / "Cargo.toml").is_file() and cargo_bin:
        rc = _run([cargo_bin, "test", "--manifest-path", "rust/Cargo.toml"])
        if rc != 0:
            return rc
    js_dir = ROOT / "tests" / "js"
    node_bin = shutil.which("node")
    if node_bin and js_dir.is_dir():
        js_tests = sorted(
            str(p.relative_to(ROOT))
            for p in js_dir.iterdir()
            if p.is_file() and p.suffix in {".mjs", ".js"}
        )
        if js_tests:
            js_env = {**os.environ, "PRAVOPYS_PYTHON": sys.executable}
            rc = _run([node_bin, "--test", *js_tests], env=js_env)
            if rc != 0:
                return rc
    return _run([sys.executable, "-m", "pytest", "-W", "error", "-m", "not fuzz_long"])


def do_build() -> int:
    rc = _run([sys.executable, "-m", "build", "--sdist", "--wheel"])
    if rc != 0:
        return rc
    dists = [str(p) for p in sorted((ROOT / "dist").glob("*"))]
    if dists and shutil.which("twine"):
        return _run(["twine", "check", *dists])
    return 0


def do_clean() -> int:
    for pattern in ("dist", "build", ".pytest_cache", ".mypy_cache", ".ruff_cache", "mutants"):
        target = ROOT / pattern
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
    for egg in ROOT.glob("*.egg-info"):
        shutil.rmtree(egg, ignore_errors=True)
    for egg in (ROOT / "src").glob("*.egg-info") if (ROOT / "src").is_dir() else []:
        shutil.rmtree(egg, ignore_errors=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Package lifecycle manager.")
    parser.add_argument("action", choices=["lint", "typecheck", "test", "build", "clean", "verify"])
    args = parser.parse_args()
    if args.action == "lint":
        return do_lint()
    if args.action == "typecheck":
        return do_typecheck()
    if args.action == "test":
        return do_test()
    if args.action == "build":
        return do_build()
    if args.action == "clean":
        return do_clean()
    for step in (do_lint, do_typecheck, do_test, do_build, do_clean):
        rc = step()
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
