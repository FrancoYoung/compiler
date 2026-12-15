"""Comprehensive test suite for Task 4.4: 13-Class Semantics & LLVM IR Generation."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from compiler.src.irgen import generate_llvm_ir
from compiler.src.parser import parse
from compiler.src.sema import analyze, format_symbol_table


PKG_DIR = ROOT / "项目4-综合实验-v2.5" / "学生配套"
STUDENT_DIR = PKG_DIR / "testbench" / "testcases" / "student"


def compile_source(src: str):
    """Run parse -> analyze -> (if ok) generate_llvm_ir."""
    ast, rep = parse(src)
    if rep.has_errors() or ast is None:
        return None, None, rep
    scopes, rep = analyze(ast, rep)
    if rep.has_errors():
        return scopes, None, rep
    ir = generate_llvm_ir(ast)
    return scopes, ir, rep


class TestTask44StarterCases(unittest.TestCase):
    """All 7 starter tests T1-T7 from Lab Guide Table 11/12."""

    def test_T1_modify_const_error_13(self) -> None:
        _, ir, rep = compile_source("int main(){const int N=10;N=5;return 0;}")
        self.assertIsNone(ir)
        self.assertTrue(rep.has_errors())
        self.assertEqual(rep.errors[0].error_type, 13)

    def test_T2_global_zero_init_valid(self) -> None:
        _, ir, rep = compile_source("int x; int y; int main(){y=x+1;return y;}")
        self.assertFalse(rep.has_errors(), msg=rep.format_all())
        assert ir is not None
        self.assertIn("@x = global i32 0", ir)
        self.assertIn("@y = global i32 0", ir)

    def test_T3_void_return_value_error_10(self) -> None:
        _, ir, rep = compile_source("void f() { return 1; }")
        self.assertIsNone(ir)
        self.assertTrue(rep.has_errors())
        self.assertEqual(rep.errors[0].error_type, 10)

    def test_T4_arg_count_mismatch_error_9(self) -> None:
        _, ir, rep = compile_source("int f(int x){return x;} int main(){return f(1,2);}")
        self.assertIsNone(ir)
        self.assertTrue(rep.has_errors())
        self.assertEqual(rep.errors[0].error_type, 9)

    def test_T5_if_else_merge_ir(self) -> None:
        _, ir, rep = compile_source("int main(){int x=1,y;if(x)y=1;else y=2;return y;}")
        self.assertFalse(rep.has_errors(), msg=rep.format_all())
        assert ir is not None
        self.assertIn("if.then", ir)
        self.assertIn("if.else", ir)
        self.assertIn("if.end", ir)

    def test_T6_float_implicit_conversion_ir(self) -> None:
        _, ir, rep = compile_source("int main(){float a=1.0;float b=a*2;return b;}")
        self.assertFalse(rep.has_errors(), msg=rep.format_all())
        assert ir is not None
        self.assertIn("sitofp i32", ir)
        self.assertIn("fmul float", ir)
        self.assertIn("fptosi float", ir)

    def test_T7_recursive_fact_ir(self) -> None:
        _, ir, rep = compile_source(
            "int fact(int n) { if (n<=1) return 1; return n*fact(n-1); }"
        )
        self.assertFalse(rep.has_errors(), msg=rep.format_all())
        assert ir is not None
        self.assertIn("define i32 @fact(i32", ir)
        self.assertIn("call i32 @fact(i32", ir)


class TestTask44All13SemanticErrors(unittest.TestCase):
    """Exhaustive coverage of all 13 course semantic error classes (Appendix C Table 20/21)."""

    def _assert_error(self, src: str, expected_code: int, expected_line: int | None = None) -> None:
        _, ir, rep = compile_source(src)
        self.assertIsNone(ir, msg="IR must not be generated when semantic errors exist.")
        self.assertTrue(rep.has_errors(), msg=f"Expected Error type {expected_code}, got no error.")
        codes = [e.error_type for e in rep.errors]
        self.assertIn(expected_code, codes, msg=f"Got errors:\n{rep.format_all()}")
        if expected_line is not None:
            matched = [e for e in rep.errors if e.error_type == expected_code]
            self.assertEqual(matched[0].line, expected_line, msg=rep.format_all())

    def test_err_01_undefined_variable_E1(self) -> None:
        src = "int main() {\n  int i = 1;\n  j = i + 1;\n  return 0;\n}\n"
        self._assert_error(src, 1, expected_line=3)

    def test_err_02_redefined_variable_E3_and_param(self) -> None:
        src = "int main() {\n  int i, j;\n  int i;\n  return 0;\n}\n"
        self._assert_error(src, 2, expected_line=3)
        self._assert_error("int f(int x) {\n  int x = 1;\n  return x;\n}\n", 2, expected_line=2)
        # Inner block shadowing MUST be allowed
        _, ir, rep = compile_source("int f(int x) { { int x = 1; } return x; }")
        self.assertFalse(rep.has_errors(), msg=rep.format_all())
        self.assertIsNotNone(ir)

    def test_err_03_undefined_function_E2(self) -> None:
        src = "int main() {\n  int i = 1;\n  inc(i);\n  return 0;\n}\n"
        self._assert_error(src, 3, expected_line=3)

    def test_err_04_redefined_function(self) -> None:
        src = "int f() { return 1; }\nint f() { return 2; }\n"
        self._assert_error(src, 4, expected_line=2)

    def test_err_05_variable_called_as_function(self) -> None:
        src = "int main() {\n  int a = 1;\n  a();\n  return 0;\n}\n"
        self._assert_error(src, 5, expected_line=3)

    def test_err_06_invalid_function_name_use(self) -> None:
        src = "int f() { return 1; }\nint main() {\n  int x = f + 1;\n  return x;\n}\n"
        self._assert_error(src, 6, expected_line=3)

    def test_err_07_non_int_array_index_E5(self) -> None:
        src = "int main() {\n  int a[10];\n  a[1.5] = 0;\n  return 0;\n}\n"
        self._assert_error(src, 7, expected_line=3)

    def test_err_08_index_non_array_and_over_index(self) -> None:
        self._assert_error("int main() {\n  int x = 0;\n  return x[0];\n}\n", 8, expected_line=3)
        self._assert_error("int main() {\n  int a[4];\n  return a[0][1];\n}\n", 8, expected_line=3)

    def test_err_09_arg_count_and_type_mismatch_E7(self) -> None:
        src = "int func(int i) {\n  return i;\n}\nint main() {\n  func(2, 3);\n  return 0;\n}\n"
        self._assert_error(src, 9, expected_line=5)
        # int[] passed to float[] must fail
        self._assert_error(
            "void g(float a[]) {}\nint main() { int b[3]; g(b); return 0; }\n",
            9,
            expected_line=2,
        )
        # Trailing dimension mismatch int[2][4] passed to int[][3] must fail
        self._assert_error(
            "int g(int a[][3]) { return a[0][0]; }\nint main() { int b[2][4]; return g(b); }\n",
            9,
            expected_line=2,
        )

    def test_err_10_return_mismatch_E6(self) -> None:
        self._assert_error("void f() {\n  return 1;\n}\nint main(){ f(); return 0; }\n", 10, expected_line=2)
        self._assert_error("int f() {\n  return;\n}\n", 10, expected_line=2)
        self._assert_error("int f() { int a[2]; return a; }", 10, expected_line=1)

    def test_err_11_operand_mismatch_E4(self) -> None:
        src = "void f() { return; }\nint main() {\n  int x = f() + 1;\n  return x;\n}\n"
        self._assert_error(src, 11, expected_line=3)
        self._assert_error("int main() { float a = 3.0; return a % 2; }", 11, expected_line=1)
        self._assert_error("int main() { int a[2]; return a + 1; }", 11, expected_line=1)

    def test_err_12_illegal_assign_or_init_type(self) -> None:
        self._assert_error("int main() { int a[2], b[2]; a = b; return 0; }", 12, expected_line=1)
        self._assert_error("void f() {}\nint main() { int x; x = f(); return 0; }", 12, expected_line=2)
        self._assert_error("int main() { int x = {1}; return x; }", 12, expected_line=1)
        self._assert_error("int main() { int a[2] = 1; return 0; }", 12, expected_line=1)

    def test_err_13_static_constraints(self) -> None:
        # Modify const array element
        self._assert_error("int main() { const int a[2] = {1, 2}; a[0] = 3; return 0; }", 13, expected_line=1)
        # break / continue outside loop
        self._assert_error("int main() { break; return 0; }", 13, expected_line=1)
        self._assert_error("int main() { continue; return 0; }", 13, expected_line=1)
        # Non-positive / non-constant array dim
        self._assert_error("int main() { int a[0]; return 0; }", 13, expected_line=1)
        self._assert_error("int main() { int n = 3; int a[n]; return 0; }", 13, expected_line=1)
        # Global non-const initializer
        self._assert_error("int x = 1;\nint g = x + 1;\nint main() { return g; }", 13, expected_line=2)
        # Too many array initializers
        self._assert_error("int main() { int a[2] = {1, 2, 3}; return 0; }", 13, expected_line=1)
        # Logical NOT outside Cond
        self._assert_error("int main() { int x = !1; return x; }", 13, expected_line=1)


class TestTask44FullProgramsAndCLI(unittest.TestCase):
    """Compile all 17 repository .sy programs + CLI --sema / --ir checks."""

    def test_all_17_repo_programs_emit_valid_ir(self) -> None:
        sy_files = sorted(STUDENT_DIR.glob("*.sy")) + [PKG_DIR / "共同分析45" / "source.sy"]
        self.assertGreaterEqual(len(sy_files), 17)
        for path in sy_files:
            with self.subTest(file=path.name):
                scopes, ir, rep = compile_source(path.read_text(encoding="utf-8"))
                self.assertFalse(rep.has_errors(), msg=f"{path.name}: {rep.format_all()}")
                self.assertIsNotNone(scopes)
                self.assertIsNotNone(ir)
                assert ir is not None and scopes is not None
                self.assertIn("define ", ir)
                self.assertIn("main", format_symbol_table(scopes))

    def test_cli_ir_and_error_stops_output(self) -> None:
        sample = STUDENT_DIR / "my_04_float_conv.sy"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "compiler" / "src" / "main.py"), "--ir", str(sample)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("define float @weighted_avg", proc.stdout)
        self.assertIn("define i32 @main()", proc.stdout)

        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad_sema.sy"
            out_ll = Path(td) / "out.ll"
            bad.write_text("int main() { const int N = 1; N = 2; return 0; }\n", encoding="utf-8")
            bad_proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "compiler" / "src" / "main.py"),
                    "--ir",
                    str(bad),
                    "-o",
                    str(out_ll),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad_proc.returncode, 1)
            self.assertIn("Error type 13 at Line 1", bad_proc.stderr)
            self.assertFalse(out_ll.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
