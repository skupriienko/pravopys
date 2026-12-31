"""Optional non-destructive python-docx adapter preserving styles, tables, and [1] anchors."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import PravopysConfig, preset_defaults
from .linter import check_text


def check_docx(
    path: Path,
    *,
    config: PravopysConfig | None = None,
    profile: str = "encyclopedic-manuscript",
    fix: bool = False,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Check (and optionally fix paragraph-by-paragraph) a .docx manuscript without corrupting tables."""
    try:
        import docx
    except ImportError as exc:
        raise RuntimeError("python-docx is not installed. Install via `pip install pravopys[docx]`.") from exc

    cfg = config or preset_defaults(profile)
    document = docx.Document(str(path))
    all_diags: list[dict[str, Any]] = []
    total_fixes = 0

    for idx, para in enumerate(document.paragraphs, start=1):
        raw = para.text
        if not raw.strip():
            continue
        res = check_text(raw, config=cfg, filename=f"{path.name}#p{idx}", fix=fix)
        for d in res.diagnostics:
            all_diags.append(d.to_dict())
        if fix and res.fixed_text is not None and res.fixed_text != raw:
            total_fixes += res.applied_fixes
            if para.runs:
                para.runs[0].text = res.fixed_text
                for extra_run in para.runs[1:]:
                    extra_run.text = ""
            else:
                para.text = res.fixed_text

    if fix and total_fixes > 0:
        dest = output_path or path
        document.save(str(dest))

    return {
        "filename": str(path),
        "paragraphs_scanned": len(document.paragraphs),
        "diagnostics_count": len(all_diags),
        "applied_fixes": total_fixes,
        "diagnostics": all_diags,
    }
