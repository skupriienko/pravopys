# Pravopys Technical Specification (`docs/spec.md`)

**Standard:** Ukrainian Orthography 2026 (NKSCDM `§§ 1–168`)  
**Package Version:** `1.1.1`

## 1. Overview

`pravopys` is a zero-dependency, Ruff-inspired linter, idempotent typographic formatter, Pure Safe Rust scanner, Stdio LSP server, and 12-tool Stdio MCP server for the 2026 Ukrainian Orthography standard.

## 2. Dataset & Rule Registry (`data.py`, `rules/catalog.py`)

- **Official 2026 Dataset:** Compiled 168 paragraphs (`§§ 1–168`, `sections.json`) and 8,545 `Покажчик` lexicon entries (`index_lexicon.json`) accessed via `load_sections()`, `get_section_map()`, `load_index_lexicon()`, `lookup_index()`.
- **Rule Prefixes (`PREFIX_DESCRIPTIONS`, `RULE_REGISTRY`):** 16 rule prefixes (`VOW`, `CON`, `APO`, `EUP`, `SFT`, `SMP`, `PFX`, `CMP`, `CAP`, `INF`, `LOAN`, `PRP`, `PNC`, `TYP`, `VAR`, `ENC`) with `FixSafety` (`safe`, `unsafe`, `display-only`) and inline `noqa` suppression.

## 3. Linter, Formatter & FSM (`linter.py`, `formatter.py`, `fsm.py`, `pipeline.py`)

- **Linter (`check_text`, `check_file`):** Returns `LintResult` containing `Diagnostic` and `TextEdit` records; `format_diagnostics()` renders 9 formats (`concise`, `full`, `json`, `json-lines`, `sarif`, `github`, `gitlab`, `junit`, `grouped`).
- **Span-Safe Formatter (`format_text`):** Idempotent typographic normalization (apostrophe `’` U+2019, guillemets `« »`, em/en-dashes) protecting Markdown code blocks/inline code, LaTeX, URLs, and `# pravopys: fmt: skip/off/on` regions.
- **7-Law FSM & Chain:** `audit_pravopys_fsm()`, `fuzz_pravopys_fsm()`, `run_pravopys_chain()`, `check_docx()` (optional `python-docx`), `render_scorecard_svg()`.

## 4. Configuration (`config.py`)

- **Discovery:** `pravopys.toml`, `.pravopys.toml`, `pyproject.toml`, `~/.config/pravopys/config.toml` via `load_config()`.
- **Presets (`preset_defaults`):** `general`, `academic`, `media`, `strict-2026`, `encyclopedic`, `encyclopedic-manuscript`, `encyclopedic-portal`.
- **Schema:** `export_json_schema()`.

## 5. Architecture & Tooling

- **Pure Safe Rust Scanner (`rust/`):** `#![forbid(unsafe_code)]` `O(N)` UTF-8 scanner (`pravopys-rs`) for protected spans, Cyrillic/Latin homoglyphs, non-Ukrainian Cyrillic characters (`ы`, `э`, `ё`, `ъ`), and typographic defects over a length-prefixed stdio pipe (`rust_bridge.py`: `is_rust_available`, `scan_text_fast`), with 1:1 pure-Python fallback.
- **Browser/Node Engine (`src/pravopys/web/`):** Canonical `window.Pravopys2026` (`v1.1.1`) JS engine (`engine.js`) and compact payload bundler (`bundle.py`: `compile_web_payload`, `build_standalone_js`) with zero external dependencies, 1:1 Python/JS parity, and live zero-egress reference deployment at `https://skupriienko.github.io/pravopys/` (`connect-src 'none'`, SHA-384 SRI, zero local-filesystem coupling).
- **CLI, LSP & MCP:** `pravopys` CLI (`check`, `format`, `rule`, `rules`, `index`, `explain`, `config`, `schema`, `server`, `mcp`), Stdio LSP (`lsp_server.py`), and 12-tool Stdio JSON-RPC 2.0 MCP server (`mcp_server.py`).
