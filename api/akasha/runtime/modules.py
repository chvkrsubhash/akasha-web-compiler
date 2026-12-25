"""The standard library:  digumathi math"""

from __future__ import annotations
import datetime
import json
import math
import re
import time
from typing import Any

from .errors import AkashaRuntimeError
from .values import (
    Builtin, EnumValue, MapValue, ModuleValue, OptionValue, RangeValue, ResultValue,
    SecretValue, SetValue, StructValue, is_number, preview, show, type_name,
)
from . import ops
from .builtins import bad, collect, extreme

MODULES: dict[str, dict[str, Any]] = {
    name: {} for name in ("math", "io", "string", "os", "time", "json", "random", "date")
}


def fn(module: str, name: str, fewest: int = 0, most: int | None = 0):
    def register(f):
        MODULES[module][name] = Builtin(f"{module}.{name}", f, (fewest, most))
        return f
    return register


def number(v: Any, what: str) -> Any:
    if not is_number(v):
        raise bad(f"{what} needs a number, not {type_name(v)}")
    return v


def text(v: Any, what: str) -> str:
    if type(v) is not str:
        raise bad(f"{what} needs a Padam, not {type_name(v)}")
    return v


def load(name: str) -> ModuleValue | None:
    members = MODULES.get(name)
    return ModuleValue(name, members) if members is not None else None


# ── math ─────────────────────────────────────────────────────────────────────

def _math(name: str, f, count: int = 1) -> None:
    def call(vm, args):
        for a in args:
            number(a, f"math.{name}()")
        try:
            return f(*args)
        except ValueError:
            shown = ", ".join(show(a) for a in args)
            raise AkashaRuntimeError(f"math.{name}({shown}) has no answer", kind="NumberError") from None
        except OverflowError:
            raise AkashaRuntimeError("This number is too large", kind="NumberError") from None
    MODULES["math"][name] = Builtin(f"math.{name}", call, (count, count))


for _name in ("sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "log10", "log2", "exp",
              "degrees", "radians", "floor", "ceil"):
    _math(_name, getattr(math, _name))
_math("abs", abs)
_math("atan2", math.atan2, 2)
_math("hypot", math.hypot, 2)
MODULES["math"]["pi"] = math.pi
MODULES["math"]["e"] = math.e


@fn("math", "pow", 2, 2)
def _pow(vm, args):
    return ops.arith(vm.host, "**", number(args[0], "math.pow()"), number(args[1], "math.pow()"))


@fn("math", "log", 1, 2)
def _log(vm, args):
    try:
        return math.log(*[number(a, "math.log()") for a in args])
    except (ValueError, ZeroDivisionError):
        raise AkashaRuntimeError("math.log() needs numbers above zero", kind="NumberError") from None


@fn("math", "round", 1, 2)
def _round(vm, args):
    v = number(args[0], "math.round()")
    if type(v) is float and not math.isfinite(v):
        return v
    if len(args) == 1:
        return round(v)
    return round(v, max(-300, min(300, number(args[1], "math.round()"))))


@fn("math", "div", 2, 2)
def _div(vm, args):
    a, b = (number(x, "math.div()") for x in args)
    if b == 0:
        raise AkashaRuntimeError("Division by zero", kind="ZeroError")
    return a // b


def _integers(name: str, args: list) -> list:
    if any(type(a) is not int for a in args):
        raise bad(f"math.{name}() needs whole numbers")
    return args


@fn("math", "gcd", 2, 2)
def _gcd(vm, args):
    return math.gcd(*_integers("gcd", args))


@fn("math", "lcm", 2, 2)
def _lcm(vm, args):
    return math.lcm(*_integers("lcm", args))


@fn("math", "factorial", 1, 1)
def _factorial(vm, args):
    n = _integers("factorial", args)[0]
    if n < 0:
        raise AkashaRuntimeError("math.factorial() needs zero or more", kind="NumberError")
    if n * max(n, 2).bit_length() > vm.host.limits.int_bits:
        raise AkashaRuntimeError("This number is too large to calculate", kind="NumberError")
    return math.factorial(n)


@fn("math", "max", 1, None)
def _max(vm, args):
    return extreme(args, ">", "math.max")


