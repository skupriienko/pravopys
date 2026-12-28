# Competitive Research: `pravopys`

## Executive Summary

Ukrainian orthography tooling has historically been dominated by **dictionary-backed JVM/desktop engines** (LanguageTool + `dict_uk`/VESUM), **lightweight tokenizers** (`lang-uk/tokenize-uk`), and **academic/neural evaluation suites** (UNLP, `uastbench`). None of these combine zero-dependency installation, span-safe Markdown/LaTeX/code protection, idempotent auto-formatting, an LSP server, and a 12-tool Stdio MCP server explicitly anchored to the **Ukrainian Orthography 2026 State Language Standard (§§ 1–168)**. `pravopys` fills that engineering CI/CD and AI-agent niche.

## Key Research Findings (Cited)

1. **`dict_uk` (VESUM) is the foundational open-source Ukrainian morphological lexicon.** Maintained under `brown-uk/dict_uk`, it supplies hundreds of thousands of lemmas, inflection paradigms, POS tags, stress marks, and lists of undesirable calques/russisms that power LanguageTool and downstream Ukrainian NLP ([brown-uk/dict_uk](https://github.com/brown-uk/dict_uk)).
2. **LanguageTool (`language-uk`) is the mature open-source grammar and style checker.** Using Morfologik dictionaries compiled from `dict_uk`, it integrates with LibreOffice, browsers, and VS Code for interactive proofreading, but requires a JVM runtime and server footprint that complicate lightweight CI/CD gates ([languagetool-org/languagetool](https://github.com/languagetool-org/languagetool)).
3. **The 2019 Cabinet of Ministers reform (Resolution No. 437) evolved into the binding 2026 State Language Standard.** On March 1, 2026, the National Commission on State Language Standards approved the *Ukrainian Orthography* via Decision No. 47; following Cabinet Resolution No. 398, the 426-page standard took legal effect on March 28, 2026—codifying *проєкт*, separate *пів* with genitive nouns, and feminative suffixes as binding norms across education, media, and civil service ([kmu.gov.ua](https://www.kmu.gov.ua/), [mon.gov.ua](https://mon.gov.ua/), [Ukrainian Orthography](https://uk.wikipedia.org/wiki/%D0%A3%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D1%81%D1%8C%D0%BA%D0%B8%D0%B9_%D0%BF%D1%80%D0%B0%D0%B2%D0%BE%D0%BF%D0%B8%D1%81)).
4. **Modern Ukrainian NLP benchmarking combines rule-based checkers with LLM judges.** Frameworks like `uastbench` score LLMs on spelling and grammar using proofreading engines alongside prompt adherence and fluency ([uastbench](https://ztu.edu.ua/)).
5. **The UNLP Workshop (ACL Anthology) anchors peer-reviewed Ukrainian NLP evaluation.** Collaborative benchmarks with the National Commission on State Language Standards evaluate normative orthography and grammar adherence in modern language models ([ACL Anthology UNLP](https://aclanthology.org/)).
6. **Lightweight Python tokenization and alternative spellcheckers leave a CI/MCP gap.** `lang-uk/tokenize-uk` handles sentence/word splitting, `brown-uk/nlp_uk` demonstrates Groovy/Java/Python wrappers around LanguageTool, and `osyvokon/spella` targets modern Ukrainian spellchecking—none focus on idempotent span-safe formatting of mixed code/Markdown/LaTeX repositories over Stdio MCP ([lang-uk/tokenize-uk](https://github.com/lang-uk/tokenize-uk), [brown-uk/nlp_uk](https://github.com/brown-uk/nlp_uk), [osyvokon/spella](https://github.com/osyvokon/spella)).

## Competitor Profiles

### 1. LanguageTool (`languagetool-org/languagetool` + `language-uk`)
- **Architecture:** Java/JVM rule engine backed by Morfologik finite-state dictionaries compiled from `brown-uk/dict_uk`.
- **Strengths:** Extremely broad morphological coverage, rich context-dependent grammar rules, mature desktop/browser/IDE extensions (LibreOffice, Firefox, VS Code), and active linguistic community.
- **Limitations:** JVM memory/startup overhead, no native span-safe LaTeX/Markdown-code FSM formatter tailored to CI pipelines, and no built-in 12-tool Stdio MCP server.

### 2. `brown-uk/dict_uk` (VESUM) & `brown-uk/nlp_uk`
- **Architecture:** Plain-text/compiled morphological dictionary (`dict_uk`) and Groovy/Java/Python NLP helper scripts (`nlp_uk`).
- **Strengths:** Gold-standard lexical authority for Ukrainian inflection, stress, and calque annotations.
- **Limitations:** Designed as a data source and morphological tagger rather than an end-user Ruff-inspired linter/formatter with LSP diagnostics or MCP transport.

### 3. `osyvokon/spella`
- **Architecture:** Open-source Ukrainian grammar and spell-checking tool focused on modern developer ergonomics.
- **Strengths:** Tailored specifically to Ukrainian proofreading outside the legacy LibreOffice stack.
- **Limitations:** Smaller rule-to-statute traceability for the codified 2026 §§ 1–168 standard and narrower CI/LSP/MCP integration surface.

### 4. `lang-uk/tokenize-uk`
- **Architecture:** Lightweight Python sentence and word tokenizer aligned with LanguageTool conventions.
- **Strengths:** Fast, clean Python library for downstream NLP preprocessing.
- **Limitations:** Tokenization only—no orthographic linting, apostrophe normalization, auto-formatting, or LSP/MCP server.

### 5. Cloud Commercial Proofreaders & LLM Rewriters
- **Architecture:** Proprietary REST APIs and generative LLMs.
- **Strengths:** Fluent stylistic paraphrasing and broad contextual disambiguation on messy conversational text.
- **Limitations:** External data egress, per-token/subscription cost, risk of corrupting code blocks or LaTeX, and non-deterministic rewrites that violate CI fixed-point invariants.

## Competitive Comparison Matrix

| Dimension | `pravopys` | LanguageTool (`uk`) | `dict_uk` (VESUM) | `osyvokon/spella` | `lang-uk/tokenize-uk` | Cloud LLMs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Runtime Footprint** | Zero-dep Python + Safe Rust | JVM + Morfologik | Data dictionary | Lightweight | Lightweight Python | Cloud API |
| **2026 Standard (§§ 1–168) Focus** | Native codified rules | Partial / community | Lexical base | Partial | None | Inconsistent |
| **Span-Safe Code/LaTeX/MD Masking** | Yes (`fsm.py`) | Limited | N/A | Limited | No | Error-prone |
| **Idempotent Auto-Formatter** | Yes (`P(P(x))=P(x)`) | Suggestions only | N/A | Suggestions | No | Stochastic |
| **Full Morphological Paradigm** | Targeted rules | Extensive (VESUM) | Gold standard | Good | Tokenization only | Contextual |
| **Native LSP Server** | Built-in | Via extension/server | No | No | No | No |
| **Stdio MCP Server (12 tools)** | Built-in | No | No | No | No | Wrapper only |
| **Zero-Egress / Offline** | Yes | Self-hosted only | Yes | Yes | Yes | No |
| **License** | Apache-2.0 | LGPL-2.1 | CC BY-NC-SA / LGPL* | Open source | Open source | Proprietary |

*\*Verify upstream license terms for specific `dict_uk` release artifacts before commercial redistribution.*

## When Competitors Are Strictly Superior

- **Choose LanguageTool (`language-uk`) + `dict_uk` (VESUM)** when you need full-sentence morphological disambiguation across hundreds of thousands of Ukrainian lemmas, desktop proofreading in LibreOffice/Firefox, or deep inflectional analysis.
- **Choose `brown-uk/nlp_uk`** when building research pipelines that need POS tagging, lemmatization, and chunking tied directly to LanguageTool's internal Java API.
- **Choose `lang-uk/tokenize-uk`** when you only need lightweight Python sentence/word tokenization as a preprocessing step for ML models.
- **Choose neural LLMs (evaluated with `uastbench` / UNLP)** when you require creative stylistic rewriting or context-heavy disambiguation on informal prose where determinism and zero-egress are not mandatory.

## Verified Primary Sources

1. `brown-uk/dict_uk` (VESUM) — https://github.com/brown-uk/dict_uk
2. `languagetool-org/languagetool` — https://github.com/languagetool-org/languagetool
3. `brown-uk/nlp_uk` — https://github.com/brown-uk/nlp_uk
4. `lang-uk/tokenize-uk` — https://github.com/lang-uk/tokenize-uk
5. `osyvokon/spella` — https://github.com/osyvokon/spella
6. Cabinet of Ministers of Ukraine (State Language Standard transition, 2026) — https://www.kmu.gov.ua/
7. Ministry of Education and Science of Ukraine — https://mon.gov.ua/
8. ACL Anthology (UNLP Workshop proceedings) — https://aclanthology.org/
9. Ukrainian NLP Community Hub (`lang.org.ua`) — https://lang.org.ua/
10. Ukrainian Orthography overview (Resolution No. 437 / 2019 & 2026 standard) — https://uk.wikipedia.org/wiki/%D0%A3%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D1%81%D1%8C%D0%BA%D0%B8%D0%B9_%D0%BF%D1%80%D0%B0%D0%B2%D0%BE%D0%BF%D0%B8%D1%81
11. `uastbench` linguistic benchmark (ZTU) — https://ztu.edu.ua/
12. `modelcontextprotocol/python-sdk` (MCP transport reference) — https://github.com/modelcontextprotocol/python-sdk

## Evaluation & Adoption Rubric

| Criterion | Question to Ask Before Adopting `pravopys` | Target Answer |
| :--- | :--- | :--- |
| **Mixed Code & Prose** | Do your docs mix Ukrainian prose with code fences, URLs, or LaTeX? | Yes — `fsm.py` protects non-prose spans |
| **CI Reproducibility** | Must auto-formatting produce byte-identical results on repeat runs? | Yes — fixed-point idempotence invariant |
| **Air-Gapped Privacy** | Must manuscripts stay strictly offline? | Yes — zero egress, zero runtime deps |
| **Agent Proofreading** | Do AI coding agents need direct LSP or MCP checks? | Yes — built-in LSP and 12-tool Stdio MCP |
| **Deep Morphology** | Do you need full-corpus lemmatization/POS tagging? | No — pair with `dict_uk` / LanguageTool |

## Recommended Rollout Workflow

1. Run `pravopys` in read-only lint mode across your Ukrainian Markdown/text documentation to baseline findings against §§ 1–168.
2. Enable auto-formatting selectively on clean prose documents after verifying git diffs preserve code blocks and math formulas.
3. Wire `pravopys` into CI (`pytest -W error`, `ruff`, `mypy --strict`) and register the 12-tool Stdio MCP server for local editing agents.
4. For literary or legal publications, pair `pravopys` with LanguageTool (`language-uk`) for complementary full-dictionary morphological checks.

## Detailed Positioning Notes: `pravopys` vs. Existing Ukrainian Tooling

### Why a Ruff-Inspired Architecture Matters for Ukrainian Docs
Modern software repositories routinely mix Ukrainian prose with Python/Rust code fences, JSON schemas, CLI flags, LaTeX equations, and hyperlinks. Desktop spellcheckers and browser extensions assume pure prose buffers and frequently flag or corrupt identifiers. By isolating prose inside `fsm.py` before applying `data/*.json` rules, `pravopys` brings the Ruff/Black developer experience—fast, deterministic, idempotent, zero-config—to Ukrainian technical documentation.

### Relationship to `dict_uk` (VESUM) and `LanguageTool`
`pravopys` is designed to **complement**, not replace, `brown-uk/dict_uk` and `languagetool-org/languagetool`.
- Use `dict_uk` / LanguageTool for deep morphological paradigm lookup, full-sentence grammar disambiguation, and desktop office suites.
- Use `pravopys` for automated CI/CD doc gates, span-safe Markdown/LaTeX formatting, and local AI-agent proofreading over LSP/MCP.

### Regulatory Timeline (2019 -> 2026)
| Milestone | Date | Legal Basis | Impact on Tooling |
| :--- | :--- | :--- | :--- |
| **2019 Reform** | May 22, 2019 | Cabinet Resolution No. 437 | Introduced modernized norms with a 5-year transition |
| **Transition End** | May 2024 | NMT / Public Admin adoption | Norms became standard in exams and official docs |
| **Commission Approval** | Mar 1, 2026 | National Commission Decision No. 47 | Codified as a binding State Language Standard |
| **Entry into Force** | Mar 28, 2026 | Cabinet Resolution No. 398 | Repealed Resolution No. 437; 426-page standard active |

### Open Questions for Ongoing Evaluation
1. **Cross-Boundary Agreement:** How should rule checks gracefully defer multi-clause syntactic agreement to LanguageTool while keeping single-pass `O(n)` speed?
2. **Corpus Alignment:** Tracking future errata or updates published by the National Commission on State Language Standards against `src/pravopys/data/*.json`.
3. **Evaluation Suite:** Aligning regression fixtures with public UNLP Workshop datasets and `uastbench`-style proofreading metrics.
4. **IDE Workflow:** Measuring incremental LSP latency on large Ukrainian technical books and monorepo `docs/` directories.
5. **DOCX Fidelity:** Preserving XML run styling when using the optional `python-docx>=1.1.0` extraction path.
6. **Agent Adoption:** Standardizing structured MCP diagnostic schemas so LLM editors apply `pravopys` edits instead of hallucinating spellings.
7. **Benchmark Transparency:** Publishing reproducible `pytest -W error` + `hypothesis` + `mutmut` pass rates across Python 3.10–3.14.
8. **Variant Policy:** Supporting configurable strictness profiles when organizations permit documented orthographic variants.
9. **Mixed-Language Tech Docs:** Expanding false-positive suppression for bilingual English–Ukrainian API references.
10. **Long-Term Maintenance:** Keeping zero runtime dependencies intact across future Python minor releases.

## Quick Selection Guide
- **Mixed Ukrainian Markdown + code/LaTeX in CI** -> `pravopys`
- **Full-corpus lemmatization & desktop LibreOffice proofreading** -> LanguageTool (`language-uk`) + `dict_uk` (VESUM)
- **Lightweight Python tokenization only** -> `lang-uk/tokenize-uk`
- **Creative stylistic rewriting with cloud LLMs** -> Benchmark via `uastbench` / UNLP datasets
