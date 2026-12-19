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
