"""Ruff-style 16-prefix rule registry and deterministic evaluators for SDM-2026 §§ 1-168."""

from __future__ import annotations

from .catalog import (
    PREFIX_DESCRIPTIONS,
    RULE_REGISTRY,
    get_rule,
    list_rules,
    resolve_selected_codes,
)
from .evaluators import evaluate_rules

__all__ = [
    "PREFIX_DESCRIPTIONS",
    "RULE_REGISTRY",
    "evaluate_rules",
    "get_rule",
    "list_rules",
    "resolve_selected_codes",
]
