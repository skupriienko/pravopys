"""30-second end-to-end quickstart for the `pravopys` Python SDK."""

from __future__ import annotations

from pravopys import (
    check_text,
    format_text,
    fuzz_pravopys_fsm,
    is_rust_available,
    lookup_index,
    preset_defaults,
    run_pravopys_chain,
)


def main() -> None:
    print("Pure Safe Rust backend available:", is_rust_available())

    sample = (
        "Цей проект обєднав пів-Києва, грунтовий ганок і 2010-2026 рр. "
        "У прикладі `project` [1] залишається незмінним."
    )
    lint_res = check_text(sample, config=preset_defaults("general"), fix=True)
    print("Diagnostics:", len(lint_res.diagnostics), "Applied fixes:", lint_res.applied_fixes)
    print("Fixed:", lint_res.fixed_text)

    formatted = format_text('Тест - "лапки" , 10 %  готово.')
    print("Formatted:", formatted)

    idx_hits = lookup_index("пів", limit=3)
    print("Index hits for 'пів':", [(h.get("term", h.get("plain")), h.get("section")) for h in idx_hits])

    chain = run_pravopys_chain("Борзна — місто. На сьогодні видатний проект.", profile="vue-manuscript")
    print("VUE chain score:", chain["score"], "Receipt:", chain["receipt_sha256"][:12])

    fsm = fuzz_pravopys_fsm(trials=128)
    print("FSM fuzz passed:", fsm["passed"], "Legal walks:", fsm["legal_walks_reached_terminal"])


if __name__ == "__main__":
    main()
