"""Plain-Chinese, textbook-aligned Graphviz (dot -Tsvg) generators for all 4 members.

Includes CJK visual-width calculation so Windows Graphviz (without pango) sizes every
Chinese box generously with zero text clipping or overlap.
"""
from __future__ import annotations

import shutil
import subprocess
from typing import Any

from compiler.src.ast_nodes import (
    AstNode,
    AssignStmt,
    BaseType,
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
)


def _find_dot() -> str | None:
    return shutil.which("dot")


def render_dot_to_svg(dot_source: str) -> dict[str, Any]:
    """Render Graphviz DOT source to inline SVG via local `dot -Tsvg`."""
    dot_exe = _find_dot()
    if not dot_exe:
        return {"ok": False, "svg": "", "dot": dot_source, "error": "未找到 Graphviz `dot` 命令。"}

    proc = subprocess.run(
        [dot_exe, "-Tsvg"],
        input=dot_source.encode("utf-8"),
        capture_output=True,
        timeout=10,
        check=False,
    )
    svg_raw = proc.stdout.decode("utf-8", errors="replace")
    if proc.returncode != 0 or "<svg" not in svg_raw:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return {"ok": False, "svg": "", "dot": dot_source, "error": err or "Graphviz 渲染失败"}

    idx = svg_raw.find("<svg")
    svg_clean = svg_raw[idx:] if idx >= 0 else svg_raw
    return {"ok": True, "svg": svg_clean, "dot": dot_source, "engine": "Graphviz dot"}


def _visual_len(line: str) -> float:
    """Estimate visual width in half-width columns (CJK chars ≈ 2.0 cols)."""
    total = 0.0
    for ch in line:
        total += 2.05 if ord(ch) > 127 else 1.0
    return total


def _box_w(text: str, font_pt: float = 11.0, min_w: float = 1.2) -> float:
    """Compute generous Graphviz node width in inches so CJK labels never clip."""
    lines = text.replace("\\l", "\n").replace("\\n", "\n").split("\n")
    max_cols = max((_visual_len(l) for l in lines), default=4.0)
    # 1 inch = 72pt; average half-width char at 11pt ≈ 6.6pt -> 0.095 in/col + safe margin
    scale = (font_pt / 11.0) * 0.105
    return round(max(min_w, max_cols * scale + 0.42), 2)


