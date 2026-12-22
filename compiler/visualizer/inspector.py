"""Compiler pipeline inspector: extracts rich JSON visualizations from the real SysY2022 compiler."""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.src.ast_nodes import (
    AssignStmt,
    AstNode,
    BinaryExpr,
    Block,
    BreakStmt,
    CallExpr,
    CompUnit,
    ContinueStmt,
    Expr,
    ExprStmt,
    FloatLiteral,
    FuncDef,
    FuncParam,
    IfStmt,
    InitVal,
    IntLiteral,
    LVal,
    ReturnStmt,
    UnaryExpr,
    VarDecl,
    VarDef,
    WhileStmt,
    _node_label_and_children,
    format_ast,
    to_dot,
)
from compiler.src.errors import ErrorReporter
from compiler.src.irgen import generate_llvm_ir
from compiler.src.lexer import TokenInfo, format_tokens, tokenize
from compiler.src.parser import parse
from compiler.src.sema import analyze, format_symbol_table
from compiler.src.symtab import ScopeStack, Symbol, SymbolKind
from compiler.visualizer.graphviz_gen import (
    build_counterexample_dot,
    build_cst_vs_ast_dot,
    build_lexer_dfa_theory_dot,
    build_lexer_dot,
    build_live_dfa_trace_dot,
    build_nfa_to_dfa_dot,
    build_parse_tree_dot,
    build_parser_theory_dot,
    build_rv64_stack_and_opt_dot,
    build_scope_tree_dot,
    build_sdt_plan,
    build_styled_ast_dot,
    build_styled_cfg_dot,
    build_team_pipeline_dot,
    render_dot_to_svg,
)

PKG_DIR = ROOT / "项目4-综合实验-v2.5" / "学生配套"
LEARN45_DIR = PKG_DIR / "共同分析45"
VIS_BUILD_DIR = ROOT / "compiler" / "build" / "visualizer_run"
VIS_BUILD_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# Token Categorization (Task 4.2)
# ============================================================

_KEYWORD_KINDS = {"CONST", "INT", "FLOAT", "VOID", "IF", "ELSE", "WHILE", "BREAK", "CONTINUE", "RETURN"}
_OP_KINDS = {
    "PLUS", "MINUS", "MUL", "DIV", "MOD",
    "LT", "GT", "LE", "GE", "EQ", "NE",
    "AND", "OR", "NOT", "ASSIGN",
}
_DELIM_KINDS = {"SEMI", "COMMA", "LPAREN", "RPAREN", "LBRACK", "RBRACK", "LBRACE", "RBRACE"}


def _token_category(kind: str) -> str:
    if kind in _KEYWORD_KINDS:
        return "keyword"
    if kind == "IDENT":
        return "ident"
    if kind == "INT_CONST":
        return "int"
    if kind == "FLOAT_CONST":
        return "float"
    if kind in _OP_KINDS:
        return "operator"
    if kind in _DELIM_KINDS:
        return "delim"
    return "other"


def _serialize_token(idx: int, tok: TokenInfo) -> dict[str, Any]:
    return {
        "index": idx,
        "kind": tok.kind,
        "category": _token_category(tok.kind),
        "text": tok.text,
        "line": tok.line,
        "column": tok.column,
        "length": len(tok.text),
        "value": tok.value,
        "base": tok.base,
    }


def _serialize_errors(reporter: ErrorReporter) -> list[dict[str, Any]]:
    return [
        {
            "error_type": err.error_type,
            "line": err.line,
            "column": err.column,
            "message": err.message,
            "formatted": err.format(),
        }
        for err in reporter.errors
    ]


# ============================================================
# AST Tree Serialization (Task 4.3 + Post-Sema Annotations)
# ============================================================

def _ast_node_category(node: AstNode) -> str:
    if isinstance(node, (CompUnit, FuncDef, FuncParam)):
        return "func"
    if isinstance(node, (VarDecl, VarDef, InitVal)):
        return "decl"
    if isinstance(node, (IfStmt, WhileStmt, BreakStmt, ContinueStmt, ReturnStmt)):
        return "ctrl"
    if isinstance(node, (Block, AssignStmt, ExprStmt)):
        return "stmt"
    if isinstance(node, (IntLiteral, FloatLiteral)):
        return "literal"
    return "expr"


def _ast_short_title(node: AstNode) -> tuple[str, str]:
    """Return (primary_title, subtitle) for crisp SVG boxes."""
    if isinstance(node, CompUnit):
        return "CompUnit", f"{len(node.items)} items"
    if isinstance(node, VarDecl):
        q = "const " if node.is_const else ""
        return "VarDecl", f"{q}{node.base_type.value}"
    if isinstance(node, VarDef):
        q = "const " if node.is_const else ""
        return f"VarDef: {node.name}", f"{q}{node.base_type.value}"
    if isinstance(node, InitVal):
        if node.is_list:
            return "InitList", f"{len(node.items or [])} items"
        return "InitScalar", "expr"
    if isinstance(node, FuncDef):
        return f"FuncDef: {node.name}", f"-> {node.return_type.value} ({len(node.params)} params)"
    if isinstance(node, FuncParam):
        arr = "[]" if node.is_array else ""
        return f"Param: {node.name}", f"{node.base_type.value}{arr}"
    if isinstance(node, Block):
        return "Block", f"{len(node.items)} items"
    if isinstance(node, AssignStmt):
        return "AssignStmt", "="
    if isinstance(node, ExprStmt):
        return ("EmptyStmt", ";") if node.expr is None else ("ExprStmt", "expr;")
    if isinstance(node, IfStmt):
        return "IfStmt", "if-else" if node.else_branch else "if"
    if isinstance(node, WhileStmt):
        return "WhileStmt", "while"
    if isinstance(node, BreakStmt):
        return "BreakStmt", "break"
    if isinstance(node, ContinueStmt):
        return "ContinueStmt", "continue"
    if isinstance(node, ReturnStmt):
        return "ReturnStmt", "return val" if node.value else "return"
    if isinstance(node, IntLiteral):
        return f"Int({node.text})", f"= {node.value} (b{node.base})"
    if isinstance(node, FloatLiteral):
        return f"Float({node.text})", f"= {node.value:g}"
    if isinstance(node, LVal):
        return f"LVal: {node.name}", f"[{len(node.indices)} idx]" if node.indices else "scalar/ref"
    if isinstance(node, UnaryExpr):
        return f"Unary({node.op.value})", "unary"
    if isinstance(node, BinaryExpr):
        return f"Binary({node.op.value})", "binary"
    if isinstance(node, CallExpr):
        return f"Call: {node.callee}", f"{len(node.args)} args"
    return type(node).__name__, ""


