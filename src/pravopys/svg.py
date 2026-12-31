"""Clean light-atelier SVG scorecard renderer for pravopys audit results."""

from __future__ import annotations

import html
from typing import Any

from ._version import __version__


def render_scorecard_svg(chain_result: dict[str, Any]) -> str:
    """Render a deterministic SVG scorecard badge/card for a pravopys chain result."""
    score = float(chain_result.get("score", 100.0))
    passed = bool(chain_result.get("passed", True))
    profile = html.escape(str(chain_result.get("profile", "general")))
    backend = html.escape(str(chain_result.get("backend", "python")))
    diags = int(chain_result.get("diagnostics_count", 0))
    fixes = int(chain_result.get("applied_fixes", 0))
    words = int(chain_result.get("word_count", 0))
    badge_bg = "#15803d" if passed else "#b91c1c"
    badge_txt = "PASS" if passed else "FAIL"
    bar_w = int(max(0.0, min(100.0, score)) * 3.2)

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="520" height="170" '
        'viewBox="0 0 520 170" role="img" aria-label="Pravopys Orthography Scorecard">\n'
        '  <rect width="520" height="170" rx="10" fill="#faf9f6" stroke="#d6d3cd" stroke-width="1.5"/>\n'
        f'  <text x="20" y="32" font-family="ui-sans-serif,system-ui,sans-serif" font-size="15" font-weight="700" fill="#1c1917">Pravopys 2026 · {profile}</text>\n'
        f'  <rect x="380" y="14" width="120" height="24" rx="12" fill="{badge_bg}"/>\n'
        f'  <text x="440" y="30" text-anchor="middle" font-family="ui-monospace,monospace" font-size="11" font-weight="700" fill="#ffffff">{badge_txt}</text>\n'
        f'  <text x="20" y="68" font-family="ui-monospace,monospace" font-size="24" font-weight="700" fill="#1c1917">{score:.1f}/100</text>\n'
        '  <rect x="160" y="50" width="320" height="14" rx="7" fill="#e7e5e4"/>\n'
        f'  <rect x="160" y="50" width="{bar_w}" height="14" rx="7" fill="{badge_bg}"/>\n'
        f'  <text x="20" y="106" font-family="ui-monospace,monospace" font-size="12" fill="#44403c">Words: {words}  |  Issues: {diags}  |  Fixes: {fixes}</text>\n'
        f'  <text x="20" y="138" font-family="ui-monospace,monospace" font-size="11" fill="#78716c">Backend: {backend}  |  SDM-2026 §§ 1-168  |  pravopys v{__version__}</text>\n'
        "</svg>\n"
    )
