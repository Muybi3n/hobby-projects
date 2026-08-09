#!/usr/bin/env python3
"""Pre-process raw Fitbit data into lightweight daily summaries for the dashboard."""
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "summary"

# Only process days on/after this date. Lower it (e.g. "2020-01-01") if you
# want to backfill older history, or raise it to speed up processing.
PROCESS_START = "2026-01-01"

def load_points(dt_name):
    f = DATA_DIR / dt_name / "data.json"
    if not f.exists():
        return []
    return json.loads(f.read_text())

def safe_int(v):
    try: return int(v)
    except: return 0

def safe_float(v):
    try: return float(v)
    except: return 0.0

def get_date_from_interval(pt, prefix):
    """Get YYYY-MM-DD from an interval data point."""
    field = pt.get(prefix, {})
    interval = field.get("interval", {})
    cs = interval.get("civilStartTime", {})
    d = cs.get("date", {})
    if d.get("year"):
        return f"{d['year']}-{d['month']:02d}-{d['day']:02d}"
    # Fallback: parse startTime
    st = interval.get("startTime", "")
    if st:
        return st[:10]
    return None

def get_date_from_sample(pt, prefix):
    """Get YYYY-MM-DD from a sample data point."""
    field = pt.get(prefix, {})
    st = field.get("sampleTime", {})
    ct = st.get("civilTime", {})
    d = ct.get("date", {})
    if d.get("year"):
        return f"{d['year']}-{d['month']:02d}-{d['day']:02d}"
    pt = st.get("physicalTime", "")
    if pt:
        return pt[:10]
    return None

def get_date_from_daily(pt, prefix):
    """Get YYYY-MM-DD from a daily data point."""
    field = pt.get(prefix, {})
    d = field.get("date", {})
    if d.get("year"):
        return f"{d['year']}-{d['month']:02d}-{d['day']:02d}"
    return None

def process_steps():
    pts = load_points("steps")
    daily = defaultdict(int)
    for pt in pts:
        date = get_date_from_interval(pt, "steps")
        if date:
            daily[date] += safe_int(pt.get("steps", {}).get("count", 0))
    return [{"date": d, "value": v} for d, v in sorted(daily.items())]

def process_distance():
    pts = load_points("distance")
    daily = defaultdict(float)
    for pt in pts:
        date = get_date_from_interval(pt, "distance")
        if date:
            daily[date] += safe_float(pt.get("distance", {}).get("millimeters", 0)) / 1000  # meters
    return [{"date": d, "value": round(v, 1)} for d, v in sorted(daily.items())]

def process_hr():
    pts = load_points("heart-rate")
    daily = defaultdict(list)
    for pt in pts:
        date = get_date_from_sample(pt, "heartRate")
        bpm = safe_int(pt.get("heartRate", {}).get("beatsPerMinute", 0))
        if date and bpm > 30:
            daily[date].append(bpm)
    result = []
    for date, bpms in sorted(daily.items()):
        result.append({
            "date": date,
            "avg": round(sum(bpms) / len(bpms), 1),
            "min": min(bpms),
            "max": max(bpms),
            "count": len(bpms),
        })
    return result

def process_active_energy():
    pts = load_points("active-energy-burned")
    daily = defaultdict(float)
    for pt in pts:
        date = get_date_from_interval(pt, "activeEnergyBurned")
        if date:
            daily[date] += safe_float(pt.get("activeEnergyBurned", {}).get("kcal", 0))
    return [{"date": d, "value": round(v, 1)} for d, v in sorted(daily.items())]

def process_active_minutes():
    pts = load_points("active-minutes")
    daily = defaultdict(int)
    for pt in pts:
        date = get_date_from_interval(pt, "activeMinutes")
        if date:
            daily[date] += safe_int(pt.get("activeMinutes", {}).get("durationSeconds", 0)) // 60
    return [{"date": d, "value": v} for d, v in sorted(daily.items())]