def serialize_ast(root: AstNode) -> dict[str, Any]:
    counter = [0]

    def walk(node: AstNode, edge: str | None) -> dict[str, Any]:
        nid = counter[0]
        counter[0] += 1
        full_label, children = _node_label_and_children(node)
        title, subtitle = _ast_short_title(node)

        inferred_type = None
        const_val = None
        if isinstance(node, Expr):
            if node.inferred_type is not None:
                inferred_type = node.inferred_type.format()
            if node.const_val is not None:
                const_val = node.const_val

        return {
            "id": f"n{nid}",
            "kind": type(node).__name__,
            "category": _ast_node_category(node),
            "edge": edge or "root",
            "title": title,
            "subtitle": subtitle,
            "full_label": full_label,
            "line": node.pos.line,
            "column": node.pos.column,
            "inferred_type": inferred_type,
            "const_val": const_val,
            "children": [walk(child, e_label) for e_label, child in children],
        }

    return walk(root, None)


# ============================================================
# Hierarchical Scope Tree Extraction (Task 4.4)
# ============================================================

def _serialize_symbol(sym: Symbol, scope_name: str, depth: int) -> dict[str, Any]:
    if sym.kind == SymbolKind.FUNC:
        params = ", ".join(p.format() for p in sym.param_types)
        type_str = f"{sym.sym_type.format()}({params})"
    else:
        type_str = sym.sym_type.format()

    const_repr = None
    if sym.const_scalar is not None:
        const_repr = str(sym.const_scalar)
    elif sym.const_array is not None:
        preview = ", ".join(str(v) for v in sym.const_array[:8])
        if len(sym.const_array) > 8:
            preview += f", ... ({len(sym.const_array)} elems)"
        const_repr = f"[{preview}]"

    return {
        "name": sym.name,
        "kind": sym.kind.value,
        "type": type_str,
        "line": sym.pos.line,
        "column": sym.pos.column,
        "is_global": sym.is_global,
        "is_builtin": sym.is_builtin,
        "ir_name": sym.ir_name,
        "scope": scope_name,
        "depth": depth,
        "const_value": const_repr,
    }


def build_scope_tree(comp_unit: CompUnit, scopes: ScopeStack) -> dict[str, Any]:
    """Build a visualizable nested scope hierarchy (Global -> Function -> Nested Blocks)."""
    global_syms: list[dict[str, Any]] = []
    func_scopes: list[dict[str, Any]] = []
    seen_names_by_depth: dict[int, set[str]] = {0: set()}

    def walk_block(block: Block, label: str, depth: int, outer_names: set[str]) -> dict[str, Any]:
        node_syms: list[dict[str, Any]] = []
        child_scopes: list[dict[str, Any]] = []
        local_names = set(outer_names)
        block_idx = 0

        def scan_stmt(stmt: Any) -> None:
            nonlocal block_idx
            if isinstance(stmt, VarDecl):
                for vdef in stmt.defs:
                    if vdef.symbol is not None:
                        s_dict = _serialize_symbol(vdef.symbol, label, depth)
                        s_dict["shadows"] = vdef.name in outer_names
                        node_syms.append(s_dict)
                        local_names.add(vdef.name)
            elif isinstance(stmt, Block):
                block_idx += 1
                child_scopes.append(
                    walk_block(stmt, f"Block #{block_idx} (L{stmt.pos.line})", depth + 1, local_names)
                )
            elif isinstance(stmt, IfStmt):
                scan_stmt(stmt.then_branch)
                if stmt.else_branch is not None:
                    scan_stmt(stmt.else_branch)
            elif isinstance(stmt, WhileStmt):
                scan_stmt(stmt.body)

        for item in block.items:
            scan_stmt(item)

        return {
            "name": label,
            "depth": depth,
            "line": block.pos.line,
            "symbols": node_syms,
            "children": child_scopes,
        }

    for item in comp_unit.items:
        if isinstance(item, VarDecl):
            for vdef in item.defs:
                if vdef.symbol is not None:
                    global_syms.append(_serialize_symbol(vdef.symbol, "Global", 0))
                    seen_names_by_depth[0].add(vdef.name)
        elif isinstance(item, FuncDef):
            if item.symbol is not None:
                global_syms.append(_serialize_symbol(item.symbol, "Global", 0))
                seen_names_by_depth[0].add(item.name)

            f_syms: list[dict[str, Any]] = []
            param_names = set(seen_names_by_depth[0])
            for p in item.params:
                if p.symbol is not None:
                    s_dict = _serialize_symbol(p.symbol, f"Func {item.name}()", 1)
                    s_dict["shadows"] = p.name in seen_names_by_depth[0]
                    f_syms.append(s_dict)
                    param_names.add(p.name)

            body_tree = walk_block(item.body, f"Body {item.name}()", 1, seen_names_by_depth[0])
            # Merge params + top-level body locals into the function scope
            func_scopes.append(
                {
                    "name": f"Function {item.name}() (L{item.pos.line})",
                    "depth": 1,
                    "line": item.pos.line,
                    "symbols": f_syms + body_tree["symbols"],
                    "children": body_tree["children"],
                }
            )

    used_builtins = [
        _serialize_symbol(s, "Builtin", 0)
        for s in scopes.all_symbols
        if s.is_builtin
    ]

    return {
        "name": "Global Scope (深度 0)",
        "depth": 0,
        "line": 1,
        "symbols": global_syms,
        "children": func_scopes,
        "builtins": used_builtins,
    }


