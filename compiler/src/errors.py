"""Unified error reporting for SysY2022 compiler (Tasks 4.2 - 4.4).

Error output format strictly follows course specification Appendix C:
    Error type <N> at Line <line>: <message>
where <N> is:
    - "A"   : Lexical error (Task 4.2)
    - "B"   : Syntax error (Task 4.3)
    - 1..13 : Semantic error (Task 4.4)
"""
from __future__ import annotations

from dataclasses import dataclass
import sys
from typing import TextIO


# Standard error type codes
ERR_LEXICAL = "A"
ERR_SYNTAX = "B"

# 13 semantic error codes (Appendix C, Table 20/21)
ERR_UNDEF_VAR = 1
ERR_REDEF_VAR = 2
ERR_UNDEF_FUNC = 3
ERR_REDEF_FUNC = 4
ERR_VAR_AS_FUNC = 5
ERR_INVALID_FUNC_USE = 6
ERR_NON_INT_INDEX = 7
ERR_INDEX_NON_ARRAY = 8
ERR_ARG_MISMATCH = 9
ERR_RETURN_MISMATCH = 10
ERR_OPERAND_MISMATCH = 11
ERR_ASSIGN_OR_TYPE = 12
ERR_STATIC_CONSTRAINT = 13


@dataclass(frozen=True)
class SourcePos:
    """1-based source code location."""

    line: int
    column: int

    def __str__(self) -> str:
        return f"{self.line}:{self.column}"


@dataclass(frozen=True)
class CompileError:
    """Single compiler diagnostic record."""

    error_type: str | int
    line: int
    message: str
    column: int | None = None

    def format(self) -> str:
        return f"Error type {self.error_type} at Line {self.line}: {self.message}"


class ErrorReporter:
    """Collects diagnostics across compilation stages."""

    def __init__(self) -> None:
        self._errors: list[CompileError] = []
        self._seen: set[tuple[str, int, str]] = set()

    @property
    def errors(self) -> list[CompileError]:
        return list(self._errors)

    def has_errors(self) -> bool:
        return bool(self._errors)

    def report(
        self,
        error_type: str | int,
        line: int,
        message: str,
        column: int | None = None,
    ) -> None:
        key = (str(error_type), line, message)
        if key in self._seen:
            return
        self._seen.add(key)
        self._errors.append(
            CompileError(
                error_type=error_type,
                line=line,
                message=message,
                column=column,
            )
        )

    def format_all(self) -> str:
        return "\n".join(err.format() for err in self._errors)

    def dump(self, stream: TextIO = sys.stderr) -> None:
        if self._errors:
            stream.write(self.format_all() + "\n")
