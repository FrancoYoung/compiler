"""Semantic AST node definitions, tree pretty-printer, and Graphviz DOT exporter (Task 4.3)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .errors import SourcePos


class BaseType(Enum):
    """SysY2022 primitive / return base types."""

    UNKNOWN = "unknown"
    INT = "int"
    FLOAT = "float"
    VOID = "void"


class Operator(Enum):
    """Unified unary and binary operators."""

    # Arithmetic
    ADD = "+"
    SUB = "-"
    MUL = "*"
    DIV = "/"
    MOD = "%"
    # Relational & Equality
    LT = "<"
    LE = "<="
    GT = ">"
    GE = ">="
    EQ = "=="
    NE = "!="
    # Logical
    AND = "&&"
    OR = "||"
    # Unary
    POS = "+u"
    NEG = "-u"
    NOT = "!"


# ============================================================
# Base AST classes
# ============================================================

@dataclass
class AstNode:
    """Base class for all semantic AST nodes."""

    pos: SourcePos


@dataclass
class Expr(AstNode):
    """Base class for expression nodes; semantic fields are populated in Task 4.4."""

    inferred_type: Any = field(default=None, init=False, repr=False, compare=False)
    const_val: int | float | None = field(default=None, init=False, repr=False, compare=False)


@dataclass
class Stmt(AstNode):
    """Base class for statement nodes."""


@dataclass
class Decl(AstNode):
    """Base class for declaration nodes."""


# ============================================================
# Program & Declarations
# ============================================================

@dataclass
class CompUnit(AstNode):
    """Root compilation unit containing top-level declarations and function definitions."""

    items: list[Decl | FuncDef]


@dataclass
class InitVal(AstNode):
    """Initializer for scalar or nested array initializer list."""

    expr: Expr | None = None
    items: list[InitVal] | None = None  # Non-None when written as '{ ... }'

    @property
    def is_list(self) -> bool:
        return self.items is not None


@dataclass
class VarDef(AstNode):
    """Single variable or constant declarator (e.g., `a[2][3] = {{1}, {2}}`)."""

    name: str
    dims: list[Expr]
    init: InitVal | None
    is_const: bool
    base_type: BaseType
    symbol: Any = field(default=None, init=False, repr=False, compare=False)


@dataclass
class VarDecl(Decl):
    """Declaration statement holding one or more variable/const definitions of a shared BType."""

    base_type: BaseType
    is_const: bool
    defs: list[VarDef]


@dataclass
class FuncParam(AstNode):
    """Formal parameter of a function (e.g., `int x` or `float a[][3]`)."""

    base_type: BaseType
    name: str
    is_array: bool = False
    # For array parameters, first dimension is omitted; remaining dimension expressions are stored here.
    dims: list[Expr] = field(default_factory=list)
    symbol: Any = field(default=None, init=False, repr=False, compare=False)


@dataclass
class FuncDef(AstNode):
    """Function definition (`funcType ident(params) block`)."""

    return_type: BaseType
    name: str
    params: list[FuncParam]
    body: Block
    symbol: Any = field(default=None, init=False, repr=False, compare=False)


# ============================================================
# Statements
# ============================================================

@dataclass
class Block(Stmt):
    """Compound block `{ decl | stmt ... }` introducing a lexical scope."""

    items: list[Decl | Stmt]


@dataclass
class AssignStmt(Stmt):
    """Assignment statement `lVal = expr;`."""

    target: LVal
    value: Expr


@dataclass
class ExprStmt(Stmt):
    """Expression statement `expr;` or empty statement `;` (`expr is None`)."""

    expr: Expr | None


@dataclass
class IfStmt(Stmt):
    """Conditional branch `if (cond) then_branch [else else_branch]`."""

    cond: Expr
    then_branch: Stmt
    else_branch: Stmt | None = None


@dataclass
class WhileStmt(Stmt):
    """Loop statement `while (cond) body`."""

    cond: Expr
    body: Stmt


@dataclass
class BreakStmt(Stmt):
    """Loop exit statement `break;`."""


@dataclass
class ContinueStmt(Stmt):
    """Loop continue statement `continue;`."""


@dataclass
class ReturnStmt(Stmt):
    """Return statement `return [expr];`."""

    value: Expr | None = None


# ============================================================
# Expressions
# ============================================================

@dataclass
class IntLiteral(Expr):
    """Integer literal constant with raw lexeme, parsed value, and radix."""

    text: str
    value: int
    base: int


@dataclass
class FloatLiteral(Expr):
    """Floating-point literal constant with raw lexeme, float32 value, and radix."""

    text: str
    value: float
    base: int


@dataclass
class LVal(Expr):
    """Identifier reference with zero or more subscript expressions (`a` or `a[i][j]`)."""

    name: str
    indices: list[Expr] = field(default_factory=list)
    symbol: Any = field(default=None, init=False, repr=False, compare=False)


@dataclass
class UnaryExpr(Expr):
    """Unary operation (`+x`, `-x`, `!x`)."""

    op: Operator
    operand: Expr


@dataclass
class BinaryExpr(Expr):
    """Binary operation (`+`, `-`, `*`, `/`, `%`, `<`, `<=`, `>`, `>=`, `==`, `!=`, `&&`, `||`)."""

    op: Operator
    lhs: Expr
    rhs: Expr


@dataclass
class CallExpr(Expr):
    """Function call `callee(args...)`."""

    callee: str
    args: list[Expr] = field(default_factory=list)
    symbol: Any = field(default=None, init=False, repr=False, compare=False)


# ============================================================
# AST Pretty-Printer & Graphviz DOT Exporter
# ============================================================

def _node_label_and_children(node: AstNode) -> tuple[str, list[tuple[str, AstNode]]]:
    """Return a concise node summary label and labeled child AST nodes."""
    loc = f"@{node.pos}"
    if isinstance(node, CompUnit):
        return f"CompUnit ({loc})", [(f"item[{i}]", it) for i, it in enumerate(node.items)]
    if isinstance(node, VarDecl):
        qual = "const " if node.is_const else ""
        return (
            f"VarDecl({qual}{node.base_type.value}) ({loc})",
            [(f"def[{i}]", d) for i, d in enumerate(node.defs)],
        )
    if isinstance(node, VarDef):
        qual = "const " if node.is_const else ""
        children: list[tuple[str, AstNode]] = [(f"dim[{i}]", d) for i, d in enumerate(node.dims)]
        if node.init is not None:
            children.append(("init", node.init))
        return f"VarDef({qual}{node.base_type.value} {node.name}) ({loc})", children
    if isinstance(node, InitVal):
        if node.is_list:
            assert node.items is not None
            return f"InitList(len={len(node.items)}) ({loc})", [
                (f"[{i}]", item) for i, item in enumerate(node.items)
            ]
        assert node.expr is not None
        return f"InitScalar ({loc})", [("expr", node.expr)]
    if isinstance(node, FuncDef):
        children = [(f"param[{i}]", p) for i, p in enumerate(node.params)]
        children.append(("body", node.body))
        return f"FuncDef({node.return_type.value} {node.name}) ({loc})", children
    if isinstance(node, FuncParam):
        arr_tag = "[]" if node.is_array else ""
        return (
            f"FuncParam({node.base_type.value} {node.name}{arr_tag}) ({loc})",
            [(f"dim[{i + 1}]", d) for i, d in enumerate(node.dims)],
        )
    if isinstance(node, Block):
        return f"Block ({loc})", [(f"item[{i}]", it) for i, it in enumerate(node.items)]
    if isinstance(node, AssignStmt):
        return f"AssignStmt ({loc})", [("target", node.target), ("value", node.value)]
    if isinstance(node, ExprStmt):
        if node.expr is None:
            return f"EmptyStmt ({loc})", []
        return f"ExprStmt ({loc})", [("expr", node.expr)]
    if isinstance(node, IfStmt):
        children = [("cond", node.cond), ("then", node.then_branch)]
        if node.else_branch is not None:
            children.append(("else", node.else_branch))
        return f"IfStmt ({loc})", children
    if isinstance(node, WhileStmt):
        return f"WhileStmt ({loc})", [("cond", node.cond), ("body", node.body)]
    if isinstance(node, BreakStmt):
        return f"BreakStmt ({loc})", []
    if isinstance(node, ContinueStmt):
        return f"ContinueStmt ({loc})", []
    if isinstance(node, ReturnStmt):
        children = [("value", node.value)] if node.value is not None else []
        return f"ReturnStmt ({loc})", children
    if isinstance(node, IntLiteral):
        return f"IntLiteral({node.text} -> {node.value}) ({loc})", []
    if isinstance(node, FloatLiteral):
        return f"FloatLiteral({node.text} -> {node.value}) ({loc})", []
    if isinstance(node, LVal):
        return f"LVal({node.name}) ({loc})", [(f"idx[{i}]", idx) for i, idx in enumerate(node.indices)]
    if isinstance(node, UnaryExpr):
        return f"UnaryExpr({node.op.value}) ({loc})", [("operand", node.operand)]
    if isinstance(node, BinaryExpr):
        return f"BinaryExpr({node.op.value}) ({loc})", [("lhs", node.lhs), ("rhs", node.rhs)]
    if isinstance(node, CallExpr):
        return f"CallExpr({node.callee}) ({loc})", [(f"arg[{i}]", a) for i, a in enumerate(node.args)]
    return f"{type(node).__name__} ({loc})", []


def format_ast(root: AstNode) -> str:
    """Render an AST as a human-readable indented tree."""
    lines: list[str] = []

    def walk(node: AstNode, prefix: str, edge_label: str | None, is_last: bool) -> None:
        label, children = _node_label_and_children(node)
        if edge_label is None:
            lines.append(label)
            child_prefix = ""
        else:
            branch = "`-- " if is_last else "|-- "
            lines.append(f"{prefix}{branch}{edge_label}: {label}")
            child_prefix = prefix + ("    " if is_last else "|   ")
        for idx, (edge, child) in enumerate(children):
            walk(child, child_prefix, edge, idx == len(children) - 1)

    walk(root, "", None, True)
    return "\n".join(lines)


def to_dot(root: AstNode) -> str:
    """Export an AST to Graphviz DOT format for visualization (bonus feature)."""
    lines = ["digraph AST {", '  node [shape=box, fontname="Consolas"];']
    counter = [0]

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace('"', '\\"')

    def walk(node: AstNode) -> int:
        nid = counter[0]
        counter[0] += 1
        label, children = _node_label_and_children(node)
        lines.append(f'  n{nid} [label="{esc(label)}"];')
        for edge, child in children:
            cid = walk(child)
            lines.append(f'  n{nid} -> n{cid} [label="{esc(edge)}"];')
        return nid

    walk(root)
    lines.append("}")
    return "\n".join(lines)