def process_sleep():
    pts = load_points("sleep")
    daily = {}
    for pt in pts:
        date = None
        interval = pt.get("sleep", {}).get("interval", {})
        st = interval.get("startTime", "")
        if st:
            date = st[:10]
        if not date:
            continue
        sd = interval.get("startTime", "")
        ed = interval.get("endTime", "")
        dur_mins = 0
        if sd and ed:
            try:
                start = datetime.fromisoformat(sd.replace("Z", "+00:00"))
                end = datetime.fromisoformat(ed.replace("Z", "+00:00"))
                dur_mins = (end - start).total_seconds() / 60
            except:
                pass
        # Get stages
        stages = pt.get("sleep", {}).get("stages", [])
        deep = sum((datetime.fromisoformat(s["endTime"].replace("Z", "+00:00")) - datetime.fromisoformat(s["startTime"].replace("Z", "+00:00"))).total_seconds() / 60
                   for s in stages if s.get("type") == "DEEP" and "startTime" in s and "endTime" in s)
        light = sum((datetime.fromisoformat(s["endTime"].replace("Z", "+00:00")) - datetime.fromisoformat(s["startTime"].replace("Z", "+00:00"))).total_seconds() / 60
                    for s in stages if s.get("type") == "LIGHT" and "startTime" in s and "endTime" in s)
        rem = sum((datetime.fromisoformat(s["endTime"].replace("Z", "+00:00")) - datetime.fromisoformat(s["startTime"].replace("Z", "+00:00"))).total_seconds() / 60
                  for s in stages if s.get("type") == "REM" and "startTime" in s and "endTime" in s)
        awake = sum((datetime.fromisoformat(s["endTime"].replace("Z", "+00:00")) - datetime.fromisoformat(s["startTime"].replace("Z", "+00:00"))).total_seconds() / 60
                    for s in stages if s.get("type") == "AWAKE" and "startTime" in s and "endTime" in s)
        daily[date] = {"total": round(dur_mins), "deep": round(deep), "light": round(light), "rem": round(rem), "awake": round(awake)}
    return [{"date": d, **v} for d, v in sorted(daily.items())]

def process_weight():
    pts = load_points("weight")
    daily = {}
    for pt in pts:
        date = get_date_from_sample(pt, "weight")
        kg = safe_float(pt.get("weight", {}).get("weightGrams", 0)) / 1000
        if date and kg > 30:
            daily[date] = round(kg, 1)
    return [{"date": d, "value": v} for d, v in sorted(daily.items())]

def process_body_fat():
    pts = load_points("body-fat")
    daily = {}
    for pt in pts:
        date = get_date_from_sample(pt, "bodyFat")
        pct = safe_float(pt.get("bodyFat", {}).get("percentage", 0))
        if date and pct > 0:
            daily[date] = round(pct, 1)
    return [{"date": d, "value": v} for d, v in sorted(daily.items())]

def process_daily_rhr():
    pts = load_points("daily-resting-heart-rate")
    result = []
    for pt in pts:
        date = get_date_from_daily(pt, "dailyRestingHeartRate")
        bpm = safe_int(pt.get("dailyRestingHeartRate", {}).get("beatsPerMinute", 0))
        if date and bpm > 30:
            result.append({"date": date, "value": bpm})
    return sorted(result, key=lambda x: x["date"])

def process_daily_hrv():
    pts = load_points("daily-heart-rate-variability")
    result = []
    for pt in pts:
        date = get_date_from_daily(pt, "dailyHeartRateVariability")
        ms = safe_int(pt.get("dailyHeartRateVariability", {}).get("milliseconds", 0))
        if date and ms > 0:
            result.append({"date": date, "value": ms})
    return sorted(result, key=lambda x: x["date"])

def process_daily_spo2():
    pts = load_points("daily-oxygen-saturation")
    result = []
    for pt in pts:
        date = get_date_from_daily(pt, "dailyOxygenSaturation")
        pct = safe_float(pt.get("dailyOxygenSaturation", {}).get("oxygenSaturationPercentage", 0))
        if date and pct > 0:
            result.append({"date": date, "value": round(pct, 1)})
    return sorted(result, key=lambda x: x["date"])

