"""Comprehensive test suite for Task 4.3: SysY2022 Parser & Semantic AST."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from compiler.src.ast_nodes import (
    AssignStmt,
    BaseType,
    BinaryExpr,
    Block,
    BreakStmt,
    CallExpr,
    CompUnit,
    ContinueStmt,
    FloatLiteral,
    FuncDef,
    IfStmt,
    InitVal,
    IntLiteral,
    LVal,
    Operator,
    ReturnStmt,
    UnaryExpr,
    VarDecl,
    WhileStmt,
    format_ast,
    to_dot,
)
from compiler.src.parser import parse


PKG_DIR = ROOT / "项目4-综合实验-v2.5" / "学生配套"
STUDENT_DIR = PKG_DIR / "testbench" / "testcases" / "student"


class TestTask43StarterCases(unittest.TestCase):
    """All 7 starter tests T1-T7 from Lab Guide Table 7/8."""

    def test_T1_minimal_main_ast(self) -> None:
        ast, rep = parse("int main() { return 0; }")
        self.assertFalse(rep.has_errors())
        self.assertIsInstance(ast, CompUnit)
        assert ast is not None
        self.assertEqual(len(ast.items), 1)
        fn = ast.items[0]
        self.assertIsInstance(fn, FuncDef)
        assert isinstance(fn, FuncDef)
        self.assertEqual(fn.return_type, BaseType.INT)
        self.assertEqual(fn.name, "main")
        self.assertEqual(fn.params, [])
        self.assertEqual(len(fn.body.items), 1)
        ret = fn.body.items[0]
        self.assertIsInstance(ret, ReturnStmt)
        assert isinstance(ret, ReturnStmt)
        self.assertIsInstance(ret.value, IntLiteral)
        assert isinstance(ret.value, IntLiteral)
        self.assertEqual(ret.value.value, 0)

    def test_T2_decl_assign_and_no_top_level_stmt(self) -> None:
        ast, rep = parse("int main(){ int a,b; a=1; b=2; return a+b; }")
        self.assertFalse(rep.has_errors())
        assert ast is not None
        fn = ast.items[0]
        assert isinstance(fn, FuncDef)
        self.assertIsInstance(fn.body.items[0], VarDecl)
        self.assertIsInstance(fn.body.items[1], AssignStmt)
        self.assertIsInstance(fn.body.items[2], AssignStmt)
        ret = fn.body.items[3]
        assert isinstance(ret, ReturnStmt)
        self.assertIsInstance(ret.value, BinaryExpr)
        assert isinstance(ret.value, BinaryExpr)
        self.assertEqual(ret.value.op, Operator.ADD)

        # Bare top-level statements must be rejected
        bad_ast, bad_rep = parse("a = 1;")
        self.assertIsNone(bad_ast)
        self.assertTrue(bad_rep.has_errors())
        self.assertEqual(bad_rep.errors[0].error_type, "B")

    def test_T3_if_else_and_dangling_else(self) -> None:
        ast, rep = parse("int main(){ int x=1,y; if(x>0)y=1;else y=2;return y; }")
        self.assertFalse(rep.has_errors())
        assert ast is not None
        fn = ast.items[0]
        assert isinstance(fn, FuncDef)
        if_stmt = fn.body.items[1]
        self.assertIsInstance(if_stmt, IfStmt)
        assert isinstance(if_stmt, IfStmt)
        self.assertIsNotNone(if_stmt.else_branch)

        # Dangling else: must bind to the INNER if
        nested_ast, nested_rep = parse(
            "int main(){ int a=1,b=0,x=0; if (a) if (b) x = 1; else x = 2; return x; }"
        )
        self.assertFalse(nested_rep.has_errors())
        assert nested_ast is not None
        nfn = nested_ast.items[0]
        assert isinstance(nfn, FuncDef)
        outer_if = nfn.body.items[1]
        assert isinstance(outer_if, IfStmt)
        self.assertIsNone(outer_if.else_branch)
        inner_if = outer_if.then_branch
        self.assertIsInstance(inner_if, IfStmt)
        assert isinstance(inner_if, IfStmt)
        self.assertIsInstance(inner_if.else_branch, AssignStmt)

    def test_T4_while_loop(self) -> None:
        ast, rep = parse("int main(){ int i=0; while(i<10)i=i+1;return i; }")
        self.assertFalse(rep.has_errors())
        assert ast is not None
        fn = ast.items[0]
        assert isinstance(fn, FuncDef)
        loop = fn.body.items[1]
        self.assertIsInstance(loop, WhileStmt)
        assert isinstance(loop, WhileStmt)
        self.assertIsInstance(loop.cond, BinaryExpr)
        self.assertIsInstance(loop.body, AssignStmt)

    def test_T5_recursive_fact(self) -> None:
        ast, rep = parse("int fact(int n) { if (n<=1) return 1; return n*fact(n-1); }")
        self.assertFalse(rep.has_errors())
        assert ast is not None
        fn = ast.items[0]
        assert isinstance(fn, FuncDef)
        self.assertEqual(fn.name, "fact")
        self.assertEqual(len(fn.params), 1)
        self.assertEqual(fn.params[0].name, "n")
        ret = fn.body.items[1]
        assert isinstance(ret, ReturnStmt)
        assert isinstance(ret.value, BinaryExpr)
        self.assertEqual(ret.value.op, Operator.MUL)
        self.assertIsInstance(ret.value.rhs, CallExpr)
        assert isinstance(ret.value.rhs, CallExpr)
        self.assertEqual(ret.value.rhs.callee, "fact")

    def test_T6_multidim_float_array_init_and_index(self) -> None:
        ast, rep = parse("int main(){float a[2][3]={{1.5},{2.5}};return a[1][0];}")
        self.assertFalse(rep.has_errors())
        assert ast is not None
        fn = ast.items[0]
        assert isinstance(fn, FuncDef)
        decl = fn.body.items[0]
        assert isinstance(decl, VarDecl)
        self.assertEqual(decl.base_type, BaseType.FLOAT)
        vdef = decl.defs[0]
        self.assertEqual(len(vdef.dims), 2)
        assert vdef.init is not None and vdef.init.is_list and vdef.init.items is not None
        self.assertEqual(len(vdef.init.items), 2)
        first_inner = vdef.init.items[0]
        self.assertTrue(first_inner.is_list)
        assert first_inner.items is not None
        self.assertIsInstance(first_inner.items[0].expr, FloatLiteral)
        ret = fn.body.items[1]
        assert isinstance(ret, ReturnStmt)
        self.assertIsInstance(ret.value, LVal)
        assert isinstance(ret.value, LVal)
        self.assertEqual(len(ret.value.indices), 2)

    def test_T7_syntax_error_missing_expr(self) -> None:
        ast, rep = parse("int main(){ int x = ; return 0; }")
        self.assertIsNone(ast)
        self.assertTrue(rep.has_errors())
        self.assertEqual(rep.errors[0].error_type, "B")
        self.assertEqual(rep.errors[0].line, 1)


class TestTask43PrecedenceBoundariesAndErrors(unittest.TestCase):
    """Precedence, associativity, Exp/Cond separation, Appendix C L2/L3, and full regression."""

    def test_precedence_and_left_associativity(self) -> None:
        ast, rep = parse(
            "int main() { int x = 1 + 2 * 3; int y = 10 - 3 - 2; int z = -x * y; return z; }"
        )
        self.assertFalse(rep.has_errors())
        assert ast is not None
        fn = ast.items[0]
        assert isinstance(fn, FuncDef)

        # 1 + (2 * 3)
        d0 = fn.body.items[0]
        assert isinstance(d0, VarDecl) and d0.defs[0].init is not None
        e0 = d0.defs[0].init.expr
        assert isinstance(e0, BinaryExpr)
        self.assertEqual(e0.op, Operator.ADD)
        self.assertIsInstance(e0.rhs, BinaryExpr)
        assert isinstance(e0.rhs, BinaryExpr)
        self.assertEqual(e0.rhs.op, Operator.MUL)

        # (10 - 3) - 2
        d1 = fn.body.items[1]
        assert isinstance(d1, VarDecl) and d1.defs[0].init is not None
        e1 = d1.defs[0].init.expr
        assert isinstance(e1, BinaryExpr)
        self.assertEqual(e1.op, Operator.SUB)
        self.assertIsInstance(e1.lhs, BinaryExpr)
        assert isinstance(e1.lhs, BinaryExpr)
        self.assertEqual(e1.lhs.op, Operator.SUB)

        # (-x) * y
        d2 = fn.body.items[2]
        assert isinstance(d2, VarDecl) and d2.defs[0].init is not None
        e2 = d2.defs[0].init.expr
        assert isinstance(e2, BinaryExpr)
        self.assertEqual(e2.op, Operator.MUL)
        self.assertIsInstance(e2.lhs, UnaryExpr)
        assert isinstance(e2.lhs, UnaryExpr)
        self.assertEqual(e2.lhs.op, Operator.NEG)

    def test_cond_precedence_and_parenthesized_cond(self) -> None:
        ast, rep = parse(
            "int main() { int a=1,b=2,c=3,d=4,e=5,f=6; "
            "if (a || b && c == d < e + f) return 1; "
            "if (!(a < b) && (a || b)) return 2; "
            "return 0; }"
        )
        self.assertFalse(rep.has_errors())
        assert ast is not None
        fn = ast.items[0]
        assert isinstance(fn, FuncDef)
        if1 = fn.body.items[1]
        assert isinstance(if1, IfStmt) and isinstance(if1.cond, BinaryExpr)
        self.assertEqual(if1.cond.op, Operator.OR)
        self.assertIsInstance(if1.cond.rhs, BinaryExpr)
        assert isinstance(if1.cond.rhs, BinaryExpr)
        self.assertEqual(if1.cond.rhs.op, Operator.AND)
        eq_node = if1.cond.rhs.rhs
        assert isinstance(eq_node, BinaryExpr)
        self.assertEqual(eq_node.op, Operator.EQ)
        rel_node = eq_node.rhs
        assert isinstance(rel_node, BinaryExpr)
        self.assertEqual(rel_node.op, Operator.LT)
        add_node = rel_node.rhs
        assert isinstance(add_node, BinaryExpr)
        self.assertEqual(add_node.op, Operator.ADD)

    def test_strict_exp_vs_cond_separation(self) -> None:
        illegal_programs = [
            "int main() { int c = 1 < 2; return c; }",
            "int main() { int c = 1 && 2; return c; }",
            "int main() { return 1 || 0; }",
            "int main() { int a[2]; return a[1 < 2]; }",
        ]
        for prog in illegal_programs:
            with self.subTest(prog=prog):
                ast, rep = parse(prog)
                self.assertIsNone(ast)
                self.assertTrue(rep.has_errors())
                self.assertEqual(rep.errors[0].error_type, "B")

    def test_appendix_c_L2_missing_rbrack(self) -> None:
        src = "int main() {\n    int a[10;\n    return 0;\n}\n"
        ast, rep = parse(src)
        self.assertIsNone(ast)
        self.assertTrue(rep.has_errors())
        self.assertEqual(rep.format_all(), 'Error type B at Line 2: Missing "]".')

    def test_appendix_c_L3_missing_semicolon(self) -> None:
        src = "int main() {\n    int i = 1\n    return 0;\n}\n"
        ast, rep = parse(src)
        self.assertIsNone(ast)
        self.assertTrue(rep.has_errors())
        self.assertEqual(rep.format_all(), 'Error type B at Line 3: Missing ";".')

    def test_lexical_error_does_not_cascade_into_syntax_error(self) -> None:
        src = "int main() {\n    int i = 1;\n    i = i ~ 2;\n    return 0;\n}\n"
        ast, rep = parse(src)
        self.assertIsNone(ast)
        self.assertEqual(rep.format_all(), 'Error type A at Line 3: Invalid character "~".')

    def test_nested_function_and_uninit_const_rejected(self) -> None:
        for src in [
            "int main() { int f() { return 0; } return 0; }",
            "int main() { const int N; return 0; }",
        ]:
            with self.subTest(src=src):
                ast, rep = parse(src)
                self.assertIsNone(ast)
                self.assertTrue(rep.has_errors())
                self.assertEqual(rep.errors[0].error_type, "B")

    def test_all_17_repository_sy_files_parse_cleanly(self) -> None:
        sy_files = sorted(STUDENT_DIR.glob("*.sy")) + [PKG_DIR / "共同分析45" / "source.sy"]
        self.assertGreaterEqual(len(sy_files), 17)
        for path in sy_files:
            with self.subTest(file=path.name):
                ast, rep = parse(path.read_text(encoding="utf-8"))
                self.assertFalse(rep.has_errors(), msg=f"{path.name}: {rep.format_all()}")
                self.assertIsInstance(ast, CompUnit)
                assert ast is not None
                self.assertIn("CompUnit", format_ast(ast))
                self.assertTrue(to_dot(ast).startswith("digraph AST {"))


class TestTask43CLI(unittest.TestCase):
    """End-to-end CLI tests for --ast and --ast-dot."""

    def test_cli_ast_and_dot(self) -> None:
        sample = STUDENT_DIR / "my_03_matrix_param.sy"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "compiler" / "src" / "main.py"), "--ast", str(sample)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("FuncDef(int weighted_sum)", proc.stdout)
        self.assertIn("FuncParam(int a[])", proc.stdout)

        dot_proc = subprocess.run(
            [sys.executable, str(ROOT / "compiler" / "src" / "main.py"), "--ast-dot", str(sample)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(dot_proc.returncode, 0)
        self.assertIn("digraph AST {", dot_proc.stdout)

    def test_cli_syntax_error_exit_nonzero_and_no_output(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.sy"
            out = Path(td) / "ast.txt"
            bad.write_text("int main() {\n  int a[10;\n  return 0;\n}\n", encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "compiler" / "src" / "main.py"),
                    "--ast",
                    str(bad),
                    "-o",
                    str(out),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn('Error type B at Line 2: Missing "]".', proc.stderr)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