# ============================================================
# LLVM IR CFG Extraction & Graphviz DOT Generator (Task 4.4 Bonus)
# ============================================================

_DEFINE_RE = re.compile(r"^define\s+([^{]+?)\s+@([A-Za-z0-9_$.]+)\(([^)]*)\)\s*\{")
_LABEL_RE = re.compile(r"^([A-Za-z0-9_$.]+):\s*(?:;.*)?$")
_BR_COND_RE = re.compile(r"br\s+i1\s+([^,]+),\s*label\s+%([A-Za-z0-9_$.]+),\s*label\s+%([A-Za-z0-9_$.]+)")
_BR_UNCOND_RE = re.compile(r"br\s+label\s+%([A-Za-z0-9_$.]+)")


def parse_llvm_cfg(ir_text: str) -> dict[str, Any]:
    """Parse textual LLVM IR (.ll) into structured per-function Control Flow Graphs + Graphviz DOT."""
    functions: list[dict[str, Any]] = []
    cur_fn: dict[str, Any] | None = None
    cur_bb: dict[str, Any] | None = None

    for raw_line in ir_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(";"):
            continue
        m_def = _DEFINE_RE.match(line)
        if m_def:
            cur_fn = {
                "name": m_def.group(2),
                "ret_type": m_def.group(1).strip(),
                "params": m_def.group(3).strip(),
                "blocks": [],
                "edges": [],
            }
            functions.append(cur_fn)
            cur_bb = None
            continue
        if cur_fn is None:
            continue
        if line == "}":
            cur_fn = None
            cur_bb = None
            continue

        m_lbl = _LABEL_RE.match(line)
        if m_lbl:
            cur_bb = {
                "id": m_lbl.group(1),
                "instructions": [],
                "kind": _classify_bb(m_lbl.group(1)),
            }
            cur_fn["blocks"].append(cur_bb)
            continue

        if cur_bb is None:
            cur_bb = {"id": "entry", "instructions": [], "kind": "entry"}
            cur_fn["blocks"].append(cur_bb)

        cur_bb["instructions"].append(line)

        m_cond = _BR_COND_RE.search(line)
        if m_cond:
            cur_fn["edges"].append({"from": cur_bb["id"], "to": m_cond.group(2), "label": "T", "kind": "true"})
            cur_fn["edges"].append({"from": cur_bb["id"], "to": m_cond.group(3), "label": "F", "kind": "false"})
        else:
            m_uncond = _BR_UNCOND_RE.search(line)
            if m_uncond:
                cur_fn["edges"].append({"from": cur_bb["id"], "to": m_uncond.group(1), "label": "", "kind": "uncond"})

    # Generate Graphviz DOT for the full LLVM IR CFG
    dot_lines = [
        "digraph LLVM_CFG {",
        '  node [shape=record, fontname="Consolas", fontsize=10];',
        '  edge [fontname="Consolas", fontsize=9];',
    ]
    for fn in functions:
        fname = fn["name"]
        dot_lines.append(f'  subgraph cluster_{fname} {{')
        dot_lines.append(f'    label="define {fn["ret_type"]} @{fname}({fn["params"]})";')
        for bb in fn["blocks"]:
            nid = f"{fname}_{bb['id']}".replace(".", "_")
            body = "\\l".join(
                inst.replace("\\", "\\\\").replace('"', '\\"').replace("{", "\\{").replace("}", "\\}").replace("<", "\\<").replace(">", "\\>")
                for inst in bb["instructions"][:8]
            )
            if len(bb["instructions"]) > 8:
                body += f"\\l... (+{len(bb['instructions']) - 8} insts)"
            dot_lines.append(f'    {nid} [label="{{{bb["id"]}:|{body}\\l}}"];')
        for e in fn["edges"]:
            u = f"{fname}_{e['from']}".replace(".", "_")
            v = f"{fname}_{e['to']}".replace(".", "_")
            attrs = f' [label="{e["label"]}"]' if e["label"] else ""
            dot_lines.append(f"    {u} -> {v}{attrs};")
        dot_lines.append("  }")
    dot_lines.append("}")

    return {"functions": functions, "dot": "\n".join(dot_lines)}


def _classify_bb(label: str) -> str:
    low = label.lower()
    if low == "entry":
        return "entry"
    if "land" in low or "lor" in low:
        return "short_circuit"
    if "while" in low:
        return "loop"
    if "if" in low:
        return "branch"
    return "normal"


# ============================================================
# Unified Compile Inspection Entrypoint
# ============================================================

