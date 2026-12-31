"""Unified Ruff-style linter, non-overlapping fix engine, and 9 output formatters."""

from __future__ import annotations

import difflib
import html
import json
from collections import Counter
from pathlib import Path
from typing import Any

from ._version import __version__
from .config import PravopysConfig
from .models import Diagnostic, FixSafety, LintResult
from .rules.evaluators import evaluate_rules
from .rust_bridge import scan_text_fast
from .suppression import add_noqa_directives, filter_noqa


def _is_fix_allowed(diag: Diagnostic, config: PravopysConfig, *, unsafe_fixes: bool) -> bool:
    if diag.fix is None:
        return False
    if diag.fix.safety == FixSafety.DISPLAY_ONLY:
        return False
    if diag.fix.safety == FixSafety.UNSAFE and not (unsafe_fixes or config.unsafe_fixes):
        return False
    code = diag.code.upper()
    if any(code == u.upper() or code.startswith(u.upper()) for u in config.unfixable):
        return False
    fixable = tuple(f.upper() for f in config.fixable)
    if "ALL" in fixable:
        return True
    return any(code == f or code.startswith(f) for f in fixable)


def apply_fixes(
    text: str,
    diagnostics: list[Diagnostic],
    config: PravopysConfig,
    *,
    unsafe_fixes: bool = False,
) -> tuple[str, int, int]:
    """Apply non-overlapping edits cleanly; return (new_text, applied_count, skipped_count)."""
    candidates: list[tuple[int, int, str]] = []
    skipped = 0
    for diag in diagnostics:
        if not _is_fix_allowed(diag, config, unsafe_fixes=unsafe_fixes):
            if diag.fix is not None:
                skipped += 1
            continue
        if diag.fix is None:
            continue
        for edit in diag.fix.edits:
            candidates.append((edit.start, edit.end, edit.replacement))

    if not candidates:
        return text, 0, skipped

    candidates.sort(key=lambda item: (item[0], item[1]))
    non_overlapping: list[tuple[int, int, str]] = []
    last_end = -1
    for s, e, repl in candidates:
        if s >= last_end:
            non_overlapping.append((s, e, repl))
            last_end = e
        else:
            skipped += 1

    out: list[str] = []
    cursor = 0
    for s, e, repl in non_overlapping:
        out.append(text[cursor:s])
        out.append(repl)
        cursor = e
    out.append(text[cursor:])
    return "".join(out), len(non_overlapping), skipped


def check_text(
    text: str,
    config: PravopysConfig | None = None,
    *,
    filename: str = "<stdin>",
    fix: bool = False,
    unsafe_fixes: bool = False,
    add_noqa: bool = False,
    force_python: bool = False,
) -> LintResult:
    """Lint text and optionally apply convergent fixes or add noqa directives."""
    cfg = config or PravopysConfig()
    scan = scan_text_fast(text, force_python=force_python)
    backend = str(scan.get("backend", "python"))

    raw_diags = evaluate_rules(text, scan, cfg, filename=filename)
    diags = filter_noqa(text, raw_diags)

    if add_noqa:
        updated = add_noqa_directives(text, diags)
        return LintResult(
            filename=filename,
            diagnostics=(),
            fixed_text=updated,
            applied_fixes=len(diags),
            skipped_fixes=0,
            backend=backend,
        )

    if not fix:
        return LintResult(
            filename=filename,
            diagnostics=tuple(diags),
            fixed_text=None,
            applied_fixes=0,
            skipped_fixes=0,
            backend=backend,
        )

    current = text
    total_applied = 0
    total_skipped = 0
    for _ in range(5):
        scan_pass = scan_text_fast(current, force_python=force_python)
        diags_pass = filter_noqa(current, evaluate_rules(current, scan_pass, cfg, filename=filename))
        nxt, applied, skipped = apply_fixes(current, diags_pass, cfg, unsafe_fixes=unsafe_fixes)
        total_applied += applied
        total_skipped = skipped
        if applied == 0 or nxt == current:
            diags = diags_pass
            break
        current = nxt
    else:
        scan_final = scan_text_fast(current, force_python=force_python)
        diags = filter_noqa(current, evaluate_rules(current, scan_final, cfg, filename=filename))

    return LintResult(
        filename=filename,
        diagnostics=tuple(diags),
        fixed_text=current,
        applied_fixes=total_applied,
        skipped_fixes=total_skipped,
        backend=backend,
    )


