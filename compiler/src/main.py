"""Unified CLI entry point for the SysY2022 compiler (Python + ANTLR4 + LLVM IR)."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

# Allow running as `python compiler/src/main.py ...` or `python -m compiler.src.main ...`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from compiler.src.ast_nodes import format_ast, to_dot
from compiler.src.errors import ErrorReporter
from compiler.src.irgen import generate_llvm_ir
from compiler.src.lexer import format_tokens, tokenize
from compiler.src.parser import parse
from compiler.src.sema import analyze, format_symbol_table


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sysyc",
        description="SysY2022 Compiler (Python + ANTLR4 + LLVM IR)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lex", action="store_true", help="Run Task 4.2 lexical analysis and dump tokens")
    mode.add_argument("--ast", action="store_true", help="Run Task 4.3 syntax analysis and dump AST")
    mode.add_argument(
        "--ast-dot",
        action="store_true",
        help="Run Task 4.3 syntax analysis and export AST as Graphviz DOT",
    )
    mode.add_argument("--sema", action="store_true", help="Run Task 4.4 semantic analysis and dump symbol table")
    mode.add_argument("--ir", action="store_true", help="Run full frontend and emit LLVM IR (.ll) [default]")
    parser.add_argument("input", help="Path to SysY2022 (.sy) source file")
    parser.add_argument("-o", "--output", help="Optional output file path (defaults to stdout)")
    return parser


def _write_output(text: str, output_path: str | None) -> None:
    if output_path:
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.is_file():
        sys.stderr.write(f"Error: input file not found: {input_path}\n")
        return 1

    source = input_path.read_text(encoding="utf-8")
    reporter = ErrorReporter()

    # Stage 4.2: Lexer only
    if args.lex:
        tokens, reporter = tokenize(source, reporter)
        if reporter.has_errors():
            reporter.dump(sys.stderr)
            return 1
        _write_output(format_tokens(tokens) + "\n", args.output)
        return 0

    # Stage 4.3: Lexer + Parser + AST
    ast, reporter = parse(source, reporter)
    if reporter.has_errors() or ast is None:
        reporter.dump(sys.stderr)
        return 1

    if args.ast or args.ast_dot:
        rendered = to_dot(ast) if args.ast_dot else format_ast(ast)
        _write_output(rendered + "\n", args.output)
        return 0

    # Stage 4.4: Semantic Analysis (13 error classes)
    scopes, reporter = analyze(ast, reporter)
    if reporter.has_errors():
        reporter.dump(sys.stderr)
        return 1

    if args.sema:
        _write_output(format_symbol_table(scopes) + "\n", args.output)
        return 0

    # Stage 4.4: LLVM IR (.ll) code generation (default mode)
    ir_text = generate_llvm_ir(ast)
    _write_output(ir_text, args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