def _extract_antlr_cst(source: str) -> tuple[Any, list[str]]:
    """Parse source with ANTLR4 SysYParser to return the real Concrete Syntax Tree (Parse Tree)."""
    from antlr4 import CommonTokenStream
    from compiler.src.generated.SysYParser import SysYParser
    from compiler.src.lexer import create_lexer

    rep = ErrorReporter()
    lexer = create_lexer(source, rep)
    stream = CommonTokenStream(lexer)
    parser = SysYParser(stream)
    parser.removeErrorListeners()
    tree = parser.compUnit()
    return tree, list(SysYParser.ruleNames)


def inspect_source(source: str, target_stage: str = "all") -> dict[str, Any]:
    """Run the real SysY2022 compiler and return structured stage-by-stage artifacts."""
    t0 = time.perf_counter()

    # Stage 4.2: Lexer (always runs so we can visualize tokens even on later errors)
    lex_reporter = ErrorReporter()
    tokens, lex_reporter = tokenize(source, lex_reporter)
    token_dicts = [_serialize_token(i, t) for i, t in enumerate(tokens)]
    cat_counts: dict[str, int] = {}
    for td in token_dicts:
        c = td["category"]
        cat_counts[c] = cat_counts.get(c, 0) + 1

    stage42 = {
        "ok": not lex_reporter.has_errors(),
        "tokens": token_dicts,
        "token_count": len(token_dicts),
        "category_counts": cat_counts,
        "formatted": format_tokens(tokens) if tokens else "",
        "errors": _serialize_errors(lex_reporter),
    }

    if target_stage == "lex":
        lex_dot = build_lexer_dot(token_dicts, stage42["errors"])
        stage42["graphviz"] = render_dot_to_svg(lex_dot)
        # Pick the most illustrative token (prefer float/int/multi-char op, else first token) for default live DFA trace
        pick = next(
            (t for t in token_dicts if t["category"] in ("float", "int") or len(t["text"]) >= 2 and t["category"] == "operator"),
            token_dicts[0] if token_dicts else None,
        )
        if stage42["errors"]:
            err0 = stage42["errors"][0]
            # Try to extract quoted lexeme from error message
            m_q = re.search(r'"([^"]+)"', err0["message"])
            bad_lex = m_q.group(1) if m_q else err0["message"][:6]
            trace_dot = build_live_dfa_trace_dot(bad_lex, "ERROR_A", error_msg=err0["message"])
            stage42["default_trace_lexeme"] = bad_lex
        elif pick is not None:
            trace_dot = build_live_dfa_trace_dot(pick["text"], pick["kind"], pick.get("value"), pick.get("base"))
            stage42["default_trace_lexeme"] = pick["text"]
        else:
            trace_dot = build_live_dfa_trace_dot("")
            stage42["default_trace_lexeme"] = ""
        stage42["dfa_trace_graphviz"] = render_dot_to_svg(trace_dot)
        return {
            "ok": stage42["ok"],
            "exit_code": 0 if stage42["ok"] else 1,
            "failed_stage": None if stage42["ok"] else "4.2",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
            "stage42": stage42,
            "stage43": None,
            "stage44": None,
        }

    # Stage 4.3: Parser + Semantic AST
    parse_reporter = ErrorReporter()
    ast, parse_reporter = parse(source, parse_reporter)
    parse_ok = (not parse_reporter.has_errors()) and (ast is not None)

    stage43: dict[str, Any] = {
        "ok": parse_ok,
        "ast": None,
        "ast_text": "",
        "ast_dot": "",
        "errors": _serialize_errors(parse_reporter),
    }

    if not parse_ok or ast is None:
        all_errs = stage43["errors"] or stage42["errors"]
        err_gv = render_dot_to_svg(build_styled_ast_dot(None, all_errs))
        stage43["graphviz"] = err_gv
        stage43["parse_tree_graphviz"] = err_gv
        stage43["compare_graphviz"] = err_gv
        stage43["cst_node_count"] = 0
        stage43["ast_node_count"] = 0
        return {
            "ok": False,
            "exit_code": 1,
            "failed_stage": "4.2" if lex_reporter.has_errors() else "4.3",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
            "stage42": stage42,
            "stage43": stage43,
            "stage44": None,
        }

    if target_stage == "ast":
        cst_root, rule_names = _extract_antlr_cst(source)
        pt_dot, cst_cnt = build_parse_tree_dot(cst_root, rule_names)
        cmp_dot, cst_cnt2, ast_cnt = build_cst_vs_ast_dot(cst_root, rule_names, ast)
        stage43["ast"] = serialize_ast(ast)
        stage43["ast_text"] = format_ast(ast)
        stage43["ast_dot"] = to_dot(ast)
        stage43["graphviz"] = render_dot_to_svg(build_styled_ast_dot(ast))
        stage43["parse_tree_graphviz"] = render_dot_to_svg(pt_dot)
        stage43["compare_graphviz"] = render_dot_to_svg(cmp_dot)
        stage43["cst_node_count"] = cst_cnt2 or cst_cnt
        stage43["ast_node_count"] = ast_cnt
        return {
            "ok": True,
            "exit_code": 0,
            "failed_stage": None,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
            "stage42": stage42,
            "stage43": stage43,
            "stage44": None,
        }

    # Stage 4.4: Semantic Analysis (13 classes) + LLVM IR Generation
    sema_reporter = ErrorReporter()
    scopes, sema_reporter = analyze(ast, sema_reporter)
    sema_ok = not sema_reporter.has_errors()

    # Now serialize AST *after* semantic analysis so inferred_type & const_val appear on nodes!
    stage43["ast"] = serialize_ast(ast)
    stage43["ast_text"] = format_ast(ast)
    stage43["ast_dot"] = to_dot(ast)
    stage43["graphviz"] = render_dot_to_svg(build_styled_ast_dot(ast))

    ir_text = ""
    cfg_data: dict[str, Any] = {"functions": [], "dot": ""}
    if sema_ok:
        ir_text = generate_llvm_ir(ast)
        cfg_data = parse_llvm_cfg(ir_text)

    # Extract after IR gen so ir_name (@g, %x.1) is populated on symbols too!
    scope_tree = build_scope_tree(ast, scopes)
    flat_symbols = [
        _serialize_symbol(s, "global" if s.is_global else "local", 0 if s.is_global else 1)
        for s in scopes.all_symbols
        if not s.is_builtin
    ]

    sema_errors = _serialize_errors(sema_reporter)
    cfg_gv = render_dot_to_svg(build_styled_cfg_dot(cfg_data, sema_errors))
    scope_gv = render_dot_to_svg(build_scope_tree_dot(scope_tree))
    sdt_plan = build_sdt_plan(ast, sema_errors)

    stage44 = {
        "ok": sema_ok,
        "ir_suppressed": not sema_ok,
        "errors": sema_errors,
        "triggered_error_codes": sorted({int(e.error_type) for e in sema_reporter.errors if isinstance(e.error_type, int)}),
        "symbol_table_text": format_symbol_table(scopes),
        "scope_tree": scope_tree,
        "symbols": flat_symbols,
        "ir_text": ir_text,
        "ir_line_count": len(ir_text.splitlines()) if ir_text else 0,
        "cfg": cfg_data,
        "cfg_graphviz": cfg_gv,
        "scope_graphviz": scope_gv,
        "sdt_graphviz": sdt_plan["graphviz"],
        "sdt_plan": sdt_plan,
    }

    return {
        "ok": sema_ok,
        "exit_code": 0 if sema_ok else 1,
        "failed_stage": None if sema_ok else "4.4",
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
        "stage42": stage42,
        "stage43": stage43,
        "stage44": stage44,
    }


