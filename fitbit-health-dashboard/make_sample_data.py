#!/usr/bin/env python3
"""
make_sample_data.py — generate realistic-looking sample data so you can
preview the dashboard and coach BEFORE setting up Google Cloud OAuth.

⚠️  This OVERWRITES any real data in ./summary and ./goals.json.
    Only run it on a fresh clone or when you just want a demo.

Usage:
    python3 make_sample_data.py
    python3 run_pipeline.py --skip-sync   # then generate the coach message
    python3 server.py                     # open http://localhost:5000
"""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SUMMARY_DIR = BASE_DIR / "summary"
random.seed(42)  # reproducible demo data

DAYS = 30
TODAY = datetime.now(timezone.utc).date()


def dstr(i):
    return (TODAY - timedelta(days=i)).isoformat()


def main():
    SUMMARY_DIR.mkdir(exist_ok=True)

    steps, distance, energy, sleep, rhr, weight, body_fat = [], [], [], [], [], [], []
    exercises, rr, skin_temp, zones, hourly, nutrition = [], [], [], [], [], []

    for i in range(DAYS):
        date = dstr(i)
        # Weekend dip, weekday push — random walk with an upward trend
        base = random.randint(8500, 14000) + (DAYS - i) * 60
        weekend = 1 if datetime.strptime(date, "%Y-%m-%d").weekday() >= 5 else 0
        val = max(0, int(base * (0.6 if weekend else 1.0) * random.uniform(0.85, 1.15)))
        steps.append({"date": date, "value": val})
        distance.append({"date": date, "value": round(val * 0.75, 1)})          # meters
        energy.append({"date": date, "value": round(val * 0.055 + 60, 1)})      # kcal

        total = int(random.uniform(300, 460))
        sleep.append({
            "date": date, "total": total,
            "deep": int(total * random.uniform(0.15, 0.25)),
            "light": int(total * random.uniform(0.45, 0.6)),
            "rem": int(total * random.uniform(0.15, 0.25)),
            "awake": int(total * random.uniform(0.03, 0.08)),
        })

        rhr.append({"date": date, "value": random.randint(58, 68)})
        w = 88.0 - (DAYS - i) * 0.03 + random.uniform(-0.4, 0.4)                 # kg
        weight.append({"date": date, "value": round(max(w, 70), 1)})
        body_fat.append({"date": date, "value": round(random.uniform(24, 28), 1)})
        rr.append({"date": date, "value": round(random.uniform(14.5, 17.5), 1)})
        skin_temp.append({
            "date": date, "nightly_c": round(random.uniform(35.8, 36.4), 2),
            "baseline_c": 36.1, "stddev_c": 0.15,
        })
        zones.append({
            "date": date, "total_min": int(random.uniform(60, 240)),
            "light": int(random.uniform(40, 180)),
            "moderate": int(random.uniform(10, 80)),
            "vigorous": int(random.uniform(0, 30)),
        })

        for h in range(24):
            pattern = 1 if (8 <= h <= 11 or 17 <= h <= 20) else 0.15
            hourly.append({"date": date, "hour": h, "value": int(val / 14 * pattern * random.uniform(0.5, 1.5))})

        # A few workouts per week
        if i % 3 == 0:
            ex_type = random.choice(["WALKING", "CARDIO_WORKOUT", "RUNNING", "SPORT"])
            exercises.append({
                "date": date, "time": f"{random.randint(6, 19):02d}:{random.randint(0, 59):02d}:00",
                "type": ex_type, "duration_min": random.randint(25, 60),
                "calories": random.randint(150, 500),
                "distance_m": random.randint(1500, 8000),
                "steps": random.randint(3000, 9000),
                "avg_hr": random.randint(110, 145),
                "max_hr": random.randint(150, 175),
            })

        # Nutrition logging on some days
        if i % 2 == 0:
            nutrition.append({"date": date, "meal": "breakfast", "food": "Oatmeal + berries", "calories": 420, "protein_g": 18, "carbs_g": 62, "fat_g": 9, "servings": 1.0})
            nutrition.append({"date": date, "meal": "lunch", "food": "Chicken salad bowl", "calories": 640, "protein_g": 45, "carbs_g": 38, "fat_g": 30, "servings": 1.0})
            nutrition.append({"date": date, "meal": "dinner", "food": "Salmon + rice + veg", "calories": 720, "protein_g": 42, "carbs_g": 55, "fat_g": 28, "servings": 1.0})
            nutrition.append({"date": date, "meal": "snack", "food": "Protein shake", "calories": 180, "protein_g": 25, "carbs_g": 8, "fat_g": 3, "servings": 1.0})

    # hr_zones summary (approximate distribution)
    hr_zones = [{
        "date": TODAY.isoformat(), "total_readings": 30000,
        "zone1": 21000, "zone2": 5500, "zone3": 2200, "zone4": 900, "zone5": 400,
        "avg_bpm": 82,
    }]

    # A few weekly snapshots for the Weekly Trends section
    weekly = []
    for wk in range(4):
        start = TODAY - timedelta(days=(wk + 1) * 7)
        week_steps = [s for s in steps if start < datetime.strptime(s["date"], "%Y-%m-%d").date() <= start + timedelta(days=7)]
        weekly.append({
            "week": f"2026-W{10 - wk:02d}",
            "date_range": f"{start} → {start + timedelta(days=6)}",
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "steps": {"total": sum(s["value"] for s in week_steps), "avg_daily": round(sum(s["value"] for s in week_steps) / 7)},
            "weight": {"latest_lbs": round(weight[wk]["value"] * 2.20462, 1)},
            "rhr": {"avg_bpm": round(sum(r["value"] for r in rhr[wk * 7:wk * 7 + 7]) / 7)},
            "sleep": {"avg_minutes": round(sum(sl["total"] for sl in sleep[wk * 7:wk * 7 + 7]) / 7)},
            "active_calories": {"avg_daily": round(sum(e["value"] for e in energy[wk * 7:wk * 7 + 7]) / 7)},
            "recovery": {"score": random.randint(55, 85), "zone": "moderate"},
        })

    files = {
        "steps.json": steps, "distance.json": distance, "active_energy.json": energy,
        "sleep.json": sleep, "daily_rhr.json": rhr, "weight.json": weight,
        "body_fat.json": body_fat, "exercises.json": exercises, "daily_rr.json": rr,
        "daily_skin_temp.json": skin_temp, "time_in_zones.json": zones,
        "hourly_steps.json": hourly, "hr_zones.json": hr_zones,
        "nutrition.json": nutrition, "weekly_snapshots.json": weekly,
        "meta.json": {"last_sync": datetime.now(timezone.utc).isoformat(), "generated_at": datetime.now(timezone.utc).isoformat()},
    }
    for name, data in files.items():
        (SUMMARY_DIR / name).write_text(json.dumps(data, indent=2))

    # Placeholder goals so the Goals + Momentum sections light up
    goals = [
        {"metric": "steps", "target": 12000, "current": steps[-1]["value"], "unit": "steps/day"},
        {"metric": "workouts", "target": 5, "current": sum(1 for _ in exercises), "unit": "per week"},
        {"metric": "active_cal", "target": 600, "current": round(energy[-1]["value"]), "unit": "kcal/day"},
        {"metric": "sleep", "target": 480, "current": sleep[-1]["total"], "unit": "min/night"},
        {"metric": "weight", "target": 180, "current": round(weight[-1]["value"] * 2.20462, 1), "unit": "lbs"},
    ]
    (BASE_DIR / "goals.json").write_text(json.dumps(goals, indent=2))

    print("✅ Sample data written to ./summary and ./goals.json")
    print("   Next:  python3 run_pipeline.py --skip-sync")
    print("   Then:  python3 server.py   ->  http://localhost:5000")


if __name__ == "__main__":
    main()
