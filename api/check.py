import sys
import json
from http.server import BaseHTTPRequestHandler
from pathlib import Path

# Ensure api directory is in sys.path
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from akasha.compiler.lexer.lexer import Lexer
from akasha.compiler.parser.parser import Parser


class handler(BaseHTTPRequestHandler):
    def _set_headers(self, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self) -> None:
        self._set_headers(200)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        data = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

        try:
            body = json.loads(data)
        except json.JSONDecodeError:
            self._set_headers(400)
            self.wfile.write(json.dumps({"success": False, "error": "Invalid JSON"}).encode("utf-8"))
            return

        source = body.get("code", "")
        try:
            tokens = Lexer(source).tokenize()
            Parser(tokens).parse()
            self._set_headers(200)
            self.wfile.write(json.dumps({"success": True, "message": "Syntax valid"}).encode("utf-8"))
        except Exception as e:
            self._set_headers(200)
            self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))