# ============================================================
# Live WSL LLVM 21.1.8 Verification & Execution (Task 4.4)
# ============================================================

def _win_to_wsl(p: Path) -> str:
    s = str(p.resolve())
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"
    return s.replace("\\", "/")


def execute_ir_in_wsl(source: str, stdin_text: str = "") -> dict[str, Any]:
    """Compile SysY2022 -> LLVM IR -> WSL llvm-as + opt verify + clang + sylib-mini -> run."""
    t0 = time.perf_counter()
    compiled = inspect_source(source, target_stage="all")
    if not compiled["ok"]:
        return {
            "ok": False,
            "stage": compiled["failed_stage"],
            "error": "编译前端未通过，按规范禁止生成与执行 LLVM IR。",
            "compile_result": compiled,
        }

    ir_text = compiled["stage44"]["ir_text"]
    key = hashlib.sha256(ir_text.encode("utf-8")).hexdigest()[:12]
    ll_path = VIS_BUILD_DIR / f"live_{key}.ll"
    exe_path = VIS_BUILD_DIR / f"live_{key}.bin"
    ll_path.write_text(ir_text, encoding="utf-8", newline="\n")

    wsl_ll = _win_to_wsl(ll_path)
    wsl_exe = _win_to_wsl(exe_path)
    wsl_sylib = _win_to_wsl(PKG_DIR / "sylib-mini.c")

    # Single WSL python one-liner for fast, atomic llvm-as -> opt verify -> clang -> run
    runner = (
        "import json, subprocess, sys\n"
        "ll, exe, sylib = sys.argv[1], sys.argv[2], sys.argv[3]\n"
        "stdin_bytes = sys.stdin.buffer.read()\n"
        "out = {'llvm_as': False, 'opt_verify': False, 'clang_link': False, 'ran': False}\n"
        "r1 = subprocess.run(['llvm-as', ll, '-o', '/dev/null'], capture_output=True, text=True)\n"
        "out['llvm_as'] = (r1.returncode == 0)\n"
        "out['llvm_as_msg'] = (r1.stderr or 'OK').strip()\n"
        "if not out['llvm_as']: print(json.dumps(out)); sys.exit(0)\n"
        "r2 = subprocess.run(['opt', '-passes=verify', '-disable-output', ll], capture_output=True, text=True)\n"
        "out['opt_verify'] = (r2.returncode == 0)\n"
        "out['opt_verify_msg'] = (r2.stderr or 'OK').strip()\n"
        "if not out['opt_verify']: print(json.dumps(out)); sys.exit(0)\n"
        "r3 = subprocess.run(['clang', '-Wno-override-module', '-O0', ll, sylib, '-o', exe], capture_output=True, text=True)\n"
        "out['clang_link'] = (r3.returncode == 0)\n"
        "out['clang_link_msg'] = (r3.stderr or 'OK').strip()\n"
        "if not out['clang_link']: print(json.dumps(out)); sys.exit(0)\n"
        "try:\n"
        "    r4 = subprocess.run([exe], input=stdin_bytes, capture_output=True, timeout=4)\n"
        "    out['ran'] = True\n"
        "    out['stdout'] = r4.stdout.decode('utf-8', errors='replace').replace('\\r\\n', '\\n')\n"
        "    out['stderr'] = r4.stderr.decode('utf-8', errors='replace')\n"
        "    out['exit_code'] = r4.returncode\n"
        "except subprocess.TimeoutExpired:\n"
        "    out['timeout'] = True\n"
        "print(json.dumps(out))\n"
    )

    try:
        proc = subprocess.run(
            ["wsl", "--", "python3", "-c", runner, wsl_ll, wsl_exe, wsl_sylib],
            input=stdin_text.encode("utf-8"),
            capture_output=True,
            timeout=15,
            check=False,
        )
    except Exception as exc:
        return {"ok": False, "stage": "wsl", "error": f"无法调用 WSL LLVM 工具链：{exc}"}

    raw_out = proc.stdout.decode("utf-8", errors="replace").strip()
    if not raw_out:
        return {
            "ok": False,
            "stage": "wsl",
            "error": proc.stderr.decode("utf-8", errors="replace").strip() or "WSL 返回空输出",
        }

    import json

    res = json.loads(raw_out.splitlines()[-1])
    res["ok"] = bool(res.get("llvm_as") and res.get("opt_verify") and res.get("clang_link") and res.get("ran"))
    res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    res["toolchain"] = "WSL Ubuntu LLVM/Clang 21.1.8 + sylib-mini.c"
    return res


