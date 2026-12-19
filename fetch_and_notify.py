import datetime
import json
import os
import re
import urllib.request
from zoneinfo import ZoneInfo

NISEKO_URL = "https://niseko.nadare.info/"
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
WEB_APP_URL = os.environ.get("WEB_APP_URL", NISEKO_URL)


def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; NisekoCompanion/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def strip_japanese(text: str) -> str:
    # Remove Hiragana, Katakana, CJK ideographs, and full-width Japanese punctuation
    cleaned = re.sub(r"[\u3000-\u303F\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF\uFF00-\uFFEF]+", " ", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_english_report(text: str) -> tuple[str | None, str]:
    num_match = re.search(r"Niseko Avalanche Info(?:rmation)?\s*No\.?\s*(\d+)", text, re.I)
    report_no = num_match.group(1) if num_match else None

    # Remove Japanese characters first so we can cleanly isolate the English copy
    en_text = strip_japanese(text)

    # Prefer the second occurrence if the title appears twice (once in the JP header, once for EN)
    matches = list(re.finditer(r"Niseko Avalanche Info(?:rmation)?\s*No\.?\s*\d+[^a-zA-Z]*", en_text, re.I))
    if len(matches) >= 2:
        start = matches[1].start()
    elif matches:
        start = matches[0].start()
    else:
        start = 0

    snippet = en_text[start : start + 500].strip()
    return report_no, snippet


def classify_report(text: str) -> dict:
    report_no, snippet = extract_english_report(text)
    lower = snippet.lower()

    if any(
        kw in lower
        for kw in ["high", "full-depth", "cornice", "strictly prohibited", "slab", "avalanche occurred"]
    ):
        level = "high"
        emoji = "🔴"
        badge = "HIGH RISK DAY"
        priority = "high"
        tip = "Storm/wind risk today. Stay on marked groomers & lower trees."
    elif any(kw in lower for kw in ["considerable", "moderate", "drift", "wind"]):
        level = "caution"
        emoji = "🟠"
        badge = "CAUTION / WIND"
        priority = "default"
        tip = "Windy or variable conditions. Stick to sheltered, lower-angle in-bounds runs."
    else:
        level = "normal"
        emoji = "🟢"
        badge = "IN-BOUNDS ONLY"
        priority = "default"
        tip = "Good day for resort powder & spaced in-bounds trees."

    now_jst = datetime.datetime.now(ZoneInfo("Asia/Tokyo"))
    return {
        "updated_jst": now_jst.strftime("%Y-%m-%d %H:%M JST"),
        "date_jst": now_jst.strftime("%Y-%m-%d"),
        "report_no": report_no,
        "level": level,
        "emoji": emoji,
        "badge": badge,
        "priority": priority,
        "tip": tip,
        "snippet": snippet,
        "source_url": NISEKO_URL,
    }


def send_ntfy(status: dict) -> None:
    if not NTFY_TOPIC:
        print("No NTFY_TOPIC set — skipping push notification.")
        return

    tag_map = {
        "high": "red_circle",
        "caution": "orange_circle",
        "normal": "green_circle",
    }
    report_label = f"Niseko #{status['report_no']}" if status["report_no"] else "Niseko Daily"
    title = f"{report_label} - {status['badge']}"
    body = (
        f"{status['tip']}\n\n"
        "🟢 Easiest powder: Annupuri edges · Silver Dream\n"
        "🟢 In-bounds trees: Strawberry & Blueberry Fields · Miharashi\n"
        "⛔ Skip ALL gates (no beacon = stay inside ropes)"
    )

    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=body.encode("utf-8"),
        method="POST",
        headers={
            "Title": title,
            "Priority": status["priority"],
            "Click": WEB_APP_URL,
            "Tags": f"{tag_map.get(status['level'], 'mountain_snow')},ski",
            "Icon": "https://jrwebb.github.io/niseko/data/images/icon
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        print(f"ntfy sent: HTTP {resp.status}")


def main() -> None:
    html = fetch_html(NISEKO_URL)
    plain_text = re.sub(r"<[^>]+>", " ", html)
    plain_text = re.sub(r"\s+", " ", plain_text).strip()

    status = classify_report(plain_text)

    os.makedirs("data", exist_ok=True)
    with open("data/status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, indent=2, ensure_ascii=False)
    print("Saved data/status.json:", status["badge"])

    send_ntfy(status)


if __name__ == "__main__":
    main()
