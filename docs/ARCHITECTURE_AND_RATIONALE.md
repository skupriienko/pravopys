# Architecture & First-Principles Rationale

This document explains `pravopys`'s core engineering decisions across five ordered layers: CS fundamentals, failure modes, trade-offs, runtime mechanics, and SDK edge cases.

## 1. CS / Unicode / Protocol Fundamentals

Natural-language linters over Markdown, MediaWiki, and source documentation operate on mixed UTF-8 byte streams containing both natural prose and formal sub-languages (fenced code, URLs, LaTeX math, MediaWiki templates, `[1]` citations). Tokenizing prose directly without first computing a disjoint **protected-span interval set** (`[start_i, end_i)`) corrupts code identifiers and URLs. `pravopys` models linting as a two-phase deterministic pass:
1. **Linear `O(N)` UTF-8 DFA scan** (Pure Safe Rust `#![forbid(unsafe_code)]` kernel or 1:1 Python fallback) producing sorted, non-overlapping protected intervals, mixed-script homoglyph tokens, non-Ukrainian Cyrillic hits, and typographic spans.
2. **Span-isolated rule evaluation & non-overlapping edit application** (`s >= last_end`), followed by an idempotent formatter satisfying `format(format(x)) == format(x)`.

## 2. Threat Model & Failure Modes

- **Silent Code/Citation Corruption:** Replacing straight quotes, hyphens, or `"project"` inside `` `code` ``, `https://...`, or `[1]` breaks executable snippets and bibliographic anchors. Guarded by Law 02 (`LAW_02_SPAN_ISOLATION`).
- **Unicode NFD/NFC Drift:** Stripping combining acute/grave stress marks (`U+0301` / `U+0300`) via NFD decomposition without re-normalizing to NFC splits `й` (`U+0439`) into `и + U+0306` and `ї` (`U+0457`) into `і + U+0308`, breaking exact dictionary lookups. `strip_stress()` enforces NFC round-trip normalization.
- **Overlapping Rewrite Divergence:** Applying multiple regex substitutions sequentially can loop or shift byte offsets. `pravopys` sorts candidate `TextEdit` spans by `(start, end)`, drops overlapping edits deterministically, and verifies idempotency via Hypothesis property tests.
- **Machine Wire Corruption:** Running prose formatting on JSON-RPC, SQL, QUIPU, or QLOOM payloads corrupts wire framing. Guarded by Law 01 (`LAW_01_WIRE_BOUNDARY_GUARD`).

## 3. Engineering Trade-Offs & Major-Version Compatibility

- **Zero Runtime Dependencies (`dependencies = []`) & Zero `unsafe` Code:** Neural taggers add hundreds of megabytes of wheel weight and non-deterministic latency, while C-ABI / `ctypes` shared libraries introduce `unsafe` pointer/lifetime hazards and glibc ABI coupling. `pravopys` chooses zero-dependency Python 3.10+ paired with an optional `std`-only Pure Safe Rust (`#![forbid(unsafe_code)]`) `rlib` + `pravopys-rs` binary.
- **Safe vs Unsafe Fix Separation:** Orthographic typos (`проект` -> `проєкт`, `ганок` -> `ґанок`) are marked `FixSafety.SAFE`, whereas context-dependent euphony (`у/в`) and morphological calques (`INF104`, `INF116`) require explicit `--unsafe-fixes`.
- **Variant Policy Isolation:** The 2026 Standard allows parallel doublets (e.g., `аудиторія`/`авдиторія`, `кафедра`/`катедра`, `ефір`/`етер`; note § 2 codifies `інди́к` with initial `і`). Default `general` uses `variant-policy = "preserve"` to avoid stylistic churn, while `encyclopedic-manuscript` enforces `"academic-main"`.

## 4. Language Runtime & Stdlib Implementation

- **Pure Safe Rust Pipe (`#![forbid(unsafe_code)]`):** `rust/src/lib.rs` and `rust/src/main.rs` enforce `#![forbid(unsafe_code)]` at crate root using only `std::env`, `std::fs`, and `std::io`. `rust_bridge.py` communicates with `pravopys-rs --worker` via `subprocess.Popen` (`stdin`/`stdout`, list args, zero shell interpolation) using length-prefixed UTF-8 framing (`<byte_len>\n<payload>`), with clean `atexit` pipe termination and 1:1 Python fallback.
- **Direct Stdio Framing (Zero Shell Interpolation):** CLI and LSP/MCP stdio servers read/write explicit `Content-Length` framed or newline-delimited UTF-8 JSON-RPC 2.0 messages directly over `sys.stdin.buffer` / `sys.stdout.buffer` without shell sub-processes.
- **TOML Discovery:** Walks parent directories with `Path.resolve().parents` and opens config files with explicit UTF-8 encoding and bounded exception handling (`OSError`, `ValueError`).

## 5. SDK Use Cases & Edge Cases

- **Inline Suppressions:** `# pravopys: noqa: CODE` and `<!-- pravopys: noqa -->` suppress diagnostics per line, while `# pravopys: fmt: skip` and `<!-- pravopys: fmt: off/on -->` isolate unformatted blocks.
- **Stress-Marked Encyclopedic Headwords:** `U+0301` marks in encyclopedic headwords (`Борзна́ — місто`) are stripped during orthographic lookup so stressed words still match rules, while `ENC001` checks that the headword actually carries `U+0301`.
- **Range Formatting:** `--range 10:1-25:1` formats only the requested line/column slice while preserving surrounding bytes.
