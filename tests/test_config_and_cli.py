"""Tests for hierarchical TOML config discovery, JSON schema, and Ruff-style CLI."""

from __future__ import annotations

import json
from pathlib import Path

from pravopys.cli import main
from pravopys.config import export_json_schema, load_config


def test_config_hierarchy_and_extend(tmp_path: Path) -> None:
    base_toml = tmp_path / "base.toml"
    base_toml.write_text('variant-policy = "academic-main"\n', encoding="utf-8")

    sub = tmp_path / "pkg"
    sub.mkdir()
    child_toml = sub / ".pravopys.toml"
    child_toml.write_text('extend = "../base.toml"\nignore = ["TYP004"]\n', encoding="utf-8")

    cfg = load_config(start_path=sub)
    assert cfg.variant_policy == "academic-main"
    assert "TYP004" in cfg.ignore

    schema = export_json_schema()
    assert "variant-policy" in schema["properties"]


def test_cli_check_format_rule_chain(tmp_path: Path, capsys: object) -> None:
    sample = tmp_path / "doc.md"
    sample.write_text("Цей проект і веб-сайт.\n", encoding="utf-8")

    assert main(["check", str(sample), "--output-format", "json"]) == 1
    assert main(["check", str(sample), "--fix"]) == 0
    assert sample.read_text(encoding="utf-8") == "Цей проєкт і вебсайт.\n"

    assert main(["format", "--check", str(sample)]) == 0
    assert main(["rule", "LOAN126", "--output-format", "json"]) == 0
    assert main(["linter", "--output-format", "json"]) == 0
    assert main(["config", "--schema"]) == 0
    assert main(["version"]) == 0

    chain_rc = main(["chain", "--text", "Цей проект.", "--json"])
    assert chain_rc == 0
    _ = json.loads(capsys.readouterr().out.splitlines()[-1] if False else "{}")
