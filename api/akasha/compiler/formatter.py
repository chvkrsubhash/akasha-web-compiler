"""
Tidies the layout of a program: four spaces per block, no trailing spaces, and
at most one blank line in a row. It only ever changes spaces at the edges of
lines, and it gives the original back if the meaning could have changed.
"""

from __future__ import annotations

from .lexer.lexer import Lexer
from .lexer.token import TokenKind

INDENT = "    "
_OPEN = {TokenKind.LBRACE, TokenKind.LPAREN, TokenKind.LBRACKET}
_CLOSE = {TokenKind.RBRACE, TokenKind.RPAREN, TokenKind.RBRACKET}


def format_source(source: str) -> str:
    """Raises LexerError if the program cannot be read."""
    source = source.replace("\r\n", "\n").replace("\r", "\n").replace("\t", INDENT)
    tokens = [t for t in Lexer(source).tokenize() if t.kind is not TokenKind.EOF]
    lines = source.split("\n")
    begins_in_text, ends_in_text = _text_lines(tokens)
    comments = _comment_lines(lines, tokens)

    by_line: dict[int, list] = {}
    for t in tokens:
        by_line.setdefault(t.line, []).append(t)

    out: list[str] = []
    stack: list[int] = []        # the indent of the line that opened each bracket
    for number, line in enumerate(lines, 1):
        row = by_line.get(number, [])
        if number in begins_in_text or number in comments:
            out.append(line if number in ends_in_text else line.rstrip())
            _advance(row, stack, 0)
            continue
        text = line.lstrip() if number in ends_in_text else line.strip()
        if not text:
            if out and out[-1] != "":
                out.append("")
            continue
        leading = 0
        for t in row:
            if t.kind not in _CLOSE:
                break
            leading += 1
        depth = stack[-leading] if 0 < leading <= len(stack) else (stack[-1] + 1 if stack else 0)
        # A line that starts with '.' carries on the call chain above it.
        if row and row[0].kind is TokenKind.DOT:
            depth += 1
        out.append(INDENT * depth + text)
        _advance(row, stack, depth)
    result = "\n".join(out).strip("\n") + "\n" if any(out) else ""

    before = [(t.kind, t.value) for t in tokens]
    after = [(t.kind, t.value) for t in Lexer(result).tokenize() if t.kind is not TokenKind.EOF]
    return result if before == after else source


def _advance(row: list, stack: list[int], depth: int) -> None:
    for t in row:
        if t.kind in _OPEN:
            stack.append(depth)
        elif t.kind in _CLOSE and stack:
            stack.pop()


def _text_lines(tokens: list) -> tuple[set[int], set[int]]:
    """Lines that begin inside an f-string, and lines that end inside one."""
    begins: set[int] = set()
    ends: set[int] = set()
    for t in tokens:
        begins.update(range(t.line + 1, t.end_line + 1))
        ends.update(range(t.line, t.end_line))
    return begins, ends


def _comment_lines(lines: list[str], tokens: list) -> set[int]:
    """Lines inside a '---' comment. Their layout belongs to the author."""
    code = {n for t in tokens for n in range(t.line, t.end_line + 1)}
    found: set[int] = set()
    inside = False
    for n, line in enumerate(lines, 1):
        if inside:
            found.add(n)
            inside = "---" not in line
        elif n not in code and line.strip().startswith("---") and "---" not in line.strip()[3:]:
            inside = True
    return found
