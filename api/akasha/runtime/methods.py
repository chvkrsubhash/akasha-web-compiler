"""Methods on the built-in types:  value.method(arguments)"""

from __future__ import annotations
import functools
from typing import Any, Callable

from .errors import AkashaRuntimeError
from .values import (
    MapValue, OptionValue, RangeValue,
    ResultValue, SetValue, CALLABLE,
    equal, is_number, key_of, show, truthy, type_name,
)
from . import ops
from .builtins import bad, collect, extreme, total
from .suggest import did_you_mean

METHODS: dict[type, dict[str, tuple[Callable, int, int | None]]] = {
    list: {}, str: {}, MapValue: {}, SetValue: {}, tuple: {}, RangeValue: {},
    ResultValue: {}, OptionValue: {}, int: {}, float: {},
}


def method(on, names: str, fewest: int = 0, most: int | None = 0):
    def register(fn):
        for t in (on if isinstance(on, tuple) else (on,)):
            for name in names.split():
                METHODS[t][name] = (fn, fewest, most)
        return fn
    return register


def arity_text(fewest: int, most: int | None) -> str:
    if most is None:
        return f"at least {fewest}"
    return str(fewest) if fewest == most else f"{fewest} to {most}"


def call_method(vm, obj: Any, name: str, args: list) -> Any:
    """Built-in methods only. The VM handles methods written in Akasha itself."""
    table = METHODS.get(type(obj))
    entry = table.get(name) if table else None
    if entry is None:
        if type(obj) is MapValue and isinstance(obj.get(name), CALLABLE):
            return vm.call(obj.get(name), args)
        if obj is None:
            raise bad(f"Cannot call '{name}' because the value is shunyam")
        raise AkashaRuntimeError(f"{type_name(obj)} has no method '{name}'", kind="NameError",
                                 suggestion=did_you_mean(name, table or ()))
    fn, fewest, most = entry
    if len(args) < fewest or (most is not None and len(args) > most):
        raise bad(f"{name}() needs {arity_text(fewest, most)} argument(s), but got {len(args)}")
    return fn(vm, obj, args)


def text(v: Any, what: str) -> str:
    if type(v) is not str:
        raise bad(f"{what} needs a Padam, not {type_name(v)}")
    return v


def whole(v: Any, what: str) -> int:
    if type(v) is not int:
        raise bad(f"{what} needs a Sankhya, not {type_name(v)}")
    return v


# ── Shared by every collection ───────────────────────────────────────────────

@method((list, str, tuple, MapValue, SetValue, RangeValue), "parimaanam length")
def _length(vm, v, args):
    return len(v)


@method((list, str, tuple, MapValue, SetValue, RangeValue), "contains undu", 1, 1)
def _contains(vm, v, args):
    return ops.contains(args[0], v)


@method((list, tuple, RangeValue, SetValue), "map", 1, 1)
def _map(vm, v, args):
    return [vm.call(args[0], [x]) for x in collect(vm, v)]


@method((list, tuple, RangeValue, SetValue), "filter", 1, 1)
def _filter(vm, v, args):
    return [x for x in collect(vm, v) if truthy(vm.call(args[0], [x]))]


@method((list, tuple, RangeValue, SetValue), "each", 1, 1)
def _each(vm, v, args):
    for x in collect(vm, v):
        vm.call(args[0], [x])


@method((list, tuple, RangeValue, SetValue), "reduce", 1, 2)
def _reduce(vm, v, args):
    # Both orders are accepted: reduce(fn, start) and reduce(start, fn).
    if len(args) == 2 and isinstance(args[1], CALLABLE) and not isinstance(args[0], CALLABLE):
        args = [args[1], args[0]]
    items = collect(vm, v)
    if len(args) == 2:
        acc = args[1]
    elif items:
        acc = items.pop(0)
    else:
        raise AkashaRuntimeError("reduce() of an empty collection needs a starting value",
                                 kind="ValueError")
    for x in items:
        acc = vm.call(args[0], [acc, x])
    return acc


