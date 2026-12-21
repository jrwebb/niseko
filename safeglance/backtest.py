"""Run the rules over every bulletin on the home page (about the last 10 days).

    python -m safeglance.backtest              # keywords only
    ANTHROPIC_API_KEY=... python -m safeglance.backtest --llm
    python -m safeglance.backtest --html saved_page.html
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import bulletin as bl
from .run import build_payload


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--html", type=Path)
    args = ap.parse_args()
    html = args.html.read_text(encoding="utf-8") if args.html else bl.fetch_home_html()
    posts = list(reversed(bl.parse_posts(html)))  # oldest first, so gates carry forward
    gates = None
    for b in posts:
        p = build_payload(b, gates, use_llm=args.llm)
        gates = p["gates_status"]
        print(f"No.{b.number:<3} {b.date}  {p['action_state']:<20} gates={gates:<7} via {p['extraction']}")
        for r in p["reasons"][:3]:
            print(f"      - {r}")
        if p.get("summary"):
            print(f"      summary: {p['summary']}")
            print(f"      why today: {p['why_today']}")
            print(f"      hazards: {', '.join(h['label'] for h in p['hazards'])}")
        if p.get("extraction_error"):
            print(f"      LLM error: {p['extraction_error']}")


if __name__ == "__main__":
    main()
