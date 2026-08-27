"""
Vercel Serverless Function Handler for Akasha Online Compiler
=============================================================
"""

import sys
import os
import io
import time
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler
from pathlib import Path

# Add api directory to sys.path so 'import akasha' resolves
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from akasha.compiler.lexer.lexer import Lexer, LexerError
from akasha.compiler.parser.parser import Parser, ParseError
from akasha.compiler.interpreter.interpreter import Interpreter
from akasha.compiler.interpreter.values import AkashaRuntimeError, ReturnSignal, _to_display_str

EXAMPLES = [
    {
        "id": "hello_world",
        "title": "01. Hello World",
        "code": """-- Hello World in Akasha
cheppu("Namaste, Akasha!")
cheppu("Welcome to the Telugu-inspired programming language.")
"""
    },
    {
        "id": "variables",
        "title": "02. Variables & Arithmetic",
        "code": """-- Variables (viluva) and Constants (sthiram)
viluva peru = "Subhash"
viluva vayasu = 22
sthiram PI = 3.14159

cheppu(f"Peru: {peru}, Vayasu: {vayasu}")

viluva a = 20
viluva b = 6
cheppu(f"a + b = {a + b}")
cheppu(f"a * b = {a * b}")
cheppu(f"a / b = {a / b}")
"""
    },
    {
        "id": "conditionals",
        "title": "03. Conditionals (okavela)",
        "code": """-- Conditional Branching
viluva marks = 85

okavela marks >= 90 {
    cheppu("Grade: A+ (Uttamam)")
} mariyu marks >= 80 {
    cheppu("Grade: A (Baga undi)")
} lekapothe {
    cheppu("Grade: Needs improvement")
}
"""
    },
    {
        "id": "functions",
        "title": "04. Recursive Fibonacci",
        "code": """-- Recursive Fibonacci in Akasha
karyam fib(n: Sankhya): Sankhya {
    okavela n <= 1 { phalitham n }
    phalitham fib(n - 1) + fib(n - 2)
}

cheppu("Fibonacci sequence (0..8):")
prathi i lo 0..9 {
    cheppu(f"  fib({i}) = {fib(i)}")
}
"""
    },
    {
        "id": "bubble_sort",
        "title": "05. Bubble Sort Algorithm",
        "code": """-- Bubble Sort Algorithm in Akasha
karyam bubble_sort(arr) {
    viluva n = parimaanam(arr)
    prathi i lo 0..n {
        prathi j lo 0..(n - i - 1) {
            okavela arr[j] > arr[j + 1] {
                viluva temp = arr[j]
                arr[j] = arr[j + 1]
                arr[j + 1] = temp
            }
        }
    }
    phalitham arr
}

viluva list_data = [64, 34, 25, 12, 22, 11, 90]
cheppu(f"Before: {list_data}")
viluva sorted_data = bubble_sort(list_data)
cheppu(f"After:  {sorted_data}")
"""
    }
]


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
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self) -> None:
        self._set_headers(200)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/api/examples", "/api/examples/"):
            self._set_headers(200)
            self.wfile.write(json.dumps({"examples": EXAMPLES}, ensure_ascii=False).encode("utf-8"))
            return

        if path in ("/api/health", "/api/health/"):
            self._set_headers(200)
            self.wfile.write(json.dumps({"status": "ok", "platform": "Vercel Serverless"}).encode("utf-8"))
            return

        self._set_headers(404)
        self.wfile.write(json.dumps({"error": "Endpoint not found"}).encode("utf-8"))

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        length = int(self.headers.get("Content-Length", 0))
        data = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

        try:
            body = json.loads(data)
        except json.JSONDecodeError:
            self._set_headers(400)
            self.wfile.write(json.dumps({"success": False, "error": "Invalid JSON"}).encode("utf-8"))
            return

        source = body.get("code", "")

        if path in ("/api/run", "/api/run/"):
            result = execute_source(source)
            self._set_headers(200)
            self.wfile.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
            return

        if path in ("/api/check", "/api/check/"):
            try:
                tokens = Lexer(source).tokenize()
                Parser(tokens).parse()
                self._set_headers(200)
                self.wfile.write(json.dumps({"success": True, "message": "Syntax valid"}).encode("utf-8"))
            except Exception as e:
                self._set_headers(200)
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))
            return

        self._set_headers(404)
        self.wfile.write(json.dumps({"error": "Endpoint not found"}).encode("utf-8"))
