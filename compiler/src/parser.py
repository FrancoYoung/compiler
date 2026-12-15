"""SysY2022 syntax analysis wrapper built on ANTLR4 SysYParser (Task 4.3)."""
from __future__ import annotations

import re
from typing import Any

from antlr4 import CommonTokenStream, Token
from antlr4.error.ErrorListener import ErrorListener

from .ast_builder import AstBuilder
from .ast_nodes import CompUnit
from .errors import ERR_LEXICAL, ERR_SYNTAX, ErrorReporter
from .generated.SysYLexer import SysYLexer
from .generated.SysYParser import SysYParser
from .lexer import (
    check_error_token,
    create_lexer,
    parse_float_literal,
    parse_int_literal,
)


_MISSING_RE = re.compile(r"^missing '([^']+)' at ")
_MISMATCH_SEMI_RE = re.compile(r"^mismatched input .+ expecting \{[^}]*';'[^}]*\}$")


def _normalize_syntax_msg(msg: str) -> str:
    """Normalize ANTLR4 syntax messages into crisp diagnostics matching Appendix C."""
    match = _MISSING_RE.match(msg)
    if match:
        return f'Missing "{match.group(1)}".'
    if _MISMATCH_SEMI_RE.match(msg):
        return 'Missing ";".'
    if not msg.endswith("."):
        return msg + "."
    return msg


class _AntlrParserErrorListener(ErrorListener):
    """Captures ANTLR4 parser errors and reports them as course Error type B."""

    def __init__(self, reporter: ErrorReporter) -> None:
        super().__init__()
        self._reporter = reporter

    def syntaxError(
        self,
        recognizer: Any,
        offendingSymbol: Any,
        line: int,
        column: int,
        msg: str,
        e: Any,
    ) -> None:
        self._reporter.report(
            ERR_SYNTAX,
            line,
            _normalize_syntax_msg(msg),
            column + 1,
        )


def parse(
    source: str,
    reporter: ErrorReporter | None = None,
) -> tuple[CompUnit | None, ErrorReporter]:
    """Lex and parse SysY2022 source into a semantic CompUnit AST.

    If any lexical (Type A) or syntax (Type B) error occurs, returns (None, reporter).
    """
    if reporter is None:
        reporter = ErrorReporter()

    lexer = create_lexer(source, reporter)
    token_stream = CommonTokenStream(lexer)
    token_stream.fill()

    # Validate lexical error tokens & literal ranges first so Type A errors
    # do not cascade into spurious Type B syntax errors.
    for tok in token_stream.tokens:
        if tok.type == Token.EOF:
            break
        if check_error_token(tok, reporter):
            continue
        if tok.type == SysYLexer.INT_CONST:
            try:
                parse_int_literal(tok.text)
            except (ValueError, OverflowError) as exc:
                reporter.report(ERR_LEXICAL, tok.line, str(exc), tok.column + 1)
        elif tok.type == SysYLexer.FLOAT_CONST:
            try:
                parse_float_literal(tok.text)
            except (ValueError, OverflowError) as exc:
                reporter.report(ERR_LEXICAL, tok.line, str(exc), tok.column + 1)

    if reporter.has_errors():
        return None, reporter

    parser = SysYParser(token_stream)
    parser.removeErrorListeners()
    parser.addErrorListener(_AntlrParserErrorListener(reporter))

    tree = parser.compUnit()
    if reporter.has_errors():
        return None, reporter

    ast = AstBuilder(reporter).visit(tree)
    if reporter.has_errors():
        return None, reporter
    return ast, reporter
