"""
Reading and writing .akb files, and showing bytecode as text.

An .akb file is a short header followed by JSON. Loading one only ever builds
numbers, text and Code objects, and every instruction is checked before it runs,
so opening a file from someone else cannot run anything except Akasha code.

(The first version stored Python pickles, which can run any Python code when
opened. Those files are refused; compile the source again.)
"""

from __future__ import annotations
import json
import struct
import zlib
from pathlib import Path
from typing import Any

from .opcodes import (
    CMP_SYMBOLS, JUMPS, USES_CONSTANT, USES_COUNT, USES_FREE, USES_NAME, USES_SLOT,
    Code, Instruction, OpCode,
)

MAGIC = b"AKB\x01\x00"
FORMAT = 2
MAX_FILE = 64 * 1024 * 1024


class BytecodeError(ValueError):
    """The file is damaged, too old, or not an .akb file."""


# ── Values ───────────────────────────────────────────────────────────────────

def _pack(v: Any) -> Any:
    if v is None or type(v) in (bool, str):
        return v
    if type(v) is int:
        return {"i": str(v)} if abs(v) > 2 ** 53 else v
    if type(v) is float:
        return {"f": repr(v)}
    if type(v) is tuple:
        return {"t": [_pack(x) for x in v]}
    if type(v) is Code:
        return {"c": _pack_code(v)}
    raise BytecodeError(f"Cannot store a {type(v).__name__} in an .akb file")


def _unpack(v: Any, depth: int) -> Any:
    if v is None or type(v) in (bool, str, int):
        return v
    if type(v) is dict and len(v) == 1:
        (tag, inner), = v.items()
        if tag == "i":
            if type(inner) is str and len(inner) < 2_000_000:
                return int(inner)
        elif tag == "f":
            return float(inner)
        elif tag == "t" and type(inner) is list:
            return tuple(_unpack(x, depth + 1) for x in inner)
        elif tag == "c":
            return _unpack_code(inner, depth + 1)
    raise BytecodeError("Damaged constant")


def _pack_code(code: Code) -> dict:
    return {
        "name": code.name, "file": code.filename, "line": code.line,
        "code": [[int(i.opcode), i.arg, i.line, i.col] for i in code.instructions],
        "constants": [_pack(c) for c in code.constants],
        "names": code.names, "params": code.params, "required": code.required,
        "slots": code.slots, "free": [[int(a), b] for a, b in code.free],
        "free_names": code.free_names, "variables": [list(v) for v in code.variables],
        "exports": code.exports,
        "modules": {k: _pack_code(m) for k, m in code.modules.items()},
    }


def _unpack_code(d: Any, depth: int = 0) -> Code:
    if depth > 200:
        raise BytecodeError("Nested too deeply")
    code = Code(
        name=str(d["name"]) or "?", filename=str(d["file"]), line=int(d["line"]),
        instructions=[Instruction(OpCode(op), arg, int(line), int(col)) for op, arg, line, col in d["code"]],
        constants=[_unpack(c, depth) for c in d["constants"]],
        names=[str(n) for n in d["names"]], params=[str(p) for p in d["params"]],
        required=int(d["required"]), slots=int(d["slots"]),
        free=[(bool(a), int(b)) for a, b in d["free"]],
        free_names=[str(n) for n in d["free_names"]],
        variables=[(str(n), int(s), int(a), int(b)) for n, s, a, b in d["variables"]],
        exports=[str(n) for n in d["exports"]],
        modules={str(k): _unpack_code(m, depth + 1) for k, m in d["modules"].items()},
    )
    _verify(code)
    return code


