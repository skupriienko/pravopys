"""Ruff-inspired hierarchical TOML configuration discovery and presets for pravopys."""

from __future__ import annotations

import importlib
import json
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any


def _load_tomllib() -> Any:
    if sys.version_info >= (3, 11):
        import tomllib as _std_tomllib

        return _std_tomllib
    try:  # pragma: no cover
        return importlib.import_module("tomli")
    except ImportError:  # pragma: no cover
        return None


tomllib: Any = _load_tomllib()


VALID_PROFILES: frozenset[str] = frozenset(
    {
        "general",
        "academic",
        "media",
        "strict-2026",
        "encyclopedic",
        "encyclopedic-manuscript",
        "encyclopedic-portal",
    }
)
VALID_VARIANT_POLICIES: frozenset[str] = frozenset({"preserve", "academic-main", "variant-b", "consistent-per-doc"})
VALID_FEMINITIVE_POLICIES: frozenset[str] = frozenset({"normative", "official-masculine", "prefer-feminine"})


@dataclass(frozen=True, slots=True)
class PravopysConfig:
    """Resolved configuration for linting and formatting."""

    profile: str = "general"
    select: tuple[str, ...] = ()
    extend_select: tuple[str, ...] = ()
    ignore: tuple[str, ...] = ()
    fixable: tuple[str, ...] = ("ALL",)
    unfixable: tuple[str, ...] = ()
    per_file_ignores: dict[str, tuple[str, ...]] = field(default_factory=dict)
    preview: bool = False
    variant_policy: str = "preserve"
    feminitive_policy: str = "normative"
    line_length: int = 120
    quote_style: str = "guillemets"
    dash_style: str = "typographic"
    apostrophe_style: str = "typographic"
    nbsp_style: str = "unicode"
    allowed_words: frozenset[str] = frozenset()
    protected_terms: frozenset[str] = frozenset()
    unsafe_fixes: bool = False
    output_format: str = "full"
    config_source: str = "default"

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile": self.profile,
            "select": list(self.select),
            "extend-select": list(self.extend_select),
            "ignore": list(self.ignore),
            "fixable": list(self.fixable),
            "unfixable": list(self.unfixable),
            "per-file-ignores": {k: list(v) for k, v in self.per_file_ignores.items()},
            "preview": self.preview,
            "variant-policy": self.variant_policy,
            "feminitive-policy": self.feminitive_policy,
            "line-length": self.line_length,
            "quote-style": self.quote_style,
            "dash-style": self.dash_style,
            "apostrophe-style": self.apostrophe_style,
            "nbsp-style": self.nbsp_style,
            "allowed-words": sorted(self.allowed_words),
            "protected-terms": sorted(self.protected_terms),
            "unsafe-fixes": self.unsafe_fixes,
            "output-format": self.output_format,
            "config-source": self.config_source,
        }


def preset_defaults(profile: str) -> PravopysConfig:
    """Return built-in defaults for a named preset profile."""
    if profile in ("encyclopedic", "encyclopedic-manuscript"):
        return PravopysConfig(
            profile=profile,
            extend_select=("ENC",),
            variant_policy="academic-main",
            feminitive_policy="normative",
            nbsp_style="unicode",
            config_source=f"preset:{profile}",
        )
    if profile == "encyclopedic-portal":
        return PravopysConfig(
            profile="encyclopedic-portal",
            extend_select=("ENC",),
            variant_policy="academic-main",
            feminitive_policy="normative",
            nbsp_style="html-entity",
            config_source="preset:encyclopedic-portal",
        )
    if profile == "academic":
        return PravopysConfig(
            profile="academic",
            variant_policy="academic-main",
            feminitive_policy="official-masculine",
            config_source="preset:academic",
        )
    if profile == "strict-2026":
        return PravopysConfig(
            profile="strict-2026",
            select=("ALL",),
            preview=True,
            variant_policy="consistent-per-doc",
            config_source="preset:strict-2026",
        )
    if profile == "media":
        return PravopysConfig(
            profile="media",
            variant_policy="preserve",
            feminitive_policy="prefer-feminine",
            config_source="preset:media",
        )
    return PravopysConfig(profile="general", config_source="preset:general")