def process_daily_rr():
    pts = load_points("daily-respiratory-rate")
    result = []
    for pt in pts:
        date = get_date_from_daily(pt, "dailyRespiratoryRate")
        rr = safe_float(pt.get("dailyRespiratoryRate", {}).get("breathsPerMinute", 0))
        if date and rr > 0:
            result.append({"date": date, "value": round(rr, 1)})
    return sorted(result, key=lambda x: x["date"])

def process_exercises():
    pts = load_points("exercise")
    result = []
    for pt in pts:
        ex = pt.get("exercise", {})
        interval = ex.get("interval", {})
        sd = interval.get("startTime", "")
        ms = ex.get("metricsSummary", {})
        result.append({
            "date": sd[:10] if sd else "",
            "time": sd[11:19] if sd else "",
            "type": ex.get("exerciseType", "?"),
            "duration_min": round((datetime.fromisoformat(interval.get("endTime", sd).replace("Z", "+00:00")) - datetime.fromisoformat(sd.replace("Z", "+00:00"))).total_seconds() / 60, 0) if sd and interval.get("endTime") else 0,
            "calories": safe_int(ms.get("caloriesKcal", 0)),
            "distance_m": safe_float(ms.get("distanceMillimeters", 0)) / 1000,
            "steps": safe_int(ms.get("steps", 0)),
            "avg_hr": safe_int(ms.get("averageHeartRateBpm", 0)),
            "max_hr": safe_int(ms.get("maxHeartRateBpm", 0)),
        })
    return sorted(result, key=lambda x: x["date"] + " " + x["time"], reverse=True)

def process_hourly_steps():
    """Group step intervals by date + hour, zero-filling all 24 slots per date."""
    pts = load_points("steps")
    date_hour = defaultdict(int)
    for pt in pts:
        interval = pt.get("steps", {}).get("interval", {})
        st = interval.get("startTime", "")
        if not st:
            continue
        date = st[:10]
        if date < PROCESS_START:
            continue
        try:
            hour = int(st[11:13])
        except (ValueError, IndexError):
            continue
        count = safe_int(pt.get("steps", {}).get("count", 0))
        date_hour[(date, hour)] += count

    # Collect all dates seen
    dates = sorted({d for d, _ in date_hour})
    result = []
    for date in dates:
        for h in range(24):
            result.append({
                "date": date,
                "hour": h,
                "value": date_hour.get((date, h), 0),
            })
    return result


def process_floors():
    pts = load_points("floors")
    daily = defaultdict(int)
    for pt in pts:
        date = get_date_from_interval(pt, "floors")
        if date:
            daily[date] += safe_int(pt.get("floors", {}).get("count", 0))
    return [{"date": d, "value": v} for d, v in sorted(daily.items())]

def process_total_calories():
    pts = load_points("total-calories")
    daily = defaultdict(float)
    for pt in pts:
        date = get_date_from_interval(pt, "totalCalories")
        if date:
            daily[date] += safe_float(pt.get("totalCalories", {}).get("kcal", 0))
    return [{"date": d, "value": round(v, 1)} for d, v in sorted(daily.items())]


def process_nutrition():
    """Process nutrition/food log data from Fitbit."""
    pts = load_points("nutrition-log")
    daily = []
    for pt in pts:
        nl = pt.get("nutritionLog", {})
        date = None
        interval = nl.get("interval", {})
        cs = interval.get("civilStartTime", {})
        d = cs.get("date", {})
        if d.get("year"):
            date = f"{d['year']}-{d['month']:02d}-{d['day']:02d}"
        if not date:
            st = interval.get("startTime", "")
            if st:
                date = st[:10]
        if not date:
            continue

        # Map mealType
        meal_type = nl.get("mealType", "")
        meal_map = {
            "BREAKFAST": "breakfast", "LUNCH": "lunch",
            "DINNER": "dinner", "SNACK": "snack"
        }
        meal = meal_map.get(meal_type, meal_type.lower())

        # Calories & macros
        energy = nl.get("energy", {})
        calories = safe_int(energy.get("kcal", 0))
        carbs = safe_float(nl.get("totalCarbohydrate", {}).get("grams", 0))
        fat = safe_float(nl.get("totalFat", {}).get("grams", 0))

        # Protein from nutrients array
        protein = 0.0
        for n in nl.get("nutrients", []):
            if n.get("nutrient") == "PROTEIN":
                protein += safe_float(n.get("quantity", {}).get("grams", 0))

        food_name = nl.get("foodDisplayName", "")
        serving_amount = safe_float(nl.get("serving", {}).get("amount", 1))

        daily.append({
            "date": date,
            "meal": meal,
            "food": food_name,
            "calories": calories,
            "protein_g": round(protein, 1),
            "carbs_g": round(carbs, 1),
            "fat_g": round(fat, 1),
            "servings": serving_amount,
        })
    return sorted(daily, key=lambda x: x["date"])


