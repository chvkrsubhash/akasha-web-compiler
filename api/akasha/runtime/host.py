"""
The host is everything a program can reach outside itself: output, input, files,
environment variables, the clock, and how much of the machine it may use.

    Host()            your own computer: files, environment, no time limit
    SandboxHost(...)  strangers' code on a server: no files, no environment,
                      and firm limits on time, memory and output
"""

from __future__ import annotations
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from .errors import AkashaRuntimeError, InputNeeded, LimitReached


@dataclass
class Limits:
    seconds: Optional[float] = None       # wall-clock time
    output: Optional[int] = None          # characters printed in total
    size: int = 50_000_000                # items or characters in one value
    allocated: Optional[int] = None       # items and characters built in total
    int_bits: int = 4_000_000             # size of one whole number
    depth: int = 5_000                    # calls inside calls


class Host:
    """Runs on the user's own machine with the user's own permissions."""

    allows_system = True

    def __init__(self, stdout: Any = None, stdin: Optional[Callable[[str], str]] = None,
                 base_dir: Optional[Path] = None, args: Optional[list[str]] = None,
                 limits: Optional[Limits] = None, seed: Optional[int] = None) -> None:
        self._stdout = stdout
        self._stdin = stdin
        self.base_dir = Path(base_dir) if base_dir else Path.cwd()
        self.args = args or []
        self.limits = limits or Limits()
        self.random = random.Random(seed)
        self.printed = 0
        self.allocated = 0
        self.deadline: Optional[float] = None

    def start(self) -> None:
        if self.limits.seconds is not None:
            self.deadline = time.monotonic() + self.limits.seconds

    # ── Input and output ─────────────────────────────────────────────────────

    def write(self, text: str) -> None:
        cap = self.limits.output
        if cap is not None and self.printed + len(text) > cap:
            self._emit(text[:max(0, cap - self.printed)])
            self.printed = cap
            raise LimitReached(f"The program printed more than {cap:,} characters, so it was stopped")
        self.printed += len(text)
        self._emit(text)

    def _emit(self, text: str) -> None:
        # Looked up on each write, so code that swaps sys.stdout still works.
        (self._stdout or sys.stdout).write(text)

    def read_line(self, prompt: str) -> str:
        if self._stdin is not None:
            return self._stdin(prompt)
        if self._stdout is not None:
            self.write(prompt)
            prompt = ""
        try:
            return input(prompt)
        except EOFError:
            return ""

    # ── Limits ───────────────────────────────────────────────────────────────

    def check_time(self) -> None:
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise LimitReached(
                f"The program ran for more than {self.limits.seconds:g} seconds, so it was stopped",
                suggestion="Check for a loop that never reaches aapu")

    def reserve(self, size: int) -> None:
        """Ask before building something large."""
        if size > self.limits.size:
            raise AkashaRuntimeError(f"This would make a value with {size:,} items, "
                                     f"and the most allowed is {self.limits.size:,}", kind="SizeError")
        if self.limits.allocated is not None:
            self.allocated += size
            if self.allocated > self.limits.allocated:
                raise LimitReached("The program used too much memory, so it was stopped")

    def sleep(self, seconds: float) -> None:
        seconds = max(0.0, seconds)
        if self.deadline is not None:
            seconds = min(seconds, max(0.0, self.deadline - time.monotonic()) + 0.01)
        time.sleep(seconds)
        self.check_time()

    # ── The computer ─────────────────────────────────────────────────────────

    def require_system(self, what: str) -> None:
        if not self.allows_system:
            raise AkashaRuntimeError(f"{what} is not available in the online compiler",
                                     suggestion="Run this program in Akasha Studio on your computer",
                                     kind="PermissionError")

    def path(self, name: str) -> Path:
        self.require_system("Reading or writing files")
        p = Path(name)
        return p if p.is_absolute() else self.base_dir / p


class SandboxHost(Host):
    """For code from strangers. Input comes from a list instead of a keyboard."""

    allows_system = False

    def __init__(self, stdout: Any, inputs: Optional[list[str]] = None,
                 limits: Optional[Limits] = None, seed: Optional[int] = None) -> None:
        super().__init__(stdout=stdout, limits=limits or SANDBOX_LIMITS, seed=seed)
        self._inputs = list(inputs or [])

    def read_line(self, prompt: str) -> str:
        self.write(prompt)
        if not self._inputs:
            raise InputNeeded(prompt)
        line = self._inputs.pop(0)
        self.write(line + "\n")
        return line


SANDBOX_LIMITS = Limits(seconds=5.0, output=100_000, size=1_000_000,
                        allocated=20_000_000, int_bits=100_000, depth=2_000)