def _esc_dot(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _esc_rec(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("<", "\\<")
        .replace(">", "\\>")
        .replace("|", "\\|")
    )


# ============================================================
# Member 1: Lexer Token Flow & Textbook NFA/DFA State Machine
# ============================================================

_TOK_PALETTE = {
    "keyword":  ("#ede9fe", "#7c3aed", "关键字"),
    "ident":    ("#e0f2fe", "#0284c7", "标识符"),
    "int":      ("#dcfce7", "#16a34a", "整数"),
    "float":    ("#ccfbf1", "#0d9488", "浮点数"),
    "operator": ("#fef3c7", "#d97706", "运算符"),
    "delim":    ("#f1f5f9", "#64748b", "分界符"),
    "other":    ("#f8fafc", "#475569", "其他"),
}


def build_lexer_dot(tokens: list[dict[str, Any]], errors: list[dict[str, Any]], max_nodes: int = 30) -> str:
    """Build a plain-Chinese Graphviz Token pipeline diagram + Error A cluster."""
    lines = [
        "digraph LexerFlow {",
        '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.28", ranksep="0.36"];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10.5, margin="0.16,0.08"];',
        '  edge [color="#94a3b8", arrowsize=0.75, fontname="Microsoft YaHei", fontsize=9];',
    ]

    shown = tokens[:max_nodes]
    cols = 5

    if not shown and not errors:
        lines.append('  empty [label="空白源码", width=1.4, fillcolor="#f8fafc", color="#94a3b8"];')
        lines.append("}")
        return "\n".join(lines)

    for idx, t in enumerate(shown):
        fill, border, cn_cat = _TOK_PALETTE.get(t["category"], _TOK_PALETTE["other"])
        val_line = ""
        if t.get("value") is not None:
            b_map = {8: "八进制", 10: "十进制", 16: "十六进制"}
            b_txt = b_map.get(t.get("base"), "")
            val_s = f"{t['value']:g}" if isinstance(t["value"], float) else str(t["value"])
            val_line = f"\n值={val_s} ({b_txt})" if b_txt else f"\n值={val_s}"
        raw_lbl = f"{cn_cat} · {t['kind']}\n「{t['text']}」{val_line}\n第{t['line']}行 第{t['column']}列"
        w = _box_w(raw_lbl, font_pt=10.5, min_w=1.35)
        lines.append(f'  t{idx} [label="{_esc_dot(raw_lbl)}", width={w}, fillcolor="{fill}", color="{border}", penwidth=1.6];')
        if idx > 0 and idx % cols != 0:
            lines.append(f"  t{idx - 1} -> t{idx};")

    for r in range(cols, len(shown), cols):
        lines.append(f'  t{r - 1} -> t{r} [style=dashed, color="#cbd5e1", constraint=false];')

    if len(tokens) > max_nodes:
        more_lbl = f"其余 +{len(tokens) - max_nodes} 个单词"
        lines.append(
            f'  more [label="{more_lbl}", width={_box_w(more_lbl, 10.5)}, fillcolor="#f8fafc", color="#94a3b8", style="dashed,filled"];'
        )
        if shown:
            lines.append(f"  t{len(shown) - 1} -> more;")

    if errors:
        lines.append("  subgraph cluster_err_a {")
        lines.append(
            '    label="词法错误 A（跳过继续扫描 · 退出码=1）"; fontname="Microsoft YaHei"; fontsize=11; '
            'color="#e11d48"; style="rounded,filled"; fillcolor="#fff1f2";'
        )
        for i, e in enumerate(errors[:8]):
            lbl = f"词法错误 A · 第{e['line']}行\n{e['message'][:36]}"
            lines.append(
                f'    ea{i} [label="{_esc_dot(lbl)}", width={_box_w(lbl, 10.5, 2.2)}, fillcolor="#ffe4e6", color="#e11d48", penwidth=1.8];'
            )
            if i > 0:
                lines.append(f'    ea{i - 1} -> ea{i} [color="#e11d48"];')
        lines.append("  }")

    lines.append("}")
    return "\n".join(lines)


def build_lexer_dfa_theory_dot() -> str:
    """Textbook Ch.3 Diagram: Regex -> NFA(ANTLR ATN) -> DFA for SysY numbers & longest match."""
    return "\n".join([
        "digraph SysY_Lexer_DFA {",
        '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.34", ranksep="0.52"];',
        '  node [fontname="Microsoft YaHei", fontsize=10.5, style="filled"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.5, color="#475569", penwidth=1.4, arrowsize=0.8];',
        # Top flow: Regex -> NFA -> DFA
        '  subgraph cluster_theory {',
        '    label="课内第 3 章原理：从正则到确定有限自动机 (DFA)"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#f8fafc"; color="#cbd5e1";',
        '    r1 [shape=box, style="rounded,filled", label="① 正则表达式\\nSysY.g4 词法规则", width=2.2, fillcolor="#ede9fe", color="#7c3aed"];',
        '    r2 [shape=box, style="rounded,filled", label="② NFA / ANTLR ATN\\n含 ε 转移的识别网络", width=2.4, fillcolor="#eff6ff", color="#2563eb"];',
        '    r3 [shape=box, style="rounded,filled", label="③ DFA 缓存 + 最长匹配\\n运行时确定性高速扫描", width=2.5, fillcolor="#ecfdf5", color="#059669"];',
        '    r1 -> r2 [label="Thompson 构造"];',
        '    r2 -> r3 [label="子集构造 / 自适应缓存"];',
        "  }",
        # Number DFA (Octal / Hex / Dec / Float / Error A)
        '  subgraph cluster_num_dfa {',
        '    label="核心识别 DFA ①：多进制整数 / 浮点常量与非法八进制拦截"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ffffff"; color="#0891b2";',
        '    s0 [shape=circle, label="初态\\nS0", width=0.72, fillcolor="#f1f5f9", color="#475569"];',
        '    s_zero [shape=box, peripheries=2, style="rounded,filled", label="S1 接受态\\n整数 0", width=1.4, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_oct [shape=box, peripheries=2, style="rounded,filled", label="S2 接受态\\n八进制整数", width=1.55, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_bad [shape=box, style="rounded,filled", label="错误态\\nError A (非法08)", width=1.9, fillcolor="#ffe4e6", color="#e11d48", penwidth=1.8];',
        '    s_0x [shape=circle, label="S3\\n0x_", width=0.75, fillcolor="#fef3c7", color="#d97706"];',
        '    s_hex [shape=box, peripheries=2, style="rounded,filled", label="S4 接受态\\n十六进制整数", width=1.65, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_hflt [shape=box, peripheries=2, style="rounded,filled", label="S5 接受态\\n十六进制浮点", width=1.65, fillcolor="#ccfbf1", color="#0d9488"];',
        '    s_dec [shape=box, peripheries=2, style="rounded,filled", label="S6 接受态\\n十进制整数", width=1.55, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_dflt [shape=box, peripheries=2, style="rounded,filled", label="S7 接受态\\n十进制浮点", width=1.55, fillcolor="#ccfbf1", color="#0d9488"];',
        '    s0 -> s_zero [label="\'0\'"];',
        '    s_zero -> s_oct [label="0..7"];',
        '    s_oct -> s_oct [label="0..7"];',
        '    s_zero -> s_bad [label="8..9", color="#e11d48", fontcolor="#e11d48"];',
        '    s_oct -> s_bad [label="8..9", color="#e11d48", fontcolor="#e11d48"];',
        '    s_zero -> s_0x [label="x / X"];',
        '    s_0x -> s_hex [label="0-9a-f"];',
        '    s_hex -> s_hex [label="0-9a-f"];',
        '    s_hex -> s_hflt [label=". / p±指数"];',
        '    s0 -> s_dec [label="1..9"];',
        '    s_dec -> s_dec [label="0..9"];',
        '    s_dec -> s_dflt [label=". / e±指数"];',
        "  }",
        # Longest Match DFA
        '  subgraph cluster_op_dfa {',
        '    label="核心识别 DFA ②：多字符运算符最长匹配原则"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ffffff"; color="#d97706";',
        '    o0 [shape=circle, label="初态", width=0.68, fillcolor="#f1f5f9", color="#475569"];',
        '    o_lt [shape=box, peripheries=2, style="rounded,filled", label="接受: < (小于)", width=1.65, fillcolor="#fef3c7", color="#d97706"];',
        '    o_le [shape=box, peripheries=2, style="rounded,filled", label="接受: <= (小于等于)", width=1.95, fillcolor="#fde68a", color="#b45309", penwidth=2.0];',
        '    o_as [shape=box, peripheries=2, style="rounded,filled", label="接受: = (赋值)", width=1.65, fillcolor="#fef3c7", color="#d97706"];',
        '    o_eq [shape=box, peripheries=2, style="rounded,filled", label="接受: == (相等)", width=1.75, fillcolor="#fde68a", color="#b45309", penwidth=2.0];',
        '    o0 -> o_lt [label="<"];',
        '    o_lt -> o_le [label="= (优先更长)"];',
        '    o0 -> o_as [label="="];',
        '    o_as -> o_eq [label="= (优先更长)"];',
        "  }",
        "}",
    ])


# ============================================================
# Member 2: Plain-Chinese AST & LR(0)/SLR(1) vs ALL(*) Theory
# ============================================================

_AST_PALETTE = {
    "func":    ("#eef2ff", "#4f46e5"),
    "decl":    ("#eff6ff", "#2563eb"),
    "ctrl":    ("#fffbeb", "#d97706"),
    "stmt":    ("#f8fafc", "#475569"),
    "expr":    ("#ecfeff", "#0891b2"),
    "literal": ("#ecfdf5", "#059669"),
}

_EDGE_CN = {
    "cond": "条件",
    "then": "真分支",
    "else": "假分支",
    "body": "函数体/循环体",
    "lhs": "左操作数",
    "rhs": "右操作数",
    "target": "左值目标",
    "value": "值",
    "init": "初始值",
    "expr": "表达式",
    "operand": "操作数",
}


def _edge_label_cn(edge: str) -> str:
    if edge in _EDGE_CN:
        return _EDGE_CN[edge]
    if edge.startswith("param["):
        return "形参" + edge[5:]
    if edge.startswith("arg["):
        return "实参" + edge[3:]
    if edge.startswith("dim["):
        return "维度" + edge[3:]
    if edge.startswith("idx["):
        return "下标" + edge[3:]
    if edge.startswith("item["):
        return "语句" + edge[4:]
    if edge.startswith("def["):
        return "定义" + edge[3:]
    return edge


def _ast_cat(node: AstNode) -> str:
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


def _ast_cn_label(node: AstNode) -> str:
    if isinstance(node, CompUnit):
        top = "程序根节点 (CompUnit)"
    elif isinstance(node, VarDecl):
        q = "常量 " if node.is_const else "变量"
        top = f"{q}声明 ({node.base_type.value})"
    elif isinstance(node, VarDef):
        q = "常量" if node.is_const else "变量"
        top = f"{q}定义: {node.name}"
    elif isinstance(node, InitVal):
        top = f"初始化列表 ({len(node.items or [])}项)" if node.is_list else "标量初值"
    elif isinstance(node, FuncDef):
        top = f"函数定义: {node.return_type.value} {node.name}()"
    elif isinstance(node, FuncParam):
        top = f"形参: {node.base_type.value} {node.name}{'[]' if node.is_array else ''}"
    elif isinstance(node, Block):
        top = "代码块 { }"
    elif isinstance(node, AssignStmt):
        top = "赋值语句 (=)"
    elif isinstance(node, ExprStmt):
        top = "空语句 (;)" if node.expr is None else "表达式语句"
    elif isinstance(node, IfStmt):
        top = "条件分支 (if-else)" if node.else_branch else "条件分支 (if)"
    elif isinstance(node, WhileStmt):
        top = "循环语句 (while)"
    elif isinstance(node, BreakStmt):
        top = "跳出循环 (break)"
    elif isinstance(node, ContinueStmt):
        top = "继续循环 (continue)"
    elif isinstance(node, ReturnStmt):
        top = "返回语句 (return)"
    elif isinstance(node, IntLiteral):
        top = f"整数: {node.text} (={node.value})"
    elif isinstance(node, FloatLiteral):
        top = f"浮点: {node.text} (={node.value:g})"
    elif isinstance(node, LVal):
        top = f"引用变量: {node.name}"
    elif isinstance(node, UnaryExpr):
        top = f"一元运算 ({node.op.value})"
    elif isinstance(node, BinaryExpr):
        top = f"二元运算 ({node.op.value})"
    elif isinstance(node, CallExpr):
        top = f"函数调用: {node.callee}()"
    else:
        top = type(node).__name__
    return f"{top}\n第{node.pos.line}行"


def _ast_textbook_style(node: AstNode) -> tuple[str, str, str, str]:
    """Return (label, shape, fillcolor, bordercolor) in classic textbook Syntax Tree style."""
    if isinstance(node, CompUnit):
        return "程序\nCompUnit", "box", "#eef2ff", "#4f46e5"
    if isinstance(node, FuncDef):
        return f"函数 {node.name}()\n返回 {node.return_type.value}", "box", "#eef2ff", "#4f46e5"
    if isinstance(node, FuncParam):
        arr = "[]" if node.is_array else ""
        return f"形参 {node.base_type.value} {node.name}{arr}", "box", "#eff6ff", "#2563eb"
    if isinstance(node, VarDecl):
        q = "const " if node.is_const else ""
        return f"声明\n{q}{node.base_type.value}", "box", "#eff6ff", "#2563eb"
    if isinstance(node, VarDef):
        return f"变量 {node.name}", "box", "#eff6ff", "#2563eb"
    if isinstance(node, InitVal):
        return (f"初值表({len(node.items or [])})" if node.is_list else "初值"), "box", "#eff6ff", "#2563eb"
    if isinstance(node, Block):
        return "语句块 { }", "box", "#f8fafc", "#475569"
    if isinstance(node, AssignStmt):
        return "=", "ellipse", "#fef3c7", "#d97706"
    if isinstance(node, ExprStmt):
        return (";" if node.expr is None else "表达式语句"), "box", "#f8fafc", "#475569"
    if isinstance(node, IfStmt):
        return ("if-else" if node.else_branch else "if"), "diamond", "#fffbeb", "#d97706"
    if isinstance(node, WhileStmt):
        return "while", "diamond", "#fffbeb", "#d97706"
    if isinstance(node, BreakStmt):
        return "break", "box", "#fffbeb", "#d97706"
    if isinstance(node, ContinueStmt):
        return "continue", "box", "#fffbeb", "#d97706"
    if isinstance(node, ReturnStmt):
        return "return", "box", "#fffbeb", "#d97706"
    if isinstance(node, BinaryExpr):
        return node.op.value, "circle", "#ecfeff", "#0891b2"
    if isinstance(node, UnaryExpr):
        op_s = node.op.value.replace("u", "")
        return f"一元 {op_s}", "ellipse", "#ecfeff", "#0891b2"
    if isinstance(node, CallExpr):
        return f"调用 {node.callee}()", "box", "#ecfeff", "#0891b2"
    if isinstance(node, IntLiteral):
        lbl = f"{node.text}" if str(node.value) == node.text else f"{node.text}\n(={node.value})"
        return lbl, "box", "#dcfce7", "#16a34a"
    if isinstance(node, FloatLiteral):
        return f"{node.text}", "box", "#ccfbf1", "#0d9488"
    if isinstance(node, LVal):
        return f"id: {node.name}", "box", "#dcfce7", "#16a34a"
    return type(node).__name__, "box", "#f8fafc", "#475569"


def _emit_ast_subgraph(root: AstNode, prefix: str = "a") -> tuple[list[str], int]:
    """Emit textbook-style AST nodes/edges and return (dot_lines, node_count)."""
    out: list[str] = []
    counter = [0]

    def walk(node: AstNode) -> int:
        nid = counter[0]
        counter[0] += 1
        _, children = _node_label_and_children(node)
        lbl, shape, fill, border = _ast_textbook_style(node)
        if shape == "circle":
            out.append(
                f'  {prefix}{nid} [label="{_esc_dot(lbl)}", shape=circle, style="filled", width=0.56, fixedsize=true, fontsize=12, fillcolor="{fill}", color="{border}", penwidth=1.8];'
            )
        elif shape == "diamond":
            out.append(
                f'  {prefix}{nid} [label="{_esc_dot(lbl)}", shape=diamond, style="filled", width=1.1, height=0.65, fontsize=10.5, fillcolor="{fill}", color="{border}", penwidth=1.7];'
            )
        elif shape == "ellipse":
            w = _box_w(lbl, font_pt=11.0, min_w=0.8)
            out.append(
                f'  {prefix}{nid} [label="{_esc_dot(lbl)}", shape=ellipse, style="filled", width={w}, fontsize=11, fillcolor="{fill}", color="{border}", penwidth=1.8];'
            )
        else:
            w = _box_w(lbl, font_pt=10.5, min_w=0.95)
            out.append(
                f'  {prefix}{nid} [label="{_esc_dot(lbl)}", shape=box, style="rounded,filled", width={w}, fillcolor="{fill}", color="{border}", penwidth=1.6];'
            )
        for edge, child in children:
            cid = walk(child)
            # Hide redundant lhs/rhs labels on clean binary operator circles so it looks purely like textbook Syntax Tree
            if isinstance(node, BinaryExpr):
                out.append(f"  {prefix}{nid} -> {prefix}{cid};")
            else:
                e_lbl = _edge_label_cn(edge)
                if e_lbl in ("语句[0]", "语句[1]", "语句[2]", "语句[3]", "定义[0]", "值"):
                    out.append(f"  {prefix}{nid} -> {prefix}{cid};")
                else:
                    out.append(f'  {prefix}{nid} -> {prefix}{cid} [label="{_esc_dot(e_lbl)}"];')
        return nid

    walk(root)
    return out, counter[0]


def _emit_parse_tree_subgraph(
    cst_root: Any,
    rule_names: list[str],
    prefix: str = "p",
    max_nodes: int = 160,
) -> tuple[list[str], int, int]:
    """Emit real ANTLR4 Parse Tree (CST) nodes/edges in textbook style.

    Internal nodes = Grammar non-terminals (ellipses).
    Leaf nodes     = Concrete source tokens / terminals (boxes).
    Returns (dot_lines, total_node_count, rendered_node_count).
    """
    from antlr4.tree.Tree import TerminalNodeImpl

    # Count full CST size first
    def count_all(n: Any) -> int:
        if isinstance(n, TerminalNodeImpl):
            return 0 if n.getText() == "<EOF>" else 1
        c = 1
        for i in range(n.getChildCount()):
            c += count_all(n.getChild(i))
        return c

    total_nodes = count_all(cst_root)
    out: list[str] = []
    counter = [0]
    truncated = [False]

    def walk(n: Any) -> int | None:
        if isinstance(n, TerminalNodeImpl):
            txt = n.getText()
            if txt == "<EOF>":
                return None
            if counter[0] >= max_nodes:
                truncated[0] = True
                return None
            nid = counter[0]
            counter[0] += 1
            is_punct = txt in {"(", ")", "{", "}", "[", "]", ";", ","}
            fill, border = ("#f1f5f9", "#64748b") if is_punct else ("#dcfce7", "#16a34a")
            lbl = f"'{txt}'"
            w = _box_w(lbl, font_pt=10.0, min_w=0.58)
            out.append(
                f'  {prefix}{nid} [label="{_esc_dot(lbl)}", shape=box, style="rounded,filled", width={w}, fontsize=10, fillcolor="{fill}", color="{border}", penwidth=1.5];'
            )
            return nid

        if counter[0] >= max_nodes:
            truncated[0] = True
            return None

        nid = counter[0]
        counter[0] += 1
        r_idx = n.getRuleIndex()
        r_name = rule_names[r_idx] if 0 <= r_idx < len(rule_names) else type(n).__name__
        w = _box_w(r_name, font_pt=10.0, min_w=0.95)
        out.append(
            f'  {prefix}{nid} [label="{_esc_dot(r_name)}", shape=ellipse, style="filled", width={w}, fontsize=10, fillcolor="#eff6ff", color="#2563eb", penwidth=1.4];'
        )
        for i in range(n.getChildCount()):
            cid = walk(n.getChild(i))
            if cid is not None:
                out.append(f"  {prefix}{nid} -> {prefix}{cid};")
        return nid

    walk(cst_root)
    if truncated[0]:
        out.append(
            f'  {prefix}_more [label="... 源码较长，分析树共 {total_nodes} 节点\\n(仅展示前 {max_nodes} 节点)", shape=note, style="filled", width=3.0, fillcolor="#fffbeb", color="#d97706"];'
        )
    return out, total_nodes, counter[0]


def build_styled_ast_dot(root: AstNode | None, errors: list[dict[str, Any]] | None = None) -> str:
    """Build a classic textbook-style Abstract Syntax Tree (语法树) in Graphviz."""
    lines = [
        "digraph AST {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.24", nodesep="0.34", ranksep="0.46"];',
        '  node [fontname="Microsoft YaHei", fontsize=10.5, margin="0.14,0.07"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.2, color="#64748b", arrowsize=0.72];',
    ]

    if root is None:
        lines.append('  src [label="SysY 源代码", shape=box, style="rounded,filled", width=1.8, fillcolor="#eff6ff", color="#2563eb", penwidth=1.6];')
        lines.append('  parser [label="ANTLR4 语法分析器\\n(自顶向下 ALL(*))", shape=box, style="rounded,filled", width=2.4, fillcolor="#fffbeb", color="#d97706", penwidth=1.6];')
        lines.append("  src -> parser;")
        for i, e in enumerate((errors or [])[:6]):
            lbl = f"语法错误 B · 第{e['line']}行\n{e['message'][:40]}"
            lines.append(f'  err{i} [label="{_esc_dot(lbl)}", shape=box, style="rounded,filled", width={_box_w(lbl, 10.5, 2.5)}, fillcolor="#ffe4e6", color="#e11d48", penwidth=2.0];')
            lines.append(f'  parser -> err{i} [label="拒绝并报错 (exit=1)", color="#e11d48", fontcolor="#e11d48"];')
        lines.append('  stop [label="停止构造语法树\\n(按规范不输出残缺树)", shape=box, style="dashed,filled", width=2.4, fillcolor="#f1f5f9", color="#94a3b8"];')
        if errors:
            lines.append('  err0 -> stop [style=dashed, color="#94a3b8"];')
        lines.append("}")
        return "\n".join(lines)

    body, _ = _emit_ast_subgraph(root, prefix="a")
    lines.extend(body)
    lines.append("}")
    return "\n".join(lines)