def process_calories_by_zone():
    """Calories burned in each heart-rate zone."""
    pts = load_points("calories-in-heart-rate-zone")
    daily = defaultdict(lambda: {"total": 0})
    for pt in pts:
        date = get_date_from_interval(pt, "caloriesInHeartRateZone")
        if not date:
            continue
        cal_data = pt.get("caloriesInHeartRateZone", {})
        kcal = safe_float(cal_data.get("kcal", 0))
        zone = cal_data.get("zone", "unknown")
        daily[date]["total"] += kcal
        daily[date][zone] = daily[date].get(zone, 0) + kcal
    result = []
    for d in sorted(daily):
        row = {"date": d, **{k: round(v, 1) for k, v in daily[d].items()}}
        result.append(row)
    return result

def process_time_in_zones():
    """Time spent in each heart-rate zone (from interval duration + zone type)."""
    pts = load_points("time-in-heart-rate-zone")
    daily = defaultdict(lambda: {"total_sec": 0})
    for pt in pts:
        tz = pt.get("timeInHeartRateZone", {})
        interval = tz.get("interval", {})
        sd = interval.get("startTime", "")
        ed = interval.get("endTime", "")
        if not sd or not ed:
            continue
        date = sd[:10]
        try:
            sec = (datetime.fromisoformat(ed.replace("Z", "+00:00")) -
                   datetime.fromisoformat(sd.replace("Z", "+00:00"))).total_seconds()
        except:
            continue
        zone = tz.get("heartRateZoneType", "unknown").lower().replace(" ", "_")
        daily[date]["total_sec"] += sec
        daily[date][zone] = daily[date].get(zone, 0) + sec
    result = []
    for d in sorted(daily):
        row = {"date": d, "total_min": round(daily[d]["total_sec"] / 60, 1)}
        row.update({k: round(v / 60, 1) for k, v in daily[d].items() if k not in ("total_sec",)})
        result.append(row)
    return result

def process_daily_hr_zones():
    """Structured daily heart-rate zone summary from Fitbit."""
    pts = load_points("daily-heart-rate-zones")
    result = []
    for pt in pts:
        date = get_date_from_daily(pt, "dailyHeartRateZones")
        if not date:
            continue
        zones = pt.get("dailyHeartRateZones", {}).get("heartRateZones", [])
        row = {"date": date}
        for z in zones:
            zone_name = z.get("zone", "unknown").lower().replace(" ", "_")
            row[f"{zone_name}_min"] = safe_int(z.get("minutesActive", 0))
            row[f"{zone_name}_cal"] = safe_int(z.get("calories", 0))
        result.append(row)
    return sorted(result, key=lambda x: x["date"])

def process_daily_skin_temp():
    """Daily sleep temperature derivations (skin temp)."""
    pts = load_points("daily-sleep-temperature-derivations")
    result = []
    for pt in pts:
        temp = pt.get("dailySleepTemperatureDerivations", {})
        d = temp.get("date", {})
        year = d.get("year")
        month = d.get("month")
        day = d.get("day")
        if not year:
            continue
        date = f"{year}-{month:02d}-{day:02d}"
        row = {"date": date}
        if "nightlyTemperatureCelsius" in temp:
            row["nightly_c"] = round(safe_float(temp["nightlyTemperatureCelsius"]), 2)
        if "baselineTemperatureCelsius" in temp:
            row["baseline_c"] = round(safe_float(temp["baselineTemperatureCelsius"]), 2)
        if "relativeNightlyStddev30dCelsius" in temp:
            row["stddev_c"] = round(safe_float(temp["relativeNightlyStddev30dCelsius"]), 3)
        result.append(row)
    return sorted(result, key=lambda x: x["date"])