def _parse_toml_text(text: str) -> dict[str, Any]:
    if tomllib is not None:
        return dict(tomllib.loads(text))
    raise RuntimeError("Python 3.11+ tomllib (or tomli on Python 3.10) is required for TOML parsing.")


def _extract_pravopys_section(raw: dict[str, Any], path: Path) -> dict[str, Any]:
    if path.name == "pyproject.toml":
        tool = raw.get("tool", {})
        if isinstance(tool, dict):
            sec = tool.get("pravopys", {})
            return sec if isinstance(sec, dict) else {}
        return {}
    return raw


def find_config_file(start_dir: Path) -> Path | None:
    """Walk directory ancestors looking for .pravopys.toml > pravopys.toml > pyproject.toml."""
    curr = start_dir.resolve()
    if curr.is_file():
        curr = curr.parent
    for directory in (curr, *curr.parents):
        for name in (".pravopys.toml", "pravopys.toml"):
            candidate = directory / name
            if candidate.is_file():
                return candidate
        pyproject = directory / "pyproject.toml"
        if pyproject.is_file():
            try:
                raw = _parse_toml_text(pyproject.read_text(encoding="utf-8"))
                if isinstance(raw.get("tool", {}), dict) and "pravopys" in raw.get("tool", {}):
                    return pyproject
            except (OSError, ValueError):
                continue
    user_cfg = Path.home() / ".config" / "pravopys" / "config.toml"
    if user_cfg.is_file():
        return user_cfg
    return None


def _apply_dict(base: PravopysConfig, data: dict[str, Any], source_label: str) -> PravopysConfig:
    lint_sec = data.get("lint", {}) if isinstance(data.get("lint"), dict) else {}
    fmt_sec = data.get("format", {}) if isinstance(data.get("format"), dict) else {}
    merged = {**data, **lint_sec, **fmt_sec}

    profile = str(merged.get("profile", base.profile))
    if profile != base.profile and profile in VALID_PROFILES:
        base = preset_defaults(profile)

    def _tup(key: str, default: tuple[str, ...]) -> tuple[str, ...]:
        val = merged.get(key)
        if isinstance(val, (list, tuple)):
            return tuple(str(x) for x in val)
        return default

    pfi_raw = merged.get("per-file-ignores", merged.get("per_file_ignores"))
    pfi = dict(base.per_file_ignores)
    if isinstance(pfi_raw, dict):
        for pat, codes in pfi_raw.items():
            if isinstance(codes, (list, tuple)):
                pfi[str(pat)] = tuple(str(c) for c in codes)

    allowed_raw = merged.get("allowed-words", merged.get("allowed_words"))
    allowed = (
        base.allowed_words | frozenset(str(x).lower() for x in allowed_raw)
        if isinstance(allowed_raw, (list, tuple))
        else base.allowed_words
    )

    prot_raw = merged.get("protected-terms", merged.get("protected_terms"))
    prot = (
        base.protected_terms | frozenset(str(x) for x in prot_raw)
        if isinstance(prot_raw, (list, tuple))
        else base.protected_terms
    )

    return replace(
        base,
        profile=profile,
        select=_tup("select", base.select),
        extend_select=_tup("extend-select", _tup("extend_select", base.extend_select)),
        ignore=_tup("ignore", base.ignore),
        fixable=_tup("fixable", base.fixable),
        unfixable=_tup("unfixable", base.unfixable),
        per_file_ignores=pfi,
        preview=bool(merged.get("preview", base.preview)),
        variant_policy=str(merged.get("variant-policy", merged.get("variant_policy", base.variant_policy))),
        feminitive_policy=str(merged.get("feminitive-policy", merged.get("feminitive_policy", base.feminitive_policy))),
        line_length=int(merged.get("line-length", merged.get("line_length", base.line_length))),
        quote_style=str(merged.get("quote-style", merged.get("quote_style", base.quote_style))),
        dash_style=str(merged.get("dash-style", merged.get("dash_style", base.dash_style))),
        apostrophe_style=str(merged.get("apostrophe-style", merged.get("apostrophe_style", base.apostrophe_style))),
        nbsp_style=str(merged.get("nbsp-style", merged.get("nbsp_style", base.nbsp_style))),
        allowed_words=allowed,
        protected_terms=prot,
        unsafe_fixes=bool(merged.get("unsafe-fixes", merged.get("unsafe_fixes", base.unsafe_fixes))),
        output_format=str(merged.get("output-format", merged.get("output_format", base.output_format))),
        config_source=source_label,
    )


