# Specification & Limitations

## 1. Normative Basis

`pravopys` implements deterministic rules compiled from:
1. **State Language Standard:** *Український правопис* (`sdm-ukrayinskii-pravopis-vidannia.pdf`, 426 pages, NKSCDM Decision No. 47 of 2026-03-01 / VRU Resolution No. 4764-IX of 2026-01-15 / CMU Resolution No. 398 of 2026-03-27 repealing Resolution No. 437, effective 2026-03-28), covering all **168 paragraphs (`§§ 1–168`)** and **8,545 `Покажчик` entries**.
2. **Typography & Editorial Standards:** DSTU 3582:2013 (abbreviations), DSTU 8302:2015 (bibliographic citations), and encyclopedic manuscript & portal style canon (`ENC001..ENC006`).

## 2. Formal Invariants (7-Law FSM)

1. `LAW_01_WIRE_BOUNDARY_GUARD` — Machine wire formats (`QLOOM/`, `QUIPU/`, `{"jsonrpc":`, SQL DDL/DML) are bypassed untouched.
2. `LAW_02_SPAN_ISOLATION` — Fenced/inline code, URLs, LaTeX math, MediaWiki links/templates/refs, and `[1]` citations remain byte-invariant.
3. `LAW_03_LEXICAL_SCAN` — Linear `O(N)` UTF-8 scanning without catastrophic backtracking.
4. `LAW_04_CONVERGENT_FIX` — Disjoint `(start, end)` edit application converges without rewrite cycles.
5. `LAW_05_IDEMPOTENT_FORMAT` — `format_text(format_text(x)) == format_text(x)`.
6. `LAW_06_PRESERVATION_INVARIANT` — Non-empty prose never collapses to empty output.
7. `LAW_07_ATTESTED_RECEIPT` — Every `run_pravopys_chain` call mints a deterministic SHA-256 receipt.

## 3. Explicit Scope & Limitations

`pravopys` is intentionally deterministic and zero-dependency; therefore:
- **Context-Dependent Homographs:** Stress/meaning pairs such as *за́мок* (castle) vs *замо́к* (lock) or *а́тлас* vs *атла́с* are not auto-rewritten without explicit context.
- **Full Morphological Disambiguation:** Syntactic agreement across arbitrary multi-clause sentences (e.g., long-distance case agreement) is outside deterministic regex/lexicon scope; context-sensitive rules (`EUP023`, `INF104`, `INF116`, `VAR001`) are marked `FixSafety.UNSAFE` so users opt in explicitly via `--unsafe-fixes`.
- **Image-Only Scanned PDFs:** `pravopys` operates on UTF-8 text and `.docx` XML paragraphs; scanned image-only PDFs require OCR before linting.