@fn("math", "min", 1, None)
def _min(vm, args):
    return extreme(args, "<", "math.min")


@fn("math", "is_prime", 1, 1)
def _is_prime(vm, args):
    n = _integers("is_prime", args)[0]
    if n < 2:
        return False
    if n > 10 ** 14:
        raise AkashaRuntimeError("math.is_prime() works up to 100 trillion", kind="NumberError")
    if n % 2 == 0:
        return n == 2
    return all(n % d for d in range(3, math.isqrt(n) + 1, 2))


# ── random ───────────────────────────────────────────────────────────────────

@fn("random", "number")
def _random(vm, args):
    return vm.host.random.random()


@fn("random", "whole", 2, 2)
def _whole(vm, args):
    if any(type(a) is not int for a in args) or args[0] > args[1]:
        raise bad("random.whole(low, high) needs two whole numbers, smallest first")
    return vm.host.random.randint(*args)


@fn("random", "choice", 1, 1)
def _choice(vm, args):
    items = collect(vm, args[0])
    if not items:
        raise AkashaRuntimeError("random.choice() of an empty collection", kind="ValueError")
    return vm.host.random.choice(items)


@fn("random", "shuffle", 1, 1)
def _shuffle(vm, args):
    items = collect(vm, args[0])
    vm.host.random.shuffle(items)
    return items


@fn("random", "seed", 1, 1)
def _seed(vm, args):
    vm.host.random.seed(show(args[0]))


# ── string ───────────────────────────────────────────────────────────────────

@fn("string", "format", 1, None)
def _format(vm, args):
    """format("{} is {}", a, b) and format("{1} {0}", a, b)"""
    template, values, turn = text(args[0], "string.format()"), args[1:], [0]

    def fill(match):
        if match.group(0) in ("{{", "}}"):
            return match.group(0)[0]
        if match.group(1):
            at = int(match.group(1))
        else:
            at = turn[0]
            turn[0] += 1
        if at >= len(values):
            raise AkashaRuntimeError(f"string.format() has no value for {match.group(0)}", kind="ValueError")
        return show(values[at])

    out = re.sub(r"\{\{|\}\}|\{(\d{0,3})\}", fill, template)
    vm.host.reserve(len(out))
    return out


@fn("string", "repeat", 2, 2)
def _repeat(vm, args):
    if type(args[1]) is not int:
        raise bad("string.repeat() needs a Padam and a Sankhya")
    return ops.arith(vm.host, "*", text(args[0], "string.repeat()"), args[1])


@fn("string", "from_code", 1, 1)
def _from_code(vm, args):
    n = args[0]
    if type(n) is not int or not 0 <= n <= 0x10FFFF or 0xD800 <= n <= 0xDFFF:
        raise AkashaRuntimeError("string.from_code() needs a valid character code", kind="ValueError")
    return chr(n)


# ── json ─────────────────────────────────────────────────────────────────────

def to_json(v: Any, budget: list, depth: int = 0) -> Any:
    budget[0] -= 1
    if budget[0] < 0 or depth > 60:
        raise AkashaRuntimeError("This value is too large or too deeply nested for JSON")
    t = type(v)
    if t is float and not math.isfinite(v):
        raise AkashaRuntimeError("JSON cannot hold this number", kind="ValueError")
    if v is None or t in (bool, int, float, str):
        return v
    if t in (list, tuple):
        return [to_json(x, budget, depth + 1) for x in v]
    if t is SetValue:
        return [to_json(x, budget, depth + 1) for x in v.values()]
    if t is MapValue:
        return {show(k): to_json(x, budget, depth + 1) for k, x in v.pairs()}
    if t is StructValue:
        return {k: to_json(x, budget, depth + 1) for k, x in v.fields.items()}
    if t is EnumValue and not v.values:
        return v.variant
    if t is OptionValue:
        return to_json(v.value, budget, depth + 1) if v.has else None
    raise AkashaRuntimeError(f"JSON cannot hold a {type_name(v)}", kind="TypeError")


def from_json(v: Any) -> Any:
    if isinstance(v, dict):
        return MapValue((k, from_json(x)) for k, x in v.items())
    if isinstance(v, list):
        return [from_json(x) for x in v]
    return v


