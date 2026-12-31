"""Immutable core data models for pravopys (Ruff-inspired Ukrainian Orthography 2026)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class FixSafety(str, Enum):
    """Three-tier fix safety classification modeled after Ruff."""

    SAFE = "safe"
    UNSAFE = "unsafe"
    DISPLAY_ONLY = "display-only"


class Severity(str, Enum):
    """Diagnostic severity levels."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True, slots=True)
class TextEdit:
    """Immutable character-offset replacement span."""

    start: int
    end: int
    replacement: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": self.start,
            "end": self.end,
            "replacement": self.replacement,
        }


@dataclass(frozen=True, slots=True)
class Fix:
    """Proposed automated edit with Ruff-style safety classification."""

    edits: tuple[TextEdit, ...]
    safety: FixSafety = FixSafety.SAFE
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "safety": self.safety.value,
            "message": self.message,
            "edits": [e.to_dict() for e in self.edits],
        }


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """Single orthographic, punctuation, typography, or encyclopedic canon finding."""

    code: str
    rule_name: str
    section: str
    message: str
    start: int
    end: int
    line: int
    column: int
    end_line: int
    end_column: int
    snippet: str = ""
    suggestion: str = ""
    severity: Severity = Severity.WARNING
    fix: Fix | None = None
    filename: str = "<stdin>"
    noqa_suppressed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "rule_name": self.rule_name,
            "section": self.section,
            "message": self.message,
            "filename": self.filename,
            "location": {"row": self.line, "column": self.column},
            "end_location": {"row": self.end_line, "column": self.end_column},
            "span": {"start": self.start, "end": self.end},
            "snippet": self.snippet,
            "suggestion": self.suggestion,
            "severity": self.severity.value,
            "fix": self.fix.to_dict() if self.fix is not None else None,
        }


@dataclass(frozen=True, slots=True)
class RuleSpec:
    """Normative rule metadata entry in the Ruff-style rule registry."""

    code: str
    prefix: str
    name: str
    section_nums: tuple[int, ...]
    section_ref: str
    summary: str
    rationale: str
    example_bad: str
    example_good: str
    fix_safety: FixSafety = FixSafety.SAFE
    default_enabled: bool = True
    preview: bool = False
    profiles: tuple[str, ...] = (
        "general",
        "academic",
        "media",
        "strict-2026",
        "encyclopedic",
        "encyclopedic-manuscript",
        "encyclopedic-portal",
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "prefix": self.prefix,
            "name": self.name,
            "section_nums": list(self.section_nums),
            "section_ref": self.section_ref,
            "summary": self.summary,
            "rationale": self.rationale,
            "example_bad": self.example_bad,
            "example_good": self.example_good,
            "fix_safety": self.fix_safety.value,
            "default_enabled": self.default_enabled,
            "preview": self.preview,
            "profiles": list(self.profiles),
        }


@dataclass(frozen=True, slots=True)
class LintResult:
    """Result of linting a single file or buffer."""

    filename: str
    diagnostics: tuple[Diagnostic, ...] = field(default_factory=tuple)
    fixed_text: str | None = None
    applied_fixes: int = 0
    skipped_fixes: int = 0
    backend: str = "python"

    @property
    def passed(self) -> bool:
        return len(self.diagnostics) == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "filename": self.filename,
            "passed": self.passed,
            "diagnostics_count": len(self.diagnostics),
            "applied_fixes": self.applied_fixes,
            "skipped_fixes": self.skipped_fixes,
            "backend": self.backend,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }
