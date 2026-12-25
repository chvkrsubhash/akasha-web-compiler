"""
The one place that turns Akasha source into results. The command line, Studio,
the local web compiler and the online compiler all call these functions.

    run(source)        run it and collect the output
    check(source)      errors and warnings for an editor
    trace(source)      run it and record every step, for the step-by-step viewer
    bytecode(source)   the compiled instructions
    format_source(source)
"""

from __future__ import annotations
import io
import time
from pathlib import Path
from typing import Any, Optional

from .compiler.bytecode.compiler import BytecodeCompiler, Names
from .compiler.bytecode.opcodes import Code, OpCode
from .compiler.bytecode.serializer import describe
from .compiler.formatter import format_source
from .compiler.lexer.lexer import Lexer, LexerError
from .compiler.parser.parser import ParseError, Parser
from .runtime import modules
from .runtime.errors import AkashaRuntimeError, InputNeeded, LimitReached
from .runtime.host import Host, Limits, SandboxHost
from .runtime.values import Cell, Function, preview, type_name
from .runtime.vm import AkashaVM, Frame, _MISSING

MAX_SOURCE = 200_000
SOURCE_SUFFIXES = (".akasha", ".aka")

__all__ = ["run", "check", "trace", "bytecode", "format_source", "compile_source",
           "compile_file", "file_loader", "error_info"]


# ── Compiling ────────────────────────────────────────────────────────────────

def compile_source(source: str, filename: str = "<akasha>", names: Optional[Names] = None,
                   debug: bool = False) -> Code:
    """Raises LexerError, ParseError or AkashaCompileError."""
    program = Parser(Lexer(source, filename).tokenize()).parse()
    return BytecodeCompiler(filename, names, debug).compile(program)


def file_loader(name: str, importer: str) -> Optional[Code]:
    """Find an imported .akasha file next to the file that imports it."""
    folder = Path(importer).parent if not importer.startswith("<") else Path.cwd()
    path = (folder / name).resolve()
    if not path.is_file():
        return None
    return compile_source(path.read_text(encoding="utf-8"), str(path))


def compile_file(path: str | Path, bundle: bool = True) -> Code:
    """Compile a file, and with bundle=True include the files it imports."""
    path = Path(path).resolve()
    code = compile_source(path.read_text(encoding="utf-8"), str(path))
    if bundle:
        found: dict[str, Code] = {}
        _bundle(code, found)
        for module in found.values():
            module.filename = Path(module.filename).name
        code.modules = found
        code.filename = path.name
        _rename(code, path.name)
    return code


def _bundle(code: Code, found: dict[str, Code]) -> None:
    for request in _imports(code):
        name, wanted, is_path = request
        if not is_path and (name in modules.MODULES or (len(wanted) == 1 and wanted[0] in modules.MODULES)):
            continue
        key = name if name.endswith(SOURCE_SUFFIXES) else name + ".akasha"
        module = file_loader(key, code.filename)
        if module is None:
            raise AkashaRuntimeError(f"Module '{name}' was not found next to {Path(code.filename).name}")
        if key in found:
            if found[key].filename != module.filename:
                raise AkashaRuntimeError(f"Two different files are both imported as '{name}'. Rename one of them")
            continue
        found[key] = module
        _bundle(module, found)


def _imports(code: Code) -> list[tuple]:
    out = [code.constants[i.arg] for i in code.instructions if i.opcode is OpCode.IMPORT]
    for c in code.constants:
        if type(c) is Code:
            out += _imports(c)
    return out


def _rename(code: Code, filename: str) -> None:
    """Keep folder names from the author's computer out of the .akb file."""
    code.filename = filename
    for c in code.constants:
        if type(c) is Code:
            _rename(c, filename)
    for module in code.modules.values():
        _rename(module, module.filename)


# ── Errors as plain data ─────────────────────────────────────────────────────

def error_info(error: Exception, source: str = "") -> dict[str, Any]:
    """An error in the shape every editor uses."""
    if isinstance(error, LexerError):
        phase = "Lexer"
    elif isinstance(error, ParseError):
        phase = "Parser"
    elif isinstance(error, AkashaRuntimeError):
        phase = error.phase
    elif isinstance(error, RecursionError):
        return {"phase": "Parser", "message": "This code is nested too deeply", "line": 1, "col": 1,
                "text": "This code is nested too deeply", "length": 1, "hint": "", "calls": []}
    else:
        # A bug in Akasha itself. Say so instead of blaming the program.
        return {"phase": "Internal", "message": f"Akasha hit an internal problem ({type(error).__name__})",
                "text": f"Internal problem: {type(error).__name__}: {error}", "line": 0, "col": 0,
                "length": 1, "hint": "", "calls": []}
    length = 1
    token = getattr(error, "token", None)
    if token is not None and token.line == token.end_line:
        length = max(1, len(token.value))
    elif source and error.line:
        length = _word_length(source, error.line, error.col)
    return {
        "phase": phase, "message": error.message, "line": error.line, "col": error.col,
        "length": length, "hint": getattr(error, "suggestion", ""), "text": str(error).strip(),
        "calls": [{"name": n, "line": line} for n, line in getattr(error, "trace", [])[:20]],
    }


def _word_length(source: str, line: int, col: int) -> int:
    lines = source.split("\n")
    if not 1 <= line <= len(lines):
        return 1
    rest = lines[line - 1][max(col - 1, 0):]
    n = 0
    while n < len(rest) and (rest[n].isalnum() or rest[n] == "_"):
        n += 1
    return max(n, 1)


def _too_long(source: Any) -> Optional[dict]:
    if not isinstance(source, str) or len(source) > MAX_SOURCE:
        return {"phase": "Limit", "message": f"Programs can be up to {MAX_SOURCE:,} characters", "text": "",
                "line": 0, "col": 0, "length": 1, "hint": "", "calls": []}
    return None


# ── Running ──────────────────────────────────────────────────────────────────

def run(source: str, inputs: Optional[list[str]] = None, seed: Optional[int] = None,
        limits: Optional[Limits] = None, filename: str = "<akasha>") -> dict[str, Any]:
    """
    Run code from anyone: no files, no environment, and firm limits.

    When the program asks for more input than it was given, 'needs_input' holds
    the question. Call again with the answer added to inputs, and the same seed.
    """
    out = io.StringIO()
    started = time.perf_counter()
    result: dict[str, Any] = {"success": False, "error": None, "needs_input": None}
    error = _too_long(source)
    if error is None:
        try:
            code = compile_source(source, filename)
            AkashaVM(host=SandboxHost(out, inputs, limits, seed)).execute(code)
            result["success"] = True
        except InputNeeded as e:
            result["success"] = True
            result["needs_input"] = e.prompt
        except Exception as e:
            error = error_info(e, source)
    result["error"] = error
    result["output"] = out.getvalue()
    result["execution_time_ms"] = round((time.perf_counter() - started) * 1000, 2)
    return result


def check(source: str, filename: str = "<akasha>") -> list[dict[str, Any]]:
    """Every problem an editor should underline, errors first."""
    too_long = _too_long(source)
    if too_long:
        return [{**too_long, "severity": "error"}]
    try:
        tokens = Lexer(source, filename).tokenize()
        program, errors = Parser(tokens).parse_all_errors()
    except (LexerError, ParseError) as e:
        return [{**error_info(e, source), "severity": "error"}]
    except RecursionError:
        return [{"severity": "error", "message": "This code is nested too deeply", "line": 1, "col": 1,
                 "length": 1, "hint": "", "phase": "Parser", "text": "", "calls": []}]
    problems = [{**error_info(e, source), "severity": "error"} for e in errors]
    if problems:
        return problems
    compiler = BytecodeCompiler(filename)
    try:
        compiler.compile(program)
    except AkashaRuntimeError as e:
        problems.append({**error_info(e, source), "severity": "error"})
    problems += [{"severity": "warning", "phase": "Check", "message": w.message, "line": w.line,
                  "col": w.col, "length": w.length, "hint": w.hint, "text": w.message, "calls": []}
                 for w in compiler.warnings]
    return problems


def bytecode(source: str, filename: str = "<akasha>") -> dict[str, Any]:
    error = _too_long(source)
    if error is None:
        try:
            return {"success": True, "functions": describe(compile_source(source, filename)), "error": None}
        except Exception as e:
            error = error_info(e, source)
    return {"success": False, "functions": [], "error": error}


# ── Step by step ─────────────────────────────────────────────────────────────

class _StopTracing(Exception):
    pass


def trace(source: str, inputs: Optional[list[str]] = None, seed: Optional[int] = None,
          max_steps: int = 500) -> dict[str, Any]:
    """
    Run a program and note, before each line, which line it is, what every
    variable holds, and how much has been printed.
    """
    out = io.StringIO()
    steps: list[dict[str, Any]] = []
    truncated = False

    def note(vm: AkashaVM, frame: Frame, line: int) -> None:
        nonlocal truncated
        if len(steps) >= max_steps:
            truncated = True
            raise _StopTracing
        steps.append({"line": line, "calls": _calls(vm), "output": vm.host.printed,
                      "globals": _named(vm.globals.items()),
                      "locals": _locals(frame, line) if frame.code.name != "<module>" or frame.slots else []})

    error, needs_input = _too_long(source), None
    vm: Optional[AkashaVM] = None
    if error is None:
        try:
            code = compile_source(source, debug=True)
            vm = AkashaVM(host=SandboxHost(out, inputs, None, seed), tracer=note)
            vm.execute(code)
        except _StopTracing:
            pass
        except InputNeeded as e:
            needs_input = e.prompt
        except Exception as e:
            error = error_info(e, source)
    if vm is not None and not truncated:
        steps.append({"line": error["line"] if error else 0, "calls": [], "output": vm.host.printed,
                      "globals": _named(vm.globals.items()), "locals": []})
    return {"success": error is None, "steps": steps, "output": out.getvalue(), "error": error,
            "needs_input": needs_input, "truncated": truncated}


def _calls(vm: AkashaVM) -> list[str]:
    return [f.code.name for f in vm.frames[1:][-12:]]


def _named(items: Any) -> list[dict[str, str]]:
    return [{"name": n, "type": type_name(v), "value": preview(v, 120)}
            for n, v in items if type_name(v) not in ("Karyam", "Muppu", "Modulu", "Rachana",
                                                      "Vishayam", "Nerpu", "Builtin")][:60]


def _locals(frame: Frame, line: int) -> list[dict[str, str]]:
    found: dict[str, Any] = {}
    for name, slot, first, last in frame.code.variables:
        value = frame.slots[slot]
        if type(value) is Cell:
            value = value.value
        if first <= line <= last and value is not _MISSING:
            found[name] = value
    # Variables of the outer function that this one uses
    for name, cell in zip(frame.code.free_names, frame.cells):
        if cell.value is not _MISSING:
            found.setdefault(name, cell.value)
    return _named(found.items())
