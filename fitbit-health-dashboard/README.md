<div align="center">

# 🏋️ FitTrack — Personal Health Dashboard + AI Coach

**Pull your Fitbit / Google Health data into a beautiful, self-hosted dashboard with a rule-based AI coach — zero subscriptions, zero cloud, zero tracking.**

[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Dependencies](https://img.shields.io/badge/dependencies-1%20package-green)](#-installation)
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey)]()

*One file for the dashboard, one command to update, one `client_secret.json` to connect.*

</div>

---

## ⏱️ How Long Does Setup Take?

| Path | What you get | Time |
|------|--------------|------|
| **Demo (recommended first)** | See the full dashboard + coach with sample data | **5 minutes** |
| **Full setup (Google Cloud)** | Your *actual* Fitbit / Google Health data flowing in | **15–25 minutes** |
| **Automatic updates (cron / Task Scheduler)** | Dashboard refreshes itself every day | **+5 minutes** |

> Most of the full-setup time is spent in the Google Cloud Console (creating an OAuth client). The code itself runs in under 60 seconds.

---

## 📋 Table of Contents

- [What Is This?](#-what-is-this)
- [Features](#-features)
- [How It Works](#-how-it-works)
- [Quickstart — See It With Sample Data (5 min)](#-quickstart--see-it-with-sample-data-5-min)
- [Full Setup — Connect Your Real Data (15–25 min)](#-full-setup--connect-your-real-data-15-25-min)
  - [Step 1: Install Python](#step-1-install-python)
  - [Step 2: Download the project](#step-2-download-the-project)
  - [Step 3: Install the one dependency](#step-3-install-the-one-dependency)
  - [Step 4: Create Google Cloud OAuth credentials](#step-4-create-google-cloud-oauth-credentials)
  - [Step 5: First sync — authorize once](#step-5-first-sync--authorize-once)
  - [Step 6: Generate the daily coaching message](#step-6-generate-the-daily-coaching-message)
  - [Step 7: Start the dashboard](#step-7-start-the-dashboard)
- [Customizing](#-customizing)
  - [`config.json` — your goals and math](#configjson--your-goals-and-math)
  - [`goals.json` — weekly goal bars](#goalsjson--weekly-goal-bars)
  - [Habit journal](#habit-journal)
- [Automatic Updates (5 min)](#-automatic-updates-5-min)
- [API Reference](#-api-reference)
- [Data Privacy & Security](#-data-privacy--security)
- [Troubleshooting](#-troubleshooting)
- [Roadmap](#-roadmap)
- [License](#-license)

---

## 🤔 What Is This?

A complete, **self-hosted** fitness data pipeline:

1. **Sync** — pull your Fitbit (or any Google Health–connected device) data into local JSON files using the **official Google Health API v4** (read-only access).
2. **Process** — convert raw API data into clean daily summaries (steps, sleep stages, resting HR, HR zones, weight, workouts, nutrition, and more).
3. **Coach** — a **rule-based AI coach** reads your numbers and writes a personalized daily message: training zone, recovery score, step challenge, protein target, weight-loss pace.
4. **Dashboard** — a single-page web app served from your own computer. Mobile-friendly, dark theme, auto-refreshing.

No LLM API keys. No subscription. No data leaves your machine (except the initial read from Google). Runs on anything with Python 3.9+.

---

## ✨ Features

- **🧠 Rule-based AI Coach** — daily message with training zone (push / recovery / moderate), recovery score (0–100), challenge, and coach tip. Works offline, instant, free.
- **💪 Recovery Ring** — animated score with 4 sub-scores: Sleep, RHR, Workouts, Consistency.
- **📈 Weekly Trends** — 6 mini-charts showing systemic 16-week trends: steps, weight, resting HR, sleep, active calories, recovery.
- **❤️ Vitals Trends** — Resting Heart Rate over 30/90/180 days + Fitbit Zone Minutes (light / moderate / vigorous).
- **⏱️ Hourly Activity Heatmap** — see exactly *when* you move during the day.
- **⚖️ Weight Projection** — dashed line to your target weight and date.
- **🥗 Nutrition** — average calories / protein / carbs / fat vs. your targets, with a macro chart per logged day.
- **🏅 Goals & Habits** — weekly goal bars + a habit journal with correlation notes.
- **📱 Mobile-optimized** — works beautifully on a phone (2-column cards, wrapping toggles, stacked charts).
- **🔒 Privacy-first** — read-only scopes, everything stored locally, credentials git-ignored.

---

## 🏗️ How It Works

```
Google Health API (Fitbit / Pixel Watch data)
        │  read-only OAuth
        ▼
┌─────────────────┐      ┌──────────────────────┐      ┌──────────────────┐
│  sync_health.py │ ───▶ │  process_summary.py  │ ───▶ │   ai_coach.py    │
│  raw API data   │      │  daily summaries     │      │  coach.json      │
└─────────────────┘      └──────────────────────┘      └──────────────────┘
        │                           │                          │
        ▼                           ▼                          ▼
    data/<type>/data.json     summary/*.json            summary/coach.json
                                                                 │
                                                                 ▼
                                                      ┌──────────────────┐
                                                      │    server.py     │
                                                      │  dashboard.html  │
                                                      │  http://localhost:5000
                                                      └──────────────────┘
```

**Project layout:**

```
fitbit-health-dashboard/
├── sync_health.py          # 1) Pull raw data from Google Health API
├── process_summary.py      # 2) Convert raw → daily summaries
├── ai_coach.py             # 3) Rule-based coach → coach.json
├── server.py               # 4) Serve the dashboard (no framework needed)
├── dashboard.html          # The single-file web app
├── run_pipeline.py         # One command: sync → process → coach
├── make_sample_data.py     # Demo data (no Google account needed)
├── config.example.json     # Copy to config.json and edit
├── goals.example.json      # Copy to goals.json and edit
├── requirements.txt        # The only package: google-auth
└── docs/screenshot.png
```

---

## 🚀 Quickstart — See It With Sample Data (5 min)

Want to see what you're building before touching Google Cloud? Run the demo:

```bash
# 1. Clone the project
git clone https://github.com/Muybi3n/hobby-projects.git
cd hobby-projects/fitbit-health-dashboard

# 2. Generate realistic sample data (30 days, fake but plausible)
python3 make_sample_data.py

# 3. Generate the coach message from that data
python3 run_pipeline.py --skip-sync

# 4. Start the dashboard
python3 server.py
```

Open **http://localhost:5000** in your browser (or on your phone, same Wi-Fi — the server prints your network address on startup).

You should see: the AI Coach message, recovery ring, momentum chips, activity charts, hourly heatmap, vitals trends, weekly trends, weight projection, nutrition, goals, and the habit journal — all filled with sample data.

> **Then, when you're ready for your real data**, continue to the full setup below. The demo's sample files in `summary/` and `goals.json` will be overwritten by real data.

---

## 🔌 Full Setup — Connect Your Real Data (15–25 min)

### Step 1: Install Python

You need **Python 3.9+**.

- **macOS:** `brew install python` (or use the installer from python.org)
- **Windows:** python.org installer — **check "Add python.exe to PATH"** during install
- **Linux:** `sudo apt install python3 python3-venv` (Debian/Ubuntu)

Verify:

```bash
python3 --version   # should print Python 3.9 or newer
```

### Step 2: Download the project

```bash
git clone https://github.com/Muybi3n/hobby-projects.git
cd hobby-projects/fitbit-health-dashboard
```

> No `git`? Download the ZIP from GitHub and unzip it instead — same result.

### Step 3: Install the one dependency

Only `google-auth` is needed (and only for the sync step — everything else is pure Python standard library).

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Step 4: Create Google Cloud OAuth credentials

This is the only "API integration" step, and you do it once (~10 minutes, mostly waiting for settings to propagate).

1. Go to the **Google Cloud Console** → https://console.cloud.google.com
2. **Create a project** (top-left dropdown → *New Project* → name it anything, e.g. `fitness-dashboard`).
3. **Enable the Google Health API**:
   - Menu ☰ → *APIs & Services* → *Library*
   - Search for **"Google Health API"** → click it → **Enable**
   - *(Wait 1–2 minutes for the API to activate — this is the most common "it doesn't work" cause.)*
4. **Configure the OAuth consent screen**:
   - *APIs & Services* → *OAuth consent screen*
   - Choose **External** → fill in app name (`Fitness Dashboard`) and your email → Save.
   - Under **Scopes**, add the following (use *Add or remove scopes* → *Manually add scopes*, paste each URL):
     ```
     https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly
     https://www.googleapis.com/auth/googlehealth.health_metrics_and_measurements.readonly
     https://www.googleapis.com/auth/googlehealth.sleep.readonly
     https://www.googleapis.com/auth/googlehealth.nutrition.readonly
     https://www.googleapis.com/auth/googlehealth.profile.readonly
     https://www.googleapis.com/auth/googlehealth.settings.readonly
     https://www.googleapis.com/auth/googlehealth.ecg.readonly
     https://www.googleapis.com/auth/googlehealth.irn.readonly
     https://www.googleapis.com/auth/userinfo.profile
     ```
   - Under **Test users**, **add your own Google account** (the one connected to Fitbit). If you skip this, the login will say "app not verified" and refuse access.
5. **Create an OAuth Client ID**:
   - *APIs & Services* → *Credentials* → *+ Create Credentials* → **OAuth client ID**
   - Application type: **Desktop app**
   - Name it anything → **Create**
   - Click **Download JSON** → rename the file to `client_secret.json` and place it in the project folder (`fitbit-health-dashboard/client_secret.json`).
6. **Never commit this file.** It is already in `.gitignore`. It's your Google credential — treat it like a password.

### Step 5: First sync — authorize once

```bash
python3 sync_health.py
```

- The script prints an **authorization URL** → open it in your browser.
- Log in with your Google account (the one linked to Fitbit).
- Google shows a scary "not verified" warning — click **Advanced → Go to Fitness Dashboard (unsafe)**. This is normal for personal projects.
- Approve the permissions, and you'll be redirected to `http://localhost:8080/?code=...` — the page won't load, **that's expected**.
- Copy the full URL from the address bar, paste it back into the terminal, and press Enter.

The script saves `token.json` and starts downloading **all your health data** (steps, heart rate, sleep, weight, workouts, nutrition, and more) into `data/`.

> **Subsequent runs need no interaction** — the saved token refreshes automatically.

### Step 6: Generate the daily coaching message

```bash
python3 run_pipeline.py
```

This runs: `sync → process → coach` and writes `summary/coach.json`. You'll see the coach's take on your day in the terminal.

### Step 7: Start the dashboard

```bash
python3 server.py
```

Open **http://localhost:5000**. You're live. 🎉

> **Different port?** `PORT=8080 python3 server.py`
>
> **Other devices on your Wi-Fi?** The server prints a network URL (e.g. `http://192.168.1.20:5000`) — open that on your phone.

---

## 🎛️ Customizing

### `config.json` — your goals and math

Copy `config.example.json` to `config.json` and edit:

```json
{
  "target_weight_lbs": 180.0,      // your goal weight
  "target_date": "2026-12-31",     // when you want to reach it
  "estimated_tdee": 2800,          // your daily maintenance calories
  "daily_deficit": 750,            // calorie deficit for weight loss
  "calorie_target": 2050,          // recommended daily intake (leave 0 to auto: tdee - deficit)
  "protein_target_g": 167,         // daily protein goal
  "step_goal": 12000,              // daily step target (used for streaks + challenge)
  "step_streak_threshold": 10000   // steps needed to count toward a streak
}
```

Every field is **optional** — the coach falls back to `goals.json` (for weight) or sensible defaults. If you only care about activity (not weight loss), just leave the weight fields out and the coach adapts.

### `goals.json` — weekly goal bars

```json
[
  {"metric": "weight",    "target": 180,  "current": 190,  "unit": "lbs"},
  {"metric": "steps",     "target": 12000,"current": 10000,"unit": "steps/day"},
  {"metric": "workouts",  "target": 5,    "current": 3,    "unit": "per week"},
  {"metric": "active_cal","target": 600,  "current": 450,  "unit": "kcal/day"},
  {"metric": "sleep",     "target": 480,  "current": 420,  "unit": "min/night"}
]
```

The dashboard renders a progress bar for each entry. (`current` updates automatically each pipeline run for metrics the coach computes — see `summary/coach.json → goals`.)

### Habit journal

Use the dropdown on the dashboard to log daily habits (caffeine after 4pm, alcohol, stretching, hydration…). Entries are stored locally in `habits.json` via `POST /api/habits`.

---

## 🔁 Automatic Updates (5 min)

Make the dashboard refresh itself every morning, no manual steps.

### macOS / Linux — cron

```bash
crontab -e
```

Add this line (runs every day at 9:00 AM):

```
0 9 * * * cd /absolute/path/to/fitbit-health-dashboard && /usr/bin/python3 run_pipeline.py >> pipeline.log 2>&1
```

> Find your absolute path with `pwd` inside the project folder. If you used a virtualenv, replace `/usr/bin/python3` with the full path inside `.venv/bin/python3`.
>
> The dashboard itself doesn't need to restart — it auto-refreshes every 2 minutes and reads the new JSON.

### Windows — Task Scheduler

1. Open **Task Scheduler** → *Create Basic Task*.
2. Name: `FitTrack Daily Update` → *Next*.
3. Trigger: **Daily**, time 9:00 AM → *Next*.
4. Action: **Start a program** → Program/script: `python.exe` (find it with `where python`) → Arguments: `run_pipeline.py` → *Start in*: your project folder → *Next* → *Finish*.
5. (Optional) In the task properties → *Conditions* → uncheck "Start the task only if the computer is on AC power".

### Verify automation

After the first scheduled run, check that `summary/coach.json` has today's date:

```bash
python3 -c "import json; print(json.load(open('summary/coach.json'))['today'])"
```

---

## 📡 API Reference

The dashboard is also a tiny JSON API — handy if you want to build your own widgets on top:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` or `/health` | GET | The dashboard HTML |
| `/api/coach` | GET | Today's coaching JSON (message, recovery, goals, insights…) |
| `/api/habits` | GET | All habit journal entries |
| `/api/habits` | POST | Log a habit `{"habit": "Hydration", "note": "optional"}` |
| `/summary/<file>.json` | GET | Any processed summary (steps, sleep, weight, hr_zones, …) |
| `/goals.json` | GET | Current goals |

Credentials and raw tokens (`client_secret.json`, `token.json`) are **never served**, even if requested directly.

---

## 🔐 Data Privacy & Security

- **Read-only access** — the OAuth scopes only *read* your health data. Nothing is ever written back to Google.
- **100% local** — after sync, your data lives only in `data/` and `summary/` on your machine. No cloud, no telemetry.
- **No API keys in the repo** — the project contains zero secrets. Your `client_secret.json` and `token.json` are git-ignored.
- **The coach is rule-based** — no third-party LLM sees your health data.
- **Serving is local** — the dashboard binds to your machine (and optionally your Wi-Fi). Don't expose port 5000 to the public internet.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---------|-----|
| `Auth flow` fails / "App not verified" | You must add your Google account under **OAuth consent screen → Test users** and wait a couple of minutes for propagation. |
| `404` on `/api/coach` | Run `python3 run_pipeline.py` first — the coach file hasn't been generated yet. |
| Sync crashes on heart-rate (out of memory) | The raw heart-rate file can get huge (hundreds of MB). Temporarily remove `"heart-rate"` from the data-type list at the top of `sync_health.py`, or run a selective sync — everything else still works. |
| `Port 5000 already in use` | `PORT=8080 python3 server.py` |
| Dashboard shows `0` for everything | You ran `process_summary.py` before the first sync completed — run the pipeline again after a successful sync. |
| `ModuleNotFoundError: google.auth` | You didn't activate the venv, or didn't run `pip install -r requirements.txt`. |
| Dashboard won't load on phone | Both devices must be on the **same Wi-Fi**; use the network URL the server prints (not `localhost`). |
| Google says "API not enabled" | Wait 1–2 min after enabling the Google Health API, then re-run sync. |

---

## 🗺️ Roadmap

- [ ] Weight trend smoothing (7-day moving average)
- [ ] Habit ↔ sleep correlation insights
- [ ] Export your data to CSV
- [ ] Custom training-zone rules in `config.json`
- [ ] Telegram / notification delivery of the daily coach message

*Ideas welcome — open an issue or a pull request.*

---

## 📄 License

[MIT](LICENSE) © 2026 Muybi3n — free to use, modify, and share. Built as a hobby project; not affiliated with or endorsed by Google or Fitbit.
