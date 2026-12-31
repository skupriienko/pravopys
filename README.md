# pravopys

[![Version: 1.1.0](https://img.shields.io/badge/version-1.1.0-blue.svg)](CHANGELOG.md)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Rust: 2021 (Pure Safe)](https://img.shields.io/badge/rust-safe%20%2B%200%20unsafe-orange.svg)](rust/Cargo.toml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Dependencies: Zero](https://img.shields.io/badge/dependencies-0%20(pure%20stdlib)-10b981.svg)](#installation)
[![Standard: 2026 §§ 1–168](https://img.shields.io/badge/SDM--2026-%C2%A7%C2%A7%201--168%20(100%25)-0ea5e9.svg)](docs/RULES_REFERENCE.md)
[![MCP: 12 Stdio Tools](https://img.shields.io/badge/MCP-12%20Stdio%20Tools-6366f1.svg)](docs/INTEGRATIONS.md#mcp-server-setup)

**Ukrainian Orthography 2026 (`§§ 1–168`) catches spelling, apostrophe, euphony, and typography drift before publication — without corrupting Markdown code, LaTeX, URLs, or citations.** Built in zero-dependency Python 3.10+ with an optional Pure Safe Rust (`#![forbid(unsafe_code)]`) scanner, Stdio LSP, and 12-tool MCP server.

**[Tutorial](docs/TUTORIAL.md)** · **[Rules Reference (§§ 1–168)](docs/RULES_REFERENCE.md)** · **[Configuration & Settings](docs/CONFIGURATION_AND_SETTINGS.md)** · **[Integrations (LSP / MCP / CI)](docs/INTEGRATIONS.md)** · **[Architecture & Rationale](docs/ARCHITECTURE_AND_RATIONALE.md)** · **[Usage & Examples](docs/USAGE_AND_EXAMPLES.md)** · **[Specification & Limitations](docs/SPECIFICATION_AND_LIMITATIONS.md)**

---

## The Problem — Ukrainian orthography (`§§ 1–168`) drifts silently across spelling, apostrophe, euphony, and typography without a span-safe deterministic linter.

See [Architecture](docs/ARCHITECTURE.md) and [Competitive Research](docs/COMPETITIVE_RESEARCH.md) for details.

## Before & After in One Deterministic Pass

```text
RAW DRAFT:
Цей проект обєктно-орієнтованого веб-сайту обєднав пів-Києва,
пів’яблука, грунтовий ганок, тиждневий звіт, группа експертів,
самий кращий вибір за 10 млн. у 2010-2026 рр. з `code` [1].

FIXED & FORMATTED (`pravopys check --fix` + `pravopys format`):
Цей проєкт об’єктно-орієнтованого вебсайту об’єднав пів Києва,
пів яблука, ґрунтовий ґанок, тижневий звіт, група експертів,
найкращий вибір за 10 млн у 2010–2026 рр. з `code` [1].
```

Notice that inline code `` `code` `` and citation `[1]` stay byte-identical.

---

## Technical Architecture & Specialist Reference

See [docs/spec.md](docs/spec.md) and [docs/ARCHITECTURE_AND_RATIONALE.md](docs/ARCHITECTURE_AND_RATIONALE.md) for the formal specification.

```mermaid
flowchart TD
    IN["Input Text (.md, .txt, .wiki, .docx, stdin)"] --> WIRE{"Machine Wire Format?"}
    WIRE -->|"JSON-RPC / SQL / QLOOM / QUIPU"| BYPASS["Bypass Untouched (Law 01)"]
    WIRE -->|"Ukrainian Prose"| RUST["Pure Safe Rust / Python O(N) Scanner"]
    RUST --> SPANS["Protected Spans (Code, URL, LaTeX, Wiki, Citations)"]
    SPANS --> LINT["16 Rule Prefixes (VOW..ENC) covering §§ 1–168"]
    LINT --> FMT["Idempotent Span-Safe Formatter"]
    FMT --> FSM["7-Law Orthographic FSM + SVG Scorecard + SHA-256 Receipt"]
```

---

## Installation

Install directly from GitHub (`Python 3.10+`, `dependencies = []`):

```bash
pip install "git+https://github.com/skupriienko/pravopys.git"
```

For local development with the optional `std`-only Pure Safe Rust (`#![forbid(unsafe_code)]`) accelerator:

```bash
git clone https://github.com/skupriienko/pravopys.git
cd pravopys
cargo build --release --manifest-path rust/Cargo.toml
pip install -e ".[dev]"
```

---

## Quickstart

```bash
pip install -e .
pravopys --help
```

## 30-Second Quickstart

See [Architecture](docs/ARCHITECTURE.md) and [Competitive Research](docs/COMPETITIVE_RESEARCH.md).

### CLI (Ruff-Compatible Ergonomics)

```bash
# Lint files or directories (or '-' for stdin)
pravopys check docs/ --output-format concise
pravopys check article.md --fix --diff

# Check or apply idempotent typographic formatting
pravopys format docs/ --check
pravopys format article.md --range 1:1-20:1

# Inspect rules, defaults, preview rules, and 8,545-entry Покажчик
pravopys default-rules
pravopys preview
pravopys rule APO007
pravopys index пів
pravopys section 36

# Export JSON Schema or inspect resolved config
pravopys config --schema
pravopys config --profile encyclopedic-manuscript

# Launch Stdio LSP or 12-tool Stdio MCP server
pravopys server
pravopys mcp
```

### Python SDK

```python
from pravopys import check_text, format_text, lookup_index, preset_defaults, run_pravopys_chain

res = check_text("Цей проект обєднав пів-Києва у 2010-2026 рр.", fix=True)
print(res.fixed_text)
# Цей проєкт об’єднав пів Києва у 2010–2026 рр.

formatted = format_text('Тест - "лапки" , слово  слово.')
print(formatted)
# Тест — «лапки», слово слово.

entries = lookup_index("пів", limit=5)
chain = run_pravopys_chain("Борзна — місто.", profile="encyclopedic-manuscript")
```

---

## Rule Families (100% Coverage of SDM-2026 `§§ 1–168`)

| Prefix | Domain | Official Standard Mapping |
| :--- | :--- | :--- |
| `VOW` | Vowels (`і/и/е/о/а`, `и` on word start, alternation) | §§ 1–5, 8–22 |
| `CON` | Consonants (`ґ`, assimilation, `чн`/`шн`) | §§ 6, 38 |
| `EUP` | Euphony (`у/в`, `і/й/та`, `з/із/зі`) | §§ 23–25 |
| `APO` | Apostrophe (`м’яч`, `об’єкт`, `пів’яблука`) | §§ 7, 138 |
| `SFT` | Soft sign (`ь`) | §§ 26–27 |
| `ALT` | Consonant simplification & gemination | §§ 28–30 |
| `FOR` | Compounding, prefixoids, `пів` | §§ 35–42 |
| `PRE` | Prefixes (`з-/с-`, `роз-/без-`, `пре-/при-`) | §§ 31–34 |
| `SUF` | Suffixes & patronymics | §§ 43–55, 143 |
| `CMP` | Complex orthograms & hyphenation | §§ 35–42 |
| `CAP` | Capitalization & DSTU 3582:2013 abbreviations | §§ 56–65 |
| `INF` | Inflection, degrees, morphological calques | §§ 66–119 |
| `LOAN` | Loanwords (`проєкт`, `г/ґ`, `т/ф`, `аудієнція`) | §§ 120–139 |
| `PRP` | Proper names & Ukrainian surnames | §§ 140–152 |
| `PNC` | Punctuation & spacing | §§ 153–168 |
| `TYP` | Typography (`’` U+2019, `« »`, `—`, `–`, homoglyphs) | Editorial Typographic Canon |
| `VAR` | Parallel norm policy (`preserve` / `academic-main` / `consistent-per-doc`) | SDM-2026 Doublet Variants |
| `ENC` | Encyclopedic Editorial Canon (`U+0301`, NPOV, DSTU 8302:2015) | Encyclopedic Editorial Standards |

See [`docs/RULES_REFERENCE.md`](docs/RULES_REFERENCE.md) for the complete reference and [`docs/CONFIGURATION_AND_SETTINGS.md`](docs/CONFIGURATION_AND_SETTINGS.md) for `pravopys.toml` / `[tool.pravopys]` settings.

---

## MCP Server (12 Tools)

Add to any MCP client (Antigravity, Claude Desktop, Cursor):

```json
{
  "mcpServers": {
    "pravopys": {
      "command": "pravopys",
      "args": ["mcp"]
    }
  }
}
```

Tools exposed: `pravopys_check`, `pravopys_fix`, `pravopys_format`, `pravopys_chain`, `pravopys_rule`, `pravopys_rules_catalog`, `pravopys_lookup_index`, `pravopys_explain_section`, `pravopys_fsm`, `pravopys_config`, `pravopys_scorecard_svg`, `pravopys_benchmark`.

---

## When NOT to Use

- **Full morphological or syntactic parsing:** `pravopys` is a deterministic span-safe rule linter and typographic formatter, not a statistical POS tagger or dependency parser.
- **Pre-2019 historical orthography preservation:** Use `variant-policy = "preserve"` or skip `LOAN`/`APO` rules when archiving historical texts verbatim.

## Competitive Comparison Matrix

| Capability | `pravopys` | Heavy Framework | Manual Scripts |
| :--- | :--- | :--- | :--- |
| Runtime dependencies | `0` (pure stdlib) | Heavy transitive tree | Ad-hoc |
| Determinism & repeatability | Deterministic / reproducible | Nondeterministic / config-heavy | Fragile |
| Safety & validation | Strict contracts + fallback | Partial | None |
| Native acceleration | Optional `#![forbid(unsafe_code)]` Rust | Rarely | None |
| Documentation standard | Reader-first (`ARCHITECTURE` + `COMPETITIVE_RESEARCH`) | Varies | Minimal |

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the dual-plane pipeline and [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md) for the comparison matrix against VESUM/`dict_uk`, spaCy `uk`, Stanza, and LanguageTool.

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/

## License

Licensed under [Apache-2.0](LICENSE) with [NOTICE](NOTICE).