def build_parse_tree_dot(
    cst_root: Any,
    rule_names: list[str],
    errors: list[dict[str, Any]] | None = None,
) -> tuple[str, int]:
    """Build the real ANTLR4 Parse Tree / CST (分析树) in textbook style."""
    lines = [
        "digraph ParseTree {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.22", nodesep="0.24", ranksep="0.40"];',
        '  node [fontname="Microsoft YaHei", fontsize=10, margin="0.10,0.05"];',
        '  edge [color="#94a3b8", arrowsize=0.65];',
    ]
    if cst_root is None:
        return build_styled_ast_dot(None, errors), 0
    body, total_cnt, _ = _emit_parse_tree_subgraph(cst_root, rule_names, prefix="p", max_nodes=180)
    lines.extend(body)
    lines.append("}")
    return "\n".join(lines), total_cnt


def build_cst_vs_ast_dot(
    cst_root: Any,
    rule_names: list[str],
    ast_root: AstNode | None,
    errors: list[dict[str, Any]] | None = None,
) -> tuple[str, int, int]:
    """Build a side-by-side Graphviz comparison of Parse Tree (分析树) vs Syntax Tree (语法树/AST)."""
    if cst_root is None or ast_root is None:
        return build_styled_ast_dot(None, errors), 0, 0

    cst_lines, cst_total, _ = _emit_parse_tree_subgraph(cst_root, rule_names, prefix="p", max_nodes=110)
    ast_lines, ast_total = _emit_ast_subgraph(ast_root, prefix="a")
    pct = round((1 - ast_total / max(cst_total, 1)) * 100)

    lines = [
        "digraph CST_vs_AST {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.24", nodesep="0.26", ranksep="0.42"];',
        '  node [fontname="Microsoft YaHei", fontsize=10, margin="0.11,0.06"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9, color="#64748b", arrowsize=0.68];',
        "  subgraph cluster_cst {",
        f'    label="① 分析树 (Parse Tree · {cst_total}节点)\\n全部非终结符 + 源标点"; '
        'fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#f8fafc"; color="#2563eb"; penwidth=1.6;',
        *[f"  {l}" for l in cst_lines],
        "  }",
        "  subgraph cluster_ast {",
        f'    label="② 语法树 (AST · {ast_total}节点, 精简{pct}%)\\n运算符作内节点, 操作数作叶子"; '
        'fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#f0fdf4"; color="#059669"; penwidth=1.6;',
        *[f"  {l}" for l in ast_lines],
        "  }",
        "}",
    ]
    return "\n".join(lines), cst_total, ast_total


