"""
What Akasha values are while a program runs.

Simple values are plain Python ones, which keeps the VM fast:

    Sankhya  int      Padam    str      Patrika  list
    Dasamsam float    Nijam    bool     Janta    tuple
    shunyam  None

Everything else has a small class below. A Python bool is also an int, so code
that wants a number checks type(v) rather than isinstance(v, int).
"""

from __future__ import annotations
from typing import Any, Callable, Iterator, Optional

from .errors import AkashaRuntimeError

DISPLAY_LIMIT = 2_000_000      # characters one value may take when printed
DISPLAY_DEPTH = 60


# ── Collections ──────────────────────────────────────────────────────────────

def key_of(v: Any) -> Any:
    """The dictionary key for a value. Keeps 1 and nijam apart, and 1 equal to 1.0."""
    t = type(v)
    if t is str or t is int:
        return v
    if t is float:
        return int(v) if v.is_integer() else v
    if t is bool:
        return ("nijam", v)
    if v is None:
        return ("shunyam",)
    if t is tuple:
        return ("janta",) + tuple(key_of(x) for x in v)
    if t is EnumValue and not v.values:
        return ("vishayam", v.type.name, v.variant)
    raise AkashaRuntimeError(f"{type_name(v)} cannot be used as a key", kind="TypeError",
                             suggestion="Use a Padam, a number or a Janta")


class MapValue:
    """Naksha. Keeps insertion order."""
    __slots__ = ("items",)

    def __init__(self, pairs=()) -> None:
        self.items: dict[Any, tuple[Any, Any]] = {}
        for k, v in pairs:
            self.set(k, v)

    def get(self, k: Any, default: Any = None) -> Any:
        found = self.items.get(key_of(k))
        return found[1] if found is not None else default

    def set(self, k: Any, v: Any) -> None:
        self.items[key_of(k)] = (k, v)

    def has(self, k: Any) -> bool:
        return key_of(k) in self.items

    def remove(self, k: Any) -> Any:
        found = self.items.pop(key_of(k), None)
        return found[1] if found is not None else None

    def keys(self) -> list:
        return [k for k, _ in self.items.values()]

    def values(self) -> list:
        return [v for _, v in self.items.values()]

    def pairs(self) -> list:
        return list(self.items.values())

    def __len__(self) -> int:
        return len(self.items)


class SetValue:
    """Gumpu. Unique values, in the order they were added."""
    __slots__ = ("items",)

    def __init__(self, values=()) -> None:
        self.items: dict[Any, Any] = {}
        for v in values:
            self.items.setdefault(key_of(v), v)

    def values(self) -> list:
        return list(self.items.values())

    def __len__(self) -> int:
        return len(self.items)


class RangeValue:
    """start..end. A missing end only makes sense when slicing: items[2..]"""
    __slots__ = ("start", "end")

    def __init__(self, start: int, end: Optional[int]) -> None:
        self.start, self.end = start, end

    def __len__(self) -> int:
        return max(0, (self.end or 0) - self.start)


# ── User-defined types ───────────────────────────────────────────────────────

class StructType:
    __slots__ = ("name", "fields", "types", "methods", "traits")

    def __init__(self, name: str, fields: list[str], types: list[Any]) -> None:
        self.name, self.fields, self.types = name, fields, types
        self.methods: dict[str, Any] = {}
        self.traits: set[str] = set()


class StructValue:
    __slots__ = ("type", "fields")

    def __init__(self, type_: StructType, fields: dict[str, Any]) -> None:
        self.type, self.fields = type_, fields


class EnumType:
    __slots__ = ("name", "variants", "methods", "traits")

    def __init__(self, name: str, variants: dict[str, int]) -> None:
        self.name, self.variants = name, variants     # variant -> number of values
        self.methods: dict[str, Any] = {}
        self.traits: set[str] = set()


class EnumValue:
    __slots__ = ("type", "variant", "values")

    def __init__(self, type_: EnumType, variant: str, values: tuple = ()) -> None:
        self.type, self.variant, self.values = type_, variant, values


class VariantMaker:
    """Shape.Circle before it is given its values."""
    __slots__ = ("type", "variant", "count")

    def __init__(self, type_: EnumType, variant: str, count: int) -> None:
        self.type, self.variant, self.count = type_, variant, count


class TraitType:
    __slots__ = ("name", "required", "defaults")

    def __init__(self, name: str, required: list[str], defaults: dict[str, Any]) -> None:
        self.name, self.required, self.defaults = name, required, defaults


# ── Results, options, errors, secrets ────────────────────────────────────────

class ResultValue:
    """Sari(value) or Tappu(error)"""
    __slots__ = ("ok", "value")

    def __init__(self, ok: bool, value: Any) -> None:
        self.ok, self.value = ok, value