def check_file(
    path: Path,
    config: PravopysConfig | None = None,
    *,
    fix: bool = False,
    unsafe_fixes: bool = False,
    add_noqa: bool = False,
) -> LintResult:
    """Read and lint a file on disk (writing back only when fix=True or add_noqa=True and changed)."""
    text = path.read_text(encoding="utf-8")
    res = check_text(
        text,
        config=config,
        filename=str(path),
        fix=fix,
        unsafe_fixes=unsafe_fixes,
        add_noqa=add_noqa,
    )
    if (fix or add_noqa) and res.fixed_text is not None and res.fixed_text != text:
        path.write_text(res.fixed_text, encoding="utf-8")
    return res


def unified_diff(before: str, after: str, filename: str = "<stdin>") -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=f"a/{filename}",
            tofile=f"b/{filename}",
        )
    )


def format_diagnostics(results: list[LintResult], output_format: str = "full") -> str:
    """Render diagnostics in 9 Ruff-compatible formats."""
    all_diags = [d for r in results for d in r.diagnostics]
    fmt = output_format.lower()

    if fmt == "json":
        return json.dumps([d.to_dict() for d in all_diags], ensure_ascii=False, indent=2)

    if fmt == "concise":
        return "\n".join(f"{d.filename}:{d.line}:{d.column}: {d.code} {d.message}" for d in all_diags)

    if fmt == "github":
        return "\n".join(
            f"::warning file={d.filename},line={d.line},col={d.column},title={d.code}::{d.message}" for d in all_diags
        )

    if fmt == "gitlab":
        payload = [
            {
                "description": f"{d.code}: {d.message}",
                "check_name": d.code,
                "fingerprint": f"{d.filename}:{d.line}:{d.column}:{d.code}",
                "severity": "major" if d.severity.value == "error" else "minor",
                "location": {"path": d.filename, "lines": {"begin": d.line}},
            }
            for d in all_diags
        ]
        return json.dumps(payload, ensure_ascii=False, indent=2)

    if fmt == "rdjson":
        payload_rd: dict[str, Any] = {
            "source": {"name": "pravopys", "url": "https://github.com/skupriienko/pravopys"},
            "severity": "WARNING",
            "diagnostics": [
                {
                    "message": f"{d.code}: {d.message}",
                    "location": {
                        "path": d.filename,
                        "range": {"start": {"line": d.line, "column": d.column}},
                    },
                    "code": {"value": d.code},
                }
                for d in all_diags
            ],
        }
        return json.dumps(payload_rd, ensure_ascii=False, indent=2)

    if fmt == "sarif":
        sarif: dict[str, Any] = {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {"driver": {"name": "pravopys", "version": __version__}},
                    "results": [
                        {
                            "ruleId": d.code,
                            "level": "error" if d.severity.value == "error" else "warning",
                            "message": {"text": d.message},
                            "locations": [
                                {
                                    "physicalLocation": {
                                        "artifactLocation": {"uri": d.filename},
                                        "region": {"startLine": d.line, "startColumn": d.column},
                                    }
                                }
                            ],
                        }
                        for d in all_diags
                    ],
                }
            ],
        }
        return json.dumps(sarif, ensure_ascii=False, indent=2)

    if fmt == "junit":
        cases = []
        for d in all_diags:
            msg = html.escape(f"{d.code} ({d.section}): {d.message}", quote=True)
            cases.append(
                f'  <testcase classname="{html.escape(d.filename, quote=True)}" name="{d.code}@L{d.line}">'
                f'<failure message="{msg}"/></testcase>'
            )
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<testsuite name="pravopys" tests="{max(1, len(all_diags))}" failures="{len(all_diags)}">\n'
            + "\n".join(cases)
            + "\n</testsuite>"
        )

    if fmt == "grouped":
        by_file: dict[str, list[Diagnostic]] = {}
        for d in all_diags:
            by_file.setdefault(d.filename, []).append(d)
        lines_out: list[str] = []
        for fname, items in by_file.items():
            lines_out.append(fname)
            for d in items:
                lines_out.append(f"  {d.line}:{d.column} {d.code} [{d.section}] {d.message}")
        return "\n".join(lines_out)

    # Default: "full"
    blocks: list[str] = []
    for d in all_diags:
        head = f"{d.code} [{d.section}] {d.message}"
        loc = f"  --> {d.filename}:{d.line}:{d.column}"
        sug = f"   = help: Замініть «{d.snippet}» → «{d.suggestion}»" if d.suggestion else ""
        blocks.append("\n".join(x for x in (head, loc, sug) if x))
    if not blocks:
        return "All checks passed!"
    counts = Counter(d.code for d in all_diags)
    summary = f"\nFound {len(all_diags)} issue(s) across {len(counts)} rule(s)."
    return "\n\n".join(blocks) + summary
