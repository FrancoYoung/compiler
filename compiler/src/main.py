"""Unified CLI entry point for the SysY2022 compiler (Python + ANTLR4 + LLVM IR)."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

# Allow running as `python compiler/src/main.py ...` or `python -m compiler.src.main ...`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from compiler.src.errors import ErrorReporter
from compiler.src.lexer import format_tokens, tokenize


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sysyc",
        description="SysY2022 Compiler (Python + ANTLR4 + LLVM IR)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lex", action="store_true", help="Run Task 4.2 lexical analysis and dump tokens")
    mode.add_argument("--ast", action="store_true", help="Run Task 4.3 syntax analysis and dump AST")
    mode.add_argument("--sema", action="store_true", help="Run Task 4.4 semantic analysis only")
    mode.add_argument("--ir", action="store_true", help="Run full frontend and emit LLVM IR (.ll)")
    parser.add_argument("input", help="Path to SysY2022 (.sy) source file")
    parser.add_argument("-o", "--output", help="Optional output file path (defaults to stdout)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.is_file():
        sys.stderr.write(f"Error: input file not found: {input_path}\n")
        return 1

    source = input_path.read_text(encoding="utf-8")
    reporter = ErrorReporter()

    # Determine selected mode (default to --ir once full pipeline is built)
    if args.lex:
        tokens, reporter = tokenize(source, reporter)
        if reporter.has_errors():
            reporter.dump(sys.stderr)
            return 1
        output_text = format_tokens(tokens) + "\n"
        if args.output:
            Path(args.output).write_text(output_text, encoding="utf-8")
        else:
            sys.stdout.write(output_text)
        return 0

    if args.ast:
        sys.stderr.write("Error: --ast mode will be implemented in Task 4.3.\n")
        return 2
    if args.sema or args.ir or True:
        sys.stderr.write("Error: --sema/--ir modes will be implemented in Task 4.4. Use --lex for Task 4.2.\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
