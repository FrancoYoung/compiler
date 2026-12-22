"""Automated tests for the SysY2022 Compiler Visualization Studio backend."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.visualizer.inspector import (
    build_stage45_trace,
    build_theory_diagrams,
    execute_ir_in_wsl,
    inspect_source,
)
from compiler.visualizer.presets import (
    SEMANTIC_ERROR_CATALOG,
    TASK42_PRESETS,
    TASK43_PRESETS,
    TASK44_PRESETS,
    build_catalog_payload,
)


class TestVisualizerBackend(unittest.TestCase):
    def test_catalog_alignment_with_task_book(self) -> None:
        cat = build_catalog_payload()
        self.assertEqual(len(cat["task41"]["checklist"]), 7)
        self.assertEqual(len(cat["task41"]["builtins"]), 10)
        self.assertEqual(len(cat["task41"]["student6"]), 6)
        self.assertEqual(len(cat["task44"]["checkpoints"]), 4)
        self.assertEqual(len(cat["task44"]["semantic_errors"]), 13)
        self.assertEqual(len(cat["report_chapters"]), 8)
        self.assertGreaterEqual(len(cat["coverage_csv"]), 10)
        self.assertGreaterEqual(len(cat["verification_csv"]), 15)

    def test_stage42_presets_match_expected_ok_or_error(self) -> None:
        for p in TASK42_PRESETS:
            res = inspect_source(p["code"], target_stage="lex")
            self.assertEqual(res["ok"], not p["is_error"], f"4.2 preset {p['id']} mismatch")
            if p["is_error"]:
                self.assertTrue(len(res["stage42"]["errors"]) >= 1)
                self.assertEqual(res["exit_code"], 1)

    def test_stage43_presets_match_expected_ok_or_error(self) -> None:
        for p in TASK43_PRESETS:
            res = inspect_source(p["code"], target_stage="ast")
            self.assertEqual(res["ok"], not p["is_error"], f"4.3 preset {p['id']} mismatch")
            if not p["is_error"]:
                self.assertIsNotNone(res["stage43"]["ast"])
                self.assertIn("digraph AST", res["stage43"]["ast_dot"])
                self.assertTrue(res["stage43"]["parse_tree_graphviz"]["ok"])
                self.assertTrue(res["stage43"]["compare_graphviz"]["ok"])
                self.assertGreater(res["stage43"]["cst_node_count"], res["stage43"]["ast_node_count"])

    def test_stage44_all_13_semantic_error_presets_and_starters(self) -> None:
        for item in SEMANTIC_ERROR_CATALOG:
            res = inspect_source(item["example"], target_stage="all")
            self.assertFalse(res["ok"], f"Semantic error {item['code']} should fail")
            self.assertTrue(res["stage44"]["ir_suppressed"])
            self.assertEqual(res["stage44"]["ir_text"], "")
            self.assertIn(item["code"], res["stage44"]["triggered_error_codes"])

        for p in TASK44_PRESETS:
            res = inspect_source(p["code"], target_stage="all")
            self.assertEqual(res["ok"], not p["is_error"], f"4.4 preset {p['id']} mismatch")

    def test_stage44_cfg_and_scope_tree_on_my05(self) -> None:
        cat = build_catalog_payload()
        my05 = next(s for s in cat["task41"]["student6"] if s["name"] == "my_05_short_circuit_scope")
        res = inspect_source(my05["code"], target_stage="all")
        self.assertTrue(res["ok"])
        self.assertTrue(res["stage43"]["graphviz"]["ok"])
        self.assertIn("<svg", res["stage43"]["graphviz"]["svg"])
        self.assertTrue(res["stage44"]["cfg_graphviz"]["ok"])
        self.assertIn("<svg", res["stage44"]["cfg_graphviz"]["svg"])
        self.assertTrue(res["stage44"]["scope_graphviz"]["ok"])
        self.assertIn("<svg", res["stage44"]["scope_graphviz"]["svg"])
        self.assertTrue(res["stage44"]["sdt_graphviz"]["ok"])
        self.assertIn("<svg", res["stage44"]["sdt_graphviz"]["svg"])
        plan = res["stage44"]["sdt_plan"]
        self.assertTrue(plan["is_l_attributed"])
        self.assertGreater(len(plan["dfs_trace"]), 5)
        self.assertGreater(len(plan["l_attrs"]), 0)
        self.assertGreater(len(plan["s_attrs"]), 0)
        theory = build_theory_diagrams()
        self.assertTrue(theory["lexer_dfa"]["ok"] and "<svg" in theory["lexer_dfa"]["svg"])
        self.assertTrue(theory["nfa_dfa_ident"]["ok"] and "<svg" in theory["nfa_dfa_ident"]["svg"])
        self.assertTrue(theory["nfa_dfa_operator"]["ok"] and "<svg" in theory["nfa_dfa_operator"]["svg"])
        self.assertTrue(theory["parser_theory"]["ok"] and "<svg" in theory["parser_theory"]["svg"])
        main_cfg = next(f for f in res["stage44"]["cfg"]["functions"] if f["name"] == "main")
        self.assertTrue(any(b["kind"] == "short_circuit" for b in main_cfg["blocks"]))
        self.assertIn("digraph LLVM_CFG", res["stage44"]["cfg"]["dot"])

        # Nested block shadowing of `x` in main()
        main_scope = next(c for c in res["stage44"]["scope_tree"]["children"] if "main" in c["name"])
        self.assertTrue(len(main_scope["children"]) >= 1)
        inner_syms = main_scope["children"][0]["symbols"]
        self.assertTrue(any(s["name"] == "x" and s.get("shadows") for s in inner_syms))

    def test_stage44_live_wsl_execution(self) -> None:
        cat = build_catalog_payload()
        my01 = next(s for s in cat["task41"]["student6"] if s["name"] == "my_01_gcd_rec")
        exec_res = execute_ir_in_wsl(my01["code"], my01["stdin"])
        self.assertTrue(exec_res["ok"], f"WSL execution failed: {exec_res}")
        self.assertTrue(exec_res["llvm_as"])
        self.assertTrue(exec_res["opt_verify"])
        self.assertTrue(exec_res["clang_link"])
        self.assertEqual(exec_res["stdout"], my01["expected_stdout"])
        self.assertEqual(exec_res["exit_code"], my01["expected_exit"])

    def test_stage45_dynamic_trace(self) -> None:
        for x, expected in [(0, 12), (5, 17), (-5, 7), (100, 112)]:
            t = build_stage45_trace(x)
            self.assertEqual(t["return_value"], expected)
            self.assertEqual(len(t["rv64_before_steps"]), 15)
            self.assertIn("digraph RV64_Opt_Compare", t["asm_dot"])
            self.assertTrue(t["pipeline_graphviz"]["ok"] and "<svg" in t["pipeline_graphviz"]["svg"])
            self.assertTrue(t["rv64_graphviz"]["ok"] and "<svg" in t["rv64_graphviz"]["svg"])
            self.assertTrue(t["peephole_graphviz"]["ok"] and "<svg" in t["peephole_graphviz"]["svg"])
            self.assertTrue(t["float_graphviz"]["ok"] and "<svg" in t["float_graphviz"]["svg"])


if __name__ == "__main__":
    unittest.main()
