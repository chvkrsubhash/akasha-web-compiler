"""Functions that are always available."""

from __future__ import annotations
import math
from typing import Any

from .errors import AkashaRuntimeError
from .values import (
    LEDU, Builtin, ErrorValue, MapValue, OptionValue, RangeValue, ResultValue, SecretValue,
    SetValue, is_number, preview, show, truthy, type_name,
)
from . import ops

BUILTINS: dict[str, Any] = {}


def builtin(name: str, fewest: int, most: int | None):
    def register(fn):
        BUILTINS[name] = Builtin(name, fn, (fewest, most))
        return fn
    return register


def bad(message: str, hint: str = "") -> AkashaRuntimeError:
    return AkashaRuntimeError(message, suggestion=hint, kind="TypeError")


@builtin("cheppu", 0, None)
def _cheppu(vm, args):
    vm.host.write(" ".join(show(a) for a in args) + "\n")


@builtin("adugu", 0, 1)
def _adugu(vm, args):
    return vm.host.read_line(show(args[0]) if args else "")


@builtin("pari", 1, 2)
def _pari(vm, args):
    if not truthy(args[0]):
        note = f": {show(args[1])}" if len(args) > 1 else ""
        raise AkashaRuntimeError(f"Assertion failed{note}", kind="AssertError")


@builtin("parimaanam", 1, 1)
def _parimaanam(vm, args):
    v = args[0]
    if type(v) in (str, list, tuple, MapValue, SetValue, RangeValue):
        return len(v)
    raise bad(f"parimaanam() needs a collection or Padam, not {type_name(v)}")


@builtin("type_of", 1, 1)
def _type_of(vm, args):
    return type_name(args[0])


@builtin("Sankhya", 1, 1)
def to_int(vm, args):
    v = args[0]
    t = type(v)
    if t is int:
        return v
    if t is bool:
        return int(v)
    if t is float:
        if not math.isfinite(v):
            raise bad(f"Cannot convert {v} to Sankhya")
        return int(v)
    if t is str:
        if len(v) * 3 > vm.host.limits.int_bits:
            raise AkashaRuntimeError("This number is too large to calculate", kind="NumberError")
        try:
            return int(v.strip().replace(",", ""))
        except ValueError:
            pass
        raise AkashaRuntimeError(f"Cannot convert {preview(v, 40)} to Sankhya", kind="ValueError",
                                 suggestion="The text must be a whole number such as 42")
    raise bad(f"Cannot convert {type_name(v)} to Sankhya")


@builtin("Dasamsam", 1, 1)
def _to_float(vm, args):
    v = args[0]
    t = type(v)
    try:
        if t is float or t is int or t is bool:
            return float(v)
        if t is str:
            return float(v.strip().replace(",", ""))
    except (ValueError, OverflowError):
        raise AkashaRuntimeError(f"Cannot convert {preview(v, 40)} to Dasamsam",
                                 kind="ValueError") from None
    raise bad(f"Cannot convert {type_name(v)} to Dasamsam")


@builtin("Padam", 1, 1)
def _to_str(vm, args):
    return show(args[0])


@builtin("Nijam", 1, 1)
def _to_bool(vm, args):
    return truthy(args[0])


@builtin("Byte", 1, 1)
def _to_byte(vm, args):
    v = to_int(vm, args)
    if not 0 <= v <= 255:
        raise AkashaRuntimeError(f"A Byte is 0 to 255, not {v}", kind="ValueError")
    return v


def collect(vm, v: Any) -> list:
    """All the items of a collection, as a new list."""
    if type(v) is RangeValue:
        vm.host.reserve(len(v))
    out = list(ops.iterate(vm.host, v))
    vm.host.reserve(len(out))
    return out


@builtin("Patrika", 0, 1)
def _to_list(vm, args):
    return collect(vm, args[0]) if args else []


@builtin("Janta", 0, 1)
def _to_tuple(vm, args):
    return tuple(collect(vm, args[0])) if args else ()


@builtin("Gumpu", 0, 1)
def _to_set(vm, args):
    return SetValue(collect(vm, args[0])) if args else SetValue()


@builtin("Naksha", 0, 1)
def _to_map(vm, args):
    if not args:
        return MapValue()
    if type(args[0]) is MapValue:
        return MapValue(args[0].pairs())
    return MapValue(ops.unpack(pair, 2) for pair in collect(vm, args[0]))


@builtin("range", 1, 3)
def _range(vm, args):
    if any(type(a) is not int for a in args):
        raise bad("range() needs whole numbers")
    if len(args) == 3 and args[2] == 0:
        raise AkashaRuntimeError("The step of a range cannot be zero", kind="ValueError")
    r = range(*args)
    # len(r) fails for ranges past 2**63, so work the size out here.
    size = max(0, (r.stop - r.start + (r.step - (1 if r.step > 0 else -1))) // r.step)
    vm.host.reserve(size)
    return list(r)


@builtin("environment", 1, 1)
def _environment(vm, args):
    vm.host.require_system("Reading environment variables")
    import os
    if type(args[0]) is not str:
        raise bad("environment() needs a Padam")
    return os.environ.get(args[0])


@builtin("bayatapettu", 1, 1)
def _reveal(vm, args):
    return args[0].hidden if type(args[0]) is SecretValue else args[0]


@builtin("Sari", 1, 1)
def _sari(vm, args):
    return ResultValue(True, args[0])


@builtin("Tappu", 1, 1)
def _tappu(vm, args):
    return ResultValue(False, args[0])


@builtin("Undu", 1, 1)
def _undu(vm, args):
    return OptionValue(True, args[0])


def numbers(name: str, args: list) -> list:
    items = args[0] if len(args) == 1 and type(args[0]) in (list, tuple) else args
    for v in items:
        if not is_number(v):
            raise bad(f"{name}() needs numbers, not {type_name(v)}")
    return items


@builtin("motham", 1, None)
def _motham(vm, args):
    return total(vm, numbers("motham", args))


def total(vm, items) -> Any:
    try:
        return sum(items)
    except OverflowError:
        raise AkashaRuntimeError("This number is too large for Dasamsam", kind="NumberError") from None


@builtin("peddadi", 1, None)
def _largest(vm, args):
    return extreme(args, ">", "peddadi")


@builtin("chinnadi", 1, None)
def _smallest(vm, args):
    return extreme(args, "<", "chinnadi")


def extreme(args: list, op: str, name: str) -> Any:
    items = args[0] if len(args) == 1 and type(args[0]) in (list, tuple) else args
    if not items:
        raise AkashaRuntimeError(f"{name}() of an empty Patrika", kind="ValueError")
    best = items[0]
    for v in items[1:]:
        if ops.less(op, v, best):
            best = v
    return best


BUILTINS["Ledu"] = LEDU
BUILTINS["PI"] = math.pi
BUILTINS["E"] = math.e
