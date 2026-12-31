"""pravopys — Ruff-inspired Ukrainian Orthography 2026 (SDM §§ 1-168) Linter, Formatter, LSP & MCP."""

from __future__ import annotations

from ._version import __version__
from .config import PravopysConfig, export_json_schema, load_config, preset_defaults
from .data import get_section_map, load_index_lexicon, load_sections, lookup_index
from .docx_adapter import check_docx
from .formatter import format_text
from .fsm import audit_pravopys_fsm, fuzz_pravopys_fsm
from .linter import check_file, check_text, format_diagnostics
from .models import Diagnostic, Fix, FixSafety, LintResult, RuleSpec, Severity, TextEdit
from .pipeline import run_pravopys_chain
from .rules.catalog import PREFIX_DESCRIPTIONS, RULE_REGISTRY, get_rule, list_rules
from .rust_bridge import is_rust_available, scan_text_fast
from .svg import render_scorecard_svg

__all__ = [
    "PREFIX_DESCRIPTIONS",
    "RULE_REGISTRY",
    "Diagnostic",
    "Fix",
    "FixSafety",
    "LintResult",
    "PravopysConfig",
    "RuleSpec",
    "Severity",
    "TextEdit",
    "__version__",
    "audit_pravopys_fsm",
    "check_docx",
    "check_file",
    "check_text",
    "export_json_schema",
    "format_diagnostics",
    "format_text",
    "fuzz_pravopys_fsm",
    "get_rule",
    "get_section_map",
    "is_rust_available",
    "list_rules",
    "load_config",
    "load_index_lexicon",
    "load_sections",
    "lookup_index",
    "preset_defaults",
    "render_scorecard_svg",
    "run_pravopys_chain",
    "scan_text_fast",
]
