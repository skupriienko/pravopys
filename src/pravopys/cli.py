"""Ruff-compatible CLI for pravopys (`check`, `format`, `chain`, `rule`, `config`, `linter`, `server`, `mcp`, `version`)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

from ._version import __version__
from .config import PravopysConfig, dump_json_schema, load_config
from .data import get_section_map, lookup_index
from .formatter import format_text
from .linter import check_file, check_text, format_diagnostics, unified_diff
from .lsp_server import serve_lsp_stdio
from .mcp_server import serve_mcp_stdio
from .models import LintResult
from .pipeline import run_pravopys_chain
from .rules.catalog import PREFIX_DESCRIPTIONS, get_rule, list_rules
from .svg import render_scorecard_svg

_TEXT_EXTS = {".md", ".txt", ".rst", ".wiki", ".html"}


def _collect_files(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in _TEXT_EXTS:
                    out.append(child)
    return out


def _apply_cli_overrides(cfg: PravopysConfig, args: argparse.Namespace) -> PravopysConfig:
    updates: dict[str, object] = {}
    if getattr(args, "select", None):
        updates["select"] = tuple(s.strip() for s in str(args.select).split(",") if s.strip())
    if getattr(args, "extend_select", None):
        updates["extend_select"] = tuple(s.strip() for s in str(args.extend_select).split(",") if s.strip())
    if getattr(args, "ignore", None):
        updates["ignore"] = tuple(s.strip() for s in str(args.ignore).split(",") if s.strip())
    if getattr(args, "preview", False):
        updates["preview"] = True
    if getattr(args, "variant_policy", None):
        updates["variant_policy"] = str(args.variant_policy)
    if getattr(args, "output_format", None):
        updates["output_format"] = str(args.output_format)
    return replace(cfg, **updates) if updates else cfg  # type: ignore[arg-type]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pravopys",
        description="Ukrainian Orthography 2026 (SDM §§ 1-168) Linter, Formatter, LSP & MCP Server",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. check
    p_check = sub.add_parser("check", help="Lint Ukrainian text files or stdin")
    p_check.add_argument("files", nargs="*", default=["-"], help="Files/directories or '-' for stdin")
    p_check.add_argument("--select", help="Comma-separated rule codes/prefixes")
    p_check.add_argument("--extend-select", help="Additional rule codes/prefixes")
    p_check.add_argument("--ignore", help="Comma-separated rules to ignore")
    p_check.add_argument(
        "--profile",
        help="Preset profile (general, academic, media, strict-2026, encyclopedic, encyclopedic-manuscript, encyclopedic-portal)",
    )
    p_check.add_argument("--config", type=Path, help="Explicit config file path")
    p_check.add_argument("--isolated", action="store_true", help="Ignore config files")
    p_check.add_argument("--preview", action="store_true", help="Enable preview rules")
    p_check.add_argument("--variant-policy", choices=["preserve", "academic-main", "variant-b", "consistent-per-doc"])
    p_check.add_argument("--fix", action="store_true", help="Apply safe fixes")
    p_check.add_argument("--unsafe-fixes", action="store_true", help="Include aggressive fixes")
    p_check.add_argument("--fix-only", action="store_true", help="Apply fixes and exit 0")
    p_check.add_argument("--diff", action="store_true", help="Show unified diff without modifying files")
    p_check.add_argument("--add-noqa", action="store_true", help="Insert inline noqa directives")
    p_check.add_argument("--exit-non-zero-on-fix", action="store_true", help="Exit 1 if fixes were applied")
    p_check.add_argument("--stdin-filename", default="<stdin>", help="Virtual filename for stdin")
    p_check.add_argument(
        "--output-format",
        default="full",
        choices=["full", "concise", "json", "grouped", "github", "gitlab", "junit", "rdjson", "sarif"],
    )
    p_check.add_argument("--watch", action="store_true", help="Watch files for changes")

    # 2. format
    p_fmt = sub.add_parser("format", help="Format Ukrainian typography, quotes, dashes, and spacing")
    p_fmt.add_argument("files", nargs="*", default=["-"])
    p_fmt.add_argument("--check", action="store_true", help="Exit 1 if any file would change")
    p_fmt.add_argument("--diff", action="store_true", help="Print unified diff")
    p_fmt.add_argument("--range", help="Format range <start_line>:<col>-<end_line>:<col>")
    p_fmt.add_argument("--profile")
    p_fmt.add_argument("--config", type=Path)
    p_fmt.add_argument("--isolated", action="store_true")

    # 3. chain
    p_chain = sub.add_parser("chain", help="Run full 6-stage orthographic pipeline with SHA-256 receipt")
    p_chain.add_argument("--file", type=Path)
    p_chain.add_argument("--text", default="")
    p_chain.add_argument("--profile", default="general")
    p_chain.add_argument("--unsafe-fixes", action="store_true")
    p_chain.add_argument("--json", action="store_true")

    # 4. rule
    p_rule = sub.add_parser("rule", help="Show documentation for a rule or list all rules")
    p_rule.add_argument("code", nargs="?", help="Rule code (e.g. LOAN126)")
    p_rule.add_argument("--all", action="store_true", help="List all registered rules")
    p_rule.add_argument("--output-format", default="text", choices=["text", "json"])

    # 5. config
    p_cfg = sub.add_parser("config", help="Inspect resolved settings or export JSON Schema")
    p_cfg.add_argument("key", nargs="?")
    p_cfg.add_argument("--profile", default="general")
    p_cfg.add_argument("--schema", action="store_true")
    p_cfg.add_argument("--json", action="store_true")

    # 6. linter
    p_lnt = sub.add_parser("linter", help="List all 16 rule prefixes")
    p_lnt.add_argument("--output-format", default="text", choices=["text", "json"])

    # 7. lookup / explain
    p_lkp = sub.add_parser("lookup", aliases=["index"], help="Search the SDM-2026 Покажчик word index")
    p_lkp.add_argument("query")
    p_lkp.add_argument("--limit", type=int, default=15)

    p_exp = sub.add_parser("explain", aliases=["section"], help="Show SDM-2026 section § N metadata")
    p_exp.add_argument("section", type=int)

    # 8. svg
    p_svg = sub.add_parser("svg", help="Render SVG scorecard for a file or text")
    p_svg.add_argument("--file", type=Path)
    p_svg.add_argument("--text", default="")
    p_svg.add_argument("--profile", default="general")

    # 9. server & mcp & version
    sub.add_parser("server", help="Run Stdio Language Server (LSP)")
    sub.add_parser("mcp", help="Run 12-tool Stdio MCP Server")
    sub.add_parser("version", help="Print pravopys version")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cmd = args.command

    if cmd == "version":
        print(f"pravopys {__version__}")
        return 0

    if cmd == "server":
        return serve_lsp_stdio()

    if cmd == "mcp":
        return serve_mcp_stdio()

    if cmd == "linter":
        if args.output_format == "json":
            print(json.dumps(PREFIX_DESCRIPTIONS, ensure_ascii=False, indent=2))
        else:
            for pfx, desc in PREFIX_DESCRIPTIONS.items():
                print(f"{pfx:5s} {desc}")
        return 0

    if cmd == "rule":
        if args.all or not args.code:
            rules = list_rules()
            if args.output_format == "json":
                print(json.dumps([r.to_dict() for r in rules], ensure_ascii=False, indent=2))
            else:
                for r in rules:
                    print(f"{r.code:8s} [{r.fix_safety.value:12s}] {r.section_ref:10s} {r.summary}")
            return 0
        spec = get_rule(args.code)
        if spec is None:
            print(f"Unknown rule: {args.code}", file=sys.stderr)
            return 2
        if args.output_format == "json":
            print(json.dumps(spec.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(f"# {spec.code} ({spec.name}) — {spec.section_ref}")
            print(f"Fix safety: {spec.fix_safety.value}")
            print(f"\n{spec.summary}\n\n{spec.rationale}")
            print(f"\nBad : {spec.example_bad}\nGood: {spec.example_good}")
        return 0

    if cmd == "config":
        if args.schema:
            print(dump_json_schema())
            return 0
        cfg = load_config(profile=args.profile)
        data = cfg.to_dict()
        if args.key:
            val = data.get(args.key)
            print(json.dumps(val, ensure_ascii=False, indent=2) if args.json else val)
        else:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    if cmd in {"lookup", "index"}:
        print(json.dumps(lookup_index(args.query, limit=args.limit), ensure_ascii=False, indent=2))
        return 0

    if cmd in {"explain", "section"}:
        sec_map = get_section_map()
        if args.section not in sec_map:
            print(f"Section {args.section} not found", file=sys.stderr)
            return 2
        print(json.dumps(sec_map[args.section], ensure_ascii=False, indent=2))
        return 0

    if cmd == "chain":
        text = args.file.read_text(encoding="utf-8") if args.file else (args.text or sys.stdin.read())
        res = run_pravopys_chain(text, profile=args.profile, apply_unsafe_fixes=args.unsafe_fixes)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(res["polished_text"])
        return 0 if res["passed"] else 1

    if cmd == "svg":
        text = args.file.read_text(encoding="utf-8") if args.file else (args.text or sys.stdin.read())
        res = run_pravopys_chain(text, profile=args.profile)
        sys.stdout.write(render_scorecard_svg(res))
        return 0

    if cmd == "format":
        cfg = load_config(config_file=args.config, isolated=args.isolated, profile=args.profile)
        if args.files == ["-"]:
            raw = sys.stdin.read()
            formatted = format_text(raw, cfg, range_spec=args.range)
            if args.diff:
                sys.stdout.write(unified_diff(raw, formatted))
            elif not args.check:
                sys.stdout.write(formatted)
            return 1 if (args.check and formatted != raw) else 0

        changed = 0
        for fp in _collect_files(args.files):
            raw = fp.read_text(encoding="utf-8")
            formatted = format_text(raw, cfg, range_spec=args.range)
            if formatted != raw:
                changed += 1
                if args.diff:
                    sys.stdout.write(unified_diff(raw, formatted, filename=str(fp)))
                elif not args.check:
                    fp.write_text(formatted, encoding="utf-8")
        if args.check:
            return 1 if changed > 0 else 0
        return 0

    if cmd == "check":
        cfg = _apply_cli_overrides(
            load_config(config_file=args.config, isolated=args.isolated, profile=args.profile),
            args,
        )
        if args.files == ["-"]:
            raw = sys.stdin.read()
            do_fix = bool(args.fix or args.fix_only) and not args.diff
            stdin_res = check_text(
                raw,
                config=cfg,
                filename=args.stdin_filename,
                fix=do_fix or args.diff,
                unsafe_fixes=args.unsafe_fixes,
                add_noqa=args.add_noqa,
            )
            if args.diff and stdin_res.fixed_text is not None:
                sys.stdout.write(unified_diff(raw, stdin_res.fixed_text, filename=args.stdin_filename))
            elif (do_fix or args.add_noqa) and stdin_res.fixed_text is not None:
                sys.stdout.write(stdin_res.fixed_text)
            else:
                print(format_diagnostics([stdin_res], cfg.output_format))
            if args.fix_only:
                return 0
            if args.exit_non_zero_on_fix and stdin_res.applied_fixes > 0:
                return 1
            return 0 if stdin_res.passed else 1

        paths = _collect_files(args.files)

        def _run_once() -> tuple[list[LintResult], int]:
            results: list[LintResult] = []
            fixes_total = 0
            for fp in paths:
                if args.diff:
                    raw_f = fp.read_text(encoding="utf-8")
                    r = check_text(raw_f, config=cfg, filename=str(fp), fix=True, unsafe_fixes=args.unsafe_fixes)
                    if r.fixed_text is not None and r.fixed_text != raw_f:
                        sys.stdout.write(unified_diff(raw_f, r.fixed_text, filename=str(fp)))
                    results.append(r)
                else:
                    r = check_file(
                        fp,
                        config=cfg,
                        fix=bool(args.fix or args.fix_only),
                        unsafe_fixes=args.unsafe_fixes,
                        add_noqa=args.add_noqa,
                    )
                    fixes_total += r.applied_fixes
                    results.append(r)
            return results, fixes_total

        results, fixes_total = _run_once()
        if not args.diff:
            print(format_diagnostics(results, cfg.output_format))
        if args.watch:  # pragma: no cover
            mtimes = {fp: fp.stat().st_mtime for fp in paths}
            while True:
                time.sleep(0.5)
                changed_any = False
                for fp in paths:
                    mt = fp.stat().st_mtime
                    if mt != mtimes.get(fp):
                        mtimes[fp] = mt
                        changed_any = True
                if changed_any:
                    results, _ = _run_once()
                    print(format_diagnostics(results, cfg.output_format))

        if args.fix_only:
            return 0
        if args.exit_non_zero_on_fix and fixes_total > 0:
            return 1
        return 0 if all(r.passed for r in results) else 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
