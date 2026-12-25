"""
Turns the syntax tree into bytecode.

Names are resolved here rather than while running:

  * top-level names live in the file's globals and are found by name
  * names inside functions and blocks get a numbered slot
  * a slot that a closure also uses becomes a shared cell, and each pass through
    a loop body gets fresh cells, so closures made in a loop do not share one

This is also where changing a sthiram is refused, and where the editor's
warnings come from.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from ..ast_nodes.nodes import (
    ArrayLiteral, Assignment, AugAssign, BinaryOp, Block, BoolLiteral, BreakStmt, Call,
    Closure, ConstDecl, ContinueStmt, DestructureDecl, EnumDecl, ExportStmt, ExprStatement,
    FieldAccess, FieldAssignment, FloatLiteral, ForEachStmt, FormattedValue, FStringLiteral,
    FunctionDecl, Identifier, IfStmt, ImplBlock, ImportStmt, Index, IndexAssignment, IntLiteral,
    LoopStmt, MapLiteral, MatchStmt, MethodCall, Node, NullLiteral, Program, PropagateError,
    RangeExpr, ReturnStmt, SecretDecl, Slice, StringLiteral, StructDecl, StructLiteral,
    ThrowStmt, TraitDecl, TryStmt, TupleLiteral, TypeAnnotation, UnaryOp, UnsafeBlock,
    VarDecl, VariantPattern, WhileStmt, Wildcard,
)
from ...runtime.builtins import BUILTINS
from ...runtime.errors import AkashaCompileError
from ...runtime.suggest import did_you_mean
from .opcodes import CMP_SYMBOLS, JUMPS, Code, Instruction, OpCode as Op

BUILTIN_TYPES = frozenset({
    "Sankhya", "Dasamsam", "Padam", "Nijam", "Byte", "Patrika", "Naksha", "Gumpu",
    "Janta", "Vikalpa", "Phalitham", "Shunyam", "Karyam",
})
_ARITHMETIC = {"+": Op.BINARY_ADD, "-": Op.BINARY_SUB, "*": Op.BINARY_MUL,
               "/": Op.BINARY_DIV, "%": Op.BINARY_MOD, "**": Op.BINARY_POW}


@dataclass
class Warning_:
    message: str
    line: int
    col: int
    length: int = 1
    hint: str = ""


@dataclass
class Known:
    """What the compiler knows about one top-level name."""
    const: bool = False
    type: Optional[tuple] = None
    is_type: bool = False


class Names:
    """Top-level names. The REPL keeps one of these between lines."""

    def __init__(self) -> None:
        self.known: dict[str, Known] = {}


class _Label:
    __slots__ = ("at",)

    def __init__(self) -> None:
        self.at = -1


@dataclass(eq=False)
class _Var:
    name: str
    owner: "_Function"
    slot: int
    line: int
    col: int = 0
    const: bool = False
    type: Optional[tuple] = None
    is_type: bool = False
    shared: bool = False
    read: bool = False
    param: bool = False
    last_line: int = 1_000_000_000


@dataclass(eq=False)
class _Scope:
    vars: dict[str, _Var] = field(default_factory=dict)
    pending: dict[str, Node] = field(default_factory=dict)   # declared further down
    early: dict[str, _Var] = field(default_factory=dict)     # pending, but a closure needs it


@dataclass(eq=False)
class _Function:
    code: Code
    parent: Optional["_Function"]
    items: list[Any] = field(default_factory=list)     # Instructions and Labels
    scopes: list[_Scope] = field(default_factory=list)
    outer: list[_Var] = field(default_factory=list)    # variables of enclosing functions
    unwind: list[tuple] = field(default_factory=list)  # loops and try blocks we are inside
    returns: Optional[tuple] = None
    const_index: dict[Any, int] = field(default_factory=dict)


class BytecodeCompiler:
    def __init__(self, filename: str = "<akasha>", names: Optional[Names] = None,
                 debug: bool = False) -> None:
        self.filename = filename
        self.names = names or Names()
        self.debug = debug
        self.warnings: list[Warning_] = []
        self._uses: list[tuple[str, int, int]] = []
        self._undeclared: set[str] = set()     # assigned at the top level without viluva
        self._line = 1
        self._col = 0
        self._fn: _Function = None            # type: ignore[assignment]

    # ══ Entry points ═════════════════════════════════════════════════════════

    def compile(self, program: Program) -> Code:
        return self._whole(lambda: self._module(program), program.body)

    def compile_value(self, node: Node) -> Code:
        """For the REPL: a program whose result is the value of one expression."""
        def body() -> None:
            self._expr(node)
            self._emit(Op.RETURN_VALUE)
        return self._whole(body, [])

    def _whole(self, body, statements: list[Node]) -> Code:
        self._fn = _Function(Code("<module>", self.filename), None, scopes=[])
        self._scan_globals(statements)
        try:
            body()
        except RecursionError:
            raise AkashaCompileError("This code is nested too deeply", self._line, self._col) from None
        code = self._finish()
        for name, line, col in self._uses:
            if name not in self.names.known and name not in BUILTINS:
                self._warn(f"'{name}' is not defined", line, col, len(name),
                           did_you_mean(name, [*self.names.known, *BUILTINS]))
        # A 'vidudala' block is compiled once per way out, so drop repeats.
        unique = {(w.line, w.col, w.message): w for w in self.warnings}
        self.warnings = [unique[k] for k in sorted(unique)]
        return code

    def _module(self, program: Program) -> None:
        self._statements(program.body, False)
        self._emit(Op.LOAD_CONST, self._const(None))
        self._emit(Op.RETURN_VALUE)

    def _scan_globals(self, statements: Iterable[Node]) -> None:
        """Learn top-level names first, so functions can use ones declared below them."""
        exports: list[str] = []
        pending: list[tuple[Known, TypeAnnotation]] = []
        for node in statements:
            exported = isinstance(node, ExportStmt)
            node = node.decl if exported else node
            declared = _declared_names(node)
            for name in declared:
                known = Known(const=isinstance(node, ConstDecl),
                              is_type=isinstance(node, (StructDecl, EnumDecl, TraitDecl, ImportStmt)))
                old = self.names.known.get(name)
                if old and old.const:
                    raise AkashaCompileError(
                        f"'{name}' is already a sthiram, so it cannot be declared again",
                        node.line, node.col)
                self.names.known[name] = known
                if isinstance(node, (VarDecl, ConstDecl)) and node.type_:
                    pending.append((known, node.type_))
            if isinstance(node, ExprStatement) and isinstance(node.expr, Assignment):
                if node.expr.name not in self.names.known:
                    self.names.known[node.expr.name] = Known()
                    self._undeclared.add(node.expr.name)
            if exported:
                exports += declared
        for known, annotation in pending:
            known.type = self._annotation(annotation, quiet=True)
        self._fn.code.exports = exports

    # ══ Emitting ═════════════════════════════════════════════════════════════

    def _at(self, node: Node) -> None:
        if node.line:
            self._line, self._col = node.line, node.col

    def _emit(self, op: Op, arg: Any = 0) -> None:
        self._fn.items.append(Instruction(op, arg, self._line, self._col))

    def _place(self, label: _Label) -> None:
        self._fn.items.append(label)

    def _const(self, value: Any) -> int:
        fn = self._fn
        try:
            key = (type(value), repr(value) if isinstance(value, float) else value)
            if key in fn.const_index:
                return fn.const_index[key]
        except TypeError:
            key = None
        fn.code.constants.append(value)
        at = len(fn.code.constants) - 1
        if key is not None and not isinstance(value, Code):
            try:
                fn.const_index[key] = at
            except TypeError:
                pass
        return at

    def _name(self, name: str) -> int:
        names = self._fn.code.names
        if name not in names:
            names.append(name)
        return names.index(name)

    def _finish(self) -> Code:
        """Settle labels, and decide which variables need to be shared cells."""
        fn = self._fn
        code = fn.code
        kept: list[Any] = []
        for item in fn.items:
            if isinstance(item, _Label):
                kept.append(item)
                continue
            arg = item.arg
            if isinstance(arg, _Var):
                if arg.owner is not fn:
                    item.opcode = {Op.LOAD_FAST: Op.LOAD_FREE, Op.STORE_FAST: Op.STORE_FREE}[item.opcode]
                    item.arg = fn.outer.index(arg)
                else:
                    if arg.shared and item.opcode is not Op.IS_SET:
                        item.opcode = {Op.LOAD_FAST: Op.LOAD_CELL, Op.STORE_FAST: Op.STORE_CELL}[item.opcode]
                    item.arg = arg.slot
            elif isinstance(arg, _Scope):          # NEW_CELLS / WRAP_CELLS
                slots = tuple(v.slot for v in arg.vars.values() if v.shared)
                if not slots:
                    continue
                item.arg = self._const(slots)
            kept.append(item)
        for item in kept:
            if isinstance(item, _Label):
                item.at = len(code.instructions)
            else:
                code.instructions.append(item)
        if any(isinstance(i, _Label) and i.at == len(code.instructions) for i in kept):
            code.instructions.append(Instruction(Op.LOAD_CONST, self._const(None), self._line, self._col))
            code.instructions.append(Instruction(Op.RETURN_VALUE, 0, self._line, self._col))
        for ins in code.instructions:
            if ins.opcode in JUMPS:
                ins.arg = ins.arg.at
        return code

    def _warn(self, message: str, line: int, col: int, length: int = 1, hint: str = "") -> None:
        self.warnings.append(Warning_(message, line, col, length, hint))

    # ══ Scopes and variables ═════════════════════════════════════════════════

    def _open_scope(self, statements: Iterable[Node] = ()) -> _Scope:
        scope = _Scope()
        for node in statements:
            for name in _declared_names(node):
                scope.pending.setdefault(name, node)
        self._fn.scopes.append(scope)
        self._emit(Op.NEW_CELLS, scope)
        return scope

    def _close_scope(self) -> None:
        scope = self._fn.scopes.pop()
        for var in scope.vars.values():
            var.last_line = self._line
            self._fn.code.variables = [
                (n, s, first, self._line if (n, s) == (var.name, var.slot) and last > self._line else last)
                for n, s, first, last in self._fn.code.variables]
            if not (var.read or var.param or var.is_type or var.name.startswith("_")
                    or var.name.startswith(".")):
                self._warn(f"'{var.name}' is never used", var.line, var.col, len(var.name))

    def _new_var(self, name: str, line: int = 0, col: int = 0) -> _Var:
        code = self._fn.code
        var = _Var(name, self._fn, code.slots, line or self._line, col or self._col)
        code.slots += 1
        if not name.startswith("."):
            code.variables.append((name, var.slot, var.line, var.last_line))
        return var

    def _temp(self) -> _Var:
        """A slot for the compiler's own use."""
        return self._new_var(".temp")

    def _declare(self, name: str, const: bool = False, type_: Optional[tuple] = None,
                 is_type: bool = False) -> Optional[_Var]:
        """Declare a name here. Returns None at the top level, where names are global."""
        if not self._fn.scopes:
            self.names.known[name] = Known(const, type_, is_type)
            return None
        scope = self._fn.scopes[-1]
        old = scope.vars.get(name)
        if old and old.const:
            raise AkashaCompileError(f"'{name}' is already a sthiram, so it cannot be declared again",
                                     self._line, self._col)
        var = old or scope.early.pop(name, None) or self._new_var(name)
        var.const, var.type, var.is_type = const, type_, is_type
        var.line, var.col = self._line, self._col
        scope.vars[name] = var
        scope.pending.pop(name, None)
        return var

    def _find(self, name: str) -> Optional[_Var]:
        fn: Optional[_Function] = self._fn
        crossed: list[_Function] = []
        while fn is not None:
            for scope in reversed(fn.scopes):
                var = scope.vars.get(name)
                if var is None and crossed:
                    var = scope.early.get(name)
                    if var is None and name in scope.pending:
                        # A closure uses a name that its block declares further down.
                        here, self._fn = self._fn, fn
                        node = scope.pending[name]
                        var = self._new_var(name, node.line, node.col)
                        var.const = isinstance(node, ConstDecl)
                        self._fn = here
                        scope.early[name] = var
                if var is not None:
                    if crossed:
                        var.shared = True
                        if var.name in scope.early:
                            scope.vars.setdefault(".early " + name, var)
                        for inner in crossed:
                            if var not in inner.outer:
                                inner.outer.append(var)
                    return var
            crossed.append(fn)
            fn = fn.parent
        return None

    def _load(self, name: str) -> None:
        var = self._find(name)
        if var is not None:
            var.read = True
            self._emit(Op.LOAD_FAST, var)
        else:
            self._uses.append((name, self._line, self._col))
            self._emit(Op.LOAD_NAME, self._name(name))

    def _store_var(self, name: str, var: Optional[_Var]) -> None:
        if var is not None:
            self._emit(Op.STORE_FAST, var)
        else:
            self._emit(Op.STORE_NAME, self._name(name))

    def _assign(self, name: str) -> None:
        """name = (top of stack), for a name that should already exist."""
        var = self._find(name)
        known = var or self.names.known.get(name)
        if known is not None and known.const:
            raise AkashaCompileError(f"'{name}' is a sthiram (constant), so it cannot be changed",
                                     self._line, self._col,
                                     suggestion=f"Declare it with viluva if it needs to change")
        if known is None or (var is None and name in self._undeclared):
            self._undeclared.discard(name)
            self._warn(f"'{name}' was not declared", self._line, self._col, 1,
                       did_you_mean(name, self._visible()) or f"Write viluva {name} = ... the first time")
            if known is None:
                var = self._declare(name)
                if var:
                    var.read = True
        elif known.type:
            self._check(known.type, f"'{name}'")
        self._store_var(name, var)

    def _visible(self) -> list[str]:
        out = list(self.names.known)
        fn: Optional[_Function] = self._fn
        while fn is not None:
            for scope in fn.scopes:
                out += [n for n in scope.vars if not n.startswith(".")]
            fn = fn.parent
        return out

    # ══ Types ════════════════════════════════════════════════════════════════

    def _annotation(self, node: Optional[TypeAnnotation], quiet: bool = False) -> Optional[tuple]:
        """A checkable form of a type, or None when there is nothing to check."""
        if node is None:
            return None
        params = [self._annotation(p, quiet) for p in node.params]
        if node.name not in BUILTIN_TYPES:
            var = self._find(node.name)
            known = var or self.names.known.get(node.name)
            if known is None or not known.is_type:
                if not quiet:
                    self._warn(f"Unknown type '{node.name}'", node.line, node.col, len(node.name),
                               did_you_mean(node.name, BUILTIN_TYPES))
                return None
            if var:
                var.read = True
        if params and all(p is not None for p in params):
            return (node.name, *params)
        return (node.name,)

    def _check(self, wanted: Optional[tuple], what: str) -> None:
        if wanted:
            self._emit(Op.CHECK_TYPE, self._const((wanted, what)))

    # ══ Statements ═══════════════════════════════════════════════════════════

    def _statements(self, body: list[Node], value: bool) -> None:
        """With value=True, leave the value of the last statement on the stack."""
        last = len(body) - 1
        for i, node in enumerate(body):
            self._at(node)
            if self.debug and not isinstance(node, (StructDecl, EnumDecl, TraitDecl, ImplBlock)):
                self._emit(Op.LINE, self._line)
            if value and i == last:
                self._statement_value(node)
                return
            self._statement(node)
            if i < last and isinstance(node, (ReturnStmt, BreakStmt, ContinueStmt, ThrowStmt)):
                self._warn("This line can never run", body[i + 1].line, body[i + 1].col)
        if value:
            self._emit(Op.LOAD_CONST, self._const(None))

    def _statement_value(self, node: Node) -> None:
        if isinstance(node, ExprStatement):
            self._expr(node.expr)
        elif isinstance(node, IfStmt):
            self._if(node, True)
        elif isinstance(node, MatchStmt):
            self._match(node, True)
        elif isinstance(node, TryStmt):
            self._try(node, True)
        elif isinstance(node, UnsafeBlock):
            self._block(node.body, True)
        else:
            self._statement(node)
            if not isinstance(node, (ReturnStmt, BreakStmt, ContinueStmt, ThrowStmt)):
                self._emit(Op.LOAD_CONST, self._const(None))

    def _block(self, block: Block, value: bool = False) -> None:
        self._open_scope(block.body)
        self._statements(block.body, value)
        self._close_scope()

    def _statement(self, node: Node) -> None:
        self._at(node)
        handler = getattr(self, "_do_" + type(node).__name__, None)
        if handler is None:
            self._expr(node)
            self._emit(Op.POP_TOP)
        else:
            handler(node)

    def _do_ExprStatement(self, node: ExprStatement) -> None:
        expr = node.expr
        if isinstance(expr, (Assignment, AugAssign, IndexAssignment, FieldAssignment)):
            self._at(expr)
            self._assignment(expr, False)
        elif isinstance(expr, IfStmt):
            self._if(expr, False)
        elif isinstance(expr, MatchStmt):
            self._match(expr, False)
        else:
            if isinstance(expr, (IntLiteral, FloatLiteral, BoolLiteral, UnaryOp, BinaryOp, Identifier)) \
                    and not (isinstance(expr, BinaryOp) and expr.operator in ("&&", "||", "??")):
                self._warn("This value is not used", node.line, node.col)
            self._expr(expr)
            self._emit(Op.POP_TOP)

    def _do_VarDecl(self, node: VarDecl) -> None:
        self._declaration(node, False)

    def _do_ConstDecl(self, node: ConstDecl) -> None:
        self._declaration(node, True)

    def _declaration(self, node: Any, const: bool) -> None:
        wanted = self._annotation(node.type_)
        self._expr(node.value)
        self._at(node)
        self._check(wanted, f"'{node.name}'")
        self._store_var(node.name, self._declare(node.name, const, wanted))

    def _do_SecretDecl(self, node: SecretDecl) -> None:
        self._expr(node.value)
        self._at(node)
        self._emit(Op.MAKE_SECRET)
        self._store_var(node.name, self._declare(node.name))

    def _do_DestructureDecl(self, node: DestructureDecl) -> None:
        self._expr(node.value)
        self._at(node)
        self._emit(Op.UNPACK, len(node.names))
        for name in node.names:
            self._store_var(name, self._declare(name))

    def _do_FunctionDecl(self, node: FunctionDecl) -> None:
        var = self._declare(node.name)
        self._function(node.name, node.params, node.body, node.return_type)
        self._store_var(node.name, var)

    def _do_ReturnStmt(self, node: ReturnStmt) -> None:
        if node.value is None:
            self._emit(Op.LOAD_CONST, self._const(None))
        else:
            self._expr(node.value)
        self._at(node)
        self._return()

    def _return(self) -> None:
        self._check(self._fn.returns, f"The result of {self._fn.code.name}()")
        self._leave_blocks(lambda entry: False)
        self._emit(Op.RETURN_VALUE)

    def _leave_blocks(self, stop) -> Optional[tuple]:
        """Undo the try blocks between here and wherever we are jumping to."""
        entries = self._fn.unwind
        found = None
        for i in range(len(entries) - 1, -1, -1):
            entry = entries[i]
            if stop(entry):
                found = entry
                break
            if entry[0] == "try":
                self._emit(Op.POP_TRY)
            elif entry[0] == "finally":
                self._emit(Op.POP_TRY)
                self._fn.unwind = entries[:i]
                self._block(entry[1])
        self._fn.unwind = entries
        return found

    def _jump_out(self, node: Node, which: int, word: str) -> None:
        if not any(e[0] == "loop" for e in self._fn.unwind):
            raise AkashaCompileError(f"'{word}' only works inside a loop", node.line, node.col)
        entry = self._leave_blocks(lambda e: e[0] == "loop")
        self._emit(Op.JUMP_ABSOLUTE, entry[which])

    def _do_BreakStmt(self, node: BreakStmt) -> None:
        self._jump_out(node, 1, "aapu")

    def _do_ContinueStmt(self, node: ContinueStmt) -> None:
        self._jump_out(node, 2, "konasaginchu")

    def _do_IfStmt(self, node: IfStmt) -> None:
        self._if(node, False)

    def _if(self, node: IfStmt, value: bool) -> None:
        end = _Label()
        for cond, block in [(node.condition, node.then_block), *node.elif_arms]:
            following = _Label()
            self._at(cond)
            self._expr(cond)
            self._emit(Op.POP_JUMP_IF_FALSE, following)
            self._block(block, value)
            self._emit(Op.JUMP_ABSOLUTE, end)
            self._place(following)
        if node.else_block:
            self._block(node.else_block, value)
        elif value:
            self._emit(Op.LOAD_CONST, self._const(None))
        self._place(end)

    def _do_WhileStmt(self, node: WhileStmt) -> None:
        start, end = _Label(), _Label()
        self._place(start)
        self._at(node)
        if self.debug:
            self._emit(Op.LINE, self._line)
        self._expr(node.condition)
        self._emit(Op.POP_JUMP_IF_FALSE, end)
        self._loop_body(node.body, start, end)

    def _do_LoopStmt(self, node: LoopStmt) -> None:
        start, end = _Label(), _Label()
        self._place(start)
        self._loop_body(node.body, start, end)

    def _loop_body(self, body: Block, start: _Label, end: _Label) -> None:
        self._fn.unwind = self._fn.unwind + [("loop", end, start)]
        self._block(body)
        self._fn.unwind = self._fn.unwind[:-1]
        self._emit(Op.JUMP_ABSOLUTE, start)
        self._place(end)

    def _do_ForEachStmt(self, node: ForEachStmt) -> None:
        start, end = _Label(), _Label()
        self._expr(node.iterable)
        self._at(node)
        self._emit(Op.GET_PAIR_ITER if node.var2 else Op.GET_ITER)
        items = self._temp()
        self._emit(Op.STORE_FAST, items)
        self._place(start)
        self._at(node)
        if self.debug:
            self._emit(Op.LINE, self._line)
        self._emit(Op.LOAD_FAST, items)
        self._emit(Op.FOR_ITER, end)
        self._open_scope(node.body.body)
        if node.var2:
            self._emit(Op.UNPACK, 2)
        for name in filter(None, (node.var, node.var2)):
            var = self._declare(name)
            var.read = True
            self._store_var(name, var)
        self._fn.unwind = self._fn.unwind + [("loop", end, start)]
        self._block(node.body)
        self._fn.unwind = self._fn.unwind[:-1]
        self._close_scope()
        self._emit(Op.JUMP_ABSOLUTE, start)
        self._place(end)

    # ── Matching ─────────────────────────────────────────────────────────────

    def _do_MatchStmt(self, node: MatchStmt) -> None:
        self._match(node, False)

    def _match(self, node: MatchStmt, value: bool) -> None:
        end = _Label()
        self._expr(node.subject)
        subject = self._temp()
        self._emit(Op.STORE_FAST, subject)
        for arm in node.arms:
            following, found = _Label(), _Label()
            self._at(arm)
            self._open_scope()
            patterns = [arm.pattern, *arm.more]
            if len(patterns) > 1 and any(isinstance(p, VariantPattern) for p in patterns):
                raise AkashaCompileError("A pattern that names its values must be the only one in its case",
                                         arm.line, arm.col)
            for i, pattern in enumerate(patterns):
                self._pattern(pattern, subject)
                if i < len(patterns) - 1:
                    self._emit(Op.POP_JUMP_IF_TRUE, found)
            self._emit(Op.POP_JUMP_IF_FALSE, following)
            self._place(found)
            if isinstance(arm.pattern, VariantPattern):
                self._bind_variant(arm.pattern, subject)
            if arm.guard is not None:
                self._expr(arm.guard)
                self._emit(Op.POP_JUMP_IF_FALSE, following)
            self._arm(arm.body, value)
            self._close_scope()
            self._emit(Op.JUMP_ABSOLUTE, end)
            self._place(following)
        if node.default is not None:
            self._arm(node.default, value)
        elif value:
            self._emit(Op.LOAD_CONST, self._const(None))
        self._place(end)

    def _arm(self, body: Node, value: bool) -> None:
        if isinstance(body, Block):
            self._block(body, value)
        elif value:
            self._expr(body)
        else:
            self._statement(ExprStatement(expr=body, line=body.line, col=body.col))

    def _pattern(self, pattern: Node, subject: _Var) -> None:
        """Leave nijam or abaddham on the stack."""
        self._at(pattern)
        if isinstance(pattern, Wildcard):
            self._emit(Op.LOAD_CONST, self._const(True))
            return
        self._emit(Op.LOAD_FAST, subject)
        if isinstance(pattern, VariantPattern):
            self._expr(pattern.callee)
            self._emit(Op.MATCH_VARIANT, len(pattern.names))
        else:
            self._expr(pattern)
            self._emit(Op.MATCH_VALUE)

    def _bind_variant(self, pattern: VariantPattern, subject: _Var) -> None:
        self._emit(Op.LOAD_FAST, subject)
        self._emit(Op.UNPACK, -len(pattern.names))
        for name in pattern.names:
            if name == "_":
                self._emit(Op.POP_TOP)
            else:
                self._store_var(name, self._declare(name))

    # ── Errors ───────────────────────────────────────────────────────────────

    def _do_ThrowStmt(self, node: ThrowStmt) -> None:
        self._expr(node.value)
        self._at(node)
        self._emit(Op.RAISE)

    def _do_TryStmt(self, node: TryStmt) -> None:
        self._try(node, False)

    def _try(self, node: TryStmt, value: bool) -> None:
        if node.finally_block is None:
            self._try_catch(node, value)
            return
        handler, end = _Label(), _Label()
        self._emit(Op.SETUP_TRY, handler)
        self._fn.unwind = self._fn.unwind + [("finally", node.finally_block)]
        if node.catch_block is not None:
            self._try_catch(node, value)
        else:
            self._block(node.body, value)
        self._fn.unwind = self._fn.unwind[:-1]
        self._emit(Op.POP_TRY)
        self._block(node.finally_block)
        self._emit(Op.JUMP_ABSOLUTE, end)
        self._place(handler)
        self._block(node.finally_block)
        self._emit(Op.RERAISE)
        self._place(end)

    def _try_catch(self, node: TryStmt, value: bool) -> None:
        handler, end = _Label(), _Label()
        self._emit(Op.SETUP_TRY, handler)
        self._fn.unwind = self._fn.unwind + [("try",)]
        self._block(node.body, value)
        self._fn.unwind = self._fn.unwind[:-1]
        self._emit(Op.POP_TRY)
        self._emit(Op.JUMP_ABSOLUTE, end)
        self._place(handler)
        self._open_scope()
        if node.catch_name:
            var = self._declare(node.catch_name)
            var.read = True
            self._store_var(node.catch_name, var)
        else:
            self._emit(Op.POP_TOP)
        self._block(node.catch_block, value)
        self._close_scope()
        self._place(end)

    # ── Types, modules ───────────────────────────────────────────────────────

    def _do_StructDecl(self, node: StructDecl) -> None:
        names = [name for name, _ in node.fields]
        for name in names:
            if names.count(name) > 1:
                raise AkashaCompileError(f"Field '{name}' appears twice in '{node.name}'", node.line, node.col)
        var = self._declare(node.name, is_type=True)
        types = tuple(self._annotation(t) for _, t in node.fields)
        self._at(node)
        self._emit(Op.MAKE_STRUCT, self._const((node.name, tuple(names), types)))
        self._store_var(node.name, var)

    def _do_EnumDecl(self, node: EnumDecl) -> None:
        var = self._declare(node.name, is_type=True)
        variants = tuple((name, len(params or ())) for name, params in node.variants)
        self._emit(Op.MAKE_ENUM, self._const((node.name, variants)))
        self._store_var(node.name, var)

    def _do_TraitDecl(self, node: TraitDecl) -> None:
        var = self._declare(node.name, is_type=True)
        required = tuple(m.name for m in node.methods if m.body is None)
        defaults = [m for m in node.methods if m.body is not None]
        for m in defaults:
            self._function(m.name, m.params, m.body, m.return_type)
        self._emit(Op.MAKE_TRAIT, self._const((node.name, required, tuple(m.name for m in defaults))))
        self._store_var(node.name, var)

    def _do_ImplBlock(self, node: ImplBlock) -> None:
        self._load(node.type_name)
        if node.trait_name:
            self._load(node.trait_name)
        else:
            self._emit(Op.LOAD_CONST, self._const(None))
        for m in node.methods:
            self._at(m)
            self._function(m.name, m.params, m.body, m.return_type)
        self._at(node)
        self._emit(Op.MAKE_IMPL, self._const(tuple(m.name for m in node.methods)))

    def _do_UnsafeBlock(self, node: UnsafeBlock) -> None:
        self._block(node.body)

    def _do_ExportStmt(self, node: ExportStmt) -> None:
        if self._fn.scopes or self._fn.parent:
            raise AkashaCompileError("'egumathi' only works at the top level of a file", node.line, node.col)
        self._statement(node.decl)

    def _do_ImportStmt(self, node: ImportStmt) -> None:
        self._emit(Op.IMPORT, self._const((node.module, tuple(node.names), node.is_path)))
        if node.names:
            self._emit(Op.UNPACK, len(node.names))
            for name in node.names:
                self._store_var(name, self._declare(name, is_type=True))
        else:
            name = _module_variable(node)
            self._store_var(name, self._declare(name, is_type=True))

    # ══ Functions ════════════════════════════════════════════════════════════

    def _function(self, name: str, params: list, body: Node, returns: Optional[TypeAnnotation]) -> None:
        wanted = self._annotation(returns)
        types = [self._annotation(p.type_) for p in params]
        outer, line = self._fn, self._line
        required = 0
        for i, p in enumerate(params):
            if p.default is None:
                if required < i:
                    raise AkashaCompileError(
                        f"Parameter '{p.name}' needs a default, because one before it has one", p.line, p.col)
                required = i + 1
            if any(q.name == p.name for q in params[:i]):
                raise AkashaCompileError(f"Parameter '{p.name}' appears twice", p.line, p.col)

        code = Code(name, self.filename, line, params=[p.name for p in params], required=required)
        self._fn = _Function(code, outer, returns=wanted)
        scope = _Scope()
        self._fn.scopes.append(scope)
        self._emit(Op.WRAP_CELLS, scope)
        for p in params:
            self._at(p)
            var = self._declare(p.name)
            var.param = True
        for p, type_ in zip(params, types):
            var = scope.vars[p.name]
            self._at(p)
            if p.default is not None:
                given = _Label()
                self._emit(Op.IS_SET, var)
                self._emit(Op.POP_JUMP_IF_TRUE, given)
                self._expr(p.default)
                self._emit(Op.STORE_FAST, var)
                self._place(given)
            if type_:
                self._emit(Op.LOAD_FAST, var)
                self._check(type_, f"'{p.name}' in {name}()")
                self._emit(Op.STORE_FAST, var)
                var.type = type_
        self._line = line
        if isinstance(body, Block):
            ends = body.body and isinstance(body.body[-1], ReturnStmt)
            # Without 'phalitham', a function returns the value of its last line.
            self._block(body, wanted != ("Shunyam",))
            if wanted == ("Shunyam",):
                self._emit(Op.LOAD_CONST, self._const(None))
                ends = False
        else:
            if self.debug:
                self._emit(Op.LINE, body.line or line)
            self._expr(body)
            ends = False
        if not ends:
            self._return()
        self._close_scope()
        self._finish()
        inner, self._fn = self._fn, outer
        for var in inner.outer:
            if var.owner is outer:
                code.free.append((True, var.slot))
            else:
                code.free.append((False, outer.outer.index(var)))
            code.free_names.append(var.name)
        self._line = line
        self._emit(Op.MAKE_FUNCTION, self._const(code))

    # ══ Expressions ══════════════════════════════════════════════════════════

    def _expr(self, node: Node) -> None:
        self._at(node)
        handler = getattr(self, "_ex_" + type(node).__name__, None)
        if handler is None:
            raise AkashaCompileError(f"{type(node).__name__} cannot be used as a value", node.line, node.col)
        handler(node)

    def _ex_IntLiteral(self, node: IntLiteral) -> None:
        self._emit(Op.LOAD_CONST, self._const(node.value))

    _ex_FloatLiteral = _ex_StringLiteral = _ex_BoolLiteral = _ex_IntLiteral

    def _ex_NullLiteral(self, node: NullLiteral) -> None:
        self._emit(Op.LOAD_CONST, self._const(None))

    def _ex_Identifier(self, node: Identifier) -> None:
        self._load(node.name)

    def _ex_FStringLiteral(self, node: FStringLiteral) -> None:
        for part in node.parts:
            if isinstance(part, str):
                self._emit(Op.LOAD_CONST, self._const(part))
                continue
            spec = None
            if isinstance(part, FormattedValue):
                part, spec = part.expr, part.spec
            self._expr(part)
            self._emit(Op.FORMAT_VALUE, self._const(spec))
        self._emit(Op.BUILD_STRING, len(node.parts))

    def _ex_ArrayLiteral(self, node: ArrayLiteral) -> None:
        for item in node.elements:
            self._expr(item)
        self._at(node)
        self._emit(Op.BUILD_LIST, len(node.elements))

    def _ex_TupleLiteral(self, node: TupleLiteral) -> None:
        for item in node.elements:
            self._expr(item)
        self._emit(Op.BUILD_TUPLE, len(node.elements))

    def _ex_MapLiteral(self, node: MapLiteral) -> None:
        for key, item in node.pairs:
            self._expr(key)
            self._expr(item)
        self._at(node)
        self._emit(Op.BUILD_MAP, len(node.pairs))

    def _ex_StructLiteral(self, node: StructLiteral) -> None:
        self._load(node.name)
        for _, item in node.fields:
            self._expr(item)
        self._at(node)
        self._emit(Op.BUILD_STRUCT, self._const(tuple(name for name, _ in node.fields)))

    def _ex_BinaryOp(self, node: BinaryOp) -> None:
        # a + b + c + ... leans left, so walk down it instead of recursing.
        spine = []
        while isinstance(node, BinaryOp) and node.operator not in ("&&", "||", "??"):
            spine.append(node)
            node = node.left
        if not spine:
            self._logical(node)
            return
        self._expr(node)
        for op in reversed(spine):
            self._expr(op.right)
            self._at(op)
            self._operator(op)

    def _operator(self, node: BinaryOp) -> None:
        symbol = node.operator
        if symbol in _ARITHMETIC:
            self._emit(_ARITHMETIC[symbol])
        elif symbol in CMP_SYMBOLS:
            self._emit(Op.COMPARE_OP, CMP_SYMBOLS.index(symbol))
        elif symbol == "lo":
            self._emit(Op.CONTAINS)
        elif symbol in ("..", "..="):
            self._emit(Op.BUILD_RANGE, 1 if symbol == "..=" else 0)
        else:
            raise AkashaCompileError(f"Unknown operator '{symbol}'", node.line, node.col)

    def _logical(self, node: BinaryOp) -> None:
        end = _Label()
        self._expr(node.left)
        if node.operator == "??":
            self._emit(Op.JUMP_IF_VALUE_OR_POP, end)
            self._expr(node.right)
            self._place(end)
            return
        stop = _Label()
        both = node.operator == "&&"
        self._emit(Op.POP_JUMP_IF_FALSE if both else Op.POP_JUMP_IF_TRUE, stop)
        self._expr(node.right)
        self._emit(Op.TO_BOOL)
        self._emit(Op.JUMP_ABSOLUTE, end)
        self._place(stop)
        self._emit(Op.LOAD_CONST, self._const(not both))
        self._place(end)

    def _ex_UnaryOp(self, node: UnaryOp) -> None:
        self._expr(node.operand)
        self._at(node)
        self._emit(Op.UNARY_NEGATIVE if node.operator == "-" else Op.UNARY_NOT)

    def _ex_RangeExpr(self, node: RangeExpr) -> None:
        self._expr(node.start)
        self._expr(node.end)
        self._emit(Op.BUILD_RANGE, 0)

    def _ex_Index(self, node: Index) -> None:
        self._expr(node.obj)
        self._expr(node.index)
        self._at(node)
        self._emit(Op.BINARY_SUBSCR)

    def _ex_Slice(self, node: Slice) -> None:
        self._expr(node.obj)
        self._expr(node.start)
        self._expr(node.end)
        self._emit(Op.BUILD_RANGE, 0)
        self._emit(Op.BINARY_SUBSCR)

    def _ex_FieldAccess(self, node: FieldAccess) -> None:
        self._expr(node.obj)
        self._at(node)
        self._emit(Op.LOAD_ATTR, self._name(node.field))

    def _ex_Call(self, node: Call) -> None:
        callee = node.callee
        if isinstance(callee, Identifier) and callee.name == "cheppu" \
                and self._find("cheppu") is None and "cheppu" not in self.names.known:
            for arg in node.arguments:
                self._expr(arg)
            self._at(callee)
            self._emit(Op.PRINT_EXPR, len(node.arguments))
            return
        self._expr(callee)
        for arg in node.arguments:
            self._expr(arg)
        self._at(callee)
        self._emit(Op.CALL_FUNCTION, len(node.arguments))

    def _ex_MethodCall(self, node: MethodCall) -> None:
        self._expr(node.obj)
        for arg in node.args:
            self._expr(arg)
        self._at(node)
        self._emit(Op.CALL_METHOD, self._const((node.method, len(node.args))))

    def _ex_Closure(self, node: Closure) -> None:
        self._function("<muppu>", node.params, node.body, None)

    def _ex_IfStmt(self, node: IfStmt) -> None:
        self._if(node, True)

    def _ex_MatchStmt(self, node: MatchStmt) -> None:
        self._match(node, True)

    def _ex_TryStmt(self, node: TryStmt) -> None:
        self._try(node, True)

    def _ex_Block(self, node: Block) -> None:
        self._block(node, True)

    def _ex_PropagateError(self, node: PropagateError) -> None:
        """expr?  takes the value out of Sari/Undu, or returns the failure to the caller."""
        self._expr(node.expr)
        self._at(node)
        if self._fn.parent is not None:
            fine = _Label()
            self._emit(Op.DUP_TOP)
            self._emit(Op.IS_FAILURE)
            self._emit(Op.POP_JUMP_IF_FALSE, fine)
            returns, self._fn.returns = self._fn.returns, None
            self._return()
            self._fn.returns = returns
            self._place(fine)
        self._emit(Op.UNWRAP)

    # ── Assignment ───────────────────────────────────────────────────────────

    def _ex_Assignment(self, node: Node) -> None:
        self._assignment(node, True)

    _ex_AugAssign = _ex_IndexAssignment = _ex_FieldAssignment = _ex_Assignment

    def _assignment(self, node: Any, value: bool) -> None:
        """Assign, and with value=True also leave the assigned value on the stack."""
        symbol, right, target = None, node.value, node
        if isinstance(node, AugAssign):
            symbol, target = _ARITHMETIC[node.operator], node.target

        if isinstance(target, (Assignment, Identifier)):
            if symbol:
                self._load(target.name)
            self._expr(right)
            self._at(node)
            if symbol:
                self._emit(symbol)
            if value:
                self._emit(Op.DUP_TOP)
            self._assign(target.name)
            return

        indexed = isinstance(target, (Index, IndexAssignment))
        self._expr(target.obj)
        if indexed:
            self._expr(target.index)
        if symbol:
            self._emit(Op.DUP_TWO if indexed else Op.DUP_TOP)
            self._at(target)
            if indexed:
                self._emit(Op.BINARY_SUBSCR)
            else:
                self._emit(Op.LOAD_ATTR, self._name(target.field))
        self._expr(right)
        self._at(node)
        if symbol:
            self._emit(symbol)
        keep = self._temp() if value else None
        if keep:
            self._emit(Op.DUP_TOP)
            self._emit(Op.STORE_FAST, keep)
        if indexed:
            self._emit(Op.STORE_SUBSCR)
        else:
            self._emit(Op.STORE_ATTR, self._name(target.field))
        if keep:
            self._emit(Op.LOAD_FAST, keep)


def _module_variable(node: ImportStmt) -> str:
    """digumathi "lib/tools.akasha" makes a variable called tools."""
    if not node.is_path:
        return node.module
    stem = node.module.replace("\\", "/").rsplit("/", 1)[-1].split(".", 1)[0]
    return "".join(c if c.isalnum() or c == "_" else "_" for c in stem) or "modulu"


def _declared_names(node: Node) -> list[str]:
    if isinstance(node, ExportStmt):
        node = node.decl
    if isinstance(node, (VarDecl, ConstDecl, SecretDecl, FunctionDecl, StructDecl, EnumDecl, TraitDecl)):
        return [node.name]
    if isinstance(node, DestructureDecl):
        return list(node.names)
    if isinstance(node, ImportStmt):
        return list(node.names) or [_module_variable(node)]
    return []
