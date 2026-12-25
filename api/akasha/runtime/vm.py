"""
The Akasha virtual machine. Every program runs here, whether it started as a
.akasha file, an .akb file, a REPL line, Studio or the online compiler.

Calls between Akasha functions do not use Python's own stack, so recursion is
limited by Limits.depth and ends in a clear error instead of a crash.
"""

from __future__ import annotations
import sys
from typing import Any, Callable, Optional

from ..compiler.bytecode.opcodes import Code, OpCode as Op
from . import modules, ops
from .builtins import BUILTINS
from .errors import AkashaRuntimeError, InputNeeded, LimitReached
from .host import Host
from .methods import arity_text, call_method
from .suggest import did_you_mean
from .values import (
    LEDU, BoundMethod, Builtin, Cell, EnumType, EnumValue, ErrorValue, Function, MapValue,
    ModuleValue, OptionValue, RangeValue, ResultValue, SecretValue, StructType, StructValue,
    TraitType, VariantMaker, equal, preview, show, truthy, type_name,
)

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)      # Limits.int_bits already bounds number size

_MISSING = object()       # a slot that has no value yet
_DONE = object()
_TIME_CHECK = 1024        # loop passes and calls between looks at the clock
_NATIVE_DEPTH = 60        # callbacks inside callbacks (map inside map ...)


class Frame:
    __slots__ = ("function", "code", "ready", "ip", "stack", "slots", "tries", "globals", "cells")

    def __init__(self, function: Function, slots: list) -> None:
        self.function = function
        self.code: Code = function.code
        self.ready = self.code.ready()
        self.ip = 0
        self.stack: list = []
        self.slots = slots
        self.tries: list[tuple[int, int]] = []
        self.globals = function.globals
        self.cells = function.cells


