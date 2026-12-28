# Architecture: `pravopys` (v1.0.3)

`pravopys` is a zero-dependency Python (`>=3.10`) + Pure Safe Rust (`#![forbid(unsafe_code)]`) linter, span-safe idempotent formatter, Language Server Protocol (LSP) server, and 12-tool Stdio MCP server for the **Ukrainian Orthography 2026 State Language Standard (§§ 1–168)**.

## System Pipeline (ASCII Architecture)

```text
+-----------------------------------------------------------------------+
|  Entrypoints: CLI (`pravopys`) | Python API | LSP | 12-Tool Stdio MCP |
+-----------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|  Plane 1: Span-Safe Masking & Finite-State Tokenizer (`fsm.py`)       |
|  - Protects fenced code blocks, inline `code`, LaTeX `$...$`, URLs    |
|  - Preserves exact byte/character offsets for deterministic edits     |
|  - Optional `.docx` XML text-run extraction (`python-docx>=1.1.0`)    |
+-----------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|  Plane 2: Orthography 2026 Rule Engine (§§ 1–168)                     |
|  - Loads rule lexicons from `src/pravopys/data/*.json`                |
|  - Pure Safe Rust scanner (`rust/`) with exact pure-Python parity     |
|  - Checks: apostrophes, `проєкт`/`пів`, feminatives, calques, dashes  |
+-----------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|  Plane 3: Idempotent Span-Safe Formatter (`formatter.py`)             |
|  - Applies non-overlapping replacements in reverse offset order       |
|  - Enforces fixed-point invariant: `format(format(x)) == format(x)`   |
|  - Emits diagnostics, unified diffs, LSP edits, or MCP JSON payloads  |
+-----------------------------------------------------------------------+
```

## Module Layout & Real Symbols

| Module Path | Responsibility | Key Symbols / Contracts |
| :--- | :--- | :--- |
| `src/pravopys/cli.py` | CLI entrypoint (`pravopys`) | `main()` — lint, format, diff, LSP, MCP, and check commands |
| `src/pravopys/fsm.py` | Span-safe masking FSM | Masks code fences, inline code, URLs, and LaTeX math spans |
| `src/pravopys/formatter.py` | Idempotent span-safe rewriter | Applies non-overlapping edits preserving offsets and formatting |
| `src/pravopys/data/*.json` | Codified rule tables | Orthography 2026 (§§ 1–168) exceptions, stems, and apostrophe rules |
| `rust/` | Pure Safe Rust scanner | `#![forbid(unsafe_code)]` high-throughput orthographic matcher |
| `src/pravopys/py.typed` | PEP 561 typing marker | Full `mypy --strict` coverage across Python 3.10–3.14 |

## Core Correctness Invariants

1. **Idempotence (`P(P(x)) == P(x)`):** Running `pravopys` formatting twice on any UTF-8 document produces byte-identical output on the second pass. Mutmut mutation testing directly targets `src/pravopys/formatter.py` and `src/pravopys/fsm.py`.
2. **Span Safety:** Fenced Markdown code blocks, inline backticks, URLs (`https://...`), email addresses, and LaTeX math delimiters are never modified by prose rules.
3. **Zero Runtime Dependencies:** Core linting, formatting, LSP, and MCP modes require `dependencies = []`; only optional `.docx` parsing pulls `python-docx>=1.1.0`.
4. **Strict Offset Preservation:** Every diagnostic carries exact line/column/byte spans compatible with LSP `TextEdit` and CI annotations.
5. **Pure Safe Rust Parity:** When the compiled Rust core is absent, the pure-Python engine produces identical diagnostics and rewrites.
6. **Zero Egress:** Documents are scanned strictly on local disk or stdin; no cloud grammar API is ever contacted.

## End-to-End Execution Flow

1. **Decode & Normalize:** Read UTF-8 file, stdin, `.docx` paragraph runs, or LSP `textDocument/didOpen` buffer.
2. **Mask Non-Prose Regions:** Run `fsm.py` to record protected byte spans (code, math, URLs, identifiers).
3. **Rule Matching:** Scan unprotected Ukrainian prose spans against `data/*.json` orthography rules (§§ 1–168), apostrophe variants (`'`, `’`, `ʼ`), and typography norms.
4. **Filter & Diagnostic Construction:** Produce structured violations with rule ID, statutory paragraph reference, span, severity, and suggested replacement.
5. **Optional Rewrite:** If formatting is requested, sort non-overlapping edits from end-to-start and apply via `formatter.py`.
6. **Emit Output:** Return CLI report, unified diff, exit code (`0` clean / non-zero on findings), LSP diagnostics, or bounded MCP JSON-RPC 2.0 response.

## Typing, Quality & Verification Gates

- **Type Checking:** `mypy --strict` targeting `python_version = "3.10"`, with only optional `docx` ignored when missing.
- **Linting & Style:** `ruff` (`line-length = 120`, rules `E, F, W, I, UP, B, SIM, S`).
- **Testing Matrix:** `pytest -W error` covering unit, property-based (`hypothesis>=6.100.0`), fuzzing (`fuzz_long` marker), and mutation testing (`mutmut` on `formatter.py` and `fsm.py`).
- **Python Compatibility:** Tested across Python 3.10, 3.11, 3.12, 3.13, and 3.14.

## Performance & Resource Profile

| Workload | Execution Mode | Scaling Behavior | Memory Footprint |
| :--- | :--- | :--- | :--- |
| Single Markdown/text file | Local FSM + rule scan | `O(n)` single pass | Proportional to file size |
| Large repo documentation tree | Pure Safe Rust core / Python | Linear in total bytes | Bounded per-file buffer |
| Interactive IDE editing (LSP) | Incremental buffer check | Sub-frame on typical docs | Stateless per document |
| AI agent proofreading (MCP) | Stdio JSON-RPC 2.0 | Zero network latency | Bounded response payload |

## AIAG-VDA FMEA (Failure Modes & Effects Analysis)

| # | Failure Mode | Effect | S | O | D | RPN | Mitigation |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | Code block or LaTeX span misclassified as prose | Corrupted source code or math | 9 | 2 | 2 | 36 | Dedicated `fsm.py` masking + Hypothesis property tests |
| 2 | Overlapping edit spans during auto-fix | Garbled UTF-8 output | 8 | 2 | 2 | 32 | Reverse-order non-overlapping edit resolver in `formatter.py` |
| 3 | Non-idempotent chained rule | Infinite diff churn in CI | 7 | 3 | 2 | 42 | Fixed-point test `format(format(x)) == format(x)` + `mutmut` |
| 4 | Mixed apostrophe codepoints (`'`, `’`, `ʼ`) | Missed spelling violations | 5 | 4 | 2 | 40 | Explicit Unicode apostrophe normalization rules |
| 5 | Missing optional `python-docx` extra | ImportError on `.docx` input | 4 | 3 | 2 | 24 | Graceful optional-dependency error message |
| 6 | Unpaired Markdown fence in malformed doc | Remaining text skipped | 5 | 3 | 3 | 45 | EOF-bounded fence recovery in `fsm.py` |
| 7 | Non-UTF-8 binary file passed to CLI | Decode crash | 4 | 3 | 2 | 24 | Strict UTF-8 check with clear non-zero exit |

## Security & Operational Boundaries

- **No Arbitrary Code Execution:** Pure data-driven rules (`data/*.json`) with no `eval` or dynamic plugin loading.
- **No Network Egress:** Safe for government, defense, legal, and pre-publication Ukrainian manuscripts.
- **Deterministic Builds:** PEP 517/621/639 packaging via `setuptools>=75.0.0`, Apache-2.0 licensed with `NOTICE`.
- **Non-Goals:** `pravopys` does not perform neural grammar rewriting, full syntactic dependency parsing, or semantic fact-checking.

## Rule Categories & Statutory Coverage (§§ 1–168)
- **Apostrophe Normalization:** Straight `'`, typographic `’`, and modifier letter `ʼ` handled consistently across labial/hard-sign rules.
- **Loanword Orthography:** Enforces codified 2026 norms (`проєкт`, `проєкція`, variant handling) without corrupting URLs or identifiers.
- **Compound & Prefix Rules:** Separate spelling of `пів` with genitive nouns vs. unified lexical compounds (`півострів`, `півколо`).
- **Feminatives:** Recognizes productive standard suffixes (`-к-`, `-иц(я)`, `-ин(я)`, `-ес-`).
- **Typography:** Non-breaking dashes, quotation marks, and spacing guards restricted to unprotected prose spans.

## LSP & MCP Integration Contract
- **LSP Diagnostics:** Maps exact UTF-8 byte/character spans to LSP `Range(start, end)` entries for real-time VS Code/Neovim feedback.
- **LSP Code Actions:** Exposes deterministic `TextEdit` quick-fixes produced by `formatter.py`.
- **12-Tool Stdio MCP:** Returns bounded JSON-RPC 2.0 responses suitable for AI coding agents without spawning a JVM server.
- **CI Exit Semantics:** Returns `0` on clean scans, non-zero on findings or decode errors, enabling drop-in pre-commit and GitHub Actions gating.