class OptionValue:
    """Undu(value) or Ledu"""
    __slots__ = ("has", "value")

    def __init__(self, has: bool, value: Any = None) -> None:
        self.has, self.value = has, value


LEDU = OptionValue(False)


class ErrorValue:
    """What 'pattuko e' receives."""
    __slots__ = ("message", "kind", "line", "value", "cause")

    def __init__(self, message: str, kind: str, line: int, value: Any = None) -> None:
        self.cause: Any = None
        self.message, self.kind, self.line, self.value = message, kind, line, value


class SecretValue:
    """rahasyam. Refuses to be printed, joined or saved."""
    __slots__ = ("hidden",)

    def __init__(self, hidden: Any) -> None:
        self.hidden = hidden


# ── Things that can be called ────────────────────────────────────────────────

class Cell:
    """A variable shared between a function and the closures inside it."""
    __slots__ = ("value",)

    def __init__(self, value: Any = None) -> None:
        self.value = value


class Function:
    __slots__ = ("code", "cells", "globals")

    def __init__(self, code: Any, cells: tuple, globals_: dict[str, Any]) -> None:
        self.code, self.cells, self.globals = code, cells, globals_


class Builtin:
    """fn(vm, args). arity is (fewest, most) arguments; most None means any number."""
    __slots__ = ("name", "fn", "arity")

    def __init__(self, name: str, fn: Callable[[Any, list], Any], arity: tuple) -> None:
        self.name, self.fn, self.arity = name, fn, arity


class BoundMethod:
    __slots__ = ("receiver", "name")

    def __init__(self, receiver: Any, name: str) -> None:
        self.receiver, self.name = receiver, name


class ModuleValue:
    __slots__ = ("name", "members")

    def __init__(self, name: str, members: dict[str, Any]) -> None:
        self.name, self.members = name, members


CALLABLE = (Function, Builtin, BoundMethod, StructType, VariantMaker)


# ── Names, truth, equality ───────────────────────────────────────────────────

_NAMES = {
    int: "Sankhya", float: "Dasamsam", bool: "Nijam", str: "Padam",
    type(None): "Shunyam", list: "Patrika", tuple: "Janta",
    MapValue: "Naksha", SetValue: "Gumpu", RangeValue: "Range",
    ResultValue: "Phalitham", OptionValue: "Vikalpa", ErrorValue: "Tappu",
    SecretValue: "Rahasyam", Builtin: "Builtin", BoundMethod: "Karyam",
    ModuleValue: "Modulu", StructType: "Rachana", EnumType: "Vishayam",
    VariantMaker: "Karyam", TraitType: "Nerpu",
}


def type_name(v: Any) -> str:
    t = type(v)
    if t is StructValue or t is EnumValue:
        return v.type.name
    if t is Function:
        return "Muppu" if v.code.name == "<muppu>" else "Karyam"
    return _NAMES.get(t, "Unknown")


def is_number(v: Any) -> bool:
    return type(v) is int or type(v) is float


def truthy(v: Any) -> bool:
    t = type(v)
    if t is bool:
        return v
    if v is None:
        return False
    if t in (int, float, str, list, tuple, MapValue, SetValue, RangeValue):
        return bool(v) if t not in (MapValue, SetValue, RangeValue) else len(v) > 0
    if t is ResultValue:
        return v.ok
    if t is OptionValue:
        return v.has
    if t is SecretValue:
        return truthy(v.hidden)
    return True


def equal(a: Any, b: Any, _budget: Optional[list] = None, _depth: int = 0) -> bool:
    ta, tb = type(a), type(b)
    if ta is SecretValue:
        return equal(a.hidden, b, _budget, _depth)
    if tb is SecretValue:
        return equal(a, b.hidden, _budget, _depth)
    if ta is not tb:
        return is_number(a) and is_number(b) and a == b
    if ta in (int, float, str, bool) or a is None:
        return a == b
    if a is b:
        return True
    if _budget is None:
        _budget = [5_000_000]
    _budget[0] -= 1
    if _depth > 200 or _budget[0] < 0:
        raise AkashaRuntimeError("These values are too large or too deeply nested to compare")

    def same(xs, ys) -> bool:
        return len(xs) == len(ys) and all(
            equal(x, y, _budget, _depth + 1) for x, y in zip(xs, ys))

    if ta is list or ta is tuple:
        _budget[0] -= len(a)
        return same(a, b)
    if ta is MapValue:
        return a.items.keys() == b.items.keys() and all(
            equal(v, b.items[k][1], _budget, _depth + 1) for k, (_, v) in a.items.items())
    if ta is SetValue:
        return a.items.keys() == b.items.keys()
    if ta is RangeValue:
        return a.start == b.start and a.end == b.end
    if ta is StructValue:
        return a.type is b.type and same(list(a.fields.values()), list(b.fields.values()))
    if ta is EnumValue:
        return a.type is b.type and a.variant == b.variant and same(a.values, b.values)
    if ta is ResultValue:
        return a.ok == b.ok and equal(a.value, b.value, _budget, _depth + 1)
    if ta is OptionValue:
        return a.has == b.has and equal(a.value, b.value, _budget, _depth + 1)
    return False


