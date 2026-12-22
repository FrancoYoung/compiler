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


def build_nfa_to_dfa_dot(rule: str = "number") -> str:
    """Textbook Ch.3 Diagram: Thompson NFA (with ε-edges) -> Subset-Construction DFA."""
    if rule == "ident":
        return "\n".join([
            "digraph Ident_NFA_DFA {",
            '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.32", ranksep="0.46"];',
            '  node [fontname="Microsoft YaHei", fontsize=10, style="filled"];',
            '  edge [fontname="Microsoft YaHei", fontsize=9.5, color="#475569", penwidth=1.4, arrowsize=0.8];',
            '  subgraph cluster_nfa {',
            '    label="① Thompson 构造 NFA（含 ε 转移）: [a-zA-Z_][a-zA-Z0-9_]*"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#f5f3ff"; color="#7c3aed";',
            '    n0 [shape=circle, label="0\\n初态", width=0.65, fillcolor="#ffffff", color="#7c3aed"];',
            '    n1 [shape=circle, label="1", width=0.52, fillcolor="#ffffff", color="#7c3aed"];',
            '    n2 [shape=circle, label="2", width=0.52, fillcolor="#ffffff", color="#7c3aed"];',
            '    n3 [shape=circle, label="3", width=0.52, fillcolor="#ffffff", color="#7c3aed"];',
            '    n4 [shape=circle, label="4", width=0.52, fillcolor="#ffffff", color="#7c3aed"];',
            '    n5 [shape=box, peripheries=2, style="rounded,filled", label="5 接受态\\n(IDENT)", width=1.25, fillcolor="#ede9fe", color="#7c3aed"];',
            '    n0 -> n1 [label="字母 / _"];',
            '    n1 -> n2 [label="ε", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
            '    n2 -> n3 [label="字母 / 数字 / _"];',
            '    n3 -> n2 [label="ε (循环*)", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
            '    n1 -> n5 [label="ε (跳过*)", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
            '    n3 -> n4 [label="ε", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
            '    n4 -> n5 [label="ε", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
            "  }",
            '  subgraph cluster_dfa {',
            '    label="② 子集构造 DFA（消除 ε，唯一确定转移）+ 关键字查表"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ecfdf5"; color="#059669";',
            '    d0 [shape=circle, label="D0\\n{0}", width=0.72, fillcolor="#ffffff", color="#059669"];',
            '    d1 [shape=box, peripheries=2, style="rounded,filled", label="D1 = {1,2,5}\\n接受态 IDENT", width=1.75, fillcolor="#dcfce7", color="#059669", penwidth=1.8];',
            '    d2 [shape=box, style="rounded,filled", label="关键字查表\\nint/float/if/while/return", width=2.45, fillcolor="#ede9fe", color="#7c3aed"];',
            '    d0 -> d1 [label="字母 / _"];',
            '    d1 -> d1 [label="字母 / 数字 / _"];',
            '    d1 -> d2 [label="最长匹配结束\\n查关键字表", style=dashed, color="#7c3aed"];',
            "  }",
            "}",
        ])

    if rule == "operator":
        return "\n".join([
            "digraph Op_NFA_DFA {",
            '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.32", ranksep="0.46"];',
            '  node [fontname="Microsoft YaHei", fontsize=10, style="filled"];',
            '  edge [fontname="Microsoft YaHei", fontsize=9.5, color="#475569", penwidth=1.4, arrowsize=0.8];',
            '  subgraph cluster_nfa {',
            '    label="① 合并各运算符的 NFA（初态通过 ε 并行分叉）"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#f5f3ff"; color="#7c3aed";',
            '    ns [shape=circle, label="0\\n总初态", width=0.72, fillcolor="#ffffff", color="#7c3aed"];',
            '    na1 [shape=circle, label="1", width=0.48, fillcolor="#ffffff", color="#7c3aed"];',
            '    na2 [shape=box, peripheries=2, style="rounded,filled", label="2 接受 <", width=1.15, fillcolor="#fef3c7", color="#d97706"];',
            '    nb1 [shape=circle, label="3", width=0.48, fillcolor="#ffffff", color="#7c3aed"];',
            '    nb2 [shape=circle, label="4", width=0.48, fillcolor="#ffffff", color="#7c3aed"];',
            '    nb3 [shape=box, peripheries=2, style="rounded,filled", label="5 接受 <=", width=1.25, fillcolor="#fde68a", color="#b45309"];',
            '    nc1 [shape=circle, label="6", width=0.48, fillcolor="#ffffff", color="#7c3aed"];',
            '    nc2 [shape=circle, label="7", width=0.48, fillcolor="#ffffff", color="#7c3aed"];',
            '    nc3 [shape=box, peripheries=2, style="rounded,filled", label="8 接受 ==", width=1.25, fillcolor="#fde68a", color="#b45309"];',
            '    ns -> na1 [label="ε", style=dashed, color="#7c3aed"];',
            '    na1 -> na2 [label="<"];',
            '    ns -> nb1 [label="ε", style=dashed, color="#7c3aed"];',
            '    nb1 -> nb2 [label="<"];',
            '    nb2 -> nb3 [label="="];',
            '    ns -> nc1 [label="ε", style=dashed, color="#7c3aed"];',
            '    nc1 -> nc2 [label="="];',
            '    nc2 -> nc3 [label="="];',
            "  }",
            '  subgraph cluster_dfa {',
            '    label="② 子集构造 DFA（消除公共前缀冲突 + 最长匹配原则）"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ecfdf5"; color="#059669";',
            '    d0 [shape=circle, label="D0\\n{0,1,3,6}", width=0.92, fillcolor="#ffffff", color="#059669"];',
            '    d_lt [shape=box, peripheries=2, style="rounded,filled", label="D1={2,4}\\n接受 < (继续前看)", width=1.95, fillcolor="#fef3c7", color="#d97706"];',
            '    d_le [shape=box, peripheries=2, style="rounded,filled", label="D2={5}\\n接受 <= (最长优先!)", width=2.05, fillcolor="#fde68a", color="#b45309", penwidth=2.0];',
            '    d_as [shape=box, peripheries=2, style="rounded,filled", label="D3={7}\\n接受 = (继续前看)", width=1.95, fillcolor="#fef3c7", color="#d97706"];',
            '    d_eq [shape=box, peripheries=2, style="rounded,filled", label="D4={8}\\n接受 == (最长优先!)", width=2.05, fillcolor="#fde68a", color="#b45309", penwidth=2.0];',
            '    d0 -> d_lt [label="<"];',
            '    d_lt -> d_le [label="="];',
            '    d0 -> d_as [label="="];',
            '    d_as -> d_eq [label="="];',
            "  }",
            "}",
        ])

    # Default: "number" — Thompson NFA (ε-branches) -> Subset-Construction DFA for SysY numbers
    return "\n".join([
        "digraph Number_NFA_DFA {",
        '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.30", ranksep="0.46"];',
        '  node [fontname="Microsoft YaHei", fontsize=10, style="filled"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9.2, color="#475569", penwidth=1.4, arrowsize=0.8];',
        # Top: NFA with ε transitions
        '  subgraph cluster_nfa {',
        '    label="① NFA（非确定有限自动机 · 含 ε 分叉并行尝试十/八/十六进制与浮点）"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#f5f3ff"; color="#7c3aed";',
        '    n0 [shape=circle, label="N0\\n初态", width=0.68, fillcolor="#ffffff", color="#7c3aed"];',
        '    nd [shape=box, style="rounded,filled", label="十进制分支\\n[1-9][0-9]*", width=1.65, fillcolor="#ffffff", color="#7c3aed"];',
        '    no [shape=box, style="rounded,filled", label="八进制分支\\n0[0-7]*", width=1.55, fillcolor="#ffffff", color="#7c3aed"];',
        '    nh [shape=box, style="rounded,filled", label="十六进制分支\\n0[xX][0-9a-f]+", width=1.85, fillcolor="#ffffff", color="#7c3aed"];',
        '    nf [shape=box, style="rounded,filled", label="浮点分支\\n小数点 . / e± / p±", width=1.85, fillcolor="#ffffff", color="#7c3aed"];',
        '    nacc [shape=box, peripheries=2, style="rounded,filled", label="接受态\\nINT / FLOAT", width=1.55, fillcolor="#ede9fe", color="#7c3aed"];',
        '    n0 -> nd [label="ε", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
        '    n0 -> no [label="ε", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
        '    n0 -> nh [label="ε", style=dashed, color="#7c3aed", fontcolor="#7c3aed"];',
        '    nd -> nf [label="ε / . / e", style=dashed, color="#7c3aed"];',
        '    nh -> nf [label="ε / . / p", style=dashed, color="#7c3aed"];',
        '    nd -> nacc [label="ε", style=dashed, color="#7c3aed"];',
        '    no -> nacc [label="ε", style=dashed, color="#7c3aed"];',
        '    nh -> nacc [label="ε", style=dashed, color="#7c3aed"];',
        '    nf -> nacc [label="ε", style=dashed, color="#7c3aed"];',
        "  }",
        # Bottom: Deterministic DFA after Subset Construction
        '  subgraph cluster_dfa {',
        '    label="② 子集构造 DFA（消除 ε，每步唯一确定状态转移 · ANTLR4 运行时自适应缓存）"; fontname="Microsoft YaHei"; fontsize=11; style="rounded,filled"; fillcolor="#ffffff"; color="#059669";',
        '    s0 [shape=circle, label="D0\\n初态", width=0.68, fillcolor="#f1f5f9", color="#475569"];',
        '    s_zero [shape=box, peripheries=2, style="rounded,filled", label="D1 接受态\\n整数 0", width=1.35, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_oct [shape=box, peripheries=2, style="rounded,filled", label="D2 接受态\\n八进制整数", width=1.5, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_bad [shape=box, style="rounded,filled", label="错误陷阱态\\nError A (如 08)", width=1.8, fillcolor="#ffe4e6", color="#e11d48", penwidth=1.8];',
        '    s_0x [shape=circle, label="D3\\n0x_", width=0.72, fillcolor="#fef3c7", color="#d97706"];',
        '    s_hex [shape=box, peripheries=2, style="rounded,filled", label="D4 接受态\\n十六进制整数", width=1.6, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_hflt [shape=box, peripheries=2, style="rounded,filled", label="D5 接受态\\n十六进制浮点", width=1.6, fillcolor="#ccfbf1", color="#0d9488"];',
        '    s_dec [shape=box, peripheries=2, style="rounded,filled", label="D6 接受态\\n十进制整数", width=1.5, fillcolor="#dcfce7", color="#16a34a"];',
        '    s_dflt [shape=box, peripheries=2, style="rounded,filled", label="D7 接受态\\n十进制浮点", width=1.5, fillcolor="#ccfbf1", color="#0d9488"];',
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
        "}",
    ])


