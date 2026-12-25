"""
The online compiler's API. The local server and the Vercel function both call
handle(), so they cannot behave differently.

Every request is a POST with JSON. Code runs in the sandbox: no files, no
environment variables, and limits on time, memory and output.
"""

from __future__ import annotations
from typing import Any

from .. import engine
from ..compiler.lexer.lexer import LexerError
from ..language import VERSION
from ..runtime.host import SANDBOX_LIMITS

MAX_BODY = 1_000_000


def _inputs(body: dict) -> list[str]:
    given = body.get("inputs")
    if not isinstance(given, list):
        return []
    return [str(line)[:10_000] for line in given[:200]]


def _seed(body: dict) -> int:
    seed = body.get("seed")
    return seed if type(seed) is int and 0 <= seed < 2 ** 53 else 0


def handle(path: str, body: Any) -> tuple[int, dict[str, Any]]:
    action = path.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
    if action == "health":
        return 200, {"status": "ok", "version": VERSION, "seconds": SANDBOX_LIMITS.seconds}
    if action not in ("run", "check", "trace", "bytecode", "format"):
        return 404, {"error": {"message": "Not found"}}
    if not isinstance(body, dict) or not isinstance(body.get("code"), str):
        return 400, {"error": {"message": "Send JSON with a 'code' text"}}
    code = body["code"]
    if action == "run":
        return 200, engine.run(code, _inputs(body), _seed(body))
    if action == "trace":
        return 200, engine.trace(code, _inputs(body), _seed(body))
    if action == "bytecode":
        return 200, engine.bytecode(code)
    if action == "check":
        return 200, {"problems": engine.check(code)}
    if len(code) > engine.MAX_SOURCE:
        return 200, {"code": code}
    try:
        return 200, {"code": engine.format_source(code)}
    except LexerError as e:
        return 200, {"code": code, "error": engine.error_info(e, code)}
