"""SysY2022 lexical analysis wrapper built on ANTLR4 SysYLexer (Task 4.2)."""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct
from typing import Any

from antlr4 import InputStream, Token
from antlr4.error.ErrorListener import ErrorListener

from .errors import ERR_LEXICAL, ErrorReporter
from .generated.SysYLexer import SysYLexer


@dataclass(frozen=True)
class TokenInfo:
    """Normalized token produced by the SysY2022 lexer."""

    kind: str
    text: str
    line: int
    column: int  # 1-based column number
    value: int | float | None = None
    base: int | None = None

    def format(self) -> str:
        loc = f"{self.line}:{self.column}"
        if self.value is not None:
            base_tag = f", base={self.base}" if self.base is not None else ""
            return f"{loc:<8} {self.kind:<14} {self.text!r:<18} value={self.value}{base_tag}"
        return f"{loc:<8} {self.kind:<14} {self.text!r}"


class _AntlrLexerErrorListener(ErrorListener):
    """Fallback listener converting unexpected ANTLR lexer errors to Error type A."""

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
        self._reporter.report(ERR_LEXICAL, line, msg, column + 1)


def parse_int_literal(text: str) -> tuple[int, int]:
    """Parse a SysY2022 integer literal, returning (value, radix).

    Preserves base detection (16 / 8 / 10) and checks 32-bit magnitude bounds.
    Note: 2147483648 (2^31) is accepted at lexical level because unary '-'
    is a separate token (e.g., -2147483648); signed range is enforced in AST/sema.
    """
    if text.startswith(("0x", "0X")):
        radix = 16
        val = int(text, 16)
    elif text.startswith("0") and len(text) > 1:
        radix = 8
        val = int(text, 8)
    else:
        radix = 8 if text == "0" else 10
        val = int(text, 10)

    if val > 0xFFFFFFFF:
        raise OverflowError(f'Integer literal "{text}" exceeds 32-bit range.')
    return val, radix


def parse_float_literal(text: str) -> tuple[float, int]:
    """Parse a SysY2022 decimal or hexadecimal float literal as IEEE-754 float32."""
    if text.startswith(("0x", "0X")):
        radix = 16
        raw = float.fromhex(text)
    else:
        radix = 10
        raw = float(text)

    if math.isinf(raw) or math.isnan(raw):
        raise OverflowError(f'Float literal "{text}" overflows float32 range.')
    try:
        f32 = struct.unpack("f", struct.pack("f", raw))[0]
    except OverflowError as exc:
        raise OverflowError(f'Float literal "{text}" overflows float32 range.') from exc
    if math.isinf(f32) or math.isnan(f32):
        raise OverflowError(f'Float literal "{text}" overflows float32 range.')
    return f32, radix


def create_lexer(source: str, reporter: ErrorReporter) -> SysYLexer:
    """Create a configured SysYLexer shared by standalone lexing and Task 4.3 parsing."""
    stream = InputStream(source)
    lexer = SysYLexer(stream)
    lexer.removeErrorListeners()
    lexer.addErrorListener(_AntlrLexerErrorListener(reporter))
    return lexer


def check_error_token(token: Token, reporter: ErrorReporter) -> bool:
    """Report Error type A if `token` is one of the explicit lexical error tokens.

    Returns True when the token represents a lexical error.
    """
    ttype = token.type
    line = token.line
    col = token.column + 1
    text = token.text

    if ttype == SysYLexer.UNKNOWN_CHAR:
        reporter.report(ERR_LEXICAL, line, f'Invalid character "{text}".', col)
        return True
    if ttype == SysYLexer.UNTERMINATED_BLOCK_COMMENT:
        reporter.report(ERR_LEXICAL, line, "Unterminated block comment.", col)
        return True
    if ttype == SysYLexer.INVALID_OCTAL:
        reporter.report(ERR_LEXICAL, line, f'Invalid octal constant "{text}".', col)
        return True
    if ttype == SysYLexer.INVALID_HEX:
        reporter.report(ERR_LEXICAL, line, f'Invalid hexadecimal constant "{text}".', col)
        return True
    return False


def tokenize(
    source: str,
    reporter: ErrorReporter | None = None,
) -> tuple[list[TokenInfo], ErrorReporter]:
    """Scan SysY2022 source code into a list of TokenInfo and collect any Type A errors."""
    if reporter is None:
        reporter = ErrorReporter()

    lexer = create_lexer(source, reporter)
    tokens: list[TokenInfo] = []

    while True:
        tok = lexer.nextToken()
        if tok.type == Token.EOF:
            break

        if check_error_token(tok, reporter):
            # Multi-error recovery: keep scanning to surface all lexical errors,
            # while reporter.has_errors() ensures compilation still fails.
            continue

        kind = SysYLexer.symbolicNames[tok.type]
        line = tok.line
        col = tok.column + 1
        text = tok.text
        value: int | float | None = None
        base: int | None = None

        if tok.type == SysYLexer.INT_CONST:
            try:
                value, base = parse_int_literal(text)
            except (ValueError, OverflowError) as exc:
                reporter.report(ERR_LEXICAL, line, str(exc), col)
                continue
        elif tok.type == SysYLexer.FLOAT_CONST:
            try:
                value, base = parse_float_literal(text)
            except (ValueError, OverflowError) as exc:
                reporter.report(ERR_LEXICAL, line, str(exc), col)
                continue

        tokens.append(
            TokenInfo(
                kind=kind,
                text=text,
                line=line,
                column=col,
                value=value,
                base=base,
            )
        )

    return tokens, reporter


def format_tokens(tokens: list[TokenInfo]) -> str:
    """Format a token sequence as a readable report table."""
    header = f"{'Pos':<8} {'Token':<14} {'Lexeme':<18} Value"
    sep = "-" * 60
    lines = [header, sep] + [tok.format() for tok in tokens]
    return "\n".join(lines)
