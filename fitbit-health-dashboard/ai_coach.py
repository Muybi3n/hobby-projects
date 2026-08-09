#!/usr/bin/env python3
"""
AI Coach — rule-based fitness coaching engine.
Generates personalized daily coaching using actual health data.
No rest days. Every day is a training day with appropriate intensity.
Outputs coach.json compatible with the dashboard.

v2 improvements:
- Hard-coded training zone rules (data-overrides-LLM)
- Dynamic recovery score with adaptive RHR baseline
- Week-over-week trend tracking
- Habit streak tracking (steps, protein, workouts)
- Real weight-loss-pace math
"""
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import defaultdict

# ── Configuration ──────────────────────────────────────────────────────
# All paths are relative to this project folder, so the whole thing is
# portable (clone it anywhere, run it, done).
BASE_DIR = Path(__file__).resolve().parent
SUMMARY_DIR = BASE_DIR / "summary"
DATA_DIR = BASE_DIR / "data"
CONFIG_PATH = BASE_DIR / "config.json"

_DEFAULTS = {
    "target_weight_lbs": None,   # fallback: goals.json "weight" target
    "target_date": None,         # fallback: today + 90 days
    "estimated_tdee": 2800,      # used for calorie math when unknown
    "daily_deficit": 750,
    "calorie_target": None,      # fallback: tdee - deficit
    "protein_target_g": 167,
    "step_goal": 12000,          # daily step target (goals + streaks)
    "step_streak_threshold": 10000,
}


