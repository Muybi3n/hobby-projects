#!/usr/bin/env python3
"""
Google Health API Sync — pull Fitbit/Pixel Watch data to local JSON.
First run: authenticates via local server redirect flow (open URL on phone).
Subsequent runs: uses saved refresh token (no interaction needed).
"""

import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request, AuthorizedSession
from google.oauth2.credentials import Credentials

# ── Configuration ──────────────────────────────────────────────────────
# Everything lives inside this project folder — clone, add your OAuth
# client_secret.json, and run. Nothing is stored elsewhere.
BASE_DIR = Path(__file__).resolve().parent
CLIENT_SECRET_PATH = BASE_DIR / "client_secret.json"
TOKEN_PATH = BASE_DIR / "token.json"
DATA_DIR = BASE_DIR / "data"
SCOPES = [
    "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
    "https://www.googleapis.com/auth/googlehealth.health_metrics_and_measurements.readonly",
    "https://www.googleapis.com/auth/googlehealth.sleep.readonly",
    "https://www.googleapis.com/auth/googlehealth.nutrition.readonly",
    "https://www.googleapis.com/auth/googlehealth.profile.readonly",
    "https://www.googleapis.com/auth/googlehealth.settings.readonly",
    "https://www.googleapis.com/auth/googlehealth.ecg.readonly",
    "https://www.googleapis.com/auth/googlehealth.irn.readonly",
    "https://www.googleapis.com/auth/userinfo.profile",
]

# Data type categories determine filter field paths
INTERVAL_TYPES = {
    "active-energy-burned", "active-minutes", "active-zone-minutes",
    "steps", "distance", "activity-level", "altitude",
    "calories-in-heart-rate-zone", "floors", "sedentary-period",
    "swim-lengths-data", "time-in-heart-rate-zone", "total-calories",
}

SAMPLE_TYPES = {
    "heart-rate", "weight", "body-fat", "blood-glucose",
    "core-body-temperature", "heart-rate-variability",
    "oxygen-saturation", "respiratory-rate-sleep-summary",
    "run-vo2-max", "vo2-max", "height",
}

DAILY_TYPES = {
    "daily-heart-rate-variability", "daily-heart-rate-zones",
    "daily-oxygen-saturation", "daily-respiratory-rate",
    "daily-resting-heart-rate", "daily-sleep-temperature-derivations",
    "daily-vo2-max",
}

SESSION_TYPES = {"sleep", "exercise", "hydration-log",
                 "electrocardiogram", "irregular-rhythm-notification",
                 "nutrition-log"}

DATA_TYPES = [
    "steps", "distance", "active-energy-burned",
    "active-minutes", "active-zone-minutes",
    "weight", "body-fat",
    "sleep", "exercise",
    "daily-resting-heart-rate",
    "daily-heart-rate-variability",
    "daily-oxygen-saturation",
    "daily-respiratory-rate",
    "daily-vo2-max",
    # ── Added for richer daily picture ──
    "daily-sleep-temperature-derivations",
    "time-in-heart-rate-zone",
    "nutrition-log",
    # ── New data types (May 2026 update) ──
    "swim-lengths-data",
    "height",
    "core-body-temperature",
    "blood-glucose",
]

DATA_DIR.mkdir(parents=True, exist_ok=True)

API_BASE = "https://health.googleapis.com/v4"