# ============================================================
# Task 4.5 Interactive Dynamic Trace (x -> TAC + RV64 Stack & Regs)
# ============================================================

def build_stage45_trace(x_val: int = 5) -> dict[str, Any]:
    """Compute exact step-by-step execution trace of Task 4.5 materials for any integer x."""
    # Clamp to 32-bit signed int
    x = ((int(x_val) + 0x80000000) & 0xFFFFFFFF) - 0x80000000
    y = x
    z = 12
    ret_val = ((y + z + 0x80000000) & 0xFFFFFFFF) - 0x80000000

    source_sy = (LEARN45_DIR / "source.sy").read_text(encoding="utf-8")
    before_tac = (LEARN45_DIR / "f-before.tac").read_text(encoding="utf-8")
    after_tac = (LEARN45_DIR / "f-after.tac").read_text(encoding="utf-8")
    before_rv64 = (LEARN45_DIR / "f-before-rv64.s").read_text(encoding="utf-8")
    after_rv64 = (LEARN45_DIR / "f-after-rv64.s").read_text(encoding="utf-8")

    tac_steps = [
        {"line": 1, "inst": "function f(x:i32) -> i32", "src_line": 1, "note": f"LP64D ABI：形参 x = {x} 通过寄存器 a0 传入", "values": {"x": x}},
        {"line": 2, "inst": "t1:i32 = add x, 0", "src_line": 2, "note": f"y = x + 0 = {x} + 0 = {y}", "values": {"x": x, "t1": y}},
        {"line": 3, "inst": "t2:i32 = mul 3, 4", "src_line": 3, "note": f"z = 3 * 4 = {z}", "values": {"x": x, "t1": y, "t2": z}},
        {"line": 4, "inst": "t3:i32 = add t1, t2", "src_line": 4, "note": f"y + z = {y} + {z} = {ret_val}", "values": {"x": x, "t1": y, "t2": z, "t3": ret_val}},
        {"line": 5, "inst": "return t3", "src_line": 4, "note": f"返回值 {ret_val} 写入 a0 并返回调用者 main()", "values": {"return": ret_val}},
    ]

    # Step-by-step RV64 before-optimization machine state trace (14 instructions, lines 5..18 in f-before-rv64.s)
    rv64_before_steps = [
        {
            "step": 0, "asm_line": 4, "inst": "f:  (调用入口)", "src_line": 1, "tac_line": 1,
            "sp_offset": 0, "regs": {"a0": x, "t0": "?", "t1": "?", "sp": "sp_old", "ra": "ret_main"},
            "stack": None,
            "explain": f"调用者 main 执行 call f：硬件将返回地址存入 ra，第 1 个整型实参 x = {x} 放入 a0，此时 sp 满足 16 字节对齐。",
        },
        {
            "step": 1, "asm_line": 5, "inst": "addi sp, sp, -16", "src_line": 1, "tac_line": 1,
            "sp_offset": -16, "regs": {"a0": x, "t0": "?", "t1": "?", "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": "未写入", "4": "未写入", "8": "未写入", "12": "4B 对齐填充"},
            "explain": "Prologue：先分配后写入！需要 3×4=12B 局部槽，按 LP64D 16 字节对齐规则向上分配 16 字节栈帧；因 f 为叶函数，无需保存 ra。",
        },
        {
            "step": 2, "asm_line": 6, "inst": "sw a0, 0(sp)", "src_line": 1, "tac_line": 1,
            "sp_offset": -16, "regs": {"a0": x, "t0": "?", "t1": "?", "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": "未写入", "8": "未写入", "12": "4B 对齐填充"},
            "changed_slot": "0",
            "explain": f"将形参 a0 ({x}) 溢出保存到栈槽 0(sp)..3(sp)。",
        },
        {
            "step": 3, "asm_line": 7, "inst": "lw t0, 0(sp)", "src_line": 2, "tac_line": 2,
            "sp_offset": -16, "regs": {"a0": x, "t0": x, "t1": "?", "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": "未写入", "8": "未写入", "12": "4B 对齐填充"},
            "changed_reg": "t0",
            "explain": f"从栈槽 0(sp) 读回 x ({x}) 到临时寄存器 t0。",
        },
        {
            "step": 4, "asm_line": 8, "inst": "addiw t0, t0, 0", "src_line": 2, "tac_line": 2,
            "sp_offset": -16, "regs": {"a0": x, "t0": y, "t1": "?", "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": "未写入", "8": "未写入", "12": "4B 对齐填充"},
            "changed_reg": "t0",
            "explain": f"计算 32 位字加法 x + 0 = {y}（未优化时生成冗余 +0 指令）。",
        },
        {
            "step": 5, "asm_line": 9, "inst": "sw t0, 4(sp)", "src_line": 2, "tac_line": 2,
            "sp_offset": -16, "regs": {"a0": x, "t0": y, "t1": "?", "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "未写入", "12": "4B 对齐填充"},
            "changed_slot": "4",
            "explain": f"将局部变量 y ({y}) 存入栈槽 4(sp)..7(sp)。",
        },
        {
            "step": 6, "asm_line": 10, "inst": "li t0, 3", "src_line": 3, "tac_line": 3,
            "sp_offset": -16, "regs": {"a0": x, "t0": 3, "t1": "?", "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "未写入", "12": "4B 对齐填充"},
            "changed_reg": "t0",
            "explain": "加载立即数 3 到寄存器 t0。",
        },
        {
            "step": 7, "asm_line": 11, "inst": "li t1, 4", "src_line": 3, "tac_line": 3,
            "sp_offset": -16, "regs": {"a0": x, "t0": 3, "t1": 4, "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "未写入", "12": "4B 对齐填充"},
            "changed_reg": "t1",
            "explain": "加载立即数 4 到寄存器 t1。",
        },
        {
            "step": 8, "asm_line": 12, "inst": "mulw t0, t0, t1", "src_line": 3, "tac_line": 3,
            "sp_offset": -16, "regs": {"a0": x, "t0": 12, "t1": 4, "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "未写入", "12": "4B 对齐填充"},
            "changed_reg": "t0",
            "explain": "执行 32 位乘法 mulw：3 * 4 = 12（未做常量折叠时的高延迟乘法指令）。",
        },
        {
            "step": 9, "asm_line": 13, "inst": "sw t0, 8(sp)", "src_line": 3, "tac_line": 3,
            "sp_offset": -16, "regs": {"a0": x, "t0": 12, "t1": 4, "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "12 (z)", "12": "4B 对齐填充"},
            "changed_slot": "8",
            "explain": "将局部变量 z (12) 存入栈槽 8(sp)..11(sp)。",
        },
        {
            "step": 10, "asm_line": 14, "inst": "lw t0, 4(sp)", "src_line": 4, "tac_line": 4,
            "sp_offset": -16, "regs": {"a0": x, "t0": y, "t1": 4, "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "12 (z)", "12": "4B 对齐填充"},
            "changed_reg": "t0",
            "explain": f"从 4(sp) 读回 y ({y}) 到 t0。",
        },
        {
            "step": 11, "asm_line": 15, "inst": "lw t1, 8(sp)", "src_line": 4, "tac_line": 4,
            "sp_offset": -16, "regs": {"a0": x, "t0": y, "t1": 12, "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "12 (z)", "12": "4B 对齐填充"},
            "changed_reg": "t1",
            "explain": "从 8(sp) 读回 z (12) 到 t1。",
        },
        {
            "step": 12, "asm_line": 16, "inst": "addw a0, t0, t1", "src_line": 4, "tac_line": 4,
            "sp_offset": -16, "regs": {"a0": ret_val, "t0": y, "t1": 12, "sp": "sp_old - 16", "ra": "ret_main"},
            "stack": {"0": f"{x} (x)", "4": f"{y} (y)", "8": "12 (z)", "12": "4B 对齐填充"},
            "changed_reg": "a0",
            "explain": f"计算 y + z = {y} + 12 = {ret_val}，写入返回值寄存器 a0。",
        },
        {
            "step": 13, "asm_line": 17, "inst": "addi sp, sp, 16", "src_line": 4, "tac_line": 5,
            "sp_offset": 0, "regs": {"a0": ret_val, "t0": y, "t1": 12, "sp": "sp_old", "ra": "ret_main"},
            "stack": None,
            "changed_reg": "sp",
            "explain": "Epilogue：释放 16 字节栈帧，恢复 sp = sp_old。",
        },
        {
            "step": 14, "asm_line": 18, "inst": "ret  (jalr zero, 0(ra))", "src_line": 4, "tac_line": 5,
            "sp_offset": 0, "regs": {"a0": ret_val, "t0": y, "t1": 12, "sp": "sp_old", "ra": "ret_main"},
            "stack": None,
            "explain": f"叶函数直接沿 ra 返回 main()，返回值 a0 = {ret_val}，最终打印 {ret_val}\\n 并以 exit=0 退出。",
        },
    ]

    rv64_after_steps = [
        {
            "step": 0, "asm_line": 5, "inst": "addiw a0, a0, 12",
            "regs": {"a0": ret_val, "sp": "sp_old (0B 栈帧)", "ra": "ret_main"},
            "explain": f"经代数化简(x+0->x) + 常量折叠(3*4->12) + 死代码删除，全程零访存，一条指令直接计算 a0 = {x} + 12 = {ret_val}。",
        },
        {
            "step": 1, "asm_line": 6, "inst": "ret",
            "regs": {"a0": ret_val, "sp": "sp_old (0B 栈帧)", "ra": "ret_main"},
            "explain": f"直接返回 a0 = {ret_val}（汇编从 14 条减至 2 条，降幅 85.7%，访存从 6 次降为 0 次）。",
        },
    ]

    asm_dot = "\n".join([
        "digraph RV64_Opt_Compare {",
        '  rankdir=LR; node [shape=record, fontname="Consolas", fontsize=10];',
        f'  src [label="source.sy (x={x})|int y = x + 0;\\lint z = 3 * 4;\\lreturn y + z;\\l"];',
        '  before [label="f-before-rv64.s (14 insts, 16B stack)|addi sp, sp, -16\\lsw a0, 0(sp)  # x\\llw t0, 0(sp)\\laddiw t0, t0, 0\\lsw t0, 4(sp)  # y\\lli t0, 3; li t1, 4; mulw\\lsw t0, 8(sp)  # z\\llw/lw/addw a0\\laddi sp, sp, 16; ret\\l"];',
        f'  after [label="f-after-rv64.s (2 insts, 0B stack)|addiw a0, a0, 12\\lret  # a0={ret_val}\\l"];',
        '  src -> before [label="无优化基线"];',
        '  before -> after [label="代数化简 + 常量折叠\\n+ 拷贝传播 + DCE"];',
        "}",
    ])

    return {
        "x": x,
        "y": y,
        "z": z,
        "return_value": ret_val,
        "files": {
            "source_sy": source_sy,
            "before_tac": before_tac,
            "after_tac": after_tac,
            "before_rv64": before_rv64,
            "after_rv64": after_rv64,
        },
        "tac_steps": tac_steps,
        "rv64_before_steps": rv64_before_steps,
        "rv64_after_steps": rv64_after_steps,
        "metrics_compare": [
            {"metric": "TAC 指令", "before": 4, "after": 2, "unit": "条", "delta": "-50%"},
            {"metric": "RV64 汇编", "before": 14, "after": 2, "unit": "条", "delta": "-85.7%"},
            {"metric": "栈帧大小", "before": 16, "after": 0, "unit": "B", "delta": "-100%"},
            {"metric": "栈访存", "before": 6, "after": 0, "unit": "次", "delta": "-100%"},
            {"metric": "mulw 乘法", "before": 1, "after": 0, "unit": "次", "delta": "-100%"},
        ],
        "asm_dot": asm_dot,
        "pipeline_graphviz": render_dot_to_svg(build_team_pipeline_dot()),
        "rv64_graphviz": render_dot_to_svg(build_rv64_stack_and_opt_dot(x)),
        "peephole_graphviz": render_dot_to_svg(build_counterexample_dot("peephole")),
        "float_graphviz": render_dot_to_svg(build_counterexample_dot("float")),
        "evidence_matrix": [
            {
                "method": "本机 C 参考运行 (make learn45)",
                "can_prove": "source.sy 在输入 0, 5, -5, 100 下输出 12, 17, 7, 112 且 exit=0（4/4 PASS）",
                "cannot_prove": "不编译学生编译器，也不执行示例 TAC 或 RV64 汇编",
                "status": "PASS (4/4)",
            },
            {
                "method": "人工逐条跟踪 (x=5)",
                "can_prove": "清晰理解 TAC 值流、LP64D 参数/返回寄存器、16B 对齐栈帧与叶函数规则",
                "cannot_prove": "覆盖有限，不能替代机器对全路径与链接接口的自动校验",
                "status": "已完成",
            },
            {
                "method": "RV64 汇编语法检查 (llvm-mc)",
                "can_prove": "两份 .s 文件通过 RV64IM 助记符、寄存器与语法核验（2/2 PASS）",
                "cannot_prove": "不验证运行逻辑正确性、跨函数调用 ABI 与链接结果",
                "status": "PASS (2/2)",
            },
            {
                "method": "RV64 目标机 / QEMU 实际运行",
                "can_prove": "完整汇编与运行库按 LP64D ABI 链接并在目标指令集下产出一致结果",
                "cannot_prove": "有限测试不是等价性证明；模拟器耗时不等同硬件性能",
                "status": "未验证（如实记录）",
            },
        ],
    }


# ============================================================
# Live Unittest Runner (for Live Defense Verification)
# ============================================================

def build_theory_diagrams() -> dict[str, Any]:
    """Return pre-rendered Graphviz textbook theory diagrams for Members 1 and 2."""
    return {
        "lexer_dfa": render_dot_to_svg(build_nfa_to_dfa_dot("number")),
        "nfa_dfa_number": render_dot_to_svg(build_nfa_to_dfa_dot("number")),
        "nfa_dfa_ident": render_dot_to_svg(build_nfa_to_dfa_dot("ident")),
        "nfa_dfa_operator": render_dot_to_svg(build_nfa_to_dfa_dot("operator")),
        "parser_theory": render_dot_to_svg(build_parser_theory_dot()),
    }


def trace_token_dfa(lexeme: str, kind: str = "", value: Any = None, base: int | None = None, error_msg: str = "") -> dict[str, Any]:
    """Generate a live character-by-character DFA state trace SVG for a chosen token."""
    return render_dot_to_svg(build_live_dfa_trace_dot(lexeme, kind, value, base, error_msg))


def run_unit_tests() -> dict[str, Any]:
    """Run all 57 compiler unit tests live and return structured pass/fail summary."""
    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "compiler/tests", "-p", "test_*.py", "-v"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    output = (proc.stderr or "") + (proc.stdout or "")
    cases: list[dict[str, str]] = []
    for line in output.splitlines():
        if " ... ok" in line:
            cases.append({"name": line.split(" ... ")[0].strip(), "status": "ok"})
        elif " ... FAIL" in line or " ... ERROR" in line:
            cases.append({"name": line.split(" ... ")[0].strip(), "status": "fail"})

    return {
        "ok": proc.returncode == 0,
        "total": len(cases),
        "passed": sum(1 for c in cases if c["status"] == "ok"),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
        "cases": cases,
        "raw": output.strip(),
    }