def build_parser_theory_dot() -> str:
    """Textbook Ch.4 Diagram: LR(0)/SLR(1) Shift-Reduce Conflict vs ANTLR4 ALL(*) Disambiguation."""
    return "\n".join([
        "digraph ParserTheory {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.24", nodesep="0.38", ranksep="0.48"];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10.5, margin="0.18,0.09"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.5, penwidth=1.5, arrowsize=0.8];',
        # Left cluster: Textbook LR(0)/SLR(1)
        '  subgraph cluster_lr {',
        '    label="课内第 4 章：自底向上 LR(0) / SLR(1) 面对悬空 else"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#fff1f2"; color="#e11d48";',
        '    lr_src [label="经典二义性语句\\nif (c1) if (c2) s1; else s2;", width=3.1, fillcolor="#ffffff", color="#64748b"];',
        '    lr_item [label="LR(0) 项目集闭包 Ik\\n① Stmt → if (Cond) Stmt •          (可归约)\\n② Stmt → if (Cond) Stmt • else Stmt  (可移进)", width=4.3, fillcolor="#fffbeb", color="#d97706", penwidth=1.6];',
        '    lr_conf [label="SLR(1) 分析表产生【移进-归约冲突】！\\n因 else ∈ FOLLOW(Stmt)，ACTION[Ik, else] 同时填有：\\n移进 Shift(else)  与  归约 Reduce(Stmt → if Cond Stmt)", width=4.7, fillcolor="#ffe4e6", color="#e11d48", penwidth=2.0];',
        '    lr_src -> lr_item [label="构造项目集族"];',
        '    lr_item -> lr_conf [label="查 FOLLOW(Stmt)", color="#e11d48", fontcolor="#e11d48"];',
        "  }",
        # Right cluster: Our project ANTLR4 ALL(*)
        '  subgraph cluster_allstar {',
        '    label="本项目选型：ANTLR4 自顶向下 ALL(*) 消歧与 AST 裁剪"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ecfdf5"; color="#059669";',
        '    a1 [label="① 悬空 else 消歧\\n规则 (\'else\' stmt)? 默认贪婪匹配\\n精确绑定到最近的内层 if", width=3.6, fillcolor="#d1fae5", color="#059669", penwidth=1.6];',
        '    a2 [label="② 多步前瞻 & 直接左递归\\n自动向前看第 3 个 Token 区分声明/函数\\n原生支持 AddExp → AddExp + MulExp 左结合", width=4.0, fillcolor="#eff6ff", color="#2563eb", penwidth=1.6];',
        '    a3 [label="③ 具体语法树 CST → 抽象语法树 AST\\nAstBuilder 裁剪括号/分号等冗余节点\\n仅保留 20 类语义节点与精确行号", width=3.8, fillcolor="#eef2ff", color="#4f46e5", penwidth=1.6];',
        '    a1 -> a2 [style=invis];',
        '    a2 -> a3 [label="遍历构建", color="#059669"];',
        "  }",
        "}",
    ])


