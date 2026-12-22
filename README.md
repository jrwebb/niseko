# 🏔️ Emily's Snow Report (Niseko Companion)

A lightweight web app and push-notification system that checks the official Niseko Avalanche Information report every morning at 05:20 JST, classifies the danger level, and pushes a daily safety alert to iPhone (via ntfy) and displays a daily haiku from home.

---

## ⚙️ What's Configurable & Where

### 1. Daily Haikus & Holiday Messages (`data/dad_notes.json`)
* **Haikus rotation:** Add, edit, or remove haikus in the `"haikus"` array. Each has an `"id"`, `"category"`, and `"lines"` (array of 3 strings). They rotate automatically based on the day of the year.
* **Date-specific messages (Christmas/New Year/Birthdays):** Under `"dated_notes"`, any entry with a `"date"` (format `"MM-DD"`, e.g., `"12-25"` or `"01-01"`) takes precedence over the haiku rotation on that exact calendar day.
* **Adding Photos:** Add an `"image": "data/images/photo.jpg"` line to any dated note or haiku. If present, the image will display below the poem.

### 2. Avalanche Danger Logic & Custom Rules (`fetch_and_notify.py`)
* **Keywords for Classification:** Inside `classify_report()`, you can modify which English words trigger **High Risk** (`🔴`) or **Caution** (`🟠`):
  * *High Risk triggers:* `"high", "full-depth", "cornice", "strictly prohibited", "slab", "avalanche occurred"`
  * *Caution triggers:* `"considerable", "moderate", "drift", "wind"`
* **Notification Text:** Inside `send_ntfy()`, edit the `body` string to customize what appears in the iPhone lock screen banner.

### 3. Recommended Runs & Web Display (`index.html`)
* **Run Recommendations:** Inside `index.html` under `const RUNS_BY_LEVEL`, edit the trails and safety advice for `normal`, `caution`, and `high` risk levels.
* **App Branding:** Modify the `<title>`, header text, and `<meta name="apple-mobile-web-app-title">` to change what shows on the iPhone home screen.

---

## 🛠️ Infrastructure Overview

* **Scraper:** `fetch_and_notify.py` runs automatically via


---

## Yukiku (new app, `app/`; code module still named `safeglance`)

A three-panel web app (avalanche status, snow and weather, haiku) at `/app/`.

* **Pipeline:** `safeglance/` fetches the newest bulletin, asks Claude (`claude-opus-5-5`, structured output) to extract facts, then fixed rules in `safeglance/rules.py` pick one of four states: `HIGH_RISK_STAY_OUT`, `WIND_SLAB_ALERT`, `GROOMERS_ONLY`, `GATES_OPEN`. Worst signal wins; green needs the bulletin to say the gates are open.
* **Without an Anthropic key** it still works, using keyword rules only (more cautious, fewer details).
* **Schedule:** `.github/workflows/safeglance.yml` checks every 30 minutes from 06:15 to 08:45 JST and sends one ntfy push per bulletin.
* **Output:** `data/safeglance/latest.json` plus a dated archive.
* **Secrets:** add `ANTHROPIC_API_KEY` in Settings → Secrets and variables → Actions. `NTFY_TOPIC` is reused.
* **Preview each state:** open `/app/?preview=GATES_OPEN` (or any state name).
* **Back-test:** `python -m safeglance.backtest` runs the rules over the ~10 bulletins on the home page. Tests: `python -m unittest discover tests`.
* **Cat art:** placeholder stickers are drawn in `catSVG()` in `app/index.html`; swap for real images later.
