# Usage & Examples

This guide summarizes runnable SDK and CLI workflows for `pravopys`.

## Runnable Examples

- [`examples/01_quickstart.py`](../examples/01_quickstart.py) — Lint and auto-fix Ukrainian orthography while preserving protected spans.
- [`examples/02_real_world_pipeline.py`](../examples/02_real_world_pipeline.py) — Run the 6-stage orthographic chain, SVG scorecard, and `Покажчик` lookup.
- [`examples/03_edge_cases_and_benchmark.py`](../examples/03_edge_cases_and_benchmark.py) — Verify Rust/Python parity on YAML frontmatter, fenced code, and citations.

## CLI Quick Reference

```bash
pravopys check docs/ --output-format concise
pravopys format article.md --check
pravopys index пів
pravopys section 36
```
