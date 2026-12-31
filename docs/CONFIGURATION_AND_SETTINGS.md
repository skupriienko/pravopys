# Configuration & Settings (`pravopys.toml` / `pyproject.toml`)

`pravopys` follows Ruff's hierarchical configuration discovery.

## Discovery Order

1. Explicit `--config path/to/pravopys.toml` (unless `--isolated` is passed).
2. Nearest `pravopys.toml`, `.pravopys.toml`, or `pyproject.toml` containing `[tool.pravopys]` walking up from the target directory.
3. User fallback `~/.config/pravopys/config.toml`.
4. Built-in `general` preset defaults.

## Full TOML Example (`pravopys.toml`)

```toml
profile = "general"          # general | academic | media | strict-2026 | encyclopedic | encyclopedic-manuscript | encyclopedic-portal
extend = "../base.pravopys.toml"
line-length = 100
preview = false
variant-policy = "preserve"  # preserve | academic-main | variant-b | consistent-per-doc
output-format = "concise"    # concise | full | json | json-lines | sarif | github | gitlab | junit | grouped
fix = false
unsafe-fixes = false
allowed-words = ["Скриптологія"]
protected-terms = ["Unicode", "GitHub"]
exclude = ["node_modules", ".git", "dist", "build"]

[lint]
select = []                  # empty = profile defaults
extend-select = ["EUP023"]
ignore = ["TYP004"]
fixable = ["ALL"]
unfixable = ["INF104"]

[lint.per-file-ignores]
"docs/drafts/*.md" = ["ENC001", "TYP004"]

[format]
quote-style = "guillemets"       # guillemets | preserve
apostrophe-style = "typographic" # typographic | preserve
dash-style = "em-en"             # em-en | preserve
line-ending = "lf"               # auto | lf | crlf
skip-magic-trailing-comma = false
```

## Export JSON Schema

```bash
pravopys config --schema > pravopys.schema.json
```
