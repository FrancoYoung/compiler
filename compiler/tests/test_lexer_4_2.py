"""Comprehensive test suite for Task 4.2: SysY2022 Lexer (ANTLR4 + Python)."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from compiler.src.lexer import tokenize


STUDENT_DIR = (
    ROOT
    / "项目4-综合实验-v2.5"
    / "学生配套"
    / "testbench"
    / "testcases"
    / "student"
)


class TestTask42StarterCases(unittest.TestCase):
    """All 7 starter tests T1-T7 from Lab Guide Table 5/6."""

    def test_T1_minimal_main(self) -> None:
        tokens, rep = tokenize("int main() { return 0; }")
        self.assertFalse(rep.has_errors())
        self.assertEqual(
            [(t.kind, t.text) for t in tokens],
            [
                ("INT", "int"),
                ("IDENT", "main"),
                ("LPAREN", "("),
                ("RPAREN", ")"),
                ("LBRACE", "{"),
                ("RETURN", "return"),
                ("INT_CONST", "0"),
                ("SEMI", ";"),
                ("RBRACE", "}"),
            ],
        )
        self.assertEqual(tokens[6].value, 0)

    def test_T2_const_and_array(self) -> None:
        tokens, rep = tokenize("const int N = 10; int a[N];")
        self.assertFalse(rep.has_errors())
        self.assertEqual(
            [t.kind for t in tokens],
            [
                "CONST",
                "INT",
                "IDENT",
                "ASSIGN",
                "INT_CONST",
                "SEMI",
                "INT",
                "IDENT",
                "LBRACK",
                "IDENT",
                "RBRACK",
                "SEMI",
            ],
        )
        self.assertEqual(tokens[4].value, 10)
        self.assertEqual(tokens[4].base, 10)

    def test_T3_if_else_unary_minus(self) -> None:
        tokens, rep = tokenize("if (x > 0) y = 1; else y = -1;")
        self.assertFalse(rep.has_errors())
        self.assertEqual(
            [(t.kind, t.text) for t in tokens],
            [
                ("IF", "if"),
                ("LPAREN", "("),
                ("IDENT", "x"),
                ("GT", ">"),
                ("INT_CONST", "0"),
                ("RPAREN", ")"),
                ("IDENT", "y"),
                ("ASSIGN", "="),
                ("INT_CONST", "1"),
                ("SEMI", ";"),
                ("ELSE", "else"),
                ("IDENT", "y"),
                ("ASSIGN", "="),
                ("MINUS", "-"),
                ("INT_CONST", "1"),
                ("SEMI", ";"),
            ],
        )

    def test_T4_while_loop(self) -> None:
        tokens, rep = tokenize("while (i < 100) i = i + 1;")
        self.assertFalse(rep.has_errors())
        self.assertEqual(
            [t.kind for t in tokens],
            [
                "WHILE",
                "LPAREN",
                "IDENT",
                "LT",
                "INT_CONST",
                "RPAREN",
                "IDENT",
                "ASSIGN",
                "IDENT",
                "PLUS",
                "INT_CONST",
                "SEMI",
            ],
        )

    def test_T5_recursive_fact(self) -> None:
        src = "int fact(int n) { if (n <= 1) return 1; return n * fact(n-1); }"
        tokens, rep = tokenize(src)
        self.assertFalse(rep.has_errors())
        kinds = [t.kind for t in tokens]
        self.assertIn("LE", kinds)
        self.assertIn("MUL", kinds)
        self.assertIn("MINUS", kinds)
        self.assertEqual(kinds.count("RETURN"), 2)

    def test_T6_float_literals_dec_and_hex(self) -> None:
        src = "float p=3.14; float q=1e2; float r=0x1.8p+1;"
        tokens, rep = tokenize(src)
        self.assertFalse(rep.has_errors())
        floats = [t for t in tokens if t.kind == "FLOAT_CONST"]
        self.assertEqual([t.text for t in floats], ["3.14", "1e2", "0x1.8p+1"])
        self.assertEqual([t.base for t in floats], [10, 10, 16])
        self.assertAlmostEqual(floats[0].value, 3.14, places=5)
        self.assertAlmostEqual(floats[1].value, 100.0, places=5)
        self.assertAlmostEqual(floats[2].value, 3.0, places=5)

    def test_T7_array_indexing(self) -> None:
        src = "int x[10]; x[0] = 1; x[9] = 100;"
        tokens, rep = tokenize(src)
        self.assertFalse(rep.has_errors())
        self.assertEqual(
            [t.kind for t in tokens],
            [
                "INT", "IDENT", "LBRACK", "INT_CONST", "RBRACK", "SEMI",
                "IDENT", "LBRACK", "INT_CONST", "RBRACK", "ASSIGN", "INT_CONST", "SEMI",
                "IDENT", "LBRACK", "INT_CONST", "RBRACK", "ASSIGN", "INT_CONST", "SEMI",
            ],
        )


class TestTask42BoundariesAndErrors(unittest.TestCase):
    """Numeric bases, comments, positions, Appendix C L1, and lexical error handling."""

    def test_int_bases_and_bounds(self) -> None:
        tokens, rep = tokenize("0 01234 0x133fAb 0XFF 2147483648")
        self.assertFalse(rep.has_errors())
        self.assertEqual([t.value for t in tokens], [0, 0o1234, 0x133FAB, 255, 2147483648])
        self.assertEqual([t.base for t in tokens], [8, 8, 16, 16, 10])

    def test_float_edge_forms(self) -> None:
        # 08.5 and 08e2 are valid decimal floats (must not be misclassified as invalid octal)
        tokens, rep = tokenize(".5 1. 1.5e-3 08.5 08e2 0x1p-2 0x1.p+3")
        self.assertFalse(rep.has_errors())
        self.assertTrue(all(t.kind == "FLOAT_CONST" for t in tokens))
        self.assertAlmostEqual(tokens[0].value, 0.5, places=5)
        self.assertAlmostEqual(tokens[1].value, 1.0, places=5)
        self.assertAlmostEqual(tokens[2].value, 0.0015, places=6)
        self.assertAlmostEqual(tokens[3].value, 8.5, places=5)
        self.assertAlmostEqual(tokens[4].value, 800.0, places=5)
        self.assertAlmostEqual(tokens[5].value, 0.25, places=5)
        self.assertAlmostEqual(tokens[6].value, 8.0, places=5)

    def test_comments_and_source_positions(self) -> None:
        src = (
            "/**/\n"
            "/***/ /* a * b / c */ /*/*/\n"
            "// single line comment\n"
            "int /* inline\n"
            "comment */ x = 42;\n"
        )
        tokens, rep = tokenize(src)
        self.assertFalse(rep.has_errors())
        self.assertEqual([(t.kind, t.line, t.column) for t in tokens], [
            ("INT", 4, 1),
            ("IDENT", 5, 12),
            ("ASSIGN", 5, 14),
            ("INT_CONST", 5, 16),
            ("SEMI", 5, 18),
        ])

    def test_longest_match_operators(self) -> None:
        tokens, rep = tokenize("== != <= >= && || = ! < > a-1")
        self.assertFalse(rep.has_errors())
        self.assertEqual(
            [t.kind for t in tokens],
            ["EQ", "NE", "LE", "GE", "AND", "OR", "ASSIGN", "NOT", "LT", "GT", "IDENT", "MINUS", "INT_CONST"],
        )

    def test_appendix_c_L1_invalid_character(self) -> None:
        src = "int main() {\n    int i = 1;\n    i = i ~ 2;\n    return 0;\n}\n"
        _, rep = tokenize(src)
        self.assertTrue(rep.has_errors())
        self.assertEqual(
            rep.format_all(),
            'Error type A at Line 3: Invalid character "~".',
        )

    def test_unterminated_block_comment(self) -> None:
        src = "int a = 1;\n/* unclosed comment\n   still open *"
        _, rep = tokenize(src)
        self.assertTrue(rep.has_errors())
        self.assertEqual(len(rep.errors), 1)
        self.assertEqual(rep.errors[0].error_type, "A")
        self.assertEqual(rep.errors[0].line, 2)
        self.assertIn("Unterminated block comment", rep.errors[0].message)

    def test_invalid_octal_hex_and_overflow(self) -> None:
        src = "08\n0x\n0x1G\n0x1.8\n0x100000000\n1e40\n"
        _, rep = tokenize(src)
        self.assertTrue(rep.has_errors())
        self.assertEqual(len(rep.errors), 6)
        self.assertEqual([e.line for e in rep.errors], [1, 2, 3, 4, 5, 6])
        self.assertTrue(all(e.error_type == "A" for e in rep.errors))

    def test_multi_error_recovery(self) -> None:
        src = "int a = @;\nint b = $;\n"
        tokens, rep = tokenize(src)
        self.assertTrue(rep.has_errors())
        self.assertEqual(len(rep.errors), 2)
        self.assertEqual(rep.errors[0].line, 1)
        self.assertEqual(rep.errors[1].line, 2)
        # Valid tokens around errors are still recovered
        self.assertIn("b", [t.text for t in tokens])

    def test_all_16_student_and_public_sy_files(self) -> None:
        sy_files = sorted(STUDENT_DIR.glob("*.sy"))
        self.assertGreaterEqual(len(sy_files), 16)
        for path in sy_files:
            with self.subTest(file=path.name):
                tokens, rep = tokenize(path.read_text(encoding="utf-8"))
                self.assertFalse(rep.has_errors(), msg=f"{path.name}: {rep.format_all()}")
                self.assertGreater(len(tokens), 0)


class TestTask42CLI(unittest.TestCase):
    """End-to-end CLI verification for `--lex`."""

    def test_cli_valid_file(self) -> None:
        sample = STUDENT_DIR / "my_01_gcd_rec.sy"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "compiler" / "src" / "main.py"), "--lex", str(sample)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("INT", proc.stdout)
        self.assertIn("IDENT", proc.stdout)
        self.assertEqual(proc.stderr, "")

    def test_cli_invalid_file_fails_and_no_output_written(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad_sy = Path(td) / "bad.sy"
            out_txt = Path(td) / "tokens.txt"
            bad_sy.write_text("int main() {\n  int i = 1;\n  i = i ~ 2;\n  return 0;\n}\n", encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "compiler" / "src" / "main.py"),
                    "--lex",
                    str(bad_sy),
                    "-o",
                    str(out_txt),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn('Error type A at Line 3: Invalid character "~".', proc.stderr)
            self.assertFalse(out_txt.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
