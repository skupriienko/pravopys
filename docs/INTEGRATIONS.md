# Integrations (CLI, CI/CD, Pre-Commit, LSP, MCP, DOCX)

## 1. Pre-Commit Hook

```yaml
repos:
  - repo: https://github.com/skupriienko/pravopys
    rev: v1.1.0
    hooks:
      - id: pravopys-check
      - id: pravopys-format
```

## 2. GitHub Actions

```yaml
- name: Ukrainian Orthography Check
  run: |
    pip install "git+https://github.com/skupriienko/pravopys.git"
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
