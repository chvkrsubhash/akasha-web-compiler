"""What each operator does. The VM is the only caller, so there is one set of rules."""

from __future__ import annotations
import math
from typing import Any

from .errors import AkashaRuntimeError
from .values import (
    EnumType, EnumValue, ErrorValue, MapValue, ModuleValue, OptionValue, RangeValue,
    ResultValue, SecretValue, SetValue, StructType, StructValue, TraitType, VariantMaker,
    CALLABLE, Function, Builtin, BoundMethod, equal, is_number, preview, show, type_name,
)
from .suggest import did_you_mean


def _type_error(message: str, hint: str = "") -> AkashaRuntimeError:
    return AkashaRuntimeError(message, suggestion=hint, kind="TypeError")


def _check_bits(host, bits: float) -> None:
    if bits > host.limits.int_bits:
        raise AkashaRuntimeError("This number is too large to calculate", kind="NumberError")


def _no_secret(*values: Any) -> None:
    if any(type(v) is SecretValue for v in values):
        raise AkashaRuntimeError("A rahasyam (secret) cannot be used in a calculation",
                                 suggestion="bayatapettu(value) reveals it", kind="SecretError")


def add(host, a: Any, b: Any) -> Any:
    ta, tb = type(a), type(b)
    if ta is str and tb is str:
        host.reserve(len(a) + len(b))
        return a + b
    if ta is list and tb is list:
        host.reserve(len(a) + len(b))
        return a + b
    if ta is tuple and tb is tuple:
        host.reserve(len(a) + len(b))
        return a + b
    if is_number(a) and is_number(b):
        return arith(host, "+", a, b)
    _no_secret(a, b)
    if ta is str or tb is str:
        other = b if ta is str else a
        raise _type_error(f"Cannot join Padam and {type_name(other)} with '+'",
                          'Use an f-string: f"{a}{b}", or convert with Padam(value)')
    raise _type_error(f"Cannot add {type_name(a)} and {type_name(b)}")


def arith(host, op: str, a: Any, b: Any) -> Any:
    if not (is_number(a) and is_number(b)):
        _no_secret(a, b)
        if op == "*" and type(b) is int and type(a) in (str, list):
            host.reserve(len(a) * max(0, b))
            return a * max(0, b)
        raise _type_error(f"Cannot use '{op}' with {type_name(a)} and {type_name(b)}")
    whole = type(a) is int and type(b) is int
    try:
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            if whole:
                bits = a.bit_length() + b.bit_length()
                if bits > 4096:
                    _check_bits(host, bits)
            return a * b
        if op == "/":
            if b == 0:
                raise AkashaRuntimeError("Division by zero", kind="ZeroError")
            return a / b
        if op == "%":
            if b == 0:
                raise AkashaRuntimeError("Modulo by zero", kind="ZeroError")
            return a % b
        if op == "**":
            if whole and b >= 0:
                if abs(a) > 1:
                    _check_bits(host, a.bit_length() * b)
                return a ** b
            if a == 0 and b < 0:
                raise AkashaRuntimeError("Zero cannot be raised to a negative power", kind="ZeroError")
            result = a ** b
            if type(result) is complex:
                raise AkashaRuntimeError("A negative number has no real root here", kind="NumberError")
            return result
    except OverflowError:
        raise AkashaRuntimeError("This number is too large for Dasamsam", kind="NumberError") from None
    raise AkashaRuntimeError(f"Unknown operator '{op}'")


def negate(a: Any) -> Any:
    if is_number(a):
        return -a
    _no_secret(a)
    raise _type_error(f"Cannot negate {type_name(a)}")


def less(op: str, a: Any, b: Any) -> bool:
    ta, tb = type(a), type(b)
    if (is_number(a) and is_number(b)) or (ta is tb and ta is str):
        return a < b if op == "<" else a <= b if op == "<=" else a > b if op == ">" else a >= b
    if ta is tb and ta in (list, tuple):
        for x, y in zip(a, b):
            if not equal(x, y):
                return less(op, x, y)
        return less(op, len(a), len(b))
    _no_secret(a, b)
    raise _type_error(f"Cannot compare {type_name(a)} and {type_name(b)} with '{op}'")


def make_range(a: Any, b: Any, inclusive: bool) -> RangeValue:
    if type(a) is not int or not (type(b) is int or b is None):
        raise _type_error("A range needs whole numbers on both sides", "e.g. 0..10")
    return RangeValue(a, b + 1 if inclusive and b is not None else b)