def load_config(
    *,
    start_path: Path | None = None,
    config_file: Path | None = None,
    isolated: bool = False,
    profile: str | None = None,
    _visited: set[Path] | None = None,
) -> PravopysConfig:
    """Resolve configuration according to Ruff precedence."""
    base = preset_defaults(profile) if profile else PravopysConfig()
    if isolated:
        return base

    target_cfg = config_file or find_config_file(start_path or Path.cwd())
    if target_cfg is None or not target_cfg.is_file():
        return base

    resolved = target_cfg.resolve()
    visited = _visited if _visited is not None else set()
    if resolved in visited:
        raise ValueError(f"Circular configuration 'extend' detected at {resolved}")
    visited.add(resolved)

    raw = _parse_toml_text(resolved.read_text(encoding="utf-8"))
    section = _extract_pravopys_section(raw, resolved)

    if "extend" in section:
        ext_path = (resolved.parent / str(section["extend"])).resolve()
        base = load_config(config_file=ext_path, profile=profile, _visited=visited)

    cfg = _apply_dict(base, section, str(resolved))
    if profile and profile in VALID_PROFILES:
        cfg = replace(cfg, profile=profile)
    return cfg


def export_json_schema() -> dict[str, Any]:
    """Return Draft 2020-12 JSON Schema for pravopys.toml / pyproject.toml [tool.pravopys]."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Pravopys Configuration",
        "type": "object",
        "properties": {
            "profile": {"type": "string", "enum": sorted(VALID_PROFILES), "default": "general"},
            "extend": {"type": "string"},
            "select": {"type": "array", "items": {"type": "string"}},
            "extend-select": {"type": "array", "items": {"type": "string"}},
            "ignore": {"type": "array", "items": {"type": "string"}},
            "fixable": {"type": "array", "items": {"type": "string"}},
            "unfixable": {"type": "array", "items": {"type": "string"}},
            "preview": {"type": "boolean", "default": False},
            "variant-policy": {"type": "string", "enum": sorted(VALID_VARIANT_POLICIES), "default": "preserve"},
            "feminitive-policy": {"type": "string", "enum": sorted(VALID_FEMINITIVE_POLICIES), "default": "normative"},
            "line-length": {"type": "integer", "minimum": 40, "maximum": 500, "default": 120},
            "quote-style": {"type": "string", "enum": ["guillemets", "preserve"], "default": "guillemets"},
            "dash-style": {"type": "string", "enum": ["typographic", "preserve"], "default": "typographic"},
            "apostrophe-style": {"type": "string", "enum": ["typographic", "preserve"], "default": "typographic"},
            "nbsp-style": {"type": "string", "enum": ["unicode", "html-entity", "preserve"], "default": "unicode"},
            "allowed-words": {"type": "array", "items": {"type": "string"}},
            "protected-terms": {"type": "array", "items": {"type": "string"}},
            "unsafe-fixes": {"type": "boolean", "default": False},
            "output-format": {
                "type": "string",
                "enum": ["full", "concise", "json", "grouped", "github", "gitlab", "junit", "rdjson", "sarif"],
                "default": "full",
            },
        },
        "additionalProperties": True,
    }


def dump_json_schema() -> str:
    return json.dumps(export_json_schema(), indent=2, ensure_ascii=False)
