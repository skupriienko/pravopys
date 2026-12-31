# Rules Reference (`§§ 1–168` & Encyclopedic Canon)

**Package Version:** `1.1.1`

Every paragraph (`§ 1` through `§ 168`) of the official 2026 State Language Standard (*Український правопис*) maps to one of **16 canonical Ruff-style rule prefixes** (`PREFIX###`) defined in `PREFIX_DESCRIPTIONS` (`src/pravopys/rules/catalog.py`).

## Summary by Canonical Prefix (16 Prefixes)

| Prefix | Domain | Standard Sections | Default Profile(s) |
| :--- | :--- | :--- | :--- |
| `VOW` | Vowels, stress, vowel alternations | §§ 1–4, 8–11 | All |
| `CON` | Consonants, letter `ґ`, alternations & stem changes (`CON006`) | §§ 5–6, 12–22 | All |
| `APO` | Apostrophe in native, borrowed, and proper words (`APO007`) | §§ 7, 138, 151 | All |
| `EUP` | Euphony: `у/в`, `і/й`, `з/із/зі/зо` (`EUP023`–`EUP025`) | §§ 23–25 | All (`unsafe` autofix) |
| `SFT` | Soft sign (`ь`) usage and omission (`SFT026`) | §§ 26–27, 139, 151 | All |
| `SMP` | Consonant simplification and gemination (`SMP028`–`SMP029`) | §§ 28–30, 128, 137 | All |
| `PFX` | Prefixes (`з-/с-`, `роз-/без-`, `пре-/при-`), suffixes, feminatives (`PFX031`–`PFX032`) | §§ 31–34 | All |
| `CMP` | Compound words: solid, hyphenated, separate (`пів`, prefixoids; `CMP035`–`CMP036`) | §§ 35–44 | All |
| `CAP` | Capitalization, DSTU 3582 abbreviations, hyphenation, stress (`CAP062`) | §§ 45–65 | All |
| `INF` | Inflectional endings, superlative & imperative calques (`INF104`, `INF116`) | §§ 66–120 | All (`INF116` `unsafe` autofix) |
| `LOAN` | Loanwords (`проєкт`, `фоє`, `г/ґ`, `т/ф`; `LOAN126`) | §§ 121–140 | All |
| `PRP` | Proper names, patronymics, surnames, geography (`PRP143`) | §§ 141–154 | All |
| `PNC` | Punctuation, heading trailing dot, em/en-dashes (`PNC155`, `PNC161`) | §§ 155–168 | All |
| `TYP` | Typography (`’` U+2019, `« »`, spaces), homoglyphs, Bidi/Trojan-Source controls (`TYP001`–`TYP007`) | Typographic Canon / Security | All |
| `VAR` | Parallel normative variant policy (`preserve` / `academic-main` / `consistent-per-doc`; `VAR001`) | §§ 95, 123, 131 (SDM-2026 Doublets) | All (`unsafe` autofix) |
| `ENC` | Encyclopedic Editorial Canon (`U+0301` stress, NPOV, pleonasm, DSTU 8302:2015; `ENC001`–`ENC006`) | Encyclopedic Canon | `encyclopedic`, `encyclopedic-manuscript`, `encyclopedic-portal` |

## Inspecting Rules Programmatically

```bash
pravopys rules --json
pravopys default-rules
pravopys preview
pravopys rule CON006
pravopys rule TYP007
pravopys section 23
pravopys index проєкт
```
