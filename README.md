# 🏔️ Emily's Snow Report (Niseko Companion)

A custom, automated iOS-optimized web app and push notification system providing daily morning Niseko avalanche safety reports, ski recommendations, and personalised haikus from home.

---

## 🚀 How It Works

1. **Daily Scheduled Check (GitHub Actions):**
   * Runs automatically every morning at **06:00 JST** (`21:00 UTC`).
   * Fetches the latest bulletin from `https://niseko.nadare.info/`.
   * Strips Japanese characters to extract the authentic English bulletin.
2. **Classification & Risk Calculation:**
   * Analyzes keywords (e.g., "high", "slab", "cornice", "wind", "moderate") to set risk level: `normal` (🟢), `caution` (🟠), or `high` (🔴).
   * Generates a status summary and updates `data/status.json`.
3. **Notification (ntfy.sh):**
   * Sends an immediate push notification to the `niseko-2908` topic on the **ntfy** iPhone app.
   * On high-risk days, triggers high-priority alerts with badge warnings.
4. **Web App Display (GitHub Pages):**
   * Accessible at `https://jrwebb.github.io/niseko/` (add to iPhone Home Screen via Safari).
   * Dynamically displays risk status, full English bulletin text, risk-adapted run safety guides, and daily haikus/photos.

---

## ⚙️ Configuration & Customization Guide

### 1. Updating Haikus (`data/dad_notes.json`)
You can edit, reorder, or add more haikus here:
* **Haiku Rotation (`haikus` array):**
  Haikus rotate automatically day-by-day based on days since epoch in Japan.
  ```json
  {
    "id": 1,
    "category": "family",
    "lines": [
      "Deep snow on the peak,",
      "Cheering
