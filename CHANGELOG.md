# Changelog

All notable changes to `pravopys` are documented in this file.

## [1.1.0] - 2026-12-31

### Added
- **Canonical Browser/Node Engine (`pravopys.web`):** Added `engine.js` (`window.Pravopys2026`), `compile_web_payload()`, and `build_standalone_js()` providing 1:1 Python/JS parity, `O(N)` UTF-16 protected-span scanning (including piped MediaWiki `[[Target|Display]]` links and astral emoji safety), cursor-aware `applyFixes()`, idempotent `formatText()`, Myers `computeDiff()`, pure-JS `sha256Hex()`, 7-Law `auditFsm()`, `searchSections()` (`4.1` + `§§ 1–168`), `searchLexicon()`, and privacy-preserving `buildFeedbackCard()`.
- **New & Expanded Rules:** Added `STEM_REPLACEMENTS` (`LOAN126` inflected/prefixed `проєкт*`, `проєкці*`, `проєктува*`, `траєкторі*`, `фоє`, `лояльн*`, `феєрверк*`, `конвеєр*`), `EUP024` (`і/й`), `EUP025` (`з/із/зі`), `TYP006` (space before punctuation with DSTU 8302:2015 guard), `TYP007` (Bidi controls, zero-width chars, soft hyphens), confusable apostrophes (`` ` ´ ‘ ʼ `` -> `’`), and unambiguous homograph collocations (`за гратами` -> `за ґратами`).
- **GitHub Issue Templates:** Added `.github/ISSUE_TEMPLATE/{false_positive,missing_rule,ux_feedback,config}.yml` with privacy warnings against pasting unpublished manuscripts.

### Fixed
- **Homograph & Dictionary Safety:** Removed 9 context-dependent homographs (`біля`, `пені`, `тона`, `мула`, `бона`, `мана`, `грати`, `гніт`, `гуля`) from unconditional single-word replacements and deleted all dead identity entries (`k == v`).
- **Orthography Precision (`CMP035`, `CMP036`, `TYP001`, `TYP004`, `INF116`):** Solid `контрадмірал`, proper-noun/ALL-CAPS hyphen retention (`екс-Югославія`, `екс-НДР`, `анти-АВН`), apostrophe insertion on consonant prefixoids before `я/ю/є/ї` (`пан’європейський`, `супер’яхта`), stress-safe `пі́в-Ки́єва` slicing, expanded fused `пів-` stems (`півострова`, `півріччя`, etc.), deduplicated `APO007`/`CMP036`, Latin-Cyrillic hyphenated compound safety (`IT-сектор`, `VIP-клієнт`), inch-mark guard on `TYP004` (`15"`), synthetic `INF116` imperatives preserving capitalization (`Давайте перевіримо` -> `Перевірмо`), and `DISPLAY_ONLY` safety on `відноситися до`.
- **Canonicalized Encyclopedic Prefix & Version Unification:** Standardized encyclopedic rules/profiles to `ENC` (`ENC001..ENC006`, `encyclopedic`, `encyclopedic-manuscript`, `encyclopedic-portal`) and unified all version strings dynamically to `1.1.0`.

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
- **Ruff-Style Linter & Diagnostics (`check_text`):** 16 rule prefixes (`VOW`, `CON`, `EUP`, `APO`, `SFT`, `SMP`, `PFX`, `CMP`, `CAP`, `INF`, `LOAN`, `PRP`, `PNC`, `TYP`, `VAR`, `ENC`), `safe`/`unsafe`/`display-only` fix classifications, `noqa` inline directives, and 9 output formats (`concise`, `full`, `json`, `json-lines`, `sarif`, `github`, `gitlab`, `junit`, `grouped`).
- **Idempotent Span-Safe Formatter (`format_text`):** Typographic apostrophe (`’` U+2019), guillemets (`« »`), em/en-dash normalization, `--range`, `--check`, and `# pravopys: fmt: skip/off/on` directives.
- **Optional Zero-Crate Pure Safe Rust (`#![forbid(unsafe_code)]`) Accelerator (`pravopys-rs`):** `O(N)` UTF-8 scanner for protected spans, Cyrillic/Latin mixed-script homoglyphs, non-Ukrainian Cyrillic letters (`ы`, `э`, `ё`, `ъ`), and typographic defects over a length-prefixed stdio pipe, with 1:1 pure-Python fallback.
- **Configuration & Presets:** Hierarchical discovery (`pravopys.toml`, `.pravopys.toml`, `pyproject.toml`, `~/.config/pravopys/config.toml`), `extend`, `per-file-ignores`, `variant-policy`, JSON Schema export, and built-in presets (`general`, `academic`, `media`, `strict-2026`, `encyclopedic`, `encyclopedic-manuscript`, `encyclopedic-portal`).
- **Ecosystem Surfaces:** CLI (`pravopys`), Stdio LSP (`pravopys server`), 12-tool Stdio JSON-RPC 2.0 MCP server (`pravopys mcp`), 7-Law Orthographic FSM + fuzzer, `.docx` adapter, and SVG scorecard generator.