# ============================================================
# Member 3: SDT Annotated Tree, Plain-Chinese CFG & Scope Stack
# ============================================================

def build_sdt_annotated_dot(root: AstNode | None, errors: list[dict[str, Any]] | None = None) -> str:
    """Textbook Ch.5 Diagram: Live Syntax-Directed Translation (SDT) Annotated AST!

    Shows synthesized attributes (`type`, `const_val`) and highlights implicit type
    conversions (`int -> float` / `float -> int`) directly on the live AST!
    """
    lines = [
        "digraph SDT_Annotated_AST {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.24", nodesep="0.34", ranksep="0.50"];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10, margin="0.16,0.08"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.2, color="#64748b", arrowsize=0.75];',
    ]

    if root is None:
        lines.append('  err [label="前端未通过，无法执行语法制导翻译 (SDT)", width=3.6, fillcolor="#ffe4e6", color="#e11d48"];')
        lines.append("}")
        return "\n".join(lines)

    counter = [0]

    def _conv_note(parent: AstNode, edge: str, child: AstNode) -> str | None:
        """Detect implicit int <-> float conversions governed by SDT semantic rules."""
        if not isinstance(child, Expr) or child.inferred_type is None:
            return None
        cty = child.inferred_type
        if isinstance(parent, BinaryExpr) and parent.inferred_type is not None:
            if parent.inferred_type.is_float and cty.is_int:
                return "隐式转换 int→float (sitofp)"
        if isinstance(parent, AssignStmt) and edge == "value":
            tty = parent.target.inferred_type
            if tty is not None:
                if tty.is_float and cty.is_int:
                    return "隐式转换 int→float"
                if tty.is_int and cty.is_float:
                    return "截断转换 float→int"
        if isinstance(parent, ReturnStmt) and edge == "value":
            # Parent func return type checked by caller context via arg
            pass
        return None

    def walk(node: AstNode, cur_ret_type: BaseType | None = None) -> int:
        nid = counter[0]
        counter[0] += 1
        next_ret = node.return_type if isinstance(node, FuncDef) else cur_ret_type
        _, children = _node_label_and_children(node)

        # Build plain-Chinese SDT attribute box
        base_lbl = _ast_cn_label(node).split("\n")[0]
        attr_lines = [base_lbl]
        is_const_folded = False
        has_attr = False

        if isinstance(node, Expr):
            if node.inferred_type is not None:
                attr_lines.append(f"综合属性 type = {node.inferred_type.format()}")
                has_attr = True
            if node.const_val is not None:
                v_str = f"{node.const_val:g}" if isinstance(node.const_val, float) else str(node.const_val)
                attr_lines.append(f"编译期常量折叠 = {v_str}")
                is_const_folded = True
        elif isinstance(node, VarDef) and node.symbol is not None:
            attr_lines.append(f"入符号表: {node.symbol.sym_type.format()} ({node.symbol.ir_name or 'local'})")
            has_attr = True
        elif isinstance(node, FuncDef):
            attr_lines.append(f"继承属性: 返回类型 {node.return_type.value}")
            has_attr = True
        elif isinstance(node, IfStmt):
            attr_lines.append("继承属性: 短路真/假基本块出口")
            has_attr = True
        elif isinstance(node, WhileStmt):
            attr_lines.append("继承属性: 循环入口/出口栈")
            has_attr = True

        full_lbl = "\n".join(attr_lines)
        w = _box_w(full_lbl, font_pt=10.0, min_w=1.7)

        if is_const_folded:
            fill, border = "#dcfce7", "#059669"
        elif has_attr:
            fill, border = "#ecfeff", "#0891b2"
        else:
            fill, border = _AST_PALETTE.get(_ast_cat(node), ("#f8fafc", "#475569"))

        lines.append(f'  s{nid} [label="{_esc_dot(full_lbl)}", width={w}, fillcolor="{fill}", color="{border}", penwidth=1.6];')

        for edge, child in children:
            cid = walk(child, next_ret)
            conv = _conv_note(node, edge, child)
            if conv is None and isinstance(node, ReturnStmt) and isinstance(child, Expr) and child.inferred_type is not None and next_ret is not None:
                if next_ret == BaseType.INT and child.inferred_type.is_float:
                    conv = "返回截断 float→int (fptosi)"
                elif next_ret == BaseType.FLOAT and child.inferred_type.is_int:
                    conv = "返回转换 int→float (sitofp)"

            e_lbl = _edge_label_cn(edge)
            if conv:
                lines.append(
                    f'  s{nid} -> s{cid} [label="{_esc_dot(e_lbl)}\\n{_esc_dot(conv)}", color="#d97706", fontcolor="#b45309", penwidth=2.0];'
                )
            else:
                lines.append(f'  s{nid} -> s{cid} [label="{_esc_dot(e_lbl)}"];')
        return nid

    walk(root)

    if errors:
        lines.append("  subgraph cluster_sdt_err {")
        lines.append('    label="语义检查拦截（未通过类型/约束验证）"; fontname="Microsoft YaHei"; fontsize=10.5; style="rounded,filled"; fillcolor="#fff1f2"; color="#e11d48";')
        for i, e in enumerate(errors[:5]):
            elbl = f"错误类型 {e['error_type']} (第{e['line']}行)\n{e['message'][:40]}"
            lines.append(f'    se{i} [label="{_esc_dot(elbl)}", width={_box_w(elbl, 10.0, 2.6)}, fillcolor="#ffe4e6", color="#e11d48", penwidth=1.8];')
        lines.append("  }")

    lines.append("}")
    return "\n".join(lines)


