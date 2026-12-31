"""Real-world pipeline: 6-stage orthographic chain, SVG scorecard, and index lookup."""

from __future__ import annotations

from pravopys import lookup_index, render_scorecard_svg, run_pravopys_chain


def main() -> None:
    sample = "---\ntitle: Тест\n---\nБорзна — місто в Україні."
    chain = run_pravopys_chain(sample, profile="encyclopedic-manuscript")
    svg = render_scorecard_svg(chain)
    entries = lookup_index("пів", limit=3)
    print("Passed:", chain["passed"], "SVG bytes:", len(svg), "Index hits:", len(entries))


if __name__ == "__main__":
    main()
