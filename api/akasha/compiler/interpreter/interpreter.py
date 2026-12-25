"""
Runs a syntax tree.

There used to be a second engine here that walked the tree, and it slowly grew
apart from the VM. Now this compiles the tree and runs it on the VM, so a program
behaves the same however it is started.
"""

from __future__ import annotations
from typing import Any, Optional

from ...runtime.errors import AkashaRuntimeError
from ...runtime.host import Host
from ...runtime.vm import AkashaVM
from ..ast_nodes.nodes import Node, Program
from ..bytecode.compiler import BytecodeCompiler, Names
from .values import box, unbox

__all__ = ["Interpreter"]


class Globals:
    """A program's top-level names, as seen from Python."""

    def __init__(self, vm: AkashaVM) -> None:
        self._vm = vm

    def get(self, name: str) -> Any:
        if name not in self._vm.globals:
            raise AkashaRuntimeError(f"'{name}' was not found", kind="NameError")
        return box(self._vm.globals[name])

    def define(self, name: str, value: Any) -> None:
        self._vm.globals[name] = unbox(value)

    def has(self, name: str) -> bool:
        return name in self._vm.globals


class Interpreter:
    """Keeps its names between calls, which is what the REPL needs."""

    def __init__(self, host: Optional[Host] = None, filename: str = "<akasha>", loader: Any = None) -> None:
        self.vm = AkashaVM(host=host, loader=loader)
        self.globals = self._globals = Globals(self.vm)
        self._names = Names()
        self._filename = filename

    def execute(self, program: Program) -> None:
        self.vm.execute(self._compiler().compile(program))

    def execute_expression(self, node: Node) -> Any:
        return box(self.vm.execute(self._compiler().compile_value(node)))

    def _compiler(self) -> BytecodeCompiler:
        return BytecodeCompiler(self._filename, self._names)
