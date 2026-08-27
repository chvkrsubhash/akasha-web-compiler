import sys
import io
import time
import json
from http.server import BaseHTTPRequestHandler
from pathlib import Path

# Ensure api directory is in sys.path
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from akasha.compiler.lexer.lexer import Lexer, LexerError
from akasha.compiler.parser.parser import Parser, ParseError
from akasha.compiler.interpreter.interpreter import Interpreter
from akasha.compiler.interpreter.values import AkashaRuntimeError, ReturnSignal, _to_display_str


def execute_source(source: str) -> dict:
    start_time = time.perf_counter()
    stdout_buf = io.StringIO()
    old_stdout = sys.stdout
    sys.stdout = stdout_buf

    try:
        lexer = Lexer(source, "<vercel>")
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        program = parser.parse()
        interp = Interpreter()
        interp.execute(program)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": True,
            "output": stdout_buf.getvalue(),
            "error": None,
            "execution_time_ms": elapsed_ms,
        }
    except LexerError as e:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": False,
            "output": stdout_buf.getvalue(),
            "error": {"phase": "Lexer", "message": str(e)},
            "execution_time_ms": elapsed_ms,
        }
    except ParseError as e:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": False,
            "output": stdout_buf.getvalue(),
            "error": {"phase": "Parser", "message": str(e)},
            "execution_time_ms": elapsed_ms,
        }
    except AkashaRuntimeError as e:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": False,
            "output": stdout_buf.getvalue(),
            "error": {"phase": "Runtime", "message": str(e)},
            "execution_time_ms": elapsed_ms,
        }
    except ReturnSignal as r:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        out = stdout_buf.getvalue()
        if r.value is not None:
            out += f"\n[Return value]: {_to_display_str(r.value)}"
        return {
            "success": True,
            "output": out,
            "error": None,
            "execution_time_ms": elapsed_ms,
        }
    except Exception as e:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            "success": False,
            "output": stdout_buf.getvalue(),
            "error": {"phase": "System", "message": str(e)},
            "execution_time_ms": elapsed_ms,
        }
    finally:
        sys.stdout = old_stdout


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
        result = execute_source(source)
        self._set_headers(200)
        self.wfile.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