@method((list, tuple, RangeValue, SetValue), "any", 1, 1)
def _any(vm, v, args):
    return any(truthy(vm.call(args[0], [x])) for x in collect(vm, v))


@method((list, tuple, RangeValue, SetValue), "all", 1, 1)
def _all(vm, v, args):
    return all(truthy(vm.call(args[0], [x])) for x in collect(vm, v))


@method((list, tuple, RangeValue, SetValue), "find", 1, 1)
def _find(vm, v, args):
    for x in collect(vm, v):
        if truthy(vm.call(args[0], [x])):
            return x
    return None


@method((list, tuple, RangeValue, SetValue), "sum motham")
def _sum(vm, v, args):
    items = collect(vm, v)
    for x in items:
        if not is_number(x):
            raise bad(f"sum() needs numbers, not {type_name(x)}")
    return total(vm, items)


@method((list, tuple, RangeValue, SetValue), "max peddadi")
def _max(vm, v, args):
    return extreme([collect(vm, v)], ">", "max")


@method((list, tuple, RangeValue, SetValue), "min chinnadi")
def _min(vm, v, args):
    return extreme([collect(vm, v)], "<", "min")


@method((RangeValue, tuple, SetValue), "to_list")
def _to_list(vm, v, args):
    return collect(vm, v)


# ── Patrika ──────────────────────────────────────────────────────────────────

@method(list, "cherchu push", 1, None)
def _push(vm, v, args):
    vm.host.reserve(len(args))
    if len(v) + len(args) > vm.host.limits.size:
        vm.host.reserve(len(v) + len(args))
    v.extend(args)


@method(list, "rosi pop")
def _pop(vm, v, args):
    if not v:
        raise AkashaRuntimeError("Cannot pop from an empty Patrika", kind="IndexError")
    return v.pop()


@method(list, "insert", 2, 2)
def _insert(vm, v, args):
    vm.host.reserve(1)
    v.insert(whole(args[0], "insert()"), args[1])


@method(list, "remove_at theesey", 1, 1)
def _remove_at(vm, v, args):
    return v.pop(ops._position(args[0], len(v), "Patrika"))


@method(list, "remove", 1, 1)
def _remove(vm, v, args):
    for i, x in enumerate(v):
        if equal(x, args[0]):
            del v[i]
            return True
    return False


@method(list, "clear")
def _clear(vm, v, args):
    v.clear()


@method(list, "copy")
def _copy(vm, v, args):
    return collect(vm, v)


@method((list, tuple), "first", 0, 0)
def _first(vm, v, args):
    return v[0] if v else None


@method((list, tuple), "last", 0, 0)
def _last(vm, v, args):
    return v[-1] if v else None


@method((list, tuple, str), "index_of", 1, 1)
def _index_of(vm, v, args):
    if type(v) is str:
        return v.find(text(args[0], "index_of()"))
    return next((i for i, x in enumerate(v) if equal(x, args[0])), -1)


@method((list, tuple, str), "count", 1, 1)
def _count(vm, v, args):
    if type(v) is str:
        return v.count(text(args[0], "count()"))
    return sum(1 for x in v if equal(x, args[0]))


@method((list, tuple), "reverse")
def _reverse(vm, v, args):
    return list(reversed(collect(vm, v)))


@method((list, tuple, SetValue), "join", 0, 1)
def _join(vm, v, args):
    sep = text(args[0], "join()") if args else ""
    parts = [show(x) for x in collect(vm, v)]
    vm.host.reserve(sum(map(len, parts)) + len(sep) * len(parts))
    return sep.join(parts)


