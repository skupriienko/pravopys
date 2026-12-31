# Security Policy

**Package Version:** `1.1.1`

## Reporting a Vulnerability

Do not open public issues for security vulnerabilities or paste unpublished manuscripts into issue templates.
Report vulnerabilities privately via GitHub Security Advisories for `skupriienko/pravopys`.

## Runtime & Supply-Chain Guarantees

- **Zero Runtime Dependencies:** Python package declares `dependencies = []` (pure stdlib), and the optional Rust accelerator (`rust/Cargo.toml`) builds `std`-only with zero third-party crates under `Apache-2.0`.
- **Pure Safe Rust Boundary:** `rust/src/` enforces `#![forbid(unsafe_code)]` with zero `unsafe` blocks and communicates over explicit `argv` (`shell=False`), length-prefixed stdio framing.
- **Bounded Subprocess Timeouts:** Lifecycle and scanner subprocesses enforce `stdin=subprocess.DEVNULL` and explicit execution timeouts (`timeout=300` in `scripts/manage_pkg.py`) alongside strict input validation.

## Browser & Zero-Egress Static Web Guarantees (`pravopys.web`)

- **Strict Zero-Egress Isolation:** The live reference validator at `https://skupriienko.github.io/pravopys/` runs entirely client-side under Content Security Policy `connect-src 'none'` and `SHA-384` Subresource Integrity (SRI) digests on static JS/CSS assets — zero telemetry, analytics, or remote text transmission.
- **Zero-XSS & Zero-CSSOM Sinks:** `src/pravopys/web/engine.js` (`window.Pravopys2026`) is pure functional ES6+ with zero unsafe DOM, CSSOM, or dynamic code execution sinks (no `.innerHTML`, `.outerHTML`, `.insertAdjacentHTML`, `.style`, `eval()`, or `Function()`).
- **Zero Local-Filesystem Coupling:** Neither `engine.js` nor the static reference validator uses `<input type="file">`, `FileReader`, `URL.createObjectURL`, `showOpenFilePicker`, or `showSaveFilePicker`; checked text stays strictly in memory and user-initiated clipboard actions.

## Text-Level Trojan-Source & Bidi Defense (`TYP007`)

- Rule `TYP007` (`invisible-bidi-control`) detects and safely removes invisible bidirectional override/isolate controls (`U+202A–U+202E`, `U+2066–U+2069`), zero-width characters (`U+200B–U+200D`, `U+FEFF`), and soft hyphens (`U+00AD`) across Python, Rust, and browser engines while preserving valid emoji ZWJ sequences.