_BB_CN = {
    "entry":         ("#eff6ff", "#2563eb", "入口基本块"),
    "branch":        ("#fffbeb", "#d97706", "条件分支块"),
    "short_circuit": ("#f5f3ff", "#7c3aed", "短路求值块"),
    "loop":          ("#ecfeff", "#0891b2", "循环基本块"),
    "normal":        ("#f8fafc", "#64748b", "基本块"),
}


def build_styled_cfg_dot(cfg_data: dict[str, Any], errors: list[dict[str, Any]] | None = None) -> str:
    """Build a plain-Chinese annotated LLVM IR CFG (or semantic error blocking diagram)."""
    lines = [
        "digraph LLVM_CFG {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.24", nodesep="0.38", ranksep="0.50", compound=true];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=9.5, margin="0.16,0.08"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.5, arrowsize=0.78];',
    ]

    funcs = cfg_data.get("functions", []) if cfg_data else []
    if not funcs:
        lines.append('  ast [label="输入：抽象语法树 AST", width=2.4, fillcolor="#eef2ff", color="#4f46e5", penwidth=1.6];')
        lines.append('  sema [label="语义分析器 (13类静态约束检查)", width=3.1, fillcolor="#fffbeb", color="#d97706", penwidth=1.6];')
        lines.append("  ast -> sema;")
        for i, e in enumerate((errors or [])[:6]):
            elbl = f"语义错误类型 {e['error_type']} · 第{e['line']}行\n{e['message'][:42]}"
            lines.append(f'  se{i} [label="{_esc_dot(elbl)}", width={_box_w(elbl, 10.0, 3.0)}, fillcolor="#ffe4e6", color="#e11d48", penwidth=2.0];')
            lines.append(f'  sema -> se{i} [color="#e11d48", label="拦截报错 (exit=1)", fontcolor="#e11d48"];')
        lines.append('  no_ir [label="按规范阻断中间代码生成\\n(禁止输出非法 LLVM IR)", width=3.0, fillcolor="#f1f5f9", color="#94a3b8", style="dashed,filled"];')
        if errors:
            lines.append('  se0 -> no_ir [style=dashed, color="#94a3b8"];')
        lines.append("}")
        return "\n".join(lines)

    for fn in funcs:
        fname = fn["name"]
        safe_fn = fname.replace(".", "_")
        lines.append(f"  subgraph cluster_{safe_fn} {{")
        lines.append(
            f'    label="函数 @{_esc_dot(fname)}() 控制流图（返回 {_esc_dot(fn["ret_type"])}）"; '
            'fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ffffff"; color="#cbd5e1"; penwidth=1.4;'
        )
        for bb in fn["blocks"]:
            nid = f"{safe_fn}_{bb['id']}".replace(".", "_")
            fill, border, cn_tag = _BB_CN.get(bb["kind"], _BB_CN["normal"])
            inst_lines = [inst[:44] + ("..." if len(inst) > 44 else "") for inst in bb["instructions"][:7]]
            if len(bb["instructions"]) > 7:
                inst_lines.append(f"... 其余 {len(bb['instructions']) - 7} 条指令")
            raw_lbl = f"【{cn_tag}】 {bb['id']}:\n" + "\n".join(inst_lines)
            w = _box_w(raw_lbl, font_pt=9.5, min_w=2.4)
            lines.append(
                f'    {nid} [label="{_esc_dot(raw_lbl)}", width={w}, fillcolor="{fill}", color="{border}", penwidth=1.6];'
            )
        for e in fn["edges"]:
            u = f"{safe_fn}_{e['from']}".replace(".", "_")
            v = f"{safe_fn}_{e['to']}".replace(".", "_")
            if e["kind"] == "true":
                attrs = 'label="真 (T)", color="#059669", fontcolor="#059669", penwidth=1.8'
            elif e["kind"] == "false":
                attrs = 'label="假 (F)", color="#e11d48", fontcolor="#e11d48", penwidth=1.8'
            else:
                attrs = 'label="跳转", color="#64748b", fontcolor="#64748b", penwidth=1.4'
            lines.append(f"    {u} -> {v} [{attrs}];")
        lines.append("  }")

    lines.append("}")
    return "\n".join(lines)


