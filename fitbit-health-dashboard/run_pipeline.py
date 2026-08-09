#!/usr/bin/env python3
"""
run_pipeline.py — one command that keeps your dashboard fresh.

Chain: sync (Google Health) -> process (daily summaries) -> coach (coach.json)

Usage:
    python3 run_pipeline.py            # full run (requires OAuth setup)
    python3 run_pipeline.py --skip-sync  # process + coach only (e.g. demo mode)

Schedule it with cron / Task Scheduler (see README "Automatic Updates")
and your dashboard will always show yesterday's completed data.
"""
import argparse
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PY = sys.executable


def step(name, *args):
    print(f"\n── {name} ──")
    subprocess.run([PY, *args], cwd=BASE_DIR, check=True)


def main():
    parser = argparse.ArgumentParser(description="Sync, process and coach in one command.")
    parser.add_argument("--skip-sync", action="store_true", help="skip the Google Health sync (use existing raw data)")
    args = parser.parse_args()

    if not args.skip_sync:
        if not (BASE_DIR / "client_secret.json").exists():
            print("⚠️  No client_secret.json found — skipping sync.")
            print("    Set up Google Cloud OAuth first (see README), or use --skip-sync with sample data.")
        else:
            step("1/3 Sync (Google Health API)", "sync_health.py")
        step("2/3 Process daily summaries", "process_summary.py")
    else:
        # In --skip-sync mode only re-process if raw data actually exists.
        # (The sample-data demo writes summaries directly, so processing
        # would wipe them.)
        raw = list((BASE_DIR / "data").glob("*/data.json")) if (BASE_DIR / "data").exists() else []
        if raw:
            step("2/3 Process daily summaries", "process_summary.py")
        else:
            print("ℹ️  No raw data found — keeping existing summaries as-is.")

    step("3/3 Generate coaching", "ai_coach.py")

    print("\n✅ Done. Start the dashboard with: python3 server.py")


if __name__ == "__main__":
    main()
