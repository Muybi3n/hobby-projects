#!/usr/bin/env python3
"""
Standalone dashboard server for the Fitbit/Google Health dashboard.

Serves:
  /              -> dashboard.html
  /health        -> dashboard.html (alias)
  /api/coach     -> summary/coach.json
  /api/habits    -> GET list / POST log habit entries (habits.json)
  /summary/*.json -> any processed summary file
  /goals.json    -> goals file
  /config.json   -> config (never exposes client_secret.json or token.json)

Usage:
    python3 server.py            # serves on port 5000 (override with PORT=8000)
"""
import json
import os
from datetime import datetime, timezone
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", 5000))
HABITS_PATH = BASE_DIR / "habits.json"

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}

# Files that must never be served (credentials / raw tokens)
FORBIDDEN = {"client_secret.json", "token.json"}


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def log_message(self, fmt, *args):
        print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {fmt % args}")

    def _json_reply(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]

        if path in ("/", "/health"):
            return self._serve_file(BASE_DIR / "dashboard.html")

        if path == "/api/coach":
            coach = BASE_DIR / "summary" / "coach.json"
            if not coach.exists():
                return self._json_reply({"error": "Coach data not yet generated. Run: python3 ai_coach.py"}, 404)
            return self._serve_file(coach, "application/json; charset=utf-8")

        if path == "/api/habits":
            habits = []
            if HABITS_PATH.exists():
                habits = json.loads(HABITS_PATH.read_text())
            return self._json_reply(habits)

        # Static JSON under /summary/, plus goals.json
        if path.startswith("/summary/") or path in ("/goals.json",):
            rel = path.lstrip("/")
            if Path(rel).name in FORBIDDEN:
                return self._json_reply({"error": "Forbidden"}, 403)
            return self._serve_file(BASE_DIR / rel)

        return super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/habits":
            return self._json_reply({"error": "Not found"}, 404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            habit = str(payload.get("habit", "")).strip()
            if not habit:
                return self._json_reply({"error": "habit is required"}, 400)
            habits = []
            if HABITS_PATH.exists():
                habits = json.loads(HABITS_PATH.read_text())
            habits.append({
                "date": datetime.now().strftime("%Y-%m-%d"),
                "time": datetime.now().strftime("%H:%M"),
                "habit": habit,
                "note": str(payload.get("note", "")).strip(),
            })
            HABITS_PATH.write_text(json.dumps(habits, indent=2))
            return self._json_reply({"ok": True, "count": len(habits)})
        except Exception as e:
            return self._json_reply({"error": str(e)}, 400)

    def _serve_file(self, path, content_type=None):
        path = Path(path)
        if not path.is_file():
            return self._json_reply({"error": f"Not found: {path.name}"}, 404)
        if path.name in FORBIDDEN:
            return self._json_reply({"error": "Forbidden"}, 403)
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type or MIME.get(path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)


def get_lan_ip():
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


if __name__ == "__main__":
    print("=" * 52)
    print("  Fitness Dashboard Server")
    print(f"  Local:   http://localhost:{PORT}/")
    print(f"  Network: http://{get_lan_ip()}:{PORT}/  (same Wi-Fi devices)")
    print("  Stop with Ctrl+C")
    print("=" * 52)
    HTTPServer(("0.0.0.0", PORT), DashboardHandler).serve_forever()