def load_config():
    cfg = dict(_DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            user_cfg = json.loads(CONFIG_PATH.read_text())
            if isinstance(user_cfg, dict):
                cfg.update({k: v for k, v in user_cfg.items() if v is not None})
        except Exception:
            pass
    # Weight target fallback: goals.json
    if not cfg["target_weight_lbs"]:
        goals_path = BASE_DIR / "goals.json"
        if goals_path.exists():
            try:
                for g in json.loads(goals_path.read_text()):
                    if g.get("metric") == "weight" and g.get("target"):
                        cfg["target_weight_lbs"] = float(g["target"])
                        break
            except Exception:
                pass
    if not cfg["target_date"]:
        cfg["target_date"] = (datetime.now(timezone.utc) + timedelta(days=90)).strftime("%Y-%m-%d")
    if not cfg["calorie_target"]:
        cfg["calorie_target"] = max(cfg["estimated_tdee"] - cfg["daily_deficit"], 1200)
    return cfg


CFG = load_config()
TARGET_WEIGHT_LBS = CFG["target_weight_lbs"]
TARGET_DATE = datetime.strptime(CFG["target_date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
ESTIMATED_TDEE = CFG["estimated_tdee"]


def load(name):
    f = SUMMARY_DIR / f"{name}.json"
    if not f.exists():
        return []
    return json.loads(f.read_text())


def safe(v, default=0):
    return v if v is not None and v != 0 else default


def calc_days_since(date_str):
    if not date_str:
        return 999
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).days
    except Exception:
        return 999


def calc_weight_loss_pace(weight_latest_lbs, all_weights_lbs):
    """Calculate actual vs required weight loss pace."""
    if not weight_latest_lbs:
        return {"pace_required_lbs_week": 0, "pace_actual_lbs_week": 0, "is_on_track": False, "message": ""}
    if not TARGET_WEIGHT_LBS or TARGET_WEIGHT_LBS >= weight_latest_lbs:
        return {"pace_required_lbs_week": 0, "pace_actual_lbs_week": 0, "is_on_track": False,
                "message": "No weight-loss target set — add one in config.json to unlock pace tracking."}
    days_to_target = max((TARGET_DATE - datetime.now(timezone.utc)).days, 1)
    weeks_to_target = max(days_to_target / 7, 0.1)
    total_to_lose = weight_latest_lbs - TARGET_WEIGHT_LBS
    pace_required = round(total_to_lose / weeks_to_target, 2)

    # Actual pace from last 14 days of weight data
    pace_actual = 0
    is_on_track = False
    if len(all_weights_lbs) >= 3:
        recent_weights = all_weights_lbs[-14:]  # last 14 days max
        if len(recent_weights) >= 3 and recent_weights[-1] < recent_weights[0]:
            days_span = min(len(recent_weights), 14)
            total_loss = recent_weights[0] - recent_weights[-1]
            pace_actual = round(total_loss / (days_span / 7), 2)
            is_on_track = pace_actual >= pace_required * 0.8  # within 80% of target

    return {
        "pace_required_lbs_week": pace_required,
        "pace_actual_lbs_week": pace_actual,
        "is_on_track": is_on_track,
        "message": (
            f"On track — losing {pace_actual} lbs/week (target: {pace_required})"
            if is_on_track
            else f"Behind pace — losing {pace_actual} lbs/week, need {pace_required} lbs/week"
        ),
    }


def build_health_context():
    """Build a structured health context for the LLM."""
    steps_data = load("steps")
    hr_data = load("heart_rate")
    rhr_data = load("daily_rhr")
    sleep_data = load("sleep")
    energy_data = load("active_energy")
    exercises_data = load("exercises")
    weight_data = load("weight")
    body_fat_data = load("body_fat")
    hourly_steps_data = load("hourly_steps")

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    days_to_target = max((TARGET_DATE - datetime.now(timezone.utc)).days, 0)

    # ── Today's raw values ──
    today_steps = max((s["value"] for s in steps_data if s["date"] == today_str), default=0)
    steps_7 = steps_data[-7:] if len(steps_data) >= 7 else steps_data
    avg_steps_7 = sum(s["value"] for s in steps_7) / max(len(steps_7), 1)

    today_energy = max((e["value"] for e in energy_data if e["date"] == today_str), default=0)
    energy_7 = energy_data[-7:] if len(energy_data) >= 7 else energy_data
    avg_energy_7 = sum(e["value"] for e in energy_7) / max(len(energy_7), 1)

    last_hr = hr_data[-1] if hr_data else None
    last_rhr = rhr_data[-1] if rhr_data else None
    last_sleep = sleep_data[-1] if sleep_data else None
    last_exercise = exercises_data[0] if exercises_data else None

    # ── Weight ──
    weight_latest_kg = weight_data[-1]["value"] if weight_data else None
    weight_latest_lbs = round(weight_latest_kg * 2.20462, 1) if weight_latest_kg else None
    weight_prev_lbs = None
    if weight_data and len(weight_data) >= 2:
        weight_prev_lbs = round(weight_data[-2]["value"] * 2.20462, 1)
    all_weights_lbs = [round(w["value"] * 2.20462, 1) for w in weight_data] if weight_data else []

    # Week-over-week weight change (7+ days ago)
    weight_week_ago_lbs = None
    if len(weight_data) >= 7:
        weight_week_ago_lbs = round(weight_data[-7]["value"] * 2.20462, 1)

    # ── Weekly trend ──
    week_over_week_weight = None
    if weight_latest_lbs and weight_week_ago_lbs:
        week_over_week_weight = round(weight_week_ago_lbs - weight_latest_lbs, 1)

    # Step trend
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    yesterday_steps = max((s["value"] for s in steps_data if s["date"] == yesterday), default=0)
    step_trend = today_steps - yesterday_steps

    # ── Workouts ──
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    recent_ex = [e for e in exercises_data if e["date"] >= week_ago]
    workout_count = len(recent_ex)
    workout_mins = sum(e.get("duration_min", 0) for e in recent_ex)
    avg_workout_mins = round(workout_mins / max(workout_count, 1))

    # Previous 7-day workout comparison
    two_weeks_ago = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%d")
    prev_week_ex = [e for e in exercises_data if two_weeks_ago <= e["date"] < week_ago]
    prev_workout_count = len(prev_week_ex)

    days_since_workout = 999
    last_workout_type = "none"
    if last_exercise:
        days_since_workout = calc_days_since(last_exercise["date"])
        last_workout_type = last_exercise.get("type", "unknown").lower()

    # ── Sleep ──
    sleep_hours = round(last_sleep["total"] / 60, 1) if last_sleep else None
    deep_sleep_min = last_sleep["deep"] if last_sleep else None
    sleep_7 = sleep_data[-7:] if sleep_data and len(sleep_data) >= 7 else []
    avg_sleep_7 = round(sum(s["total"] for s in sleep_7) / max(len(sleep_7), 1) / 60, 1) if sleep_7 else None

    # ── HR data ──
    rhr_val = last_rhr["value"] if last_rhr else None

    # Adaptive RHR baseline: average of last 7 days
    rhr_7 = [r["value"] for r in rhr_data[-7:]] if rhr_data else []
    avg_rhr_7 = round(sum(rhr_7) / max(len(rhr_7), 1)) if rhr_7 else 62

    # ── HR Zones ──
    hr_zones_data = load("hr_zones")
    hr_zones_latest = hr_zones_data[-1] if isinstance(hr_zones_data, list) and hr_zones_data else {}
    total_hr_readings = hr_zones_latest.get("total_readings", 1)
    zone2_pct = round(hr_zones_latest.get("zone2", 0) / max(total_hr_readings, 1) * 100, 1)
    zone3_pct = round(hr_zones_latest.get("zone3", 0) / max(total_hr_readings, 1) * 100, 1)

    # ── Body fat ──
    last_bf = body_fat_data[-1]["value"] if body_fat_data else None

    # ── Weight loss math ──
    pace_info = calc_weight_loss_pace(weight_latest_lbs, all_weights_lbs)

    # ── Habit streaks ──
    # Step streak
    step_streak = 0
    for i in range(min(len(steps_data), 30)):
        idx = -(i + 1)
        if steps_data[idx]["value"] >= CFG["step_streak_threshold"]:
            step_streak += 1
        else:
            break
    # Protein/calorie streak — we don't track protein directly, rely on daily deficit proxy
    # Workout streak — consecutive days with a logged workout
    workout_streak = 0
    ex_dates = sorted(set(e["date"] for e in exercises_data), reverse=True)
    for i, d in enumerate(ex_dates):
        if calc_days_since(d) == workout_streak:
            workout_streak += 1
        else:
            break

    # ── Hourly step analysis for NEAT ──
    # Find the most recent hourly data
    hourly_latest = {}
    if isinstance(hourly_steps_data, list) and hourly_steps_data:
        last_entry = hourly_steps_data[-1]
        if isinstance(last_entry, dict):
            hourly_latest = last_entry

    # ── Training zone rules (data-driven) ──
    zone_reasons = []
    forced_zone = None

    if days_since_workout >= 3:
        forced_zone = "push"
        zone_reasons.append(f"no workout in {days_since_workout} days — MUST push today")
    elif days_since_workout >= 2:
        forced_zone = "high_intensity"
        zone_reasons.append(f"2 days since last workout — time to ramp up")
    elif workout_count >= 6 and days_since_workout <= 1:
        if rhr_val and rhr_val > avg_rhr_7 + 3:
            forced_zone = "active_recovery"
            zone_reasons.append(f"RHR {rhr_val} elevated {rhr_val - avg_rhr_7}bpm above baseline — recovery needed")

    if last_sleep:
        sleep_total_h = last_sleep["total"] / 60
        if sleep_total_h < 5.0:
            forced_zone = "active_recovery"
            zone_reasons.append(f"only {sleep_total_h:.1f}h sleep — light day enforced")
        elif sleep_total_h < 6.0 and not forced_zone:
            forced_zone = "moderate"
            zone_reasons.append(f"only {sleep_total_h:.1f}h sleep — go moderate")

    if not forced_zone:
        forced_zone = "high_intensity"
        zone_reasons.append("normal recovery — push hard")

    return {
        "context_str": "",  # filled below
        "today_str": today_str,
        "today_steps": today_steps,
        "avg_steps_7": round(avg_steps_7),
        "yesterday_steps": yesterday_steps,
        "step_trend": step_trend,
        "today_energy": round(today_energy, 1),
        "avg_energy_7": round(avg_energy_7),
        "weight_latest_lbs": weight_latest_lbs,
        "weight_prev_lbs": weight_prev_lbs,
        "weight_week_ago_lbs": weight_week_ago_lbs,
        "week_over_week_weight": week_over_week_weight,
        "all_weights_lbs": all_weights_lbs,
        "last_bf": last_bf,
        "rhr_val": rhr_val,
        "avg_rhr_7": avg_rhr_7,
        "sleep_hours": sleep_hours,
        "deep_sleep_min": deep_sleep_min,
        "avg_sleep_7": avg_sleep_7,
        "workout_count": workout_count,
        "prev_workout_count": prev_workout_count,
        "avg_workout_mins": avg_workout_mins,
        "workout_mins": workout_mins,
        "days_since_workout": days_since_workout,
        "last_workout_type": last_workout_type,
        "zone2_pct": zone2_pct,
        "zone3_pct": zone3_pct,
        "days_to_target": days_to_target,
        "pace_info": pace_info,
        "step_streak": step_streak,
        "workout_streak": workout_streak,
        "forced_zone": forced_zone,
        "zone_reasons": zone_reasons,
        "hourly_latest": hourly_latest,
    }


def compute_recovery_score(ctx):
    """
    Compute recovery score dynamically.
    Adaptive RHR baseline, proportional scoring.
    """
    sleep_score = 0
    if ctx["sleep_hours"]:
        # Max 30 points for 8h sleep
        sleep_score = min(ctx["sleep_hours"] / 8 * 30, 30)
    else:
        sleep_score = 15  # Neutral

    rhr_score = 0
    rhr_val = ctx["rhr_val"]
    avg_rhr = ctx["avg_rhr_7"]
    if rhr_val is not None and avg_rhr:
        # Lower RHR = better recovery. Score drops 5 points per bpm above baseline
        rhr_diff = rhr_val - avg_rhr
        rhr_score = max(0, 30 - abs(rhr_diff) * 5)
    else:
        rhr_score = 15  # Neutral

    workout_score = min(ctx["workout_count"] * 3.5, 20)

    step_consistency = min(ctx["avg_steps_7"] / 12000 * 10, 10)

    sleep_quality_bonus = 0
    if ctx["deep_sleep_min"] and ctx["deep_sleep_min"] >= 90:
        sleep_quality_bonus = 10
    elif ctx["deep_sleep_min"] and ctx["deep_sleep_min"] >= 60:
        sleep_quality_bonus = 5

    total = round(sleep_score + rhr_score + workout_score + step_consistency + sleep_quality_bonus)
    total = max(1, min(100, total))

    if total >= 85:
        label, color = "Excellent", "green"
    elif total >= 70:
        label, color = "Good", "yellow"
    elif total >= 50:
        label, color = "Fair", "orange"
    else:
        label, color = "Needs Attention", "red"

    return total, label, color


def gen_coach():
    """Main entry point."""
    print("  ⚡ AI Coach v2 engine starting...")

    ctx = build_health_context()
    print(f"  📊 Context built for {ctx['today_str']}")

    # Build the compact context string for the LLM
    c = ctx
    pace = c["pace_info"]

    context_lines = [
        f"Today: {c['today_str']} | {c['days_to_target']} days to target ({TARGET_WEIGHT_LBS} lbs by {CFG['target_date']})",
        f"Weight: {c['weight_latest_lbs']} lbs{' (no change)' if c['weight_prev_lbs'] else ''}",
        f"Weight Δ: {'−' + str(abs(c['week_over_week_weight'])) + ' lbs/wk' if c['week_over_week_weight'] else 'N/A'} WoW",
        f"Pace: {pace['message']}",
        f"Steps: {c['today_steps']:,} today, {c['avg_steps_7']:,} 7d avg, {'up' if c['step_trend'] > 0 else 'down'} {abs(c['step_trend'])} from yesterday",
        f"Step streak: {c['step_streak']} consecutive days ≥10k steps",
        f"Active cal: {c['today_energy']} today, {c['avg_energy_7']} 7d avg",
        f"Sleep: {c['sleep_hours']}h ({c['deep_sleep_min']}m deep), 7d avg: {c['avg_sleep_7']}h",
        f"RHR: {c['rhr_val']} bpm (7d avg: {c['avg_rhr_7']})",
        f"Workouts 7d: {c['workout_count']} ({c['workout_mins']} min total, {c['avg_workout_mins']} avg), prev week: {c['prev_workout_count']}",
        f"Last workout: {c['last_workout_type']}, {c['days_since_workout']} days ago",
        f"Workout streak: {c['workout_streak']} consecutive days",
        f"HR Zone2%: {c['zone2_pct']}%, Zone3%: {c['zone3_pct']}%",
        f"Forced zone: {c['forced_zone']} — {'; '.join(c['zone_reasons'])}",
    ]
    if c["last_bf"]:
        context_lines.append(f"Body fat: {c['last_bf']}%")
    context_str = "\n".join(context_lines)
    ctx["context_str"] = context_str

    # Rule-based coach — no external LLM needed (zero cost, instant, works offline)
    coach_result = fallback_coach(ctx)
    persona = "AI Coach (Rule-based)"

    # Compute recovery score
    recovery_score, recovery_label, recovery_color = compute_recovery_score(ctx)

    # Compute goals
    goals_path = BASE_DIR / "goals.json"
    goals = []
    if goals_path.exists():
        goals_raw = json.loads(goals_path.read_text())
        for g in goals_raw if isinstance(goals_raw, list) else []:
            metric = g.get("metric", "unknown")
            target = g.get("target", 0)
            current = g.get("current", 0)
            percent = round(current / target * 100) if target > 0 else 0
            goals.append({"metric": metric, "target": target, "current": current, "percent": percent})

    # Get hourly steps
    hourly_steps_data = load("hourly_steps")
    hourly_latest = {}
    if isinstance(hourly_steps_data, list) and hourly_steps_data:
        last_entry = hourly_steps_data[-1]
        if isinstance(last_entry, dict):
            hourly_latest = last_entry

    # HR zones
    hr_zones_data = load("hr_zones")
    hr_zones_latest = hr_zones_data[-1] if isinstance(hr_zones_data, list) and hr_zones_data else {}

    coach_output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "persona": persona,
        "message": coach_result.get("message", ""),
        "encouragement": coach_result.get("encouragement", "Keep showing up."),
        "coach_tip": coach_result.get("coach_tip", ""),
        "challenge": coach_result.get("challenge", ""),
        "insights": coach_result.get("insights", [])[:8],
        "training_zone": ctx["forced_zone"],
        "focus_today": coach_result.get("focus_today", ctx["forced_zone"]),
        "estimated_deficit": coach_result.get("estimated_deficit", 750),
        "protein_focus_g": coach_result.get("protein_focus_g", 167),
        "today": ctx["today_str"],
        "today_steps": ctx["today_steps"],
        "today_energy": ctx["today_energy"],
        "rhr": ctx["rhr_val"],
        "weight_lbs": ctx["weight_latest_lbs"],
        "weight_target": TARGET_WEIGHT_LBS,
        "weight_target_date": CFG["target_date"],
        "days_to_target": ctx["days_to_target"],
        "estimated_tdee": ESTIMATED_TDEE,
        "calorie_target": CFG["calorie_target"],
        "daily_deficit": CFG["daily_deficit"],
        "protein_target_g": CFG["protein_target_g"],
        "weight_loss_pace": ctx["pace_info"]["message"],
        "pace_required_lbs_week": ctx["pace_info"]["pace_required_lbs_week"],
        "pace_actual_lbs_week": ctx["pace_info"]["pace_actual_lbs_week"],
        "is_on_track": ctx["pace_info"]["is_on_track"],
        "weight_loss_assessment": coach_result.get("weight_loss_assessment", ""),
        "sleep_minutes": round(ctx["sleep_hours"] * 60) if ctx["sleep_hours"] else None,
        "deep_sleep_minutes": ctx["deep_sleep_min"],
        "workout_count_7d": ctx["workout_count"],
        "prev_workout_count_7d": ctx["prev_workout_count"],
        "avg_workout_mins_7d": ctx["avg_workout_mins"],
        "days_since_workout": ctx["days_since_workout"],
        "last_workout_type": ctx["last_workout_type"],
        "step_streak_days": ctx["step_streak"],
        "workout_streak_days": ctx["workout_streak"],
        "week_over_week_weight": ctx["week_over_week_weight"],
        "recovery_score": recovery_score,
        "recovery_label": recovery_label,
        "recovery_color": recovery_color,
        "recovery_components": {
            "sleep_score": round(min(ctx["sleep_hours"] / 8 * 30, 30) if ctx["sleep_hours"] else 15),
            "rhr_score": round(max(0, 30 - abs((ctx["rhr_val"] or ctx["avg_rhr_7"]) - ctx["avg_rhr_7"]) * 5)),
            "workout_score": round(min(ctx["workout_count"] * 3.5, 20)),
            "step_consistency": round(min(ctx["avg_steps_7"] / 12000 * 10, 10)),
            "deep_sleep_bonus": round(10 if ctx["deep_sleep_min"] and ctx["deep_sleep_min"] >= 90 else (5 if ctx["deep_sleep_min"] and ctx["deep_sleep_min"] >= 60 else 0)),
        },
        "hourly_steps": hourly_latest,
        "hr_zones": hr_zones_latest,
        "goals": goals,
        "zone_override_reason": "; ".join(ctx["zone_reasons"]),
    }

    (SUMMARY_DIR / "coach.json").write_text(json.dumps(coach_output, indent=2))
    print(f"  ✅ AI Coach v2 written — {len(coach_output.get('message', ''))} chars coaching")
    print(f"     Training zone: {ctx['forced_zone']}")
    print(f"     Challenge: {coach_result.get('challenge', 'none')}")
    print(f"     Recovery: {recovery_score}/100 ({recovery_label})")
    print(f"     Pace: {ctx['pace_info']['message']}")
    return coach_output


def fallback_coach(ctx):
    """Rule-based coach — warm, encouraging, data-driven tone."""
    zone = ctx["forced_zone"]
    pace = ctx["pace_info"]

    # Dynamic message based on data
    parts = []
    if ctx['weight_latest_lbs']:
        parts.append(f"**{ctx['weight_latest_lbs']} lbs** this morning")
    if TARGET_WEIGHT_LBS and pace['is_on_track']:
        parts.append(f"on track losing {pace['pace_actual_lbs_week']} lbs/week")
    elif TARGET_WEIGHT_LBS:
        parts.append(f"targeting {pace['pace_required_lbs_week']} lbs/week loss")
    weight_line = " · ".join(parts)

    # Context-aware encouragement
    if ctx['days_since_workout'] >= 3:
        msg = (
            f"{weight_line}. "
            f"Been **{ctx['days_since_workout']} days** since your last workout — "
            f"even a light session today gets the momentum back. "
            f"Steps so far: **{ctx['today_steps']:,}** (avg **{ctx['avg_steps_7']:,}**). "
            f"Today's zone: **{zone}**."
        )
        enc = "A small step today is still a step forward. One workout breaks the cycle."
        tip = f"Keep it simple: 20 min of anything you enjoy. Movement first, perfection later."
    elif ctx['today_steps'] < 2000 and ctx['days_since_workout'] <= 1:
        msg = (
            f"{weight_line}. "
            f"Quiet start to the day — **{ctx['today_steps']:,}** steps so far "
            f"(7-day avg: **{ctx['avg_steps_7']:,}**). "
            f"Plenty of time to build. Zone: **{zone}**."
        )
        enc = "Momentum builds through small wins. A walk, some movement, then build from there."
        tip = "Front-load protein at breakfast (40g+) and aim for a midday walk to wake up the system."
    else:
        msg = (
            f"{weight_line}. "
            f"Steps: **{ctx['today_steps']:,}** today (avg **{ctx['avg_steps_7']:,}**). "
            f"Sleep: **{ctx['sleep_hours']}h** ({ctx['deep_sleep_min']}m deep). "
            f"Workouts: **{ctx['workout_count']}** this week. "
            f"Zone today: **{zone}**."
        )
        enc = "Consistency over intensity — showing up daily is what moves the needle."
        tip = f"Stay on top of hydration and protein today. The small habits compound."

    return {
        "message": msg,
        "encouragement": enc,
        "coach_tip": tip,
        "challenge": f"**{CFG['step_goal'] if ctx['today_steps'] < CFG['step_goal'] * 0.7 else CFG['step_goal'] + 3000}** steps · **{CFG['protein_target_g']}g** protein · move daily",
        "insights": [
            {"emoji": "📉", "text": f"Weight {ctx['weight_latest_lbs']} lbs{' (−' + str(abs(ctx['week_over_week_weight'])) + ' lbs WoW)' if ctx['week_over_week_weight'] else ''}", "type": "good" if (ctx.get('week_over_week_weight') or 0) > 0 else "warning"},
            {"emoji": "🚶", "text": f"Steps: {ctx['today_steps']:,} today ({ctx['avg_steps_7']:,} avg, streak: {ctx['step_streak']}d)", "type": "highlight"},
            {"emoji": "😴", "text": f"Sleep: {ctx['sleep_hours']}h ({ctx['deep_sleep_min']}m deep)", "type": "good" if (ctx['sleep_hours'] or 0) >= 7 else "warning"},
            {"emoji": "💪", "text": f"Workouts: {ctx['workout_count']} this week, {ctx['days_since_workout']}d since last", "type": "good" if ctx['days_since_workout'] <= 1 else "warning"},
            {"emoji": "❤️", "text": f"RHR: {ctx['rhr_val']} bpm (baseline: {ctx['avg_rhr_7']})", "type": "highlight"},
            {"emoji": "🔥", "text": f"Deficit target: {CFG['daily_deficit']} kcal/day ({pace['pace_required_lbs_week']} lbs/wk needed)", "type": "highlight"},
        ],
        "training_zone": zone,
        "focus_today": f"{'Ease back in — light movement today' if zone == 'active_recovery' else 'Protein · steps · consistency'}",
        "estimated_deficit": CFG["daily_deficit"],
        "protein_focus_g": CFG["protein_target_g"],
        "weight_loss_assessment": pace["message"],
    }


if __name__ == "__main__":
    gen_coach()