def sort_values(vm, items: list, key: Any = None) -> list:
    """Stable sort by the '<' rules of the language."""
    keys = [vm.call(key, [x]) for x in items] if key is not None else items

    def compare(a, b):
        return -1 if ops.less("<", a[0], b[0]) else 1 if ops.less("<", b[0], a[0]) else 0

    if all(map(is_number, keys)) or all(type(k) is str for k in keys):
        order = sorted(range(len(items)), key=keys.__getitem__)
        return [items[i] for i in order]
    return [x for _, x in sorted(zip(keys, items), key=functools.cmp_to_key(compare))]


@method((list, tuple, SetValue), "sort", 0, 1)
def _sort(vm, v, args):
    return sort_values(vm, collect(vm, v), args[0] if args else None)


@method((list, tuple), "unique")
def _unique(vm, v, args):
    return SetValue(v).values()


@method((list, tuple, RangeValue), "chunk", 1, 1)
def _chunk(vm, v, args):
    size = whole(args[0], "chunk()")
    if size < 1:
        raise AkashaRuntimeError("chunk() needs a size of 1 or more", kind="ValueError")
    items = collect(vm, v)
    return [items[i:i + size] for i in range(0, len(items), size)]


@method((list, tuple, RangeValue), "zip", 1, 1)
def _zip(vm, v, args):
    return [tuple(p) for p in zip(collect(vm, v), collect(vm, args[0]))]


@method((list, tuple), "flatten")
def _flatten(vm, v, args):
    out: list = []
    for x in v:
        if type(x) in (list, tuple):
            vm.host.reserve(len(x))
            out.extend(x)
        else:
            out.append(x)
    return out


@method((list, tuple), "group_by", 1, 1)
def _group_by(vm, v, args):
    out = MapValue()
    for x in collect(vm, v):
        k = vm.call(args[0], [x])
        if not out.has(k):
            out.set(k, [])
        out.get(k).append(x)
    return out


# ── Padam ────────────────────────────────────────────────────────────────────

@method(str, "upper")
def _upper(vm, v, args):
    return v.upper()


@method(str, "lower")
def _lower(vm, v, args):
    return v.lower()


@method(str, "title")
def _title(vm, v, args):
    return " ".join(w[:1].upper() + w[1:].lower() for w in v.split(" "))


@method(str, "strip trim")
def _strip(vm, v, args):
    return v.strip()


@method(str, "split", 0, 1)
def _split(vm, v, args):
    sep = text(args[0], "split()") if args else " "
    vm.host.reserve(len(v))
    return list(v) if sep == "" else v.split(sep)


@method(str, "lines")
def _lines(vm, v, args):
    return v.splitlines()


@method(str, "chars")
def _chars(vm, v, args):
    return collect(vm, v)


@method(str, "starts_with", 1, 1)
def _starts(vm, v, args):
    return v.startswith(text(args[0], "starts_with()"))


@method(str, "ends_with", 1, 1)
def _ends(vm, v, args):
    return v.endswith(text(args[0], "ends_with()"))


@method(str, "replace", 2, 2)
def _replace(vm, v, args):
    old, new = text(args[0], "replace()"), text(args[1], "replace()")
    vm.host.reserve(len(v) + v.count(old) * len(new))
    return v.replace(old, new)


@method(str, "repeat", 1, 1)
def _repeat(vm, v, args):
    return ops.arith(vm.host, "*", v, whole(args[0], "repeat()"))


@method(str, "reverse")
def _reverse_text(vm, v, args):
    return v[::-1]


def _pad(vm, v, args, left: bool):
    width = whole(args[0], "padding")
    fill = text(args[1], "padding") if len(args) > 1 else " "
    if len(fill) != 1:
        raise AkashaRuntimeError("The padding must be one character", kind="ValueError")
    vm.host.reserve(max(width, 0))
    return v.rjust(width, fill) if left else v.ljust(width, fill)


@method(str, "pad_left", 1, 2)
def _pad_left(vm, v, args):
    return _pad(vm, v, args, True)


