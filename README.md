# pravopys

[![Version: 1.1.1](https://img.shields.io/badge/version-1.1.1-blue.svg)](CHANGELOG.md)
[![Online Validator: Zero-Egress](https://img.shields.io/badge/Online%20Validator-Zero--Egress-10b981.svg)](https://skupriienko.github.io/pravopys/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Rust: 2021 (Pure Safe)](https://img.shields.io/badge/rust-safe%20%2B%200%20unsafe-orange.svg)](rust/Cargo.toml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Dependencies: Zero](https://img.shields.io/badge/dependencies-0%20(pure%20stdlib)-10b981.svg)](#installation)
[![Standard: 2026 §§ 1–168](https://img.shields.io/badge/SDM--2026-%C2%A7%C2%A7%201--168%20(100%25)-0ea5e9.svg)](docs/RULES_REFERENCE.md)
[![MCP: 12 Stdio Tools](https://img.shields.io/badge/MCP-12%20Stdio%20Tools-6366f1.svg)](docs/INTEGRATIONS.md#4-mcp-server-setup-12-stdio-tools)

**`pravopys` checks and formats Ukrainian Orthography 2026 (`§§ 1–168`) before publication**. It catches spelling, apostrophe, euphony, and typography drift while keeping Markdown code, LaTeX, URLs, and citations intact. The package ships zero-dependency Python 3.10+, a Pure Safe Rust scanner, a static JS engine, Stdio LSP, and 12 MCP tools.

**[Tutorial](docs/TUTORIAL.md)** · **[Rules Reference (§§ 1–168)](docs/RULES_REFERENCE.md)** · **[Configuration & Settings](docs/CONFIGURATION_AND_SETTINGS.md)** · **[Integrations (LSP / MCP / Web / CI)](docs/INTEGRATIONS.md)** · **[Architecture & Rationale](docs/ARCHITECTURE_AND_RATIONALE.md)** · **[Usage & Examples](docs/USAGE_AND_EXAMPLES.md)** · **[Specification & Limitations](docs/SPECIFICATION_AND_LIMITATIONS.md)**

---

## The Problem: Silent Orthography Drift

Ukrainian prose drifts across spelling, apostrophes, euphony, and typography when teams lack a span-safe deterministic linter. `pravopys` enforces SDM-2026 rules deterministically without breaking fenced code, inline code, URLs, or citations.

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

Inline code spans and citation `[1]` stay byte-identical after linting and formatting.

---

## SDM-2026 Normative Provenance

- **Legal Mandate:** NKSCDM Decision No. 47 of 01.03.2026, Verkhovna Rada Resolution `VRU No. 4764-IX`, and Cabinet Resolution `CMU No. 398`.
- **Effective Scope:** Binding State Language Standard effective 28.03.2026, covering all 168 paragraphs (`§§ 1–168`) and the 8,545-entry `Покажчик`.
- **Canonical Source:** 426-page official PDF (`SHA-256: e593956bfba6737d991a76fa86970db9c10a5cd7fd8895bae67f2b9a950c3a92`).

---

## Technical Architecture & Specialist Reference

Read [docs/spec.md](docs/spec.md) and [docs/ARCHITECTURE_AND_RATIONALE.md](docs/ARCHITECTURE_AND_RATIONALE.md) for the formal specification.

```mermaid
flowchart TD
    IN["Input Text (.md, .txt, .wiki, .docx, stdin)"] --> WIRE{"Machine Wire Format?"}
    WIRE -->|"JSON-RPC / SQL / QLOOM / QUIPU"| BYPASS["Bypass Untouched (Law 01)"]
    WIRE -->|"Ukrainian Prose"| RUST["Pure Safe Rust / Python / JS O(N) Scanner"]
    RUST --> SPANS["Protected Spans (Code, URL, LaTeX, Wiki, Citations)"]
    SPANS --> LINT["16 Rule Prefixes (VOW..ENC) covering §§ 1–168"]
    LINT --> FMT["Idempotent Span-Safe Formatter"]
    FMT --> FSM["7-Law Orthographic FSM + SVG Scorecard + SHA-256 Receipt"]
```

---

## Installation

Install `pravopys` directly from GitHub (`Python 3.10+`, `dependencies = []`):

```bash
pip install "git+https://github.com/skupriienko/pravopys.git"
```

Clone locally to build the optional `std`-only Pure Safe Rust (`#![forbid(unsafe_code)]`) accelerator:

```bash
git clone https://github.com/skupriienko/pravopys.git
cd pravopys
cargo build --release --manifest-path rust/Cargo.toml
pip install -e ".[dev]"
```

---

## 30-Second Quickstart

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

## Browser & Zero-Egress Static Web SDK (`pravopys.web`)

`pravopys.web` compiles the SDM-2026 rule engine and dataset into a single zero-dependency ES6+ bundle (`window.Pravopys2026`). The live reference validator runs at [https://skupriienko.github.io/pravopys/](https://skupriienko.github.io/pravopys/) under `connect-src 'none'`, SHA-384 SRI, and zero local-filesystem coupling.

```python
from pravopys.web import build_standalone_js, compile_web_payload

payload = compile_web_payload(include_lexicon=True, include_sections=True)
standalone_js = build_standalone_js(include_lexicon=True)
```

```javascript
const diags = window.Pravopys2026.evaluate("Цей проект обєднав пів-Києва.", { profile: "strict-2026" });
const fixed = window.Pravopys2026.applyFixes("Цей проект обєднав пів-Києва.", {
  profile: "strict-2026",
  formatTypography: true,
});
const formatted = window.Pravopys2026.formatText(fixed.text);
```

The static JS runtime exports `evaluate`, `applyFixes`, `formatText`, `computeDiff`, `sha256Hex`, `auditFsm`, `searchSections`, `searchLexicon`, and `buildFeedbackCard` with 1:1 Python parity.

---

## Rule Families (16 Canonical Prefixes for SDM-2026 `§§ 1–168`)

### Phonetics, Orthograms & Word Formation (`§§ 1–44`)

|Prefix|Domain|Standard|
|:---|:---|:---|
|`VOW`|Vowels, stress, alternations|§§ 1–4, 8–11|
|`CON`|Consonants, letter `ґ`, stem changes|§§ 5–6, 12–22|
|`APO`|Apostrophe in native and borrowed words|§§ 7, 138, 151|
|`EUP`|Euphony (`у/в`, `і/й`, `з/із/зі`)|§§ 23–25|
|`SFT`|Soft sign (`ь`) usage|§§ 26–27, 139, 151|
|`SMP`|Consonant simplification and gemination|§§ 28–30, 128, 137|
|`PFX`|Prefixes, suffixes, feminatives|§§ 31–34|
|`CMP`|Compound words, prefixoids, `пів`|§§ 35–44|

### Grammar, Loanwords, Punctuation & Editorial Standards (`§§ 45–168`)

|Prefix|Domain|Standard|
|:---|:---|:---|
|`CAP`|Capitalization, abbreviations, hyphenation, stress|§§ 45–65|
|`INF`|Inflection, degrees, verb calques|§§ 66–120|
|`LOAN`|Loanwords (`проєкт`, `фоє`, `г/ґ`)|§§ 121–140|
|`PRP`|Proper names, patronymics, geography|§§ 141–154|
|`PNC`|Punctuation, headings, numeric ranges|§§ 155–168|
|`TYP`|Typography, homoglyphs, Bidi controls (`TYP007`)|Typographic Canon|
|`VAR`|Parallel variants (`preserve`/`academic-main`)|SDM-2026 Doublets|
|`ENC`|Encyclopedic canon (`U+0301`, NPOV, DSTU 8302)|Editorial Canon|

Read [`docs/RULES_REFERENCE.md`](docs/RULES_REFERENCE.md) for rule details and [`docs/CONFIGURATION_AND_SETTINGS.md`](docs/CONFIGURATION_AND_SETTINGS.md) for `pravopys.toml` configuration.

---

## MCP Server (12 Tools)

Configure the 12-tool Stdio MCP server in Antigravity, Claude Desktop, or Cursor:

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

The MCP server exposes `pravopys_check`, `pravopys_fix`, `pravopys_format`, `pravopys_chain`, `pravopys_rule`, `pravopys_rules_catalog`, `pravopys_lookup_index`, `pravopys_explain_section`, `pravopys_fsm`, `pravopys_config`, `pravopys_scorecard_svg`, and `pravopys_benchmark`.

---

## When NOT to Use

- **Full morphological or syntactic parsing:** `pravopys` runs deterministic span-safe orthography rules rather than statistical POS tagging or dependency parsing.
- **Pre-2019 historical orthography preservation:** Set `variant-policy = "preserve"` or ignore `LOAN` and `APO` rules when archiving historical texts verbatim.

## Competitive Comparison Matrix

|Capability|`pravopys`|Heavy Framework|Manual Scripts|
|:---|:---|:---|:---|
|Runtime dependencies|`0` (pure stdlib)|Heavy transitive tree|Ad-hoc|
|Determinism|Deterministic / reproducible|Config-heavy|Fragile|
|Browser static SDK|Zero-egress ES6+ bundle|Server/JVM required|None|
|Native acceleration|Optional Pure Safe Rust|Rarely|None|
|Documentation|Reader-first reference|Varies|Minimal|

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the dual-plane pipeline. See [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md) for benchmarks against VESUM, spaCy, Stanza, and LanguageTool.

## Maintainer

Serhii Kupriienko (@skupriienko): https://github.com/skupriienko · https://skupriienko.github.io/

## License

Apache-2.0 License. Read [Apache-2.0 terms](LICENSE) and [copyright attributions](NOTICE).