class AkashaVM:
    """
    vm = AkashaVM(stdout=buffer)      or  AkashaVM(host=SandboxHost(...))
    vm.execute(code)
    """

    def __init__(self, stdout: Any = None, host: Optional[Host] = None,
                 tracer: Optional[Callable[["AkashaVM", Frame, int], None]] = None,
                 loader: Optional[Callable[[str, str], Code]] = None) -> None:
        self.host = host or Host(stdout=stdout)
        self.globals: dict[str, Any] = {}
        self.frames: list[Frame] = []
        self.tracer = tracer
        self._loader = loader
        self._bundle: dict[str, Code] = {}
        self._modules: dict[str, ModuleValue] = {}
        self._loading: list[str] = []
        self._ticks = 0
        self._native = 0

    # ── Running ──────────────────────────────────────────────────────────────

    def execute(self, code: Code) -> Any:
        """Run a compiled file. Its top-level names stay in self.globals."""
        self.host.start()
        self._bundle.update(code.modules)
        self.frames.clear()
        self._native = 0
        try:
            return self._run_function(Function(code, (), self.globals), [])
        except RecursionError:
            raise LimitReached("The program went too deep and was stopped") from None
        except MemoryError:
            raise LimitReached("The program ran out of memory") from None
        finally:
            self.frames.clear()

    def call(self, fn: Any, args: list) -> Any:
        """Call any Akasha function value from Python, as map() and sort() do."""
        if type(fn) is Function:
            return self._run_function(fn, args)
        return self._call_native(fn, args)

    def _run_function(self, fn: Function, args: list) -> Any:
        if self._native >= _NATIVE_DEPTH:
            raise AkashaRuntimeError("Functions passed to map, filter or sort are nested too deeply",
                                     kind="RecursionError")
        base = len(self.frames)
        self._push(fn, args)
        self._native += 1
        try:
            return self._loop(base)
        finally:
            self._native -= 1
            del self.frames[base:]

    def _push(self, fn: Function, args: list) -> Frame:
        code = fn.code
        given = len(args)
        most = len(code.params)
        if not code.required <= given <= most:
            if given < code.required:
                missing = code.params[given:code.required]
                raise AkashaRuntimeError(
                    f"{code.name}() is missing {', '.join(missing)}", kind="TypeError",
                    suggestion=f"It needs {arity_text(code.required, most)} argument(s), but got {given}")
            raise AkashaRuntimeError(
                f"{code.name}() was given too many arguments", kind="TypeError",
                suggestion=f"It needs {arity_text(code.required, most)}, but got {given}")
        if len(self.frames) >= self.host.limits.depth:
            raise AkashaRuntimeError(
                f"{code.name}() called itself too many times ({len(self.frames):,} calls deep)",
                suggestion="Check the okavela that should stop the recursion", kind="RecursionError")
        frame = Frame(fn, args + [_MISSING] * (code.slots - given))
        self.frames.append(frame)
        return frame

    def _call_native(self, fn: Any, args: list) -> Any:
        t = type(fn)
        if t is Builtin:
            fewest, most = fn.arity
            if len(args) < fewest or (most is not None and len(args) > most):
                raise AkashaRuntimeError(f"{fn.name}() needs {arity_text(fewest, most)} argument(s), "
                                         f"but got {len(args)}", kind="TypeError")
            return fn.fn(self, args)
        if t is StructType:
            if len(args) != len(fn.fields):
                raise AkashaRuntimeError(f"{fn.name} has {len(fn.fields)} fields, but got {len(args)} values",
                                         suggestion=f"{fn.name}({', '.join(fn.fields)})", kind="TypeError")
            return self._make_struct(fn, dict(zip(fn.fields, args)))
        if t is VariantMaker:
            if len(args) != fn.count:
                raise AkashaRuntimeError(f"{fn.type.name}.{fn.variant} needs {fn.count} value(s), "
                                         f"but got {len(args)}", kind="TypeError")
            return EnumValue(fn.type, fn.variant, tuple(args))
        if t is BoundMethod:
            method = _user_methods(fn.receiver).get(fn.name)
            if method is not None:
                return self.call(method, [fn.receiver, *args])
        raise AkashaRuntimeError(f"{type_name(fn)} ({preview(fn, 30)}) cannot be called", kind="TypeError",
                                 suggestion="Only a karyam or muppu can be called")

    def _make_struct(self, type_: StructType, fields: dict[str, Any]) -> StructValue:
        for name, wanted in zip(type_.fields, type_.types):
            if wanted:
                fields[name] = ops.coerce(fields[name], wanted, f"Field '{name}'")
        return StructValue(type_, fields)

    # ── The loop ─────────────────────────────────────────────────────────────

    def _loop(self, base: int) -> Any:
        """Run until the frame at index base returns."""
        while True:
            try:
                return self._dispatch(base)
            except (LimitReached, InputNeeded):
                self._locate(sys.exc_info()[1], base)
                raise
            except AkashaRuntimeError as error:
                self._locate(error, base)
                if not self._handle(error, base):
                    raise
            except (RecursionError, MemoryError):
                raise
            except OverflowError:
                error = AkashaRuntimeError("This number is too large", kind="NumberError")
                self._locate(error, base)
                if not self._handle(error, base):
                    raise error from None

    def _locate(self, error: Any, base: int) -> None:
        if not isinstance(error, AkashaRuntimeError):
            return
        frame = self.frames[-1]
        at = min(max(frame.ip - 1, 0), len(frame.code.instructions) - 1)
        ins = frame.code.instructions[at]
        if not error.line:
            error.at(ins.line, ins.col)
            error.filename = frame.code.filename
            for outer, inner in zip(reversed(self.frames[:-1]), reversed(self.frames)):
                calling = outer.code.instructions[max(outer.ip - 1, 0)]
                error.trace.append((inner.code.name + ("" if inner.code.name[0] == "<" else "()"), calling.line))
                if len(error.trace) >= 200:
                    break

    def _handle(self, error: AkashaRuntimeError, base: int) -> bool:
        """Jump to the nearest 'pattuko' or 'vidudala' within these frames."""
        for i in range(len(self.frames) - 1, base - 1, -1):
            frame = self.frames[i]
            if frame.tries:
                del self.frames[i + 1:]
                frame.ip, height = frame.tries.pop()
                del frame.stack[height:]
                caught = ErrorValue(error.message, error.kind, error.line, error.value)
                caught.cause = error
                frame.stack.append(caught)
                return True
        return False

    def _tick(self) -> None:
        self._ticks = 0
        self.host.check_time()

    def _dispatch(self, base: int) -> Any:
        frames, host = self.frames, self.host
        frame = frames[-1]
        ready, stack, slots, ip = frame.ready, frame.stack, frame.slots, frame.ip
        push, pop = stack.append, stack.pop

        while True:
            op, arg = ready[ip]
            ip += 1
            frame.ip = ip

            # Ordered by how often programs use them.
            if op == 13:                                        # LOAD_FAST
                push(slots[arg])
            elif op == 10:                                      # LOAD_CONST
                push(arg)
            elif op == 11:                                      # LOAD_NAME
                value = frame.globals.get(arg, _MISSING)
                if value is _MISSING:
                    value = BUILTINS.get(arg, _MISSING)
                    if value is _MISSING:
                        raise AkashaRuntimeError(
                            f"'{arg}' was not found", kind="NameError",
                            suggestion=did_you_mean(arg, [*frame.globals, *BUILTINS])
                            or f"Declare it first: viluva {arg} = ...")
                push(value)
            elif op == 39:                                      # COMPARE_OP
                b = pop()
                a = stack[-1]
                if arg == "==":
                    stack[-1] = equal(a, b)
                elif arg == "!=":
                    stack[-1] = not equal(a, b)
                elif type(a) is int and type(b) is int:
                    stack[-1] = (a < b if arg == "<" else a <= b if arg == "<="
                                 else a > b if arg == ">" else a >= b)
                else:
                    stack[-1] = ops.less(arg, a, b)
            elif op == 51:                                      # POP_JUMP_IF_FALSE
                value = pop()
                if value is False or (value is not True and not truthy(value)):
                    ip = arg
            elif op == 30:                                      # BINARY_ADD
                b = pop()
                a = stack[-1]
                stack[-1] = a + b if type(a) is int and type(b) is int else ops.add(host, a, b)
            elif op == 31:                                      # BINARY_SUB
                b = pop()
                a = stack[-1]
                stack[-1] = a - b if type(a) is int and type(b) is int else ops.arith(host, "-", a, b)
            elif op == 14:                                      # STORE_FAST
                slots[arg] = pop()
            elif op == 91:                                      # CALL_FUNCTION
                if arg:
                    args = stack[-arg:]
                    del stack[-arg:]
                else:
                    args = []
                fn = pop()
                self._ticks += 1
                if self._ticks > _TIME_CHECK:
                    self._tick()
                if type(fn) is Function:
                    frame = self._push(fn, args)
                    ready, stack, slots, ip = frame.ready, frame.stack, frame.slots, 0
                    push, pop = stack.append, stack.pop
                else:
                    push(self._call_native(fn, args))
            elif op == 93:                                      # RETURN_VALUE
                value = pop()
                frames.pop()
                if len(frames) == base:
                    return value
                frame = frames[-1]
                ready, stack, slots, ip = frame.ready, frame.stack, frame.slots, frame.ip
                push, pop = stack.append, stack.pop
                push(value)
            elif op == 50:                                      # JUMP_ABSOLUTE
                if arg < ip:
                    self._ticks += 1
                    if self._ticks > _TIME_CHECK:
                        self._tick()
                ip = arg
            elif op == 12:                                      # STORE_NAME
                frame.globals[arg] = pop()
            elif op == 1:                                       # POP_TOP
                pop()
            elif op == 82:                                      # FOR_ITER
                value = next(pop(), _DONE)
                if value is _DONE:
                    ip = arg
                else:
                    push(value)
            elif op == 63:                                      # BINARY_SUBSCR
                index = pop()
                stack[-1] = ops.get_index(host, stack[-1], index)
            elif op == 92:                                      # CALL_METHOD
                name, count = arg
                if count:
                    args = stack[-count:]
                    del stack[-count:]
                else:
                    args = []
                obj = pop()
                self._ticks += 1
                if self._ticks > _TIME_CHECK:
                    self._tick()
                fn = self._method(obj, name)
                if fn is None:
                    push(call_method(self, obj, name, args))
                else:
                    if type(fn) is _Plain:
                        fn = fn.fn
                    elif type(obj) in (StructValue, EnumValue):
                        args.insert(0, obj)
                    if type(fn) is Function:
                        frame = self._push(fn, args)
                        ready, stack, slots, ip = frame.ready, frame.stack, frame.slots, 0
                        push, pop = stack.append, stack.pop
                    else:
                        push(self._call_native(fn, args))
            elif op == 32:                                      # BINARY_MUL
                b = pop()
                stack[-1] = ops.arith(host, "*", stack[-1], b)
            elif op == 33:                                      # BINARY_DIV
                b = pop()
                stack[-1] = ops.arith(host, "/", stack[-1], b)
            elif op == 34:                                      # BINARY_MOD
                b = pop()
                stack[-1] = ops.arith(host, "%", stack[-1], b)
            elif op == 35:                                      # BINARY_POW
                b = pop()
                stack[-1] = ops.arith(host, "**", stack[-1], b)
            elif op == 70:                                      # LOAD_ATTR
                stack[-1] = ops.get_field(stack[-1], arg)
            elif op == 15:                                      # LOAD_CELL
                value = slots[arg].value
                if value is _MISSING:
                    raise self._too_early(frame, arg)
                push(value)
            elif op == 16:                                      # STORE_CELL
                slots[arg].value = pop()
            elif op == 17:                                      # LOAD_FREE
                value = frame.cells[arg].value
                if value is _MISSING:
                    raise AkashaRuntimeError(f"'{frame.code.free_names[arg]}' is used before it has a value",
                                             kind="NameError")
                push(value)
            elif op == 18:                                      # STORE_FREE
                frame.cells[arg].value = pop()
            elif op == 94:                                      # PRINT_EXPR
                if arg:
                    args = stack[-arg:]
                    del stack[-arg:]
                    host.write(" ".join([show(a) for a in args]) + "\n")
                else:
                    host.write("\n")
                push(None)
            elif op == 66:                                      # FORMAT_VALUE
                stack[-1] = show(stack[-1]) if arg is None else _format(stack[-1], arg)
            elif op == 67:                                      # BUILD_STRING
                parts = stack[-arg:] if arg else []
                if arg:
                    del stack[-arg:]
                host.reserve(sum(map(len, parts)))
                push("".join(parts))
            elif op == 64:                                      # STORE_SUBSCR
                value, index, box = pop(), pop(), pop()
                if type(box) is MapValue:
                    host.reserve(1)
                ops.set_index(box, index, value)
            elif op == 71:                                      # STORE_ATTR
                value = pop()
                ops.set_field(pop(), arg, value)
            elif op == 60:                                      # BUILD_LIST
                host.reserve(arg)
                items = stack[-arg:] if arg else []
                if arg:
                    del stack[-arg:]
                push(items)
            elif op == 61:                                      # BUILD_MAP
                host.reserve(arg)
                made = MapValue()
                if arg:
                    flat = stack[-2 * arg:]
                    del stack[-2 * arg:]
                    for i in range(0, len(flat), 2):
                        made.set(flat[i], flat[i + 1])
                push(made)
            elif op == 62:                                      # BUILD_TUPLE
                items = tuple(stack[-arg:]) if arg else ()
                if arg:
                    del stack[-arg:]
                push(items)
            elif op == 36:                                      # UNARY_NEGATIVE
                stack[-1] = ops.negate(stack[-1])
            elif op == 37:                                      # UNARY_NOT
                stack[-1] = not truthy(stack[-1])
            elif op == 38:                                      # TO_BOOL
                stack[-1] = truthy(stack[-1])
            elif op == 52:                                      # POP_JUMP_IF_TRUE
                if truthy(pop()):
                    ip = arg
            elif op == 53:                                      # JUMP_IF_VALUE_OR_POP
                value = stack[-1]
                if value is None or value is LEDU:
                    pop()
                else:
                    ip = arg
            elif op == 40:                                      # CONTAINS
                box = pop()
                stack[-1] = ops.contains(stack[-1], box)
            elif op == 41:                                      # BUILD_RANGE
                end = pop()
                stack[-1] = ops.make_range(stack[-1], end, arg == 1)
            elif op == 80:                                      # GET_ITER
                stack[-1] = ops.iterate(host, stack[-1])
            elif op == 81:                                      # GET_PAIR_ITER
                stack[-1] = ops.iterate_pairs(host, stack[-1])
            elif op == 65:                                      # UNPACK
                value = pop()
                if arg < 0:
                    value = list(value.values) if type(value) is EnumValue else [value.value]
                    arg = -arg
                stack.extend(reversed(ops.unpack(value, arg)))
            elif op == 90:                                      # MAKE_FUNCTION
                push(Function(arg, tuple(slots[i] if local else frame.cells[i] for local, i in arg.free),
                              frame.globals))
            elif op == 19:                                      # NEW_CELLS
                for i in arg:
                    slots[i] = Cell(_MISSING)
            elif op == 20:                                      # WRAP_CELLS
                for i in arg:
                    slots[i] = Cell(slots[i])
            elif op == 21:                                      # IS_SET
                value = slots[arg]
                push((value.value if type(value) is Cell else value) is not _MISSING)
            elif op == 77:                                      # CHECK_TYPE
                stack[-1] = ops.coerce(stack[-1], arg[0], arg[1])
            elif op == 100:                                     # MATCH_VALUE
                pattern = pop()
                stack[-1] = _matches(stack[-1], pattern)
            elif op == 101:                                     # MATCH_VARIANT
                pattern = pop()
                stack[-1] = _matches_variant(stack[-1], pattern, arg)
            elif op == 2:                                       # DUP_TOP
                push(stack[-1])
            elif op == 3:                                       # DUP_TWO
                stack.extend(stack[-2:])
            elif op == 102:                                     # SETUP_TRY
                frame.tries.append((arg, len(stack)))
            elif op == 103:                                     # POP_TRY
                frame.tries.pop()
            elif op == 104:                                     # RAISE
                value = pop()
                if type(value) is ErrorValue:
                    raise AkashaRuntimeError(value.message, kind=value.kind, value=value.value)
                raise AkashaRuntimeError(show(value, 10_000), kind="Error", value=value)
            elif op == 105:                                     # RERAISE
                raise pop().cause
            elif op == 106:                                     # IS_FAILURE
                value = stack[-1]
                stack[-1] = (type(value) is ResultValue and not value.ok) or value is LEDU
            elif op == 107:                                     # UNWRAP
                value = stack[-1]
                if type(value) in (ResultValue, OptionValue):
                    stack[-1] = call_method(self, value, "unwrap", [])
            elif op == 78:                                      # MAKE_SECRET
                stack[-1] = SecretValue(stack[-1])
            elif op == 72:                                      # MAKE_STRUCT
                push(StructType(arg[0], list(arg[1]), list(arg[2])))
            elif op == 73:                                      # BUILD_STRUCT
                values = stack[-len(arg):] if arg else []
                if arg:
                    del stack[-len(arg):]
                stack[-1] = self._struct_literal(stack[-1], arg, values)
            elif op == 74:                                      # MAKE_ENUM
                push(EnumType(arg[0], dict(arg[1])))
            elif op == 75:                                      # MAKE_TRAIT
                name, required, defaults = arg
                fns = stack[len(stack) - len(defaults):]
                del stack[len(stack) - len(defaults):]
                push(TraitType(name, list(required), dict(zip(defaults, fns))))
            elif op == 76:                                      # MAKE_IMPL
                fns = stack[len(stack) - len(arg):]
                del stack[len(stack) - len(arg):]
                trait = pop()
                _implement(pop(), trait, dict(zip(arg, fns)))
            elif op == 110:                                     # IMPORT
                push(self._import(arg, frame.code.filename))
            elif op == 111:                                     # LINE
                if self.tracer:
                    self.tracer(self, frame, arg)
            else:
                raise AkashaRuntimeError(f"This .akb file has an unknown instruction ({op})")

    # ── Helpers for single instructions ──────────────────────────────────────

    def _too_early(self, frame: Frame, slot: int) -> AkashaRuntimeError:
        name = next((n for n, s, *_ in frame.code.variables if s == slot), "This variable")
        return AkashaRuntimeError(f"'{name}' is used before it has a value", kind="NameError")

    def _method(self, obj: Any, name: str) -> Any:
        """A method written in Akasha, or None if this is a built-in one."""
        t = type(obj)
        if t is StructValue:
            found = obj.type.methods.get(name)
            if found is None:
                if name in obj.fields:                # a function stored in a field
                    return _Plain(obj.fields[name])
                raise AkashaRuntimeError(f"{obj.type.name} has no method '{name}'", kind="NameError",
                                         suggestion=did_you_mean(name, obj.type.methods))
            return found
        if t is EnumValue:
            found = obj.type.methods.get(name)
            if found is None:
                raise AkashaRuntimeError(f"{obj.type.name} has no method '{name}'", kind="NameError",
                                         suggestion=did_you_mean(name, obj.type.methods))
            return found
        if t in (StructType, EnumType, ModuleValue):
            return ops.get_field(obj, name)
        return None

    def _struct_literal(self, type_: Any, names: tuple, values: list) -> StructValue:
        if type(type_) is not StructType:
            raise AkashaRuntimeError(f"{preview(type_, 30)} is not a rachana", kind="TypeError")
        fields = dict(zip(names, values))
        unknown = [n for n in names if n not in type_.fields]
        if unknown:
            raise AkashaRuntimeError(f"{type_.name} has no field '{unknown[0]}'", kind="NameError",
                                     suggestion=did_you_mean(unknown[0], type_.fields))
        missing = [n for n in type_.fields if n not in fields]
        if missing:
            raise AkashaRuntimeError(f"{type_.name} is missing {', '.join(missing)}", kind="TypeError")
        return self._make_struct(type_, {n: fields[n] for n in type_.fields})

    # ── Imports ──────────────────────────────────────────────────────────────

    def _import(self, request: tuple, filename: str) -> Any:
        name, wanted, is_path = request
        module = None if is_path else modules.load(name)
        if module is None and len(wanted) == 1 and wanted[0] in modules.MODULES:
            # The first version of the language wrote this the other way round.
            name, wanted = wanted[0], (name,)
            module = modules.load(name)
        if module is None:
            module = self._import_file(name, filename)
        if not wanted:
            return module
        found = []
        for member in wanted:
            if member not in module.members:
                raise AkashaRuntimeError(f"Module '{name}' has no '{member}'", kind="NameError",
                                         suggestion=did_you_mean(member, module.members))
            found.append(module.members[member])
        return found

    def _import_file(self, name: str, importer: str) -> ModuleValue:
        key = name if name.endswith((".akasha", ".aka")) else name + ".akasha"
        code = self._bundle.get(key)
        if code is None and self._loader is not None and self.host.allows_system:
            code = self._loader(key, importer)
        if code is None:
            hint = did_you_mean(name, modules.MODULES) or \
                f"Built-in modules: {', '.join(sorted(modules.MODULES))}"
            raise AkashaRuntimeError(f"Module '{name}' was not found", suggestion=hint, kind="ImportError")
        where = code.filename
        if where in self._modules:
            return self._modules[where]
        if where in self._loading:
            raise AkashaRuntimeError(f"'{name}' and this file import each other", kind="ImportError")
        self._loading.append(where)
        self._bundle.update(code.modules)
        members: dict[str, Any] = {}
        try:
            self._run_function(Function(code, (), members), [])
        finally:
            self._loading.pop()
        shown = {n: members[n] for n in code.exports if n in members} if code.exports else members
        module = ModuleValue(name.rsplit("/", 1)[-1].split(".")[0], shown)
        self._modules[where] = module
        return module