@method(str, "pad_right", 1, 2)
def _pad_right(vm, v, args):
    return _pad(vm, v, args, False)


@method(str, "is_number")
def _is_number(vm, v, args):
    try:
        float(v.strip())
        return True
    except ValueError:
        return False


@method(str, "is_empty")
def _is_empty(vm, v, args):
    return not v.strip()


@method(str, "code")
def _code(vm, v, args):
    if len(v) != 1:
        raise AkashaRuntimeError("code() needs a Padam with one character", kind="ValueError")
    return ord(v)


# ── Naksha ───────────────────────────────────────────────────────────────────

@method(MapValue, "keys")
def _keys(vm, v, args):
    vm.host.reserve(len(v))
    return v.keys()


@method(MapValue, "values")
def _values(vm, v, args):
    vm.host.reserve(len(v))
    return v.values()


@method(MapValue, "entries")
def _entries(vm, v, args):
    vm.host.reserve(len(v))
    return [tuple(p) for p in v.pairs()]


@method(MapValue, "get", 1, 2)
def _get(vm, v, args):
    return v.get(args[0], args[1] if len(args) > 1 else None)


@method(MapValue, "set", 2, 2)
def _set(vm, v, args):
    v.set(args[0], args[1])


@method(MapValue, "remove theesey", 1, 1)
def _remove_key(vm, v, args):
    return v.remove(args[0])


@method(MapValue, "merge", 1, 1)
def _merge(vm, v, args):
    if type(args[0]) is not MapValue:
        raise bad("merge() needs another Naksha")
    vm.host.reserve(len(v) + len(args[0]))
    return MapValue(v.pairs() + args[0].pairs())


@method(MapValue, "copy")
def _copy_map(vm, v, args):
    vm.host.reserve(len(v))
    return MapValue(v.pairs())


# ── Gumpu ────────────────────────────────────────────────────────────────────

@method(SetValue, "add cherchu", 1, None)
def _add(vm, v, args):
    vm.host.reserve(len(args))
    for x in args:
        v.items.setdefault(key_of(x), x)


@method(SetValue, "remove theesey", 1, 1)
def _remove_item(vm, v, args):
    return v.items.pop(key_of(args[0]), None) is not None


def _other_set(vm, args) -> SetValue:
    return args[0] if type(args[0]) is SetValue else SetValue(collect(vm, args[0]))


@method(SetValue, "union", 1, 1)
def _union(vm, v, args):
    return SetValue(v.values() + _other_set(vm, args).values())


@method(SetValue, "common", 1, 1)
def _common(vm, v, args):
    other = _other_set(vm, args)
    return SetValue(x for k, x in v.items.items() if k in other.items)


@method(SetValue, "minus", 1, 1)
def _minus(vm, v, args):
    other = _other_set(vm, args)
    return SetValue(x for k, x in v.items.items() if k not in other.items)


# ── Numbers, results, options ────────────────────────────────────────────────

@method((int, float), "round", 0, 1)
def _round(vm, v, args):
    places = whole(args[0], "round()") if args else 0
    return round(v) if not args else round(v, max(-300, min(300, places)))


@method((int, float), "abs")
def _abs(vm, v, args):
    return abs(v)


@method((ResultValue, OptionValue), "or_else", 1, 1)
def _or_else(vm, v, args):
    good = v.ok if type(v) is ResultValue else v.has
    return v.value if good else args[0]


@method((ResultValue, OptionValue), "unwrap")
def _unwrap(vm, v, args):
    if type(v) is ResultValue:
        if not v.ok:
            raise AkashaRuntimeError(f"unwrap() on Tappu: {show(v.value)}", kind="Error", value=v.value)
    elif not v.has:
        raise AkashaRuntimeError("unwrap() on Ledu", kind="ValueError")
    return v.value


@method(ResultValue, "is_ok")
def _is_ok(vm, v, args):
    return v.ok
