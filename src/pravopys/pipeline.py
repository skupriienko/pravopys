"""6-stage deterministic orthographic pipeline with SHA-256 receipt."""

from __future__ import annotations

import hashlib
from typing import Any

from .config import PravopysConfig, preset_defaults
from .formatter import format_text
from .fsm import audit_pravopys_fsm, is_machine_wire_payload
from .linter import check_text
from .rust_bridge import scan_text_fast


def run_pravopys_chain(
    text: str,
    *,
    config: PravopysConfig | None = None,
    profile: str = "general",
    apply_safe_fixes: bool = True,
    apply_unsafe_fixes: bool = False,
    apply_format: bool = True,
    filename: str = "<stdin>",
) -> dict[str, Any]:
    """Execute 6-stage deterministic pipeline: wire_gate -> scan -> fix -> format -> lint -> fsm+receipt."""
    cfg = config or preset_defaults(profile)
    if is_machine_wire_payload(text):
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        fsm = audit_pravopys_fsm(
            raw_text=text,
            final_text=text,
            protected_spans_preserved=True,
            idempotent=True,
            has_receipt=True,
            bypassed=True,
        )
        return {
            "bypassed": True,
            "passed": True,
            "score": 100.0,
            "backend": "bypass",
            "profile": cfg.profile,
            "polished_text": text,
            "applied_fixes": 0,
            "diagnostics_count": 0,
            "diagnostics": [],
            "fsm": fsm,
            "receipt_sha256": digest,
        }

    scan_before = scan_text_fast(text)
    protected_before = [text[int(s) : int(e)] for s, e, _ in scan_before.get("protected_spans", [])]

    lint_res = check_text(
        text,
        config=cfg,
        filename=filename,
        fix=apply_safe_fixes,
        unsafe_fixes=apply_unsafe_fixes,
    )
    working = lint_res.fixed_text if lint_res.fixed_text is not None else text

    if apply_format:
        working = format_text(working, cfg)
        idempotent = format_text(working, cfg) == working
    else:
        idempotent = True

    final_res = check_text(working, config=cfg, filename=filename, fix=False)
    scan_after = scan_text_fast(working)
    protected_after = [working[int(s) : int(e)] for s, e, _ in scan_after.get("protected_spans", [])]
    spans_ok = protected_before == protected_after

    digest = hashlib.sha256(working.encode("utf-8")).hexdigest()
    fsm = audit_pravopys_fsm(
        raw_text=text,
        final_text=working,
        protected_spans_preserved=spans_ok,
        idempotent=idempotent,
        has_receipt=True,
        bypassed=False,
    )
    penalty = min(100.0, len(final_res.diagnostics) * 5.0)
    score = round(max(0.0, 100.0 - penalty), 1)
    return {
        "bypassed": False,
        "passed": len(final_res.diagnostics) == 0 and fsm["passed"],
        "score": score,
        "backend": final_res.backend,
        "profile": cfg.profile,
        "polished_text": working,
        "applied_fixes": lint_res.applied_fixes,
        "diagnostics_count": len(final_res.diagnostics),
        "diagnostics": [d.to_dict() for d in final_res.diagnostics],
        "word_count": scan_after.get("word_count", 0),
        "fsm": fsm,
        "receipt_sha256": digest,
    }