class _Plain:
    """Marks a callable that must not receive the object as its first argument."""
    __slots__ = ("fn",)

    def __init__(self, fn: Any) -> None:
        self.fn = fn


def _user_methods(v: Any) -> dict:
    return v.type.methods if type(v) in (StructValue, EnumValue) else {}


def _format(v: Any, spec: str) -> str:
    if type(v) not in (int, float, str):
        v = show(v)
    try:
        return format(v, spec)
    except (ValueError, OverflowError):
        raise AkashaRuntimeError(f"The format ':{spec}' does not work with {type_name(v)}",
                                 kind="TypeError") from None


def _matches(value: Any, pattern: Any) -> bool:
    t = type(pattern)
    if t is RangeValue:
        return ops.contains(value, pattern) if type(value) in (int, float) else equal(value, pattern)
    if t in (StructType, EnumType):
        return type(value) in (StructValue, EnumValue) and value.type is pattern
    if t is Builtin and pattern.name[0].isupper():        # sthithi Sankhya => ...
        return type_name(value) == pattern.name
    return equal(value, pattern)


def _matches_variant(value: Any, pattern: Any, count: int) -> bool:
    if type(pattern) is VariantMaker:
        if pattern.count != count:
            raise AkashaRuntimeError(f"{pattern.type.name}.{pattern.variant} holds {pattern.count} value(s), "
                                     f"but this pattern names {count}", kind="TypeError")
        return type(value) is EnumValue and value.type is pattern.type and value.variant == pattern.variant
    if type(pattern) is Builtin:
        if type(value) is ResultValue:
            return pattern.name == ("Sari" if value.ok else "Tappu")
        return type(value) is OptionValue and value.has and pattern.name == "Undu"
    raise AkashaRuntimeError(f"{preview(pattern, 30)} cannot be used as a pattern", kind="TypeError")


def _implement(type_: Any, trait: Any, methods: dict[str, Any]) -> None:
    if type(type_) not in (StructType, EnumType):
        raise AkashaRuntimeError(f"adugu needs a rachana or vishayam, not {type_name(type_)}", kind="TypeError")
    if trait is not None:
        if type(trait) is not TraitType:
            raise AkashaRuntimeError(f"{preview(trait, 30)} is not a nerpu", kind="TypeError")
        missing = [n for n in trait.required if n not in methods and n not in type_.methods]
        if missing:
            raise AkashaRuntimeError(f"{type_.name} must have {', '.join(m + '()' for m in missing)} "
                                     f"to be a {trait.name}", kind="TypeError")
        for name, fn in trait.defaults.items():
            type_.methods.setdefault(name, fn)
        type_.traits.add(trait.name)
    type_.methods.update(methods)