def _verify(code: Code) -> None:
    """Refuse instructions that point outside the function they belong to."""
    if not code.instructions or not 0 <= code.slots <= 100_000 or len(code.params) > code.slots \
            or not 0 <= code.required <= len(code.params):
        raise BytecodeError("Damaged function")
    for ins in code.instructions:
        op, arg = ins.opcode, ins.arg
        if type(arg) is not int:
            raise BytecodeError("Damaged instruction")
        limit = (len(code.instructions) if op in JUMPS else
                 len(code.constants) if op in USES_CONSTANT else
                 len(code.names) if op in USES_NAME else
                 code.slots if op in USES_SLOT else
                 len(code.free) if op in USES_FREE else
                 len(CMP_SYMBOLS) if op is OpCode.COMPARE_OP else
                 1_000_000 if op in USES_COUNT else 2)
        if not (0 <= arg < limit or (op is OpCode.UNPACK and -limit < arg < 0)):
            raise BytecodeError("Damaged instruction")
    if code.instructions[-1].opcode not in (OpCode.RETURN_VALUE, OpCode.JUMP_ABSOLUTE,
                                            OpCode.RAISE, OpCode.RERAISE):
        raise BytecodeError("The program has no end")


# ── Files ────────────────────────────────────────────────────────────────────

def serialize_to_bytes(code: Code) -> bytes:
    body = json.dumps(_pack_code(code), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return MAGIC + bytes([FORMAT]) + struct.pack("<II", len(body), zlib.crc32(body)) + body


def deserialize_from_bytes(data: bytes) -> Code:
    if not data.startswith(MAGIC):
        raise BytecodeError("This is not an .akb file")
    head = len(MAGIC) + 1
    if len(data) < head + 8 or data[len(MAGIC)] != FORMAT:
        raise BytecodeError("This .akb file was made by another version of Akasha. "
                            "Compile the .akasha source again with akashac")
    size, check = struct.unpack("<II", data[head:head + 8])
    body = data[head + 8:]
    if len(body) != size or size > MAX_FILE or zlib.crc32(body) != check:
        raise BytecodeError("This .akb file is damaged. Compile the source again")
    try:
        return _unpack_code(json.loads(body))
    except BytecodeError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError) as e:
        raise BytecodeError(f"This .akb file is damaged ({type(e).__name__})") from None


def save_bytecode_file(code: Code, filepath: str) -> None:
    Path(filepath).write_bytes(serialize_to_bytes(code))


def load_bytecode_file(filepath: str) -> Code:
    return deserialize_from_bytes(Path(filepath).read_bytes())


# ── Reading bytecode ─────────────────────────────────────────────────────────

def describe(code: Code) -> list[dict]:
    """Every function in the program, with its instructions in readable form."""
    listing = [{
        "name": code.name, "line": code.line, "params": code.params,
        "instructions": [{"at": i, "op": ins.opcode.name, "arg": _describe_arg(code, ins),
                          "line": ins.line} for i, ins in enumerate(code.instructions)],
    }]
    for c in code.constants:
        if type(c) is Code:
            listing += describe(c)
    return listing


def _describe_arg(code: Code, ins: Instruction) -> str:
    op, arg = ins.opcode, ins.arg
    if op in JUMPS:
        return f"to {arg}"
    if op in USES_CONSTANT:
        v = code.constants[arg]
        if type(v) is Code:
            return v.name
        if op is OpCode.LOAD_CONST:
            text = {None: "shunyam", True: "nijam", False: "abaddham"}.get(v, None) \
                if v is None or type(v) is bool else repr(v)
            return text if len(text) <= 60 else text[:57] + "..."
        if op is OpCode.CALL_METHOD:
            return f"{v[0]}, {v[1]}"
        return "" if v is None else str(v)
    if op in USES_NAME:
        return code.names[arg]
    if op in USES_SLOT:
        return next((n for n, s, *_ in code.variables if s == arg), f"temp {arg}")
    if op in USES_FREE:
        return code.free_names[arg]
    if op is OpCode.COMPARE_OP:
        return CMP_SYMBOLS[arg]
    return str(arg) if op in USES_COUNT else ""


def disassemble(code: Code) -> str:
    out = []
    for fn in describe(code):
        title = fn["name"] if fn["name"].startswith("<") else f"karyam {fn['name']}"
        out.append(f"{title}({', '.join(fn['params'])})" if fn["name"] != "<module>" else "<module>")
        last = None
        for ins in fn["instructions"]:
            line = "" if ins["line"] == last else ins["line"]
            last = ins["line"]
            out.append(f"  {line!s:>4}  {ins['at']:>4}  {ins['op']:<22} {ins['arg']}".rstrip())
        out.append("")
    return "\n".join(out)
