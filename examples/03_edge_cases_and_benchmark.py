"""Edge cases & backend parity: compare Rust and Python scanner outputs."""

from __future__ import annotations

from pravopys.rust_core import is_rust_available, scan_text_fast


def main() -> None:
    sample = "---\nauthor: Редактор\n---\nТекст з `inline` та https://example.org [1].\nНовий рядок."
    py_res = scan_text_fast(sample, force_python=True)
    active_res = scan_text_fast(sample, force_python=False)
    print("Rust available:", is_rust_available())
    print("Python lines  :", py_res["line_count"], "Active lines:", active_res["line_count"])
    if py_res["line_count"] != active_res["line_count"]:
        raise RuntimeError("Line count parity mismatch")
    if py_res["protected_spans"] != active_res["protected_spans"]:
        raise RuntimeError("Protected spans parity mismatch")


if __name__ == "__main__":
    main()