@fn("json", "text", 1, 2)
def _json_text(vm, args):
    indent = args[1] if len(args) > 1 and type(args[1]) is int else None
    if indent is not None and not 0 <= indent <= 8:
        raise AkashaRuntimeError("json.text() can indent by 0 to 8 spaces", kind="ValueError")
    data = to_json(args[0], [1_000_000])
    out = json.dumps(data, ensure_ascii=False, indent=indent)
    vm.host.reserve(len(out))
    return out


@fn("json", "parse", 1, 1)
def _json_parse(vm, args):
    source = text(args[0], "json.parse()")
    vm.host.reserve(len(source))
    try:
        return from_json(json.loads(source))
    except RecursionError:
        raise AkashaRuntimeError("This JSON is nested too deeply", kind="ValueError") from None
    except ValueError as e:
        raise AkashaRuntimeError(f"This is not valid JSON: {e}", kind="ValueError") from None


# ── time and date ────────────────────────────────────────────────────────────

@fn("time", "now")
def _now(vm, args):
    return time.time()


@fn("time", "sleep", 1, 1)
def _sleep(vm, args):
    vm.host.sleep(float(number(args[0], "time.sleep()")))


def _day(d: datetime.datetime) -> MapValue:
    return MapValue([("year", d.year), ("month", d.month), ("day", d.day),
                     ("hour", d.hour), ("minute", d.minute), ("second", d.second),
                     ("weekday", d.strftime("%A"))])


@fn("date", "today")
def _today(vm, args):
    return _day(datetime.datetime.now())


@fn("date", "parse", 1, 1)
def _date_parse(vm, args):
    try:
        return _day(datetime.datetime.fromisoformat(text(args[0], "date.parse()")))
    except ValueError:
        raise AkashaRuntimeError(f"{preview(args[0], 40)} is not a date", kind="ValueError",
                                 suggestion="Write it as 2026-01-31") from None


@fn("date", "days_between", 2, 2)
def _days_between(vm, args):
    try:
        a, b = (datetime.date.fromisoformat(text(x, "date.days_between()")) for x in args)
    except ValueError:
        raise AkashaRuntimeError("Dates must look like 2026-01-31", kind="ValueError") from None
    return (b - a).days


# ── io and os: only on the user's own computer ───────────────────────────────

def _file(name: str, fewest: int, most: int):
    def register(f):
        def call(vm, args):
            path = vm.host.path(text(args[0], f"io.{name}()"))
            try:
                return f(vm, path, args)
            except FileNotFoundError:
                raise AkashaRuntimeError(f"File not found: '{args[0]}'", kind="FileError") from None
            except UnicodeDecodeError:
                raise AkashaRuntimeError(f"'{args[0]}' is not a text file", kind="FileError") from None
            except OSError as e:
                raise AkashaRuntimeError(f"Cannot use '{args[0]}': {e.strerror or e}",
                                         kind="FileError") from None
        MODULES["io"][name] = Builtin(f"io.{name}", call, (fewest, most))
        return f
    return register


@_file("read", 1, 1)
def _read(vm, path, args):
    return path.read_text(encoding="utf-8")


@_file("lines", 1, 1)
def _read_lines(vm, path, args):
    return path.read_text(encoding="utf-8").splitlines()


@_file("write", 2, 2)
def _write(vm, path, args):
    path.write_text(show(args[1]), encoding="utf-8")


@_file("append", 2, 2)
def _append(vm, path, args):
    content = show(args[1])
    with path.open("a", encoding="utf-8") as f:
        f.write(content)


@_file("exists", 1, 1)
def _exists(vm, path, args):
    return path.exists()


@_file("list", 1, 1)
def _list(vm, path, args):
    return sorted(p.name for p in path.iterdir())


@_file("delete", 1, 1)
def _delete(vm, path, args):
    path.unlink()


@fn("os", "env", 1, 1)
def _env(vm, args):
    import os
    vm.host.require_system("Reading environment variables")
    return os.environ.get(text(args[0], "os.env()"))


@fn("os", "cwd")
def _cwd(vm, args):
    vm.host.require_system("The current folder")
    return str(vm.host.base_dir)


@fn("os", "args")
def _args(vm, args):
    vm.host.require_system("Command-line arguments")
    return list(vm.host.args)