# ── Display ──────────────────────────────────────────────────────────────────

def show_float(f: float) -> str:
    if f.is_integer() and abs(f) < 1e16:
        return f"{f:.1f}"
    return repr(f)


def show(v: Any, limit: int = DISPLAY_LIMIT) -> str:
    """The text cheppu() prints for a value."""
    t = type(v)
    if t is str:
        return v
    if t is int:
        return str(v)
    out: list[str] = []
    room = limit
    for piece in _pieces(v, 0, []):
        out.append(piece)
        room -= len(piece)
        if room < 0:
            raise AkashaRuntimeError("This value is too large to show as text")
    return "".join(out)


def _pieces(v: Any, depth: int, seen: list) -> Iterator[str]:
    t = type(v)
    if t is str:
        yield v
    elif t is bool:
        yield "nijam" if v else "abaddham"
    elif v is None:
        yield "shunyam"
    elif t is int:
        yield str(v)
    elif t is float:
        yield show_float(v)
    elif t is SecretValue:
        raise AkashaRuntimeError(
            "This is a rahasyam (secret), so it cannot be shown or joined to text",
            suggestion="Use bayatapettu(value) if you really want to reveal it", kind="SecretError")
    elif depth > DISPLAY_DEPTH or any(v is s for s in seen):
        yield "..."
    elif t is list:
        yield from _joined("[", v, "]", depth, seen + [v])
    elif t is tuple:
        yield from _joined("(", v, ",)" if len(v) == 1 else ")", depth, seen + [v])
    elif t is SetValue:
        yield from _joined("Gumpu(", v.values(), ")", depth, seen + [v])
    elif t is MapValue:
        yield from _named("{", v.pairs(), "}", depth, seen + [v])
    elif t is StructValue:
        yield from _named(f"{v.type.name} {{ ", list(v.fields.items()), " }", depth, seen + [v])
    elif t is EnumValue:
        yield f"{v.type.name}.{v.variant}"
        if v.values:
            yield from _joined("(", v.values, ")", depth, seen + [v])
    elif t is ResultValue:
        yield from _joined("Sari(" if v.ok else "Tappu(", [v.value], ")", depth, seen + [v])
    elif t is OptionValue:
        if v.has:
            yield from _joined("Undu(", [v.value], ")", depth, seen + [v])
        else:
            yield "Ledu"
    elif t is RangeValue:
        yield f"{v.start}..{'' if v.end is None else v.end}"
    elif t is ErrorValue:
        yield v.message
    elif t is Function:
        yield "<muppu>" if v.code.name == "<muppu>" else f"<karyam {v.code.name}>"
    elif t is Builtin:
        yield f"<builtin {v.name}>"
    elif t is BoundMethod:
        yield f"<karyam {v.name}>"
    elif t is ModuleValue:
        yield f"<modulu {v.name}>"
    elif t is VariantMaker:
        yield f"<{v.type.name}.{v.variant}>"
    elif t in (StructType, EnumType, TraitType):
        yield f"<{type_name(v).lower()} {v.name}>"
    else:
        yield "<unknown>"


def _joined(open_: str, items, close: str, depth: int, seen: list) -> Iterator[str]:
    yield open_
    first = True
    for item in items:
        if not first:
            yield ", "
        first = False
        yield from _pieces(item, depth + 1, seen)
    yield close


def _named(open_: str, pairs, close: str, depth: int, seen: list) -> Iterator[str]:
    yield open_
    first = True
    for k, item in pairs:
        if not first:
            yield ", "
        first = False
        yield from _pieces(k, depth + 1, seen)
        yield ": "
        yield from _pieces(item, depth + 1, seen)
    yield close


def preview(v: Any, width: int = 80) -> str:
    """A short, quoted description for error messages and the variable viewer."""
    if type(v) is SecretValue:
        return "***"
    if type(v) is str:
        text = '"' + v[:width].replace("\n", "\\n") + ('"' if len(v) <= width else '..."')
        return text
    out, size = [], 0
    try:
        for piece in _pieces(v, 0, []):
            out.append(piece)
            size += len(piece)
            if size > width:
                break
    except AkashaRuntimeError:
        out.append("***")
    text = "".join(out)
    return text if len(text) <= width else text[:width - 3] + "..."
