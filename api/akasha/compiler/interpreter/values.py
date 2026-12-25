"""
Akasha values as Python objects, for programs that embed Akasha:

    interp = Interpreter()
    interp.execute(program)
    interp.globals.get("x")      -> AkashaInt(42)

The VM itself works with plain Python values (see akasha/runtime/values.py).
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Any

from ...runtime import values as rt
from ...runtime.errors import AkashaRuntimeError

__all__ = ["AkashaRuntimeError", "SHUNYAM", "box", "unbox", "_to_display_str"]


class AkashaNullType:
    def __repr__(self) -> str:
        return "shunyam"

    def __bool__(self) -> bool:
        return False


SHUNYAM = AkashaNullType()


class _Shown:
    def __repr__(self) -> str:
        return rt.preview(unbox(self))


@dataclass(frozen=True, repr=False)
class AkashaInt(_Shown):
    value: int


@dataclass(frozen=True, repr=False)
class AkashaFloat(_Shown):
    value: float


@dataclass(frozen=True, repr=False)
class AkashaBool(_Shown):
    value: bool

    def __bool__(self) -> bool:
        return self.value


@dataclass(frozen=True, repr=False)
class AkashaString(_Shown):
    value: str


@dataclass(repr=False)
class AkashaArray(_Shown):
    elements: list


@dataclass(repr=False)
class AkashaTuple(_Shown):
    elements: list


@dataclass(repr=False)
class AkashaMap(_Shown):
    pairs: dict


@dataclass(repr=False)
class AkashaStruct(_Shown):
    type_name: str
    fields: dict
    native: Any = None


@dataclass(repr=False)
class AkashaObject(_Shown):
    """Anything else: functions, modules, results, sets and so on."""
    native: Any


def box(v: Any) -> Any:
    t = type(v)
    if v is None:
        return SHUNYAM
    if t is bool:
        return AkashaBool(v)
    if t is int:
        return AkashaInt(v)
    if t is float:
        return AkashaFloat(v)
    if t is str:
        return AkashaString(v)
    if t is list:
        return AkashaArray([box(x) for x in v])
    if t is tuple:
        return AkashaTuple([box(x) for x in v])
    if t is rt.MapValue and all(type(k) in (int, float, str, bool, type(None)) for k in v.keys()):
        return AkashaMap({box(k): box(x) for k, x in v.pairs()})
    if t is rt.StructValue:
        return AkashaStruct(v.type.name, {k: box(x) for k, x in v.fields.items()}, v)
    return AkashaObject(v)


def unbox(v: Any) -> Any:
    if isinstance(v, AkashaNullType):
        return None
    if isinstance(v, (AkashaInt, AkashaFloat, AkashaBool, AkashaString)):
        return v.value
    if isinstance(v, AkashaArray):
        return [unbox(x) for x in v.elements]
    if isinstance(v, AkashaTuple):
        return tuple(unbox(x) for x in v.elements)
    if isinstance(v, AkashaMap):
        return rt.MapValue((unbox(k), unbox(x)) for k, x in v.pairs.items())
    if isinstance(v, (AkashaStruct, AkashaObject)):
        return v.native
    return v


def _to_display_str(v: Any) -> str:
    return rt.show(unbox(v))
