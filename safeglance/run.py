"""Daily job: fetch today's bulletin, decide the Action State, publish JSON, send a push.

Safe to run several times a morning: it does nothing until today's bulletin is
up, and pushes only once per bulletin.

    python -m safeglance.run            # normal run
    python -m safeglance.run --no-push  # write JSON only
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from . import bulletin as bl
from . import llm, rules

JST = ZoneInfo("Asia/Tokyo")
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "safeglance"
APP_URL = os.environ.get("SAFEGLANCE_URL", "https://jrwebb.github.io/niseko/app/")
SCHEMA_VERSION = 1


def _load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


_HAZARD_PATTERNS = [
    ("cornice", r"cornice", "Fragile cornices on ridges"),
    ("slab", r"slab|wind deposit|snow ?drift", "Wind slabs on leeward slopes"),
    ("visibility", r"visibility (is )?(poor|marginal)|poor visibility|whiteout|flat light", "Poor visibility"),
    ("rocks", r"rocks?|stumps?|bamboo|bush", "Rocks and bushes off-piste"),
    ("cold", r"frostbite", "Frostbite risk"),
]


def keyword_hazards(text: str) -> list[dict]:
    out = []
    for icon, pattern, label in _HAZARD_PATTERNS:
        if re.search(pattern, text, re.I):
            out.append({"icon": icon, "label": label})
    return out[:3]


def keyword_conditions(text: str) -> dict:
    temp = re.search(r"base(?:\s*\d+\s*am)?[^\d\n-]{0,15}(-?\d+(?:\.\d+)?)\s*[℃°]", text, re.I)
    snow = re.search(r"(\d+)\s*cm (of )?(new snow|snowfall|wet snow|dry snow|dry powder)", text, re.I)
    vis = "UNKNOWN"
    if re.search(r"poor visibility|visibility (is )?poor|whiteout", text, re.I):
        vis = "POOR"
    elif re.search(r"visibility (is )?marginal|marginal visibility", text, re.I):
        vis = "MARGINAL"
    elif re.search(r"good visibility|clear", text, re.I):
        vis = "GOOD"
    return {
        "base_temp_c": float(temp.group(1)) if temp else None,
        "new_snow_cm": float(snow.group(1)) if snow else (0.0 if re.search(r"no snowfall", text, re.I) else None),
        "visibility": vis,
    }


def build_payload(b: bl.Bulletin, previous_gates: str | None, use_llm: bool) -> dict:
    extraction = None
    method = "keywords"
    error = None
    if use_llm and llm.available():
        try:
            extraction = llm.extract(b.full_text)
            method = "llm"
        except Exception as exc:  # fall back to keywords; never fail the morning run
            error = f"{type(exc).__name__}: {exc}"[:300]

    kw = rules.keyword_signals(b.english_text, include_weak=extraction is None)
    if extraction is None and not b.english_text.strip():
        # Nothing we can read: hold yesterday's gates and stay cautious.
        kw.blue.append("Could not read today's bulletin; showing the cautious default")
    signals = rules.merge(kw, llm.to_signals(extraction) if extraction else None)
    state, gates, reasons = rules.decide(signals, previous_gates)

    conditions = keyword_conditions(b.english_text)
    conditions["mountain_wind_ms"] = rules.max_mountain_wind(b.english_text)
    if extraction:
        conditions.update(
            {k: v for k, v in {
                "base_temp_c": extraction.base_temp_c,
                "new_snow_cm": extraction.new_snow_cm,
                "visibility": extraction.visibility if extraction.visibility != "UNKNOWN" else None,
            }.items() if v is not None}
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": dt.datetime.now(JST).isoformat(timespec="seconds"),
        "bulletin": {
            "number": b.number,
            "date": b.date,
            "published_at": b.published_at,
            "url": b.url,
        },
        "action_state": state,
        "banner": rules.BANNERS[state],
        "gates_status": gates,
        "previous_gates": previous_gates,
        "reasons": reasons[:6],
        "summary": extraction.summary if extraction else None,
        "why_today": (extraction.why_today if extraction else None) or rules.DEFAULT_WHY_TODAY[state],
        "hazards": [h.model_dump() for h in extraction.hazards][:3] if extraction else keyword_hazards(b.english_text),
        "conditions": conditions,
        "extraction": method,
        "model": llm.MODEL if method == "llm" else None,
        "extraction_error": error,
    }


PUSH_TAGS = {
    rules.RED: "red_circle",
    rules.ORANGE: "orange_circle",
    rules.BLUE: "large_blue_circle",
    rules.GREEN: "green_circle",
}


def send_push(payload: dict) -> None:
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        print("No NTFY_TOPIC set; skipping push.")
        return
    number = payload["bulletin"]["number"]
    title = f"Niseko #{number}: {payload['banner']}" if number else payload["banner"]
    body = payload["why_today"] + "\n\nNo avalanche kit = no gates. Rescue starts at ¥100,000."
    if payload.get("hazards"):
        body += "\n\n" + " · ".join(h["label"] for h in payload["hazards"])
    req = urllib.request.Request(
        f"https://ntfy.sh/{topic}",
        data=body.encode("utf-8"),
        method="POST",
        headers={
            "Title": title.encode("utf-8").decode("latin-1", "ignore"),
            "Priority": "high" if payload["action_state"] == rules.RED else "default",
            "Click": APP_URL,
            "Tags": f"{PUSH_TAGS[payload['action_state']]},ski",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        print(f"Push sent: HTTP {resp.status}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--force", action="store_true", help="reprocess even if already done today")
    args = ap.parse_args(argv)

    latest_path = OUT_DIR / "latest.json"
    previous = _load(latest_path) or {}
    b = bl.fetch_latest()
    if b is None:
        print("No bulletin found on the page.")
        return 0

    today = dt.datetime.now(JST).date().isoformat()
    if b.date != today and not args.force:
        print(f"Newest bulletin is from {b.date}; today's ({today}) is not up yet.")
        return 0

    prev_bulletin = (previous.get("bulletin") or {}).get("number")
    same_bulletin = prev_bulletin is not None and prev_bulletin == b.number
    if same_bulletin and not args.force:
        upgrade = previous.get("extraction") != "llm" and llm.available()
        if not upgrade:
            print(f"Bulletin No.{b.number} already processed.")
            return 0

    previous_gates = previous.get("previous_gates") if same_bulletin else previous.get("gates_status")
    payload = build_payload(b, previous_gates, use_llm=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    latest_path.write_text(text, encoding="utf-8")
    archive = OUT_DIR / "archive" / f"{b.date}.json"
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_text(text, encoding="utf-8")
    print(text)

    if not same_bulletin and not args.no_push:
        send_push(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