def process_hr_zones():
    """Group heart-rate readings by date into HR zones."""
    pts = load_points("heart-rate")
    # date -> {zone_counts, bpms_list}
    date_data = defaultdict(lambda: {"z1": 0, "z2": 0, "z3": 0, "z4": 0, "z5": 0, "bpms": []})
    for pt in pts:
        st = pt.get("heartRate", {}).get("sampleTime", {}).get("physicalTime", "")
        if not st:
            continue
        date = st[:10]
        if date < PROCESS_START:
            continue
        bpm = safe_int(pt.get("heartRate", {}).get("beatsPerMinute", 0))
        if bpm <= 30:
            continue
        dd = date_data[date]
        dd["bpms"].append(bpm)
        if bpm < 100:
            dd["z1"] += 1
        elif bpm < 120:
            dd["z2"] += 1
        elif bpm < 140:
            dd["z3"] += 1
        elif bpm < 160:
            dd["z4"] += 1
        else:
            dd["z5"] += 1

    result = []
    for date in sorted(date_data):
        dd = date_data[date]
        total = len(dd["bpms"])
        if total == 0:
            continue
        avg_bpm = round(sum(dd["bpms"]) / total, 1)
        result.append({
            "date": date,
            "total_readings": total,
            "zone1": dd["z1"],
            "zone2": dd["z2"],
            "zone3": dd["z3"],
            "zone4": dd["z4"],
            "zone5": dd["z5"],
            "avg_bpm": avg_bpm,
        })
    return result


def process_latest():
    """Get today's latest stats."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    steps = [s for s in process_steps() if s["date"] == today]
    hr = [h for h in process_hr() if h["date"] == today]
    energy = [e for e in process_active_energy() if e["date"] == today]
    return {
        "today": today,
        "steps": steps[-1]["value"] if steps else 0,
        "heart_rate_avg": hr[-1]["avg"] if hr else 0,
        "heart_rate_min": hr[-1]["min"] if hr else 0,
        "heart_rate_max": hr[-1]["max"] if hr else 0,
        "heart_rate_count": sum(h["count"] for h in hr),
        "active_calories": energy[-1]["value"] if energy else 0,
    }

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    processors = {
        "steps": process_steps,
        "distance": process_distance,
        "heart_rate": process_hr,
        "active_energy": process_active_energy,
        "active_minutes": process_active_minutes,
        "sleep": process_sleep,
        "weight": process_weight,
        "body_fat": process_body_fat,
        "daily_rhr": process_daily_rhr,
        "daily_hrv": process_daily_hrv,
        "daily_spo2": process_daily_spo2,
        "daily_rr": process_daily_rr,
        "exercises": process_exercises,
        "hourly_steps": process_hourly_steps,
        "hr_zones": process_hr_zones,
        # ── New data types ──
        "daily_skin_temp": process_daily_skin_temp,
        "time_in_zones": process_time_in_zones,
        # ── Just enabled ──
        "total_calories": process_total_calories,
        "nutrition": process_nutrition,
    }

    summary = {}
    for name, fn in processors.items():
        print(f"  Processing {name}...", end=" ", flush=True)
        data = fn()
        (OUTPUT_DIR / f"{name}.json").write_text(json.dumps(data, indent=2))
        print(f"{len(data)} entries")

    # Latest stats
    latest = process_latest()
    (OUTPUT_DIR / "latest.json").write_text(json.dumps(latest, indent=2))
    print(f"  Latest: {latest}")

    # Metadata
    sync_meta = {}
    sync_meta_path = DATA_DIR / "meta.json"
    if sync_meta_path.exists():
        try: sync_meta = json.loads(sync_meta_path.read_text())
        except: pass
    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "last_sync": sync_meta.get("last_sync", "unknown"),
        "sync_time": sync_meta.get("sync_time", "unknown"),
        "data_dir": str(DATA_DIR),
    }
    (OUTPUT_DIR / "meta.json").write_text(json.dumps(meta, indent=2))

    print(f"\n✅ Summaries written to {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
