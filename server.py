import json
import queue
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import yaml

BASE_DIR = Path(__file__).parent.resolve()
STATIC_DIR = BASE_DIR / "static"
PROGRAM_FILE = BASE_DIR / "program.yaml"
PNG_FILE = STATIC_DIR / "speaker-bg.png"

STATIC_DIR.mkdir(exist_ok=True)

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Station Chooser</title>
  <style>
    body {
      font-family: system-ui, -apple-system, sans-serif;
      background: #0f1115;
      color: #f3f4f6;
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
    }
    .grid {
      display: flex;
      gap: 24px;
      flex-wrap: wrap;
      justify-content: center;
      padding: 24px;
    }
    a.card {
      display: block;
      width: 260px;
      padding: 28px;
      border-radius: 12px;
      background: #181c24;
      border: 1px solid #2b3240;
      color: inherit;
      text-decoration: none;
    }
    a.card:hover {
      border-color: #38bdf8;
      background: #1e2430;
    }
    h2 { margin: 0 0 8px; font-size: 1.4rem; }
    p { margin: 0; color: #9ca3af; line-height: 1.4; }
  </style>
</head>
<body>
  <div class="grid">
    <a class="card" href="/monitor">
      <h2>Monitor</h2>
      <p>Camera screenshot previews, live tally, and preset buttons.</p>
    </a>
    <a class="card" href="/program">
      <h2>Program</h2>
      <p>YAML editor, jump-to rundown, segment timers, lyrics, and overlays.</p>
    </a>
  </div>
</body>
</html>
"""

state_lock = threading.Lock()
subscribers: list[queue.Queue] = []

live_state = {
    "speaker": {"name": "", "role": "", "visible": False},
    "lyrics": {"text": "", "visible": False, "song_id": None, "slide_index": 0},
    "selected_camera_id": "cam1",
    "png_version": int(time.time()),
    "rundown": {
        "active_item_id": None,
        "started_at_ms": None,
        "completed_deltas_sec": {},
    },
}


def broadcast():
    payload = f"data: {json.dumps(live_state)}\n\n".encode("utf-8")
    dead = []
    for q in subscribers:
        try:
            q.put_nowait(payload)
        except queue.Full:
            dead.append(q)
    for q in dead:
        if q in subscribers:
            subscribers.remove(q)


class StationHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def _send_json(self, payload, status=200):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        clean_path = self.path.split("?", 1)[0]

        if clean_path == "/":
            raw = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if clean_path == "/monitor":
            self.path = "/static/monitor.html"
            return super().do_GET()

        if clean_path == "/program":
            self.path = "/static/program.html"
            return super().do_GET()

        if clean_path == "/api/program":
            raw_yaml = (
                PROGRAM_FILE.read_text(encoding="utf-8")
                if PROGRAM_FILE.exists()
                else "settings: {}\nitems: []\n"
            )
            parsed = yaml.safe_load(raw_yaml) or {"settings": {}, "items": []}
            with state_lock:
                snap = json.loads(json.dumps(live_state))
            return self._send_json({"yaml": raw_yaml, "data": parsed, "state": snap})

        if clean_path == "/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()

            q: queue.Queue = queue.Queue(maxsize=32)
            with state_lock:
                subscribers.append(q)
                initial = f"data: {json.dumps(live_state)}\n\n".encode("utf-8")
            try:
                self.wfile.write(initial)
                self.wfile.flush()
                while True:
                    msg = q.get()
                    self.wfile.write(msg)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with state_lock:
                    if q in subscribers:
                        subscribers.remove(q)
            return

        return super().do_GET()

    def do_POST(self):
        clean_path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)

        if clean_path == "/api/program":
            payload = json.loads(body.decode("utf-8"))
            if "yaml" in payload:
                parsed = yaml.safe_load(payload["yaml"])
                PROGRAM_FILE.write_text(payload["yaml"], encoding="utf-8")
                raw_yaml = payload["yaml"]
            else:
                # partial update (e.g. Monitor saving camera settings): merge into the
                # current program instead of replacing it, so the rundown isn't wiped
                current = (
                    yaml.safe_load(PROGRAM_FILE.read_text(encoding="utf-8"))
                    if PROGRAM_FILE.exists()
                    else None
                ) or {}
                parsed = {**current, **payload["data"]}
                if isinstance(current.get("settings"), dict) and isinstance(
                    payload["data"].get("settings"), dict
                ):
                    parsed["settings"] = {
                        **current["settings"],
                        **payload["data"]["settings"],
                    }
                raw_yaml = yaml.safe_dump(parsed, sort_keys=False, allow_unicode=True)
                PROGRAM_FILE.write_text(raw_yaml, encoding="utf-8")
            return self._send_json({"ok": True, "yaml": raw_yaml, "data": parsed})

        if clean_path == "/api/state":
            patch = json.loads(body.decode("utf-8"))
            with state_lock:
                for key, val in patch.items():
                    if isinstance(val, dict) and isinstance(live_state.get(key), dict):
                        live_state[key].update(val)
                    else:
                        live_state[key] = val
                broadcast()
                snap = json.loads(json.dumps(live_state))
            return self._send_json({"ok": True, "state": snap})

        if clean_path == "/api/upload-png":
            PNG_FILE.write_bytes(body)
            with state_lock:
                live_state["png_version"] = int(time.time() * 1000)
                broadcast()
                ver = live_state["png_version"]
            return self._send_json({"ok": True, "png_version": ver})

        self.send_error(404)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), StationHandler)
    print("Serving on http://0.0.0.0:8080")
    server.serve_forever()