def build_lexer_dfa_theory_dot() -> str:
    """Default NFA->DFA diagram (number constants)."""
    return build_nfa_to_dfa_dot("number")


def build_live_dfa_trace_dot(lexeme: str, kind: str = "", value: Any = None, base: int | None = None, error_msg: str = "") -> str:
    """Build a character-by-character live DFA execution trace diagram for a single SysY token."""
    lines = [
        "digraph LiveDFATrace {",
        '  graph [rankdir=LR, bgcolor="transparent", pad="0.22", nodesep="0.30", ranksep="0.44"];',
        '  node [fontname="Microsoft YaHei", fontsize=10, style="filled"];',
        '  edge [fontname="Consolas", fontsize=10, color="#059669", fontcolor="#047857", penwidth=1.8, arrowsize=0.8];',
    ]
    if not lexeme:
        lines.append('  empty [shape=box, style="rounded,filled", label="点击左侧源码中的任意单词\\n查看其 DFA 逐字符识别路径", width=3.2, fillcolor="#f8fafc", color="#94a3b8"];')
        lines.append("}")
        return "\n".join(lines)

    # Simulate exact textbook DFA state names per character
    states: list[tuple[str, str, bool]] = [("D0\n初态", "circle", False)]
    chars = list(lexeme)
    is_err = bool(error_msg)

    def next_state_name(prefix: str, ch: str, idx: int) -> str:
        low = prefix.lower()
        if is_err and idx == len(chars) - 1:
            return "ERR\n错误陷阱态"
        if low.startswith(("0x", "0X")):
            if "p" in low or "." in low:
                return f"D5\n十六进制浮点"
            if len(low) == 2:
                return "D3\n0x前缀"
            return "D4\n十六进制整数"
        if prefix == "0":
            return "D1\n整数0"
        if prefix.startswith("0") and prefix[1:].isdigit():
            if any(c in "89" for c in prefix):
                return "ERR\n非法八进制"
            return "D2\n八进制整数"
        if prefix[0].isdigit() or prefix[0] == ".":
            if "." in prefix or "e" in low:
                return "D7\n十进制浮点"
            return "D6\n十进制整数"
        if prefix[0].isalpha() or prefix[0] == "_":
            return f"D_ID\n标识符态"
        return f"D_OP{idx + 1}\n运算符/标点"

    # Build state chain (cap at 10 characters so diagram stays super crisp)
    shown_chars = chars[:10]
    for i, ch in enumerate(shown_chars):
        pref = "".join(shown_chars[: i + 1])
        st_lbl = next_state_name(pref, ch, i)
        is_last = (i == len(shown_chars) - 1)
        states.append((st_lbl, "box" if is_last else "circle", is_last))

    for i, (slbl, shape, is_last) in enumerate(states):
        if i == 0:
            lines.append(f'  q{i} [shape=circle, label="{_esc_dot(slbl)}", width=0.72, fillcolor="#eff6ff", color="#2563eb", penwidth=1.8];')
        elif is_last:
            if is_err:
                fin = f"拒绝 · Error A\n{error_msg[:26]}"
                lines.append(f'  q{i} [shape=box, style="rounded,filled", label="{_esc_dot(fin)}", width={_box_w(fin, 10, 2.1)}, fillcolor="#ffe4e6", color="#e11d48", penwidth=2.0];')
            else:
                val_s = f"\n值={value:g}" if isinstance(value, float) else (f"\n值={value}" if value is not None else "")
                b_s = f" ({ {8:'8进制',10:'10进制',16:'16进制'}.get(base, '') })" if base else ""
                fin = f"接受态: {kind or 'TOKEN'}\n词素「{lexeme}」{val_s}{b_s}"
                lines.append(f'  q{i} [shape=box, peripheries=2, style="rounded,filled", label="{_esc_dot(fin)}", width={_box_w(fin, 10, 2.0)}, fillcolor="#dcfce7", color="#059669", penwidth=2.0];')
        else:
            lines.append(f'  q{i} [shape=box, style="rounded,filled", label="{_esc_dot(slbl)}", width={_box_w(slbl, 9.8, 1.25)}, fillcolor="#ecfdf5", color="#10b981", penwidth=1.5];')

    for i, ch in enumerate(shown_chars):
        edge_col = "#e11d48" if (is_err and i == len(shown_chars) - 1) else "#059669"
        lines.append(f'  q{i} -> q{i + 1} [label="\'{_esc_dot(ch)}\'", color="{edge_col}", fontcolor="{edge_col}"];')

    lines.append("}")
    return "\n".join(lines)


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

