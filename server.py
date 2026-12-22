"""FreeView TV guide server. Run: python3 server.py  ->  http://localhost:8000"""

import json
import mimetypes
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from guide.guide import build_guide
from guide.epg import load_epg
from guide.settings import SettingsError, SettingsStore
from guide.thumbs import thumbnail_png

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
MAX_BODY_BYTES = 64 * 1024
MAX_DAYS_AHEAD = 7


class App:
    def __init__(self, settings_path=ROOT / "settings.json", clock=time.time, log_requests=True):
        self.channels = load_epg()["channels"]
        self.program_ids = {p["id"] for c in self.channels for p in c["programs"]}
        self.settings = SettingsStore(settings_path)
        self.clock = clock
        self.log_requests = log_requests

    def now(self):
        return int(self.clock())

    def get_guide(self, query):
        now = self.now()
        start = _int_param(query, "start")
        hours = _int_param(query, "hours", default=3)
        if start is not None and not now - 86400 <= start <= now + MAX_DAYS_AHEAD * 86400:
            raise ValueError("start is out of range")
        return build_guide(self.channels, self.settings.load(), now, start, hours)


def _public_channel(channel):
    return {k: v for k, v in channel.items() if k != "programs"}


def _int_param(query, name, default=None):
    values = query.get(name)
    if not values:
        return default
    try:
        return int(values[0])
    except ValueError:
        raise ValueError(f"{name} must be an integer") from None


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            query = parse_qs(url.query)
            try:
                if url.path == "/api/guide":
                    return self._json(200, app.get_guide(query))
                if url.path == "/api/channels":
                    return self._json(200, [_public_channel(c) for c in app.channels])
                if url.path == "/api/settings":
                    return self._json(200, app.settings.load())
                if url.path.startswith("/api/"):
                    return self._json(404, {"error": "not found"})
                if url.path.startswith("/thumbs/"):
                    return self._thumb(url.path)
                return self._static(url.path)
            except ValueError as e:
                return self._json(400, {"error": str(e)})

        def do_PUT(self):
            if urlparse(self.path).path != "/api/settings":
                return self._json(404, {"error": "not found"})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY_BYTES:
                return self._json(413, {"error": "request too large"})
            try:
                patch = json.loads(self.rfile.read(length) or b"{}")
                return self._json(200, app.settings.update(patch))
            except (ValueError, SettingsError) as e:
                return self._json(400, {"error": str(e)})

        def _thumb(self, path):
            program_id = path[len("/thumbs/"):-len(".png")] if path.endswith(".png") else ""
            if not program_id or program_id not in app.program_ids:
                return self._json(404, {"error": "not found"})
            body = thumbnail_png(program_id)
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            self.wfile.write(body)

        def _static(self, path):
            target = (WEB_DIR / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
            if WEB_DIR not in target.parents or not target.is_file():
                return self._json(404, {"error": "not found"})
            body = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            if app.log_requests:
                sys.stderr.write(f"[server] {fmt % args}\n")

    return Handler


def create_server(app, host="127.0.0.1", port=8000):
    return ThreadingHTTPServer((host, port), make_handler(app))


def main():
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "127.0.0.1")
    server = create_server(App(), host, port)
    print(f"FreeView guide running at http://localhost:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
