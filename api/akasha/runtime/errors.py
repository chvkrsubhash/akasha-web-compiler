"""Errors raised while a program runs, plus the limits that stop a runaway one."""

from __future__ import annotations


class AkashaRuntimeError(Exception):
    """A mistake the running program made. Programs can catch it with 'pattuko'."""

    phase = "Runtime"

    def __init__(self, message: str, line: int = 0, col: int = 0,
                 suggestion: str = "", kind: str = "Error", value=None) -> None:
        self.message = message
        self.line = line
        self.col = col
        self.suggestion = suggestion
        self.kind = kind
        self.value = value                  # what 'tappu value' threw, if anything
        self.trace: list[tuple[str, int]] = []   # (function, line), innermost first
        super().__init__(message)

    def at(self, line: int, col: int) -> "AkashaRuntimeError":
        """Fill in the position if the code that raised this did not know it."""
        if not self.line:
            self.line, self.col = line, col
        return self

    def __str__(self) -> str:
        where = f" at line {self.line}, col {self.col}" if self.line else ""
        hint = f"\n  Hint: {self.suggestion}" if self.suggestion else ""
        calls = "".join(f"\n  in {name}, called on line {line}" for name, line in self.trace[:6])
        more = f"\n  ... and {len(self.trace) - 6} more calls" if len(self.trace) > 6 else ""
        return f"\n{self.phase} Error{where}:\n  {self.message}{hint}{calls}{more}\n"


class AkashaCompileError(AkashaRuntimeError):
    """A mistake found before the program starts, such as changing a sthiram."""

    phase = "Compile"


class LimitReached(AkashaRuntimeError):
    """The program used too much time, memory or output. It cannot be caught."""

    phase = "Limit"


class InputNeeded(Exception):
    """The program called adugu() and no more input is available yet."""

    def __init__(self, prompt: str) -> None:
        self.prompt = prompt
        super().__init__(prompt)