def build_sdt_plan(root: AstNode | None, errors: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Textbook Ch.5 3-step SDT Pipeline:
      Step 1: Classify S-attributed vs L-attributed grammar based on actual AST constructs.
      Step 2: Build Graphviz Syntax Tree with embedded semantic action nodes `{#k ...}`.
      Step 3: Produce exact left-to-right DFS traversal trace with step-by-step IR emission.
    """
    if root is None:
        dot = (
            "digraph SDT_Err {\n"
            '  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=11];\n'
            '  e [label="前端未通过，无法进行 S/L 判定与语法制导翻译", width=4.0, fillcolor="#ffe4e6", color="#e11d48"];\n'
            "}\n"
        )
        return {
            "grammar_class": "未判定",
            "reason": "词法或语法阶段存在错误，未能构建语法树。",
            "s_attrs": [],
            "l_attrs": [],
            "dfs_trace": [],
            "graphviz": render_dot_to_svg(dot),
        }

    # --- Step 1: Detect actual S-attributes and L-attributes used in this program ---
    s_attrs: list[str] = ["Expr.type（自底向上综合表达式类型）"]
    l_attrs: list[str] = []
    has_decl = False
    has_const_fold = False
    has_conv = False
    has_branch = False
    has_loop = False
    has_func = False
    has_block = False

    def scan_props(n: AstNode, cur_ret: BaseType | None = None) -> None:
        nonlocal has_decl, has_const_fold, has_conv, has_branch, has_loop, has_func, has_block
        nr = n.return_type if isinstance(n, FuncDef) else cur_ret
        if isinstance(n, VarDecl):
            has_decl = True
        elif isinstance(n, FuncDef):
            has_func = True
        elif isinstance(n, Block):
            has_block = True
        elif isinstance(n, IfStmt):
            has_branch = True
        elif isinstance(n, WhileStmt):
            has_loop = True
        elif isinstance(n, Expr):
            if n.const_val is not None:
                has_const_fold = True
            if isinstance(n, BinaryExpr) and n.inferred_type and n.inferred_type.is_float:
                if (n.lhs.inferred_type and n.lhs.inferred_type.is_int) or (n.rhs.inferred_type and n.rhs.inferred_type.is_int):
                    has_conv = True
        elif isinstance(n, ReturnStmt) and n.value and n.value.inferred_type and nr:
            if (nr == BaseType.INT and n.value.inferred_type.is_float) or (nr == BaseType.FLOAT and n.value.inferred_type.is_int):
                has_conv = True
        _, kids = _node_label_and_children(n)
        for _, c in kids:
            scan_props(c, nr)

    scan_props(root)

    if has_const_fold:
        s_attrs.append("Expr.val（综合常量折叠值）")
    s_attrs.append("Expr.addr（综合临时寄存器/IR值名）")
    if has_conv:
        s_attrs.append("隐式类型提升/截断（sitofp / fptosi）")

    if has_decl:
        l_attrs.append("BType.type → VarDef.in_type（左兄弟继承，经典 D→TL）")
    if has_func:
        l_attrs.append("FuncDef.ret → Return.expected（父向子继承）")
    if has_block:
        l_attrs.append("Scope 作用域栈（进入 push / 离开 pop）")
    if has_branch:
        l_attrs.append("Cond.true / Cond.false（父向子继承短路跳转出口）")
    if has_loop:
        l_attrs.append("While.cond_bb / end_bb（父向子继承 break/continue 目标）")

    is_l = len(l_attrs) > 0
    grammar_class = "L-属性文法 (L-SDD)" if is_l else "S-属性文法 (S-SDD)"
    reason = (
        "含父→子与左兄弟→右兄弟的继承属性（且无右向左依赖），属于 L-属性文法；"
        "可通过「带嵌入语义动作的语法树 + 一次从左到右深度优先遍历 (DFS)」完成语义检查与 LLVM IR 生成。"
        if is_l
        else "仅含自底向上综合属性，属于 S-属性文法（L-属性文法的真子集），一次后序 DFS 即可完成翻译。"
    )

    # --- Step 2 & 3: Build Graphviz Tree with Embedded `{#k 语义动作}` Nodes & Exact DFS Trace ---
    dot_lines = [
        "digraph SDT_ActionTree {",
        '  graph [rankdir=TB, bgcolor="transparent", pad="0.24", nodesep="0.28", ranksep="0.46"];',
        '  node [fontname="Microsoft YaHei", fontsize=9.8, margin="0.13,0.06"];',
        '  edge [fontname="Microsoft YaHei", fontsize=9, color="#64748b", arrowsize=0.70];',
    ]
    dfs_trace: list[dict[str, Any]] = []
    node_id_seq = [0]
    act_seq = [0]
    tmp_seq = [1]

    def next_nid() -> str:
        node_id_seq[0] += 1
        return f"sdt_n_{node_id_seq[0]}"

    def add_action_child(
        parent_nid: str,
        action_text: str,
        attr_kind: str,
        detail: str,
        emitted_ir: str = "",
    ) -> None:
        act_seq[0] += 1
        k = act_seq[0]
        aid = f"sdt_act_{k}"
        if attr_kind == "L-继承":
            fill, border, e_col, tag = "#f5f3ff", "#7c3aed", "#7c3aed", "↓继承"
        elif attr_kind == "S-综合":
            fill, border, e_col, tag = "#dcfce7", "#059669", "#059669", "↑综合"
        else:
            fill, border, e_col, tag = "#fffbeb", "#d97706", "#d97706", "⚡动作"

        lbl = f"{{ #{k} {action_text} }}"
        w = _box_w(lbl, font_pt=9.6, min_w=1.65)
        dot_lines.append(
            f'  {aid} [id="{aid}", label="{_esc_dot(lbl)}", shape=box, style="dashed,rounded,filled", '
            f'width={w}, fillcolor="{fill}", color="{border}", penwidth=1.6];'
        )
        dot_lines.append(
            f'  {parent_nid} -> {aid} [label="{tag}", style=dashed, color="{e_col}", fontcolor="{e_col}"];'
        )
        dfs_trace.append({
            "step": len(dfs_trace) + 1,
            "action_no": k,
            "node_id": aid,
            "parent_id": parent_nid,
            "attr_kind": attr_kind,
            "title": f"#{k} {action_text}",
            "detail": detail,
            "emitted_ir": emitted_ir,
        })

    def emit_node(node: AstNode) -> str:
        nid = next_nid()
        lbl, shape, fill, border = _ast_textbook_style(node)
        if shape == "circle":
            dot_lines.append(
                f'  {nid} [id="{nid}", label="{_esc_dot(lbl)}", shape=circle, style="filled", width=0.54, fixedsize=true, fontsize=11.5, fillcolor="{fill}", color="{border}", penwidth=1.7];'
            )
        elif shape == "diamond":
            dot_lines.append(
                f'  {nid} [id="{nid}", label="{_esc_dot(lbl)}", shape=diamond, style="filled", width=1.05, height=0.62, fontsize=10, fillcolor="{fill}", color="{border}", penwidth=1.6];'
            )
        else:
            w = _box_w(lbl, font_pt=10.0, min_w=0.95)
            dot_lines.append(
                f'  {nid} [id="{nid}", label="{_esc_dot(lbl)}", shape=box, style="rounded,filled", width={w}, fillcolor="{fill}", color="{border}", penwidth=1.6];'
            )
        return nid

    def llvm_ty(bt: BaseType) -> str:
        return "i32" if bt == BaseType.INT else ("float" if bt == BaseType.FLOAT else "void")

    def walk_dfs(node: AstNode, cur_ret: BaseType | None = None) -> tuple[str, str]:
        """DFS walk that builds the action-annotated tree in EXACT left-to-right L-attributed order.

        Returns (graphviz_node_id, ir_operand_repr).
        """
        nid = emit_node(node)
        next_ret = node.return_type if isinstance(node, FuncDef) else cur_ret

        # 1) Pre-order (Inherited L-attribute actions BEFORE visiting children)
        if isinstance(node, FuncDef):
            add_action_child(
                nid,
                f"入栈作用域; 继承返回={node.return_type.value}",
                "L-继承",
                f"进入函数 {node.name}()：符号表 push 作用域，将返回类型 {node.return_type.value} 作为继承属性向下传递。",
                f"define {llvm_ty(node.return_type)} @{node.name}(...) {{\nentry:",
            )
        elif isinstance(node, VarDecl):
            add_action_child(
                nid,
                f"左兄弟继承 in_type={node.base_type.value}",
                "L-继承",
                f"经典 L-属性文法 D → T L：将左侧 BType={node.base_type.value} 继承给右侧变量定义。",
                "",
            )
        elif isinstance(node, IfStmt):
            add_action_child(
                nid,
                "分配真/假出口标签并向下继承",
                "L-继承",
                "父节点为条件 Cond 预先分配 if.then / if.else / if.end 基本块标签作为继承属性。",
                "; 分配基本块标签 %if.then, %if.else, %if.end",
            )
        elif isinstance(node, WhileStmt):
            add_action_child(
                nid,
                "循环入口/出口标签压栈 (继承)",
                "L-继承",
                "将 while.cond 与 while.end 压入循环栈，供子树中的 break / continue 继承。",
                "br label %while.cond\nwhile.cond:",
            )

        # 2) Recurse children strictly left-to-right
        _, children = _node_label_and_children(node)
        child_ops: list[tuple[str, AstNode, str]] = []
        for edge, ch in children:
            cid, cop = walk_dfs(ch, next_ret)
            if isinstance(node, BinaryExpr):
                dot_lines.append(f"  {nid} -> {cid};")
            else:
                el = _edge_label_cn(edge)
                if el in ("语句[0]", "语句[1]", "语句[2]", "语句[3]", "定义[0]", "值"):
                    dot_lines.append(f"  {nid} -> {cid};")
                else:
                    dot_lines.append(f'  {nid} -> {cid} [label="{_esc_dot(el)}"];')
            child_ops.append((edge, ch, cop))

        # 3) Post-order (Synthesized S-attribute checks & IR emission AFTER children)
        op_repr = ""
        if isinstance(node, IntLiteral):
            op_repr = str(node.value)
            add_action_child(
                nid,
                f"综合 type=int, val={node.value}",
                "S-综合",
                f"叶节点规约：综合属性 type=int，常量值 val={node.value}。",
                "",
            )
        elif isinstance(node, FloatLiteral):
            op_repr = f"{node.value:g}"
            add_action_child(
                nid,
                f"综合 type=float, val={node.value:g}",
                "S-综合",
                f"叶节点规约：综合属性 type=float，float32 值 {node.value:g}。",
                "",
            )
        elif isinstance(node, LVal):
            ty_s = node.inferred_type.format() if node.inferred_type else "?"
            ir_n = node.symbol.ir_name if getattr(node, "symbol", None) and node.symbol.ir_name else f"%{node.name}"
            t = f"%t{tmp_seq[0]}"
            tmp_seq[0] += 1
            op_repr = t
            ll_t = "float" if (node.inferred_type and node.inferred_type.is_float) else "i32"
            add_action_child(
                nid,
                f"查符号表→type={ty_s}; load",
                "S-综合",
                f"由内向外查符号表绑定 {node.name} ({ty_s})，综合类型并生成访存 load。",
                f"{t} = load {ll_t}, ptr {ir_n}",
            )
        elif isinstance(node, BinaryExpr):
            lty = node.lhs.inferred_type
            rty = node.rhs.inferred_type
            rslt = node.inferred_type
            res_s = rslt.format() if rslt else "?"
            l_op = child_ops[0][2] if len(child_ops) > 0 else "%l"
            r_op = child_ops[1][2] if len(child_ops) > 1 else "%r"
            ir_lines: list[str] = []
            conv_note = ""
            if rslt and rslt.is_float:
                if lty and lty.is_int:
                    ct = f"%f{tmp_seq[0]}"
                    tmp_seq[0] += 1
                    ir_lines.append(f"{ct} = sitofp i32 {l_op} to float")
                    l_op = ct
                    conv_note = " + sitofp"
                if rty and rty.is_int:
                    ct = f"%f{tmp_seq[0]}"
                    tmp_seq[0] += 1
                    ir_lines.append(f"{ct} = sitofp i32 {r_op} to float")
                    r_op = ct
                    conv_note = " + sitofp"
            out_t = f"%t{tmp_seq[0]}"
            tmp_seq[0] += 1
            op_repr = out_t
            is_flt = bool(rslt and rslt.is_float)
            op_map = {
                "+": "fadd float" if is_flt else "add i32",
                "-": "fsub float" if is_flt else "sub i32",
                "*": "fmul float" if is_flt else "mul i32",
                "/": "fdiv float" if is_flt else "sdiv i32",
                "%": "srem i32",
            }
            inst = op_map.get(node.op.value, f"icmp {node.op.value}")
            ir_lines.append(f"{out_t} = {inst} {l_op}, {r_op}")
            add_action_child(
                nid,
                f"综合 type={res_s}{conv_note}; 发射 {node.op.value}",
                "IR发射",
                f"综合左右子树类型得到 {res_s}{'（插入隐式整型转浮点 sitofp）' if conv_note else ''}，发射运算指令。",
                "\n".join(ir_lines),
            )
        elif isinstance(node, VarDef):
            ty_s = node.symbol.sym_type.format() if getattr(node, "symbol", None) else node.base_type.value
            ir_n = node.symbol.ir_name if getattr(node, "symbol", None) and node.symbol.ir_name else f"%{node.name}"
            ll_t = llvm_ty(node.base_type)
            init_op = child_ops[-1][2] if (node.init and child_ops) else ""
            emitted = f"{ir_n} = alloca {ll_t}"
            if init_op:
                emitted += f"\nstore {ll_t} {init_op}, ptr {ir_n}"
            add_action_child(
                nid,
                f"填表 {node.name}:{ty_s}; alloca/store",
                "IR发射",
                f"接收继承类型，将 {node.name} 写入当前作用域符号表并分配栈槽与初始化。",
                emitted,
            )
        elif isinstance(node, AssignStmt):
            ir_n = node.target.symbol.ir_name if getattr(node.target, "symbol", None) and node.target.symbol.ir_name else f"%{node.target.name}"
            val_op = child_ops[1][2] if len(child_ops) > 1 else "%v"
            ll_t = "float" if (node.target.inferred_type and node.target.inferred_type.is_float) else "i32"
            add_action_child(
                nid,
                f"检查左值可写; emit store",
                "IR发射",
                f"核对 {node.target.name} 非 const 且类型相容，发射存储指令。",
                f"store {ll_t} {val_op}, ptr {ir_n}",
            )
        elif isinstance(node, ReturnStmt):
            val_op = child_ops[0][2] if child_ops else ""
            ir_lines = []
            conv_note = ""
            if node.value and node.value.inferred_type and next_ret:
                if next_ret == BaseType.INT and node.value.inferred_type.is_float:
                    ct = f"%i{tmp_seq[0]}"
                    tmp_seq[0] += 1
                    ir_lines.append(f"{ct} = fptosi float {val_op} to i32")
                    val_op = ct
                    conv_note = " + fptosi截断"
                elif next_ret == BaseType.FLOAT and node.value.inferred_type.is_int:
                    ct = f"%f{tmp_seq[0]}"
                    tmp_seq[0] += 1
                    ir_lines.append(f"{ct} = sitofp i32 {val_op} to float")
                    val_op = ct
                    conv_note = " + sitofp转换"
            if next_ret == BaseType.VOID or not val_op:
                ir_lines.append("ret void")
            else:
                ir_lines.append(f"ret {llvm_ty(next_ret or BaseType.INT)} {val_op}")
            add_action_child(
                nid,
                f"核对继承返回类型{conv_note}; ret",
                "IR发射",
                f"对照从父函数继承的返回类型 {next_ret.value if next_ret else 'int'}{'，插入向零截断/提升转换' if conv_note else ''}，发射 ret 指令。",
                "\n".join(ir_lines),
            )
        elif isinstance(node, InitVal) and child_ops:
            op_repr = child_ops[0][2]
        elif isinstance(node, FuncDef):
            add_action_child(
                nid,
                "函数体遍历毕; pop 作用域",
                "L-继承",
                f"深度优先遍历离开函数 {node.name}()，弹出局部符号表并封闭函数定义。",
                "}",
            )

        return nid, op_repr

    walk_dfs(root)

    if errors:
        dot_lines.append("  subgraph cluster_sdt_err {")
        dot_lines.append('    label="语义检查拦截（未通过约束）"; fontname="Microsoft YaHei"; fontsize=10.5; style="rounded,filled"; fillcolor="#fff1f2"; color="#e11d48";')
        for i, e in enumerate(errors[:4]):
            elbl = f"错误类型 {e['error_type']} (第{e['line']}行)\n{e['message'][:38]}"
            dot_lines.append(f'    se{i} [label="{_esc_dot(elbl)}", shape=box, style="rounded,filled", width={_box_w(elbl, 10.0, 2.6)}, fillcolor="#ffe4e6", color="#e11d48", penwidth=1.8];')
        dot_lines.append("  }")

    dot_lines.append("}")
    return {
        "grammar_class": grammar_class,
        "is_l_attributed": is_l,
        "reason": reason,
        "s_attrs": s_attrs,
        "l_attrs": l_attrs,
        "dfs_trace": dfs_trace,
        "graphviz": render_dot_to_svg("\n".join(dot_lines)),
    }


def build_sdt_annotated_dot(root: AstNode | None, errors: list[dict[str, Any]] | None = None) -> str:
    """Backward-compatible helper returning the action-annotated SDT Graphviz DOT."""
    return build_sdt_plan(root, errors)["graphviz"]["dot"]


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