# ── OAuth ──────────────────────────────────────────────────────────────
def get_authenticated_session():
    creds = None

    # Load saved token
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    # Refresh if expired
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        save_token(creds)

    # Authenticate fresh — local server redirect flow
    if not creds or not creds.valid:
        if not CLIENT_SECRET_PATH.exists():
            print("=" * 60)
            print("  FIRST-TIME SETUP REQUIRED")
            print("=" * 60)
            print()
            print("  1. Go to https://console.cloud.google.com")
            print("  2. Create a project > Enable 'Google Health API'")
            print("  3. APIs & Services > OAuth consent screen > External")
            print("     - Add scopes: ../auth/health.*")
            print("     - Add your email as a test user")
            print("  4. Credentials > Create OAuth 2.0 Client ID > Desktop app")
            print("  5. Download the JSON and save it as:")
            print(f"     {CLIENT_SECRET_PATH}")
            print()
            sys.exit(1)

        client_data = json.loads(CLIENT_SECRET_PATH.read_text())
        client_type = "web" if "web" in client_data else "installed"
        client_id = client_data[client_type]["client_id"]
        client_secret = client_data[client_type]["client_secret"]

        import requests as reqs

        # Build the authorization URL manually (no local server needed)
        params = {
            "client_id": client_id,
            "response_type": "code",
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "scope": " ".join(SCOPES),
            "redirect_uri": "http://localhost:8080",
        }
        auth_url = "https://accounts.google.com/o/oauth2/auth?" + urllib.parse.urlencode(params)

        print("=" * 60)
        print("  AUTHORIZATION REQUIRED")
        print("=" * 60)
        print()
        print("  1. Open this URL on your phone or laptop:")
        print(f"  {auth_url}")
        print()
        print("  2. Sign in with your Google account (linked to Fitbit)")
        print()
        print("  3. After authorizing, Google will redirect to")
        print("     http://localhost:8080/?code=...")
        print("     That page won't load on your phone — that's OK!")
        print()
        print("  4. Copy the FULL failed URL from your browser's")
        print("     address bar (starts with http://localhost:8080/...)")
        print("     and paste it here:")
        print()
        redirect_url = input("  Redirect URL: ").strip()

        # Extract code from URL
        parsed = urllib.parse.urlparse(redirect_url)
        qs = urllib.parse.parse_qs(parsed.query)
        code = qs.get("code", [None])[0]
        if not code:
            print("  ❌ Could not find authorization code in URL.")
            print(f"     Parsed: {qs}")
            sys.exit(1)

        # Exchange code for tokens
        tresp = reqs.post("https://oauth2.googleapis.com/token", data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": "http://localhost:8080",
            "grant_type": "authorization_code",
        })
        tresp.raise_for_status()
        tdata = tresp.json()

        creds = Credentials(
            token=tdata["access_token"],
            refresh_token=tdata.get("refresh_token"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=SCOPES,
        )
        save_token(creds)
        print("  ✅ Token saved — no further auth needed.")

    session = AuthorizedSession(creds)
    return session


def save_token(creds):
    token_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": creds.scopes,
        "expiry": creds.expiry.isoformat() if creds.expiry else None,
    }
    TOKEN_PATH.write_text(json.dumps(token_data, indent=2))
    TOKEN_PATH.chmod(0o600)


# ── Data Fetching ──────────────────────────────────────────────────────
def list_data_points(session, data_type, start_time=None, end_time=None, page_token=None):
    """Fetch data points for a given data type."""
    dt_field = data_type.replace("-", "_")

    params = {"pageSize": 10000}
    if start_time:
        # Use ISO timestamp with `>` for precise incremental sync
        rfc_start = start_time.replace("+00:00", "Z").replace("+0000", "Z")
        if "T" not in rfc_start:
            rfc_start = f"{rfc_start}T00:00:00Z"
        date_part = start_time[:10]

        if data_type in INTERVAL_TYPES:
            params["filter"] = f'{dt_field}.interval.start_time >= "{rfc_start}"'
        elif data_type in SAMPLE_TYPES:
            params["filter"] = f'{dt_field}.sample_time.physical_time >= "{rfc_start}"'
        elif data_type in SESSION_TYPES:
            if data_type == "sleep":
                params["filter"] = f'{dt_field}.interval.end_time >= "{rfc_start}"'
            else:
                params["filter"] = f'{dt_field}.interval.start_time >= "{rfc_start}"'
        elif data_type in DAILY_TYPES:
            params["filter"] = f'{dt_field}.date >= "{date_part}"'
    if page_token:
        params["pageToken"] = page_token

    url = f"{API_BASE}/users/me/dataTypes/{data_type}/dataPoints"
    resp = session.get(url, params=params)
    resp.raise_for_status()
    return resp.json()


def get_profile(session):
    resp = session.get(f"{API_BASE}/users/me/profile")
    resp.raise_for_status()
    return resp.json()


def get_identity(session):
    resp = session.get(f"{API_BASE}/users/me/identity")
    resp.raise_for_status()
    return resp.json()


def get_paired_devices(session):
    resp = session.get(f"{API_BASE}/users/me/pairedDevices")
    resp.raise_for_status()
    return resp.json()


