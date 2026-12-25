"""The Vercel function behind /api/run, /api/check and the rest."""

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from akasha.web.api import MAX_BODY, handle


class handler(BaseHTTPRequestHandler):
    def _reply(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8", errors="replace")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply(*handle("/api/health", {}))

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = -1
        if not 0 <= size <= MAX_BODY:
            return self._reply(413, {"error": {"message": "That is too much text"}})
        try:
            body = json.loads(self.rfile.read(size) or b"{}")
        except (ValueError, RecursionError):
            return self._reply(400, {"error": {"message": "That was not valid JSON"}})
        self._reply(*handle(self.path if "action=" not in self.path else self.path.split("action=")[1].split("&")[0], body))