def contains(item: Any, box: Any) -> bool:
    t = type(box)
    if t is list or t is tuple:
        return any(equal(x, item) for x in box)
    if t is MapValue:
        return box.has(item)
    if t is SetValue:
        from .values import key_of
        return key_of(item) in box.items
    if t is RangeValue:
        return is_number(item) and box.start <= item and (box.end is None or item < box.end)
    if t is str:
        if type(item) is not str:
            raise _type_error(f"Can only look for a Padam inside a Padam, not {type_name(item)}")
        return item in box
    raise _type_error(f"Cannot look inside {type_name(box)} with 'lo'")


# ── Items ────────────────────────────────────────────────────────────────────

def _position(index: Any, length: int, what: str) -> int:
    if type(index) is not int:
        raise _type_error(f"{what} index must be Sankhya, not {type_name(index)}")
    i = index + length if index < 0 else index
    if not 0 <= i < length:
        raise AkashaRuntimeError(f"Index {index} out of bounds (length {length})",
                                 suggestion=f"Use 0 to {length - 1}" if length else "It is empty",
                                 kind="IndexError")
    return i


def get_index(host, box: Any, index: Any) -> Any:
    t = type(box)
    if t in (list, str, tuple):
        if type(index) is RangeValue:
            piece = box[index.start:index.end]
            host.reserve(len(piece))
            return piece
        return box[_position(index, len(box), type_name(box))]
    if t is MapValue:
        return box.get(index)
    if t is RangeValue and box.end is not None:
        return box.start + _position(index, len(box), "Range")
    raise _type_error(f"{type_name(box)} does not support indexing")


def set_index(box: Any, index: Any, value: Any) -> None:
    t = type(box)
    if t is list:
        box[_position(index, len(box), "Patrika")] = value
    elif t is MapValue:
        box.set(index, value)
    elif t in (str, tuple):
        raise _type_error(f"{type_name(box)} cannot be changed after it is made")
    else:
        raise _type_error(f"Cannot set an item on {type_name(box)}")


# ── Fields ───────────────────────────────────────────────────────────────────

def _missing(kind: str, owner: str, field: str, options) -> AkashaRuntimeError:
    return AkashaRuntimeError(f"{owner} has no {kind} '{field}'",
                              suggestion=did_you_mean(field, options), kind="NameError")


def get_field(obj: Any, field: str) -> Any:
    t = type(obj)
    if t is StructValue:
        if field in obj.fields:
            return obj.fields[field]
        if field in obj.type.methods:
            return BoundMethod(obj, field)
        raise _missing("field", f"Struct '{obj.type.name}'", field, obj.type.fields)
    if t is ModuleValue:
        if field in obj.members:
            return obj.members[field]
        raise _missing("member", f"Module '{obj.name}'", field, obj.members)
    if t is EnumType:
        if field in obj.variants:
            count = obj.variants[field]
            return VariantMaker(obj, field, count) if count else EnumValue(obj, field)
        if field in obj.methods:
            return obj.methods[field]
        raise _missing("value", f"Vishayam '{obj.name}'", field, obj.variants)
    if t is StructType:
        if field in obj.methods:
            return obj.methods[field]
        raise _missing("function", f"Rachana '{obj.name}'", field, obj.methods)
    if t is ResultValue:
        if field in ("ok", "tappudu"):
            return obj.ok
        if field == "value":
            return obj.value if obj.ok else None
        if field in ("error", "tappu"):
            return None if obj.ok else obj.value
    if t is OptionValue:
        if field == "has_value":
            return obj.has
        if field == "value":
            return obj.value
    if t is ErrorValue and field in ("message", "kind", "line", "value"):
        return getattr(obj, field)
    if t is EnumValue:
        if field == "name":
            return obj.variant
        if field == "values":
            return list(obj.values)
    if t is MapValue and obj.has(field):
        return obj.get(field)
    if obj is None:
        raise _type_error(f"Cannot read '{field}' because the value is shunyam",
                          "Check it with okavela value != shunyam first")
    raise _type_error(f"{type_name(obj)} has no field '{field}'")


