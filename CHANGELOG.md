# Changelog

All notable changes to `pravopys` are documented in this file.

## [1.0.3] - 2026-12-12

### Changed
- Standardized CI matrix, packaging floors, 5-tier smoke tests, and release hygiene.

## [1.0.2] - 2026-12-08

### Added
- Concise technical specification in `docs/spec.md` covering the SDM-2026 dataset (§§ 1–168, 8,942 `Покажчик` entries), span-safe formatter, Pure Safe Rust scanner, LSP, and 12-tool MCP server.
- Pain-first `pyproject.toml` description and refreshed `README.md` with version badge, `## Technical Architecture & Specialist Reference`, `## When NOT to Use`, and `## Maintainer`.

## [1.0.0] — 2026-12-01

### Added
- **Compiled Official 2026 Standard Dataset:** Extracted all **168 paragraphs (`§§ 1–168`)** and **8,942 `Покажчик` entries** from the official NKSCDM 2026 Ukrainian Orthography edition (`sections.json`, `index_lexicon.json`).
- **Ruff-Style Linter & Diagnostics (`check_text`):** 16 rule prefixes (`VOW`, `CON`, `EUP`, `APO`, `SFT`, `ALT`, `FOR`, `PRE`, `SUF`, `CMP`, `CAP`, `INF`, `LOAN`, `PRP`, `PNC`, `TYP`, `VAR`, `VUE`), `safe`/`unsafe`/`display-only` fix classifications, `noqa` inline directives, and 9 output formats (`concise`, `full`, `json`, `json-lines`, `sarif`, `github`, `gitlab`, `junit`, `grouped`).
- **Idempotent Span-Safe Formatter (`format_text`):** Typographic apostrophe (`’` U+2019), guillemets (`« »`), em/en-dash normalization, `--range`, `--check`, and `# pravopys: fmt: skip/off/on` directives.
- **Optional Zero-Crate Pure Safe Rust (`#![forbid(unsafe_code)]`) Accelerator (`pravopys-rs`):** `O(N)` UTF-8 scanner for protected spans, Cyrillic/Latin mixed-script homoglyphs, non-Ukrainian Cyrillic letters (`ы`, `э`, `ё`, `ъ`), and typographic defects over a length-prefixed stdio pipe, with 1:1 pure-Python fallback.
- **Configuration & Presets:** Hierarchical discovery (`pravopys.toml`, `.pravopys.toml`, `pyproject.toml`, `~/.config/pravopys/config.toml`), `extend`, `per-file-ignores`, `variant-policy`, JSON Schema export, and 5 presets (`general`, `academic`, `strict-2026`, `vue-manuscript`, `vue-portal`).
- **Ecosystem Surfaces:** CLI (`pravopys`), Stdio LSP (`pravopys server`), 12-tool Stdio JSON-RPC 2.0 MCP server (`pravopys mcp`), 7-Law Orthographic FSM + fuzzer, `.docx` adapter, and SVG scorecard generator.
