"""Quickstart: lint and auto-fix Ukrainian prose while preserving code spans."""

from __future__ import annotations

from pravopys import check_text, format_text


def main() -> None:
    raw = 'Цей проект обєднав пів-Києва та `code` [1] у 2010-2026 рр. з "лапками".'
    res = check_text(raw, fix=True)
    formatted = format_text(res.fixed_text or raw)
    print("Original :", raw)
    print("Formatted:", formatted)
    print("Remaining:", len(res.diagnostics))


if __name__ == "__main__":
    main()
