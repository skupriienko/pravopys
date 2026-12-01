# Integrations (CLI, CI/CD, Pre-Commit, LSP, MCP, DOCX)

## 1. Pre-Commit Hook

```yaml
repos:
  - repo: https://github.com/skupriienko/pravopys
    rev: v1.0.0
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
2. `pravopys_format`
3. `pravopys_chain`
4. `pravopys_rule`
5. `pravopys_rules_list`
6. `pravopys_index_lookup`
7. `pravopys_section_lookup`
8. `pravopys_fsm_audit`
9. `pravopys_fsm_fuzz`
10. `pravopys_config`
11. `pravopys_scorecard_svg`
12. `pravopys_benchmark`

## 5. DOCX Editorial Adapter

Check Word manuscripts (`.docx`) paragraph-by-paragraph without breaking XML styles:

```python
from pravopys import check_docx_file
report = check_docx_file("manuscript.docx", profile="vue-manuscript")
```
