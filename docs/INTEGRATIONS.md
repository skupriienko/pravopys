# Integrations (CLI, CI/CD, Pre-Commit, LSP, MCP, DOCX, Web)

**Package Version:** `1.1.1`

## 1. Pre-Commit Hook

```yaml
repos:
  - repo: https://github.com/skupriienko/pravopys
    rev: v1.1.1
    hooks:
      - id: pravopys-check
      - id: pravopys-format
```

## 2. GitHub Actions

```yaml
- name: Ukrainian Orthography Check
  run: |
    pip install "git+https://github.com/skupriienko/pravopys.git@v1.1.1"
    pravopys check docs/ --output-format github
    pravopys format docs/ --check
```

## 3. Stdio Language Server Protocol (LSP)

Launch `pravopys server` for VS Code, Neovim (`nvim-lspconfig`), or Helix:

- Supports `initialize`, `textDocument/didOpen`, `textDocument/didChange`, `textDocument/formatting`, `textDocument/codeAction` (`source.fixAll.pravopys`), and `textDocument/publishDiagnostics`.

## 4. MCP Server Setup (12 Stdio Tools)

Configure in Antigravity, Claude Desktop, or Cursor:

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

Available tools:
1. `pravopys_check`
2. `pravopys_fix`
3. `pravopys_format`
4. `pravopys_chain`
5. `pravopys_rule`
6. `pravopys_rules_catalog`
7. `pravopys_lookup_index`
8. `pravopys_explain_section`
9. `pravopys_fsm`
10. `pravopys_config`
11. `pravopys_scorecard_svg`
12. `pravopys_benchmark`

## 5. DOCX Editorial Adapter

Check Word manuscripts (`.docx`) paragraph-by-paragraph without breaking XML styles:

```python
from pathlib import Path
from pravopys import check_docx

report = check_docx(Path("manuscript.docx"), profile="encyclopedic-manuscript")
```

## 6. Browser & Zero-Egress Static Web Bundle (`pravopys.web`)

Build a single self-contained, zero-dependency ES6+ bundle (`window.Pravopys2026`, `v1.1.1`) embedding the full SDM-2026 engine, `§§ 1–168` rules, and `Покажчик` lexicon for static web apps or Node.js (`node --test`):

```python
from pathlib import Path
from pravopys.web import build_standalone_js, compile_web_payload

# Inspect the compact JSON payload directly
payload = compile_web_payload(include_lexicon=True, include_sections=True)

# Emit a standalone static JS file (optionally appending custom UI code)
bundle_js = build_standalone_js(ui_js_code="", include_lexicon=True)
Path("dist/pravopys.js").write_text(bundle_js, encoding="utf-8")
```

Use `window.Pravopys2026` in the browser (or `const P = require("./dist/pravopys.js")` in Node.js):

```javascript
const diags = window.Pravopys2026.evaluate("Цей проект обєднав пів-Києва.", {
  profile: "strict-2026",
});
const fixed = window.Pravopys2026.applyFixes("Цей проект обєднав пів-Києва.", {
  profile: "strict-2026",
  formatTypography: true,
});
const diffOps = window.Pravopys2026.computeDiff("Цей проект", fixed.text);
const receipt = window.Pravopys2026.auditFsm("Цей проект", fixed.text);
```

### Static Zero-Egress Hardening (Reference Deployment)

The canonical zero-egress validator runs at [https://skupriienko.github.io/pravopys/](https://skupriienko.github.io/pravopys/) and follows these hardening controls:

- **Zero-Egress CSP:** Serve with `connect-src 'none'` so user text never leaves the browser tab.
- **SHA-384 SRI Integrity:** Pin `<script src="..." integrity="sha384-..." crossorigin="anonymous">` and stylesheet SRI digests on every bundle rebuild.
- **Zero Local-Filesystem & XSS Sinks:** Keep `engine.js` free of `.innerHTML`, `.outerHTML`, `.insertAdjacentHTML`, `.style`, `eval()`, `Function()`, `FileReader`, `URL.createObjectURL`, and `<input type="file">`.
