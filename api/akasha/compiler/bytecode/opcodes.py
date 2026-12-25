"""The instruction set, and the Code object that holds a compiled function."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any


class OpCode(IntEnum):
    # The numbers are part of the .akb format: add new ones, never renumber.

    # Stack
    POP_TOP = 1                 # throw away the top value
    DUP_TOP = 2                 # copy the top value
    DUP_TWO = 3                 # copy the top two values

    # Constants and variables
    LOAD_CONST = 10             # constants[arg]
    LOAD_NAME = 11              # a top-level or built-in name
    STORE_NAME = 12
    LOAD_FAST = 13              # a variable that only this function uses
    STORE_FAST = 14
    LOAD_CELL = 15              # a variable shared with a closure inside this function
    STORE_CELL = 16
    LOAD_FREE = 17              # a variable that belongs to an outer function
    STORE_FREE = 18
    NEW_CELLS = 19              # fresh shared variables for this pass through a block
    WRAP_CELLS = 20             # make these parameters shareable
    IS_SET = 21                 # was this parameter given a value?

    # Operators
    BINARY_ADD = 30
    BINARY_SUB = 31
    BINARY_MUL = 32
    BINARY_DIV = 33
    BINARY_MOD = 34
    BINARY_POW = 35
    UNARY_NEGATIVE = 36
    UNARY_NOT = 37
    TO_BOOL = 38
    COMPARE_OP = 39             # arg: index into CMP_SYMBOLS
    CONTAINS = 40               # item lo box
    BUILD_RANGE = 41            # arg: 1 if the end is included

    # Jumps
    JUMP_ABSOLUTE = 50
    POP_JUMP_IF_FALSE = 51
    POP_JUMP_IF_TRUE = 52
    JUMP_IF_VALUE_OR_POP = 53   # ??

    # Collections and text
    BUILD_LIST = 60
    BUILD_MAP = 61
    BUILD_TUPLE = 62
    BINARY_SUBSCR = 63
    STORE_SUBSCR = 64
    UNPACK = 65
    FORMAT_VALUE = 66           # arg: constant holding the format, or None
    BUILD_STRING = 67

    # Fields and types
    LOAD_ATTR = 70
    STORE_ATTR = 71
    MAKE_STRUCT = 72
    BUILD_STRUCT = 73
    MAKE_ENUM = 74
    MAKE_TRAIT = 75
    MAKE_IMPL = 76
    CHECK_TYPE = 77
    MAKE_SECRET = 78

    # Loops
    GET_ITER = 80
    GET_PAIR_ITER = 81
    FOR_ITER = 82               # next item, or jump to arg when there are none left

    # Functions
    MAKE_FUNCTION = 90
    CALL_FUNCTION = 91
    CALL_METHOD = 92
    RETURN_VALUE = 93
    PRINT_EXPR = 94             # cheppu(...)

    # Matching and errors
    MATCH_VALUE = 100
    MATCH_VARIANT = 101
    SETUP_TRY = 102             # errors from here on jump to arg
    POP_TRY = 103
    RAISE = 104
    RERAISE = 105
    IS_FAILURE = 106            # is this Tappu(...) or Ledu?
    UNWRAP = 107

    IMPORT = 110
    LINE = 111                  # only present when compiled for the step-by-step viewer


CMP_SYMBOLS = ["==", "!=", "<", "<=", ">", ">="]

JUMPS = frozenset({
    OpCode.JUMP_ABSOLUTE, OpCode.POP_JUMP_IF_FALSE, OpCode.POP_JUMP_IF_TRUE,
    OpCode.JUMP_IF_VALUE_OR_POP, OpCode.FOR_ITER, OpCode.SETUP_TRY,
})
USES_CONSTANT = frozenset({
    OpCode.LOAD_CONST, OpCode.MAKE_FUNCTION, OpCode.CALL_METHOD, OpCode.NEW_CELLS,
    OpCode.WRAP_CELLS, OpCode.CHECK_TYPE, OpCode.MAKE_STRUCT, OpCode.BUILD_STRUCT,
    OpCode.MAKE_ENUM, OpCode.MAKE_TRAIT, OpCode.MAKE_IMPL, OpCode.IMPORT, OpCode.FORMAT_VALUE,
})
USES_NAME = frozenset({OpCode.LOAD_NAME, OpCode.STORE_NAME, OpCode.LOAD_ATTR, OpCode.STORE_ATTR})
USES_SLOT = frozenset({OpCode.LOAD_FAST, OpCode.STORE_FAST, OpCode.LOAD_CELL,
                       OpCode.STORE_CELL, OpCode.IS_SET})
USES_FREE = frozenset({OpCode.LOAD_FREE, OpCode.STORE_FREE})
USES_COUNT = frozenset({
    OpCode.BUILD_LIST, OpCode.BUILD_MAP, OpCode.BUILD_TUPLE, OpCode.BUILD_STRING,
    OpCode.CALL_FUNCTION, OpCode.PRINT_EXPR, OpCode.MATCH_VARIANT, OpCode.UNPACK,
    OpCode.LINE,
})


@dataclass
class Instruction:
    opcode: OpCode
    arg: Any = 0
    line: int = 0
    col: int = 0


@dataclass
class Code:
    """One compiled function, or a whole file."""
    name: str
    filename: str = "<akasha>"
    line: int = 1
    instructions: list[Instruction] = field(default_factory=list)
    constants: list[Any] = field(default_factory=list)
    names: list[str] = field(default_factory=list)
    params: list[str] = field(default_factory=list)
    required: int = 0                      # parameters without a default
    slots: int = 0                         # how many local variables
    free: list[tuple[bool, int]] = field(default_factory=list)
    # Where each shared outer variable comes from: (from the caller's own slots?, index)
    free_names: list[str] = field(default_factory=list)
    variables: list[tuple[str, int, int, int]] = field(default_factory=list)
    # (name, slot, first line, last line), for the variable viewer
    exports: list[str] = field(default_factory=list)
    modules: dict[str, "Code"] = field(default_factory=dict)
    # Other .akasha files this program imports, bundled into the .akb
    _ready: Any = None

    @property
    def locals(self) -> list[str]:
        return [name for name, *_ in self.variables]

    def ready(self) -> list[tuple[int, Any]]:
        """Instructions with their constants and names already looked up."""
        if self._ready is None:
            out = []
            for ins in self.instructions:
                op, arg = ins.opcode, ins.arg
                if op in USES_CONSTANT:
                    arg = self.constants[arg]
                elif op in USES_NAME:
                    arg = self.names[arg]
                elif op is OpCode.COMPARE_OP:
                    arg = CMP_SYMBOLS[arg]
                out.append((int(op), arg))
            self._ready = out
        return self._ready


CodeObject = Code