def fetch_all(session, data_type, since=None):
    """Fetch all data points of a type, handling pagination."""
    all_points = []
    page_token = None

    while True:
        try:
            data = list_data_points(session, data_type, start_time=since, page_token=page_token)
        except Exception as e:
            # Some types (e.g. exercise) don't support filter — retry without
            if since and "400" in str(e):
                print(f"(no filter)", end=" ", flush=True)
                try:
                    data = list_data_points(session, data_type, start_time=None, page_token=page_token)
                except Exception as e2:
                    print(f"⚠ Error fetching {data_type}: {e2}")
                    break
            else:
                print(f"⚠ Error fetching {data_type}: {e}")
                break

        points = data.get("dataPoints", [])
        all_points.extend(points)

        page_token = data.get("nextPageToken")
        if not page_token or not points:
            break

        time.sleep(0.5)

    return all_points


def save_data(data_type, points):
    """Save data points to a JSON file, deduplicating by unique key."""
    type_dir = DATA_DIR / data_type
    type_dir.mkdir(parents=True, exist_ok=True)

    filepath = type_dir / "data.json"
    existing = []
    if filepath.exists():
        existing = json.loads(filepath.read_text())

    # Dedup by a unique key
    seen = set()
    for p in existing:
        key = json.dumps(p, sort_keys=True, default=str)
        seen.add(key)
    
    new_count = 0
    for p in points:
        key = json.dumps(p, sort_keys=True, default=str)
        if key not in seen:
            seen.add(key)
            existing.append(p)
            new_count += 1

    filepath.write_text(json.dumps(existing, indent=2, default=str))
    return new_count


def sync_data_type(session, data_type, since):
    """Fetch and save a single data type."""
    print(f"  📥 {data_type}...", end=" ", flush=True)

    # If this type has never been synced, do a full backfill (no since filter)
    type_dir = DATA_DIR / data_type
    never_synced = not (type_dir / "data.json").exists()
    points = fetch_all(session, data_type, since if not never_synced else None)
    if points:
        save_data(data_type, points)
        print(f"{len(points)} points" + (" (backfill)" if never_synced else ""))
    else:
        print("no new data" + (" (backfill: none found)" if never_synced else ""))


# ── Main ───────────────────────────────────────────────────────────────
def main():
    print()
    print("🚀 Google Health Sync")
    print()

    session = get_authenticated_session()

    # Get user info — profile endpoint no longer has displayName,
    # use identity endpoint instead
    try:
        identity = get_identity(session)
        uid = identity.get("legacyUserId") or identity.get("healthUserId", "unknown")
        print(f"  👤 User ID: {uid}")
    except Exception as e:
        print(f"  ⚠ Could not fetch identity: {e}")

    try:
        profile = get_profile(session)
        print(f"  🎂 Age: {profile.get('age', '?')}")
    except Exception as e:
        print(f"  ⚠ Could not fetch profile: {e}")

    try:
        devices_data = get_paired_devices(session)
        devices = devices_data.get("pairedDevices", []) if isinstance(devices_data, dict) else (devices_data if isinstance(devices_data, list) else [])
        if devices:
            print(f"  📱 Paired devices: {len(devices)}")
            for d in devices:
                print(f"     - {d.get('deviceVersion', d.get('name', 'unknown'))} ({d.get('deviceType', '')})")
    except Exception as e:
        print(f"  ⚠ Could not fetch devices: {e}")

    # Determine sync window
    state_file = DATA_DIR / ".last_sync"
    if state_file.exists() and state_file.read_text().strip():
        last_sync = state_file.read_text().strip()
        since = last_sync
        print(f"  ⏰ Syncing since: {since}")
    else:
        since = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
        print(f"  ⏰ First sync — pulling last 90 days")

    print()

    for dt in DATA_TYPES:
        sync_data_type(session, dt, since)

    now_iso = datetime.now(timezone.utc).isoformat()
    state_file.write_text(now_iso)

    print()
    print(f"  ✅ Sync complete — {now_iso}")
    print(f"  📁 Data at: {DATA_DIR}")

    # Write sync meta
    meta = {"last_sync": now_iso, "sync_time": now_iso}
    (DATA_DIR / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"  📝 Sync timestamp: {now_iso}")


if __name__ == "__main__":
    main()
