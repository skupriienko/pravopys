# `pravopys` Tutorial

Learn how to lint, auto-fix, format, and configure Ukrainian Orthography 2026 checks in 5 minutes.

## 1. Install

```bash
pip install "git+https://github.com/skupriienko/pravopys.git"
```

## 2. Check a Document

Run `pravopys check` on any Markdown, plain-text, MediaWiki, or `.docx` file:

```bash
pravopys check docs/article.md
```

Emit GitHub-friendly concise output or SARIF for CI:

```bash
pravopys check docs/ --output-format concise
pravopys check docs/ --output-format sarif > pravopys.sarif
```

## 3. Auto-Fix Safely & Preview Diffs

`pravopys` separates **safe fixes** (orthographic typos like `проект` -> `проєкт`, `ганок` -> `ґанок`, `пів-Києва` -> `пів Києва`) from **unsafe fixes** (context-sensitive euphony `у/в` or morphological calques):

```bash
# Preview safe fixes as a unified diff
pravopys check docs/article.md --fix --diff

# Apply safe fixes in place
pravopys check docs/article.md --fix

# Opt in to unsafe fixes explicitly
pravopys check docs/article.md --fix --unsafe-fixes
```

## 4. Idempotent Typographic Formatting

```bash
# Check formatting in CI (exits 1 if changes needed)
pravopys format docs/ --check

# Format a file in place (guarantees format(format(x)) == format(x))
pravopys format docs/article.md
```

## 5. Look Up Official Standard Rules (`§§ 1–168`) & `Покажчик`

```bash
pravopys rule APO007
pravopys section 36
pravopys index об'єкт
pravopys default-rules
pravopys preview
```

## 6. Suppress Specific Lines or Blocks

- Inline suppression: `Текст із проектом. # pravopys: noqa: LOAN126` or `<!-- pravopys: noqa: LOAN126 -->`
- Formatter skip: `# pravopys: fmt: skip` or wrap blocks with `<!-- pravopys: fmt: off --> ... <!-- pravopys: fmt: on -->`.