def build_scope_tree_dot(scope_tree: dict[str, Any] | None) -> str:
    """Build a plain-Chinese nested cluster Graphviz diagram of the Symbol Table Stack."""
    lines = [
        "digraph ScopeTree {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.24", nodesep="0.3", ranksep="0.38"];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10, margin="0.16,0.08"];',
    ]
    if not scope_tree:
        lines.append('  none [label="暂无符号表数据", width=2.0, fillcolor="#f8fafc", color="#94a3b8"];')
        lines.append("}")
        return "\n".join(lines)

    kind_cn = {"var": "变量", "const": "常量", "param": "形参", "func": "函数"}
    cluster_colors = [("#f8fafc", "#2563eb"), ("#eef2ff", "#4f46e5"), ("#fffbeb", "#d97706"), ("#ecfdf5", "#059669")]
    cid_counter = [0]
    nid_counter = [0]

    def walk(node: dict[str, Any]) -> None:
        cid = cid_counter[0]
        cid_counter[0] += 1
        depth = min(node.get("depth", 0), 3)
        bg, border = cluster_colors[depth]
        raw_name = str(node.get("name", f"作用域 {depth}"))
        cn_name = (
            raw_name.replace("Global Scope", "全局作用域 (栈底)")
            .replace("Function ", "函数作用域 ")
            .replace("Block #", "嵌套块作用域 #")
        )
        lines.append(f"  subgraph cluster_s{cid} {{")
        lines.append(
            f'    label="{_esc_dot(cn_name)}"; fontname="Microsoft YaHei"; fontsize=10.5; '
            f'style="rounded,filled"; fillcolor="{bg}"; color="{border}"; penwidth=1.6;'
        )
        syms = node.get("symbols", [])
        if not syms and not node.get("children"):
            nid = nid_counter[0]
            nid_counter[0] += 1
            lines.append(f'    sym{nid} [label="(本层无新声明变量)", width=2.0, fillcolor="#ffffff", color="#cbd5e1"];')
        for s in syms:
            nid = nid_counter[0]
            nid_counter[0] += 1
            k = kind_cn.get(s["kind"], s["kind"])
            parts = [f"{k} {s['name']} : {s['type']}"]
            meta = []
            if s.get("ir_name"):
                meta.append(f"IR名 {s['ir_name']}")
            if s.get("const_value") is not None:
                meta.append(f"常量值={s['const_value']}")
            if meta:
                parts.append(" · ".join(meta))
            if s.get("shadows"):
                parts.append("⚠ 遮蔽外层同名变量 (由内向外查找)")
            lbl = "\n".join(parts)
            fill = "#fef3c7" if s.get("shadows") else "#ffffff"
            scol = "#d97706" if s.get("shadows") else border
            lines.append(f'    sym{nid} [label="{_esc_dot(lbl)}", width={_box_w(lbl, 10.0, 2.2)}, fillcolor="{fill}", color="{scol}", penwidth=1.5];')
        for ch in node.get("children", []):
            walk(ch)
        lines.append("  }")

    walk(scope_tree)
    lines.append("}")
    return "\n".join(lines)


# ============================================================
# Member 4: Plain-Chinese Team Pipeline, Error Handling & 4.5 Opt
# ============================================================

def build_team_pipeline_dot() -> str:
    """Plain-Chinese 4-Member Division + Textbook Error Handling Architecture Diagram."""
    return "\n".join([
        "digraph TeamPipeline {",
        '  graph [rankdir=LR, bgcolor="transparent", pad="0.2", nodesep="0.30", ranksep="0.45"];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10.5, margin="0.18,0.10"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.5, color="#475569", penwidth=1.6, arrowsize=0.8];',
        '  m1 [label="成员 1 · 词法分析 (4.2)\\n正则 → DFA · 最长匹配\\n错误A：跳过继续恢复\\n✅ 单元 18/18", width=2.7, fillcolor="#ede9fe", color="#7c3aed", penwidth=1.8];',
        '  m2 [label="成员 2 · 语法与AST (4.3)\\nALL(*) 消歧 · 裁剪建树\\n错误B：报错拒绝建树\\n✅ 单元 17/17", width=2.7, fillcolor="#eff6ff", color="#2563eb", penwidth=1.8];',
        '  m3 [label="成员 3 · 语义与IR (4.4)\\nSDT属性 · 符号表栈 · CFG\\n错误1-13：阻断IR输出\\n✅ 单元 22/22", width=2.8, fillcolor="#ecfeff", color="#0891b2", penwidth=1.8];',
        '  m4 [label="成员 4 · 集成与4.5分析\\n全链路CLI · 栈帧与优化\\n✅ 37/37 端到端对拍\\n✅ 4/4 learn45", width=2.7, fillcolor="#ecfdf5", color="#059669", penwidth=1.8];',
        '  llvm [label="LLVM 21.1.8 校验链\\n静态校验 llvm-as / opt\\n动态运行 clang+运行库\\n🎯 逐字节一致", width=2.6, fillcolor="#fffbeb", color="#d97706", penwidth=1.6, style="dashed,filled"];',
        '  m1 -> m2 [label="单词流\\nToken"];',
        '  m2 -> m3 [label="抽象语法树\\nAST"];',
        '  m3 -> m4 [label="中间代码\\nLLVM IR"];',
        '  m4 -> llvm [label="验证", style=dashed, color="#d97706"];',
        "}",
    ])