def set_field(obj: Any, field: str, value: Any) -> None:
    if type(obj) is StructValue:
        if field not in obj.fields:
            raise _missing("field", f"Struct '{obj.type.name}'", field, obj.type.fields)
        wanted = obj.type.types[obj.type.fields.index(field)]
        obj.fields[field] = coerce(value, wanted, f"Field '{field}'") if wanted else value
        return
    if type(obj) is MapValue:
        obj.set(field, value)
        return
    raise _type_error(f"Cannot set a field on {type_name(obj)}")


def iterate(host, v: Any) -> Any:
    t = type(v)
    if t is list or t is tuple or t is str:
        return iter(v)
    if t is RangeValue:
        if v.end is None:
            raise _type_error("A loop needs a range with an end", "e.g. 0..10")
        return iter(range(v.start, v.end))
    if t is MapValue:
        return iter(v.keys())
    if t is SetValue:
        return iter(v.values())
    raise _type_error(f"'prathi' cannot loop over {type_name(v)}",
                      "It works with Patrika, Padam, Naksha, Gumpu, Janta and ranges")


def iterate_pairs(host, v: Any) -> Any:
    """prathi a, b lo v"""
    if type(v) is MapValue:
        return iter(v.pairs())
    return iter(enumerate(iterate(host, v)))


def unpack(v: Any, count: int) -> list:
    if type(v) not in (list, tuple):
        raise _type_error(f"Cannot split {type_name(v)} into {count} names")
    if len(v) != count:
        raise AkashaRuntimeError(f"Expected {count} values but there are {len(v)}", kind="TypeError")
    return list(v)


# ── Type annotations ─────────────────────────────────────────────────────────
# An annotation is a tuple: (name, param, param, ...). The compiler leaves out names
# it does not know, and warns about them.

_SIMPLE = {"Sankhya": int, "Dasamsam": float, "Padam": str, "Nijam": bool,
           "Patrika": list, "Janta": tuple, "Naksha": MapValue, "Gumpu": SetValue,
           "Shunyam": type(None), "Phalitham": ResultValue, "Vikalpa": OptionValue}


def describe(wanted: tuple) -> str:
    if len(wanted) == 1:
        return wanted[0]
    return f"{wanted[0]}[{', '.join(describe(p) for p in wanted[1:])}]"


def coerce(v: Any, wanted: tuple, what: str) -> Any:
    """Check a value against its annotation. A whole number may become a Dasamsam."""
    if wanted[0] == "Dasamsam" and type(v) is int:
        try:
            return float(v)
        except OverflowError:
            raise AkashaRuntimeError("This number is too large for Dasamsam", kind="NumberError") from None
    if fits(v, wanted):
        return v
    hint = ""
    if v is None:
        hint = f"Use Vikalpa[{describe(wanted)}] if it may be shunyam"
    elif wanted[0] == "Sankhya" and type(v) is float:
        hint = "'/' always gives a Dasamsam. Convert with Sankhya(value)"
    elif wanted[0] in ("Sankhya", "Padam") and type(v) in (str, int):
        hint = f"Convert it with {wanted[0]}(value)"
    raise _type_error(f"{what} must be {describe(wanted)}, but this is {type_name(v)} "
                      f"({preview(v, 40)})", hint)


def fits(v: Any, wanted: tuple) -> bool:
    name, params = wanted[0], wanted[1:]
    if name == "Vikalpa":
        if v is None:
            return True
        if type(v) is OptionValue:
            return not v.has or not params or fits(v.value, params[0])
        return bool(params) and fits(v, params[0])
    if name in _SIMPLE:
        if type(v) is not _SIMPLE[name]:
            return name == "Dasamsam" and type(v) is int
        if not params:
            return True
        if name in ("Patrika", "Gumpu"):
            items = v if name == "Patrika" else v.values()
            return all(fits(x, params[0]) for x in items)
        if name == "Janta":
            return len(v) == len(params) and all(fits(x, p) for x, p in zip(v, params))
        if name == "Naksha" and len(params) == 2:
            return all(fits(k, params[0]) and fits(x, params[1]) for k, x in v.pairs())
        if name == "Phalitham":
            return not v.ok or fits(v.value, params[0])
        return True
    if name == "Byte":
        return type(v) is int and 0 <= v <= 255
    if name == "Karyam":
        return isinstance(v, CALLABLE)
    t = type(v)
    if t is StructValue or t is EnumValue:
        return v.type.name == name or name in v.type.traits
    return False