def build_rv64_stack_and_opt_dot(x: int) -> str:
    """Plain-Chinese RV64 Activation Record (16B Stack Frame) & Local Optimization Comparison."""
    x32 = ((int(x) + 0x80000000) & 0xFFFFFFFF) - 0x80000000
    ret_v = ((x32 + 12 + 0x80000000) & 0xFFFFFFFF) - 0x80000000
    return "\n".join([
        "digraph RV64_45 {",
        '  graph [rankdir=LR, bgcolor="transparent", pad="0.2", nodesep="0.34", ranksep="0.46"];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10.5, margin="0.18,0.10"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.5, penwidth=1.6];',
        '  subgraph cluster_before {',
        '    label="优化前：f-before-rv64.s（14条指令 · 16字节活动记录 · 6次栈访存）"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#f8fafc"; color="#64748b";',
        f'    in_reg [label="调用入口 (LP64D 约定)\\n参数寄存器 a0 = {x32}\\n返回地址 ra 留在寄存器\\n(叶函数不调用别人, 不压栈)", width=3.1, fillcolor="#eff6ff", color="#2563eb"];',
        f'    stack [label="运行时活动记录 (16字节对齐栈帧)\\n────────────────────\\n高地址 sp_old\\n12(sp)..15(sp) : 4B 对齐填充\\n 8(sp)..11(sp) : 局部 z = 3*4 = 12\\n 4(sp).. 7(sp) : 局部 y = x+0 = {x32}\\n 0(sp).. 3(sp) : 形参 x = {x32}\\n低地址 sp = sp_old - 16", width=3.7, fillcolor="#fffbeb", color="#d97706", penwidth=1.7];',
        f'    out_b [label="函数出口 (Epilogue)\\n算得返回值 a0 = {x32}+12 = {ret_v}\\n释放栈帧 addi sp,sp,16 ; ret", width=3.1, fillcolor="#f1f5f9", color="#475569"];',
        '    in_reg -> stack [label="开栈帧\\n压入局部量", color="#64748b"];',
        '    stack -> out_b [label="读回求和", color="#64748b"];',
        "  }",
        '  subgraph cluster_after {',
        '    label="优化后：f-after-rv64.s（仅 2 条指令 · 0字节栈帧）"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ecfdf5"; color="#059669";',
        f'    opt [label="教材第 8 章局部优化成果\\n① 代数化简：x + 0 → x\\n② 常量折叠：3 * 4 → 12\\n③ 死代码删除：消去 y, z 与栈帧\\n────────────────────\\naddiw a0, a0, 12  (a0={ret_v})\\nret  (指令 -85.7%, 零访存!)", width=3.6, fillcolor="#d1fae5", color="#059669", penwidth=2.0];',
        "  }",
        '  out_b -> opt [label="代码优化\\n-12条指令", color="#059669", fontcolor="#059669", style=bold];',
        "}",
    ])


def build_counterexample_dot(mode: str = "peephole") -> str:
    """Plain-Chinese Chapter 7 Optimization Premise & Counterexample Graphviz Diagram."""
    if mode == "float":
        return "\n".join([
            "digraph FloatCounterexample {",
            '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.34", ranksep="0.52"];',
            '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10.5, margin="0.18,0.10"];',
            '  edge [fontname="Microsoft YaHei", fontsize=9.5, penwidth=1.6];',
            '  i_in [label="情形 1：32位整数 int\\n计算 x + 0", width=2.5, fillcolor="#ecfdf5", color="#059669"];',
            '  i_out [label="✅ 安全化简为 x\\n补码加法无溢出，语义完全等价", width=3.3, fillcolor="#d1fae5", color="#059669", penwidth=1.8];',
            '  i_in -> i_out [label="满足前提", color="#059669", fontcolor="#059669"];',
            '  f_in [label="情形 2：单精度浮点 float\\n输入 x = -0.0 (符号位为1)", width=2.9, fillcolor="#fff1f2", color="#e11d48"];',
            '  f_out [label="❌ 反例：语义被破坏！\\nIEEE-754 规定 (-0.0) + (+0.0) = +0.0\\n符号位从 1 翻转为 0，不能直接删去 +0！", width=4.0, fillcolor="#ffe4e6", color="#e11d48", penwidth=2.0];',
            '  f_in -> f_out [label="不满足前提", color="#e11d48", fontcolor="#e11d48"];',
            "}",
        ])

    return "\n".join([
        "digraph PeepholeCounterexample {",
        '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.34", ranksep="0.52"];',
        '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=10.5, margin="0.18,0.10"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.5, penwidth=1.6];',
        '  init [label="进入代码段初始状态\\n参数 a0 = 5\\n寄存器 t0 残留旧值 = 999", width=3.0, fillcolor="#eff6ff", color="#2563eb"];',
        '  keep [label="✅ 正确保留 addi t0, a0, 0\\n因 rd(t0) ≠ rs(a0)，它实为拷贝 mv t0, a0\\nt0 变为 5 → a0 置 100 → 相加返回 105", width=4.1, fillcolor="#d1fae5", color="#059669", penwidth=1.8];',
        '  del [label="❌ 盲目窥孔删去 addi t0, a0, 0\\n丢失拷贝！t0 仍是旧值 999\\na0 置 100 → 100 + 999 错误返回 1099！", width=4.1, fillcolor="#ffe4e6", color="#e11d48", penwidth=2.0];',
        '  init -> keep [label="正确：rd ≠ rs 不可删", color="#059669", fontcolor="#059669"];',
        '  init -> del  [label="错误：盲目删 +0", color="#e11d48", fontcolor="#e11d48"];',
        "}",
    ])
