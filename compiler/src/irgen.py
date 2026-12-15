"""SysY2022 textual LLVM IR (.ll) generator using opaque pointers (LLVM 15+ compatible, Task 4.4)."""
from __future__ import annotations

import math
import struct
from typing import Any

from .ast_nodes import (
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
    IfStmt,
    IntLiteral,
    LVal,
    Operator,
    ReturnStmt,
    Stmt,
    UnaryExpr,
    VarDecl,
    VarDef,
    WhileStmt,
)
from .symtab import Symbol, SymbolKind, Type, to_f32, to_i32


# ============================================================
# LLVM IR formatting helpers
# ============================================================

def llvm_base_type(base: BaseType) -> str:
    if base == BaseType.INT:
        return "i32"
    if base == BaseType.FLOAT:
        return "float"
    if base == BaseType.VOID:
        return "void"
    raise ValueError(f"Unsupported LLVM base type: {base}")


def llvm_array_type(base: BaseType, dims: tuple[int, ...]) -> str:
    ty = llvm_base_type(base)
    for d in reversed(dims):
        ty = f"[{d} x {ty}]"
    return ty


def format_llvm_float(val: float) -> str:
    """Format a float32 value as an exact LLVM IR IEEE-754 double hex constant."""
    f32 = to_f32(val)
    if f32 == 0.0:
        return "0.0" if math.copysign(1.0, f32) > 0 else "-0.0"
    bits64 = struct.unpack("<Q", struct.pack("<d", f32))[0]
    return f"0x{bits64:016X}"


def format_llvm_const_scalar(base: BaseType, val: int | float) -> str:
    if base == BaseType.INT:
        return str(to_i32(val))
    return format_llvm_float(float(val))


def _format_global_array_const(
    base: BaseType, dims: tuple[int, ...], values: list[int | float], offset: int = 0
) -> tuple[str, int]:
    """Recursively render a nested LLVM IR constant array initializer."""
    if len(dims) == 1:
        n = dims[0]
        elem_ty = llvm_base_type(base)
        chunk = values[offset : offset + n]
        if all(v == 0 for v in chunk):
            return "zeroinitializer", offset + n
        items = ", ".join(f"{elem_ty} {format_llvm_const_scalar(base, v)}" for v in chunk)
        return f"[{items}]", offset + n

    sub_dims = dims[1:]
    sub_ty = llvm_array_type(base, sub_dims)
    sub_size = 1
    for d in sub_dims:
        sub_size *= d
    total = dims[0] * sub_size
    if all(v == 0 for v in values[offset : offset + total]):
        return "zeroinitializer", offset + total

    parts: list[str] = []
    cur = offset
    for _ in range(dims[0]):
        sub_str, cur = _format_global_array_const(base, sub_dims, values, cur)
        parts.append(f"{sub_ty} {sub_str}")
    return "[" + ", ".join(parts) + "]", cur


def _flat_to_coords(flat_idx: int, dims: tuple[int, ...]) -> list[int]:
    coords = [0] * len(dims)
    rem = flat_idx
    for i in range(len(dims) - 1, -1, -1):
        coords[i] = rem % dims[i]
        rem //= dims[i]
    return coords


# ============================================================
# LLVM IR Module Generator
# ============================================================

_BUILTIN_DECLS: dict[str, str] = {
    "getint": "declare i32 @getint()",
    "getch": "declare i32 @getch()",
    "getfloat": "declare float @getfloat()",
    "getarray": "declare i32 @getarray(ptr)",
    "getfarray": "declare i32 @getfarray(ptr)",
    "putint": "declare void @putint(i32)",
    "putch": "declare void @putch(i32)",
    "putfloat": "declare void @putfloat(float)",
    "putarray": "declare void @putarray(i32, ptr)",
    "putfarray": "declare void @putfarray(i32, ptr)",
}


class LLVMIRGenerator:
    """Translates a semantically verified SysY2022 CompUnit AST into textual LLVM IR."""

    def __init__(self) -> None:
        self._globals: list[str] = []
        self._functions: list[str] = []
        self._used_builtins: set[str] = set()
        self._uses_memset: bool = False

        # Per-function state
        self._tmp_id: int = 0
        self._lbl_id: int = 0
        self._var_id: int = 0
        self._entry_allocas: list[str] = []
        self._entry_setup: list[str] = []
        self._body_lines: list[str] = []
        self._terminated: bool = False
        self._cur_ret_type: BaseType = BaseType.VOID
        self._loop_stack: list[tuple[str, str]] = []  # (cond_label, exit_label)

    def generate(self, comp_unit: CompUnit) -> str:
        for item in comp_unit.items:
            if isinstance(item, VarDecl):
                for vdef in item.defs:
                    self._emit_global(vdef)
            elif isinstance(item, FuncDef):
                self._emit_function(item)

        sections: list[str] = [
            "; SysY2022 Compiler - Generated LLVM IR (Opaque Pointers)",
        ]

        decl_lines: list[str] = []
        for name in sorted(self._used_builtins):
            decl_lines.append(_BUILTIN_DECLS[name])
        if self._uses_memset:
            decl_lines.append("declare void @llvm.memset.p0.i64(ptr nocapture writeonly, i8, i64, i1 immarg)")
        if decl_lines:
            sections.append("\n".join(decl_lines))

        if self._globals:
            sections.append("\n".join(self._globals))

        if self._functions:
            sections.append("\n\n".join(self._functions))

        return "\n\n".join(sections) + "\n"

    # ---------- Naming & Emission Helpers ----------

    def _new_tmp(self) -> str:
        self._tmp_id += 1
        return f"%t{self._tmp_id}"

    def _new_var(self, base_name: str) -> str:
        self._var_id += 1
        return f"%{base_name}.{self._var_id}"

    def _new_label(self, prefix: str) -> str:
        self._lbl_id += 1
        return f"{prefix}.{self._lbl_id}"

    def _emit(self, inst: str) -> None:
        if not self._terminated:
            self._body_lines.append(f"  {inst}")

    def _emit_label(self, label: str) -> None:
        self._body_lines.append(f"{label}:")
        self._terminated = False

    def _emit_br(self, target: str) -> None:
        if not self._terminated:
            self._body_lines.append(f"  br label %{target}")
            self._terminated = True

    def _emit_cond_br(self, cond_i1: str, true_bb: str, false_bb: str) -> None:
        if not self._terminated:
            self._body_lines.append(f"  br i1 {cond_i1}, label %{true_bb}, label %{false_bb}")
            self._terminated = True

    def _emit_ret(self, ty: BaseType, val: str | None = None) -> None:
        if not self._terminated:
            if ty == BaseType.VOID:
                self._body_lines.append("  ret void")
            else:
                assert val is not None
                self._body_lines.append(f"  ret {llvm_base_type(ty)} {val}")
            self._terminated = True

    # ---------- Globals ----------

    def _emit_global(self, vdef: VarDef) -> None:
        sym: Symbol = vdef.symbol
        assert sym is not None
        sym.ir_name = f"@{sym.name}"
        linkage = "constant" if sym.sym_type.is_const else "global"
        base = sym.sym_type.base

        if sym.sym_type.is_scalar:
            val = sym.flat_init[0] if sym.flat_init else (0 if base == BaseType.INT else 0.0)
            c_str = format_llvm_const_scalar(base, val)
            self._globals.append(f"{sym.ir_name} = {linkage} {llvm_base_type(base)} {c_str}")
        else:
            dims = tuple(d for d in sym.sym_type.dims if d is not None)
            arr_ty = llvm_array_type(base, dims)
            values = sym.flat_init if sym.flat_init is not None else []
            if not values or all(v == 0 for v in values):
                self._globals.append(f"{sym.ir_name} = {linkage} {arr_ty} zeroinitializer")
            else:
                init_str, _ = _format_global_array_const(base, dims, values, 0)
                self._globals.append(f"{sym.ir_name} = {linkage} {arr_ty} {init_str}")

    # ---------- Functions ----------

    def _emit_function(self, func: FuncDef) -> None:
        self._tmp_id = 0
        self._lbl_id = 0
        self._var_id = 0
        self._entry_allocas = []
        self._entry_setup = []
        self._body_lines = []
        self._terminated = False
        self._cur_ret_type = func.return_type
        self._loop_stack = []

        ret_ty_str = llvm_base_type(func.return_type)
        param_sig_parts: list[str] = []

        for param in func.params:
            psym: Symbol = param.symbol
            assert psym is not None
            if psym.is_ptr_param:
                arg_name = self._new_var(f"{param.name}.arg")
                psym.ir_name = arg_name
                param_sig_parts.append(f"ptr {arg_name}")
            else:
                arg_name = self._new_var(f"{param.name}.arg")
                slot_name = self._new_var(param.name)
                psym.ir_name = slot_name
                pty_str = llvm_base_type(psym.sym_type.base)
                param_sig_parts.append(f"{pty_str} {arg_name}")
                self._entry_allocas.append(f"  {slot_name} = alloca {pty_str}")
                self._entry_setup.append(f"  store {pty_str} {arg_name}, ptr {slot_name}")

        self._emit_block_items(func.body)

        # Ensure fallthrough basic block has a valid LLVM terminator
        if not self._terminated:
            if func.return_type == BaseType.VOID:
                self._emit_ret(BaseType.VOID)
            elif func.return_type == BaseType.INT:
                self._emit_ret(BaseType.INT, "0")
            else:
                self._emit_ret(BaseType.FLOAT, "0.0")

        header = f"define {ret_ty_str} @{func.name}({', '.join(param_sig_parts)}) {{"
        lines = [header, "entry:"]
        lines.extend(self._entry_allocas)
        lines.extend(self._entry_setup)
        lines.extend(self._body_lines)
        lines.append("}")
        self._functions.append("\n".join(lines))

    # ---------- Statements & Local Declarations ----------

    def _emit_block_items(self, block: Block) -> None:
        for item in block.items:
            if self._terminated:
                break
            if isinstance(item, VarDecl):
                for vdef in item.defs:
                    self._emit_local_var(vdef)
            else:
                self._emit_stmt(item)

    def _emit_local_var(self, vdef: VarDef) -> None:
        sym: Symbol = vdef.symbol
        assert sym is not None
        base = sym.sym_type.base

        # Local scalar const can be constant-propagated directly without stack allocation
        if sym.kind == SymbolKind.CONST and sym.sym_type.is_scalar and sym.const_scalar is not None:
            return

        slot = self._new_var(sym.name)
        sym.ir_name = slot

        if sym.sym_type.is_scalar:
            ty_str = llvm_base_type(base)
            self._entry_allocas.append(f"  {slot} = alloca {ty_str}")
            if sym.flat_init:
                init_item = sym.flat_init[0]
                if isinstance(init_item, Expr):
                    val, src_ty = self._emit_expr(init_item)
                    val = self._convert(val, src_ty, base)
                else:
                    val = format_llvm_const_scalar(base, init_item)
                self._emit(f"store {ty_str} {val}, ptr {slot}")
        else:
            dims = tuple(d for d in sym.sym_type.dims if d is not None)
            arr_ty = llvm_array_type(base, dims)
            self._entry_allocas.append(f"  {slot} = alloca {arr_ty}")
            if sym.flat_init is not None:
                total_bytes = sym.sym_type.total_elements * 4
                self._uses_memset = True
                self._emit(
                    f"call void @llvm.memset.p0.i64(ptr {slot}, i8 0, i64 {total_bytes}, i1 false)"
                )
                base_str = llvm_base_type(base)
                for flat_idx, item in enumerate(sym.flat_init):
                    if not isinstance(item, Expr) and item == 0:
                        continue
                    coords = _flat_to_coords(flat_idx, dims)
                    idx_args = ", ".join(f"i32 {c}" for c in coords)
                    ep = self._new_tmp()
                    self._emit(
                        f"{ep} = getelementptr inbounds {arr_ty}, ptr {slot}, i32 0, {idx_args}"
                    )
                    if isinstance(item, Expr):
                        val, src_ty = self._emit_expr(item)
                        val = self._convert(val, src_ty, base)
                    else:
                        val = format_llvm_const_scalar(base, item)
                    self._emit(f"store {base_str} {val}, ptr {ep}")

    def _emit_stmt(self, stmt: Stmt) -> None:
        if self._terminated:
            return

        if isinstance(stmt, Block):
            self._emit_block_items(stmt)
            return

        if isinstance(stmt, AssignStmt):
            dst_ptr = self._emit_lval_ptr(stmt.target)
            dst_base = stmt.target.inferred_type.base
            rhs_val, rhs_base = self._emit_expr(stmt.value)
            rhs_val = self._convert(rhs_val, rhs_base, dst_base)
            self._emit(f"store {llvm_base_type(dst_base)} {rhs_val}, ptr {dst_ptr}")
            return

        if isinstance(stmt, ExprStmt):
            if stmt.expr is not None:
                self._emit_expr(stmt.expr)
            return

        if isinstance(stmt, IfStmt):
            then_bb = self._new_label("if.then")
            merge_bb = self._new_label("if.end")
            if stmt.else_branch is not None:
                else_bb = self._new_label("if.else")
                self._emit_cond(stmt.cond, then_bb, else_bb)

                self._emit_label(then_bb)
                self._emit_stmt(stmt.then_branch)
                then_falls = not self._terminated
                if then_falls:
                    self._emit_br(merge_bb)

                self._emit_label(else_bb)
                self._emit_stmt(stmt.else_branch)
                else_falls = not self._terminated
                if else_falls:
                    self._emit_br(merge_bb)

                if then_falls or else_falls:
                    self._emit_label(merge_bb)
                else:
                    self._terminated = True
            else:
                self._emit_cond(stmt.cond, then_bb, merge_bb)
                self._emit_label(then_bb)
                self._emit_stmt(stmt.then_branch)
                if not self._terminated:
                    self._emit_br(merge_bb)
                self._emit_label(merge_bb)
            return

        if isinstance(stmt, WhileStmt):
            cond_bb = self._new_label("while.cond")
            body_bb = self._new_label("while.body")
            end_bb = self._new_label("while.end")

            self._emit_br(cond_bb)
            self._emit_label(cond_bb)
            self._emit_cond(stmt.cond, body_bb, end_bb)

            self._loop_stack.append((cond_bb, end_bb))
            self._emit_label(body_bb)
            self._emit_stmt(stmt.body)
            if not self._terminated:
                self._emit_br(cond_bb)
            self._loop_stack.pop()

            self._emit_label(end_bb)
            return

        if isinstance(stmt, BreakStmt):
            _, end_bb = self._loop_stack[-1]
            self._emit_br(end_bb)
            return

        if isinstance(stmt, ContinueStmt):
            cond_bb, _ = self._loop_stack[-1]
            self._emit_br(cond_bb)
            return

        if isinstance(stmt, ReturnStmt):
            if self._cur_ret_type == BaseType.VOID:
                self._emit_ret(BaseType.VOID)
            else:
                assert stmt.value is not None
                val, src_ty = self._emit_expr(stmt.value)
                val = self._convert(val, src_ty, self._cur_ret_type)
                self._emit_ret(self._cur_ret_type, val)

    # ---------- Short-Circuit Condition Translation ----------

    def _emit_cond(self, expr: Expr, true_bb: str, false_bb: str) -> None:
        if isinstance(expr, BinaryExpr):
            if expr.op == Operator.AND:
                rhs_bb = self._new_label("land.rhs")
                self._emit_cond(expr.lhs, rhs_bb, false_bb)
                self._emit_label(rhs_bb)
                self._emit_cond(expr.rhs, true_bb, false_bb)
                return
            if expr.op == Operator.OR:
                rhs_bb = self._new_label("lor.rhs")
                self._emit_cond(expr.lhs, true_bb, rhs_bb)
                self._emit_label(rhs_bb)
                self._emit_cond(expr.rhs, true_bb, false_bb)
                return
            if expr.op in (
                Operator.LT,
                Operator.LE,
                Operator.GT,
                Operator.GE,
                Operator.EQ,
                Operator.NE,
            ):
                cmp_i1 = self._emit_compare_i1(expr)
                self._emit_cond_br(cmp_i1, true_bb, false_bb)
                return

        if isinstance(expr, UnaryExpr) and expr.op == Operator.NOT:
            self._emit_cond(expr.operand, false_bb, true_bb)
            return

        val, ty = self._emit_expr(expr)
        cmp = self._new_tmp()
        if ty == BaseType.INT:
            self._emit(f"{cmp} = icmp ne i32 {val}, 0")
        else:
            self._emit(f"{cmp} = fcmp one float {val}, 0.0")
        self._emit_cond_br(cmp, true_bb, false_bb)

    def _emit_compare_i1(self, expr: BinaryExpr) -> str:
        lval, lty = self._emit_expr(expr.lhs)
        rval, rty = self._emit_expr(expr.rhs)
        is_float = lty == BaseType.FLOAT or rty == BaseType.FLOAT
        if is_float:
            lval = self._convert(lval, lty, BaseType.FLOAT)
            rval = self._convert(rval, rty, BaseType.FLOAT)
            pred = {
                Operator.LT: "olt",
                Operator.LE: "ole",
                Operator.GT: "ogt",
                Operator.GE: "oge",
                Operator.EQ: "oeq",
                Operator.NE: "one",
            }[expr.op]
            res = self._new_tmp()
            self._emit(f"{res} = fcmp {pred} float {lval}, {rval}")
            return res

        pred = {
            Operator.LT: "slt",
            Operator.LE: "sle",
            Operator.GT: "sgt",
            Operator.GE: "sge",
            Operator.EQ: "eq",
            Operator.NE: "ne",
        }[expr.op]
        res = self._new_tmp()
        self._emit(f"{res} = icmp {pred} i32 {lval}, {rval}")
        return res

    # ---------- Value & Address Expressions ----------

    def _convert(self, val: str, src: BaseType, dst: BaseType) -> str:
        if src == dst:
            return val
        res = self._new_tmp()
        if src == BaseType.INT and dst == BaseType.FLOAT:
            self._emit(f"{res} = sitofp i32 {val} to float")
            return res
        if src == BaseType.FLOAT and dst == BaseType.INT:
            self._emit(f"{res} = fptosi float {val} to i32")
            return res
        raise ValueError(f"Unsupported conversion: {src} -> {dst}")

    def _emit_lval_ptr(self, lval: LVal) -> str:
        sym: Symbol = lval.symbol
        assert sym is not None
        if sym.sym_type.is_scalar:
            return sym.ir_name

        idx_vals: list[str] = []
        for idx_expr in lval.indices:
            v, ty = self._emit_expr(idx_expr)
            v = self._convert(v, ty, BaseType.INT)
            idx_vals.append(v)

        base = sym.sym_type.base
        rank = sym.sym_type.rank
        decay = len(idx_vals) < rank

        if sym.is_ptr_param:
            if not idx_vals:
                return sym.ir_name
            trailing_dims = tuple(d for d in sym.sym_type.dims[1:] if d is not None)
            stride_ty = (
                llvm_array_type(base, trailing_dims)
                if trailing_dims
                else llvm_base_type(base)
            )
            gep_indices = [f"i32 {v}" for v in idx_vals]
            if decay:
                gep_indices.append("i32 0")
            ptr_tmp = self._new_tmp()
            self._emit(
                f"{ptr_tmp} = getelementptr inbounds {stride_ty}, ptr {sym.ir_name}, {', '.join(gep_indices)}"
            )
            return ptr_tmp

        dims = tuple(d for d in sym.sym_type.dims if d is not None)
        arr_ty = llvm_array_type(base, dims)
        gep_indices = ["i32 0"] + [f"i32 {v}" for v in idx_vals]
        if decay:
            gep_indices.append("i32 0")
        ptr_tmp = self._new_tmp()
        self._emit(
            f"{ptr_tmp} = getelementptr inbounds {arr_ty}, ptr {sym.ir_name}, {', '.join(gep_indices)}"
        )
        return ptr_tmp

    def _emit_expr(self, expr: Expr) -> tuple[str, BaseType]:
        if isinstance(expr, IntLiteral):
            return str(to_i32(expr.value)), BaseType.INT

        if isinstance(expr, FloatLiteral):
            return format_llvm_float(expr.value), BaseType.FLOAT

        if isinstance(expr, LVal):
            sym: Symbol = expr.symbol
            assert sym is not None
            ety: Type = expr.inferred_type
            # Fold scalar const directly to immediate
            if (
                sym.kind == SymbolKind.CONST
                and sym.sym_type.is_scalar
                and sym.const_scalar is not None
            ):
                return format_llvm_const_scalar(ety.base, sym.const_scalar), ety.base

            ptr = self._emit_lval_ptr(expr)
            # Passing an array / sub-array decays to its element pointer (no load)
            if ety.is_array:
                return ptr, ety.base

            res = self._new_tmp()
            self._emit(f"{res} = load {llvm_base_type(ety.base)}, ptr {ptr}")
            return res, ety.base

        if isinstance(expr, CallExpr):
            fn_sym: Symbol = expr.symbol
            assert fn_sym is not None
            if fn_sym.is_builtin:
                self._used_builtins.add(fn_sym.name)

            arg_parts: list[str] = []
            for arg_expr, ptype in zip(expr.args, fn_sym.param_types):
                if ptype.is_array:
                    assert isinstance(arg_expr, LVal)
                    ptr = self._emit_lval_ptr(arg_expr)
                    arg_parts.append(f"ptr {ptr}")
                else:
                    val, src_ty = self._emit_expr(arg_expr)
                    val = self._convert(val, src_ty, ptype.base)
                    arg_parts.append(f"{llvm_base_type(ptype.base)} {val}")

            ret_base = fn_sym.sym_type.base
            args_str = ", ".join(arg_parts)
            if ret_base == BaseType.VOID:
                self._emit(f"call void {fn_sym.ir_name}({args_str})")
                return "", BaseType.VOID
            res = self._new_tmp()
            self._emit(f"{res} = call {llvm_base_type(ret_base)} {fn_sym.ir_name}({args_str})")
            return res, ret_base

        if isinstance(expr, UnaryExpr):
            if expr.op == Operator.NOT:
                val, ty = self._emit_expr(expr.operand)
                cmp = self._new_tmp()
                if ty == BaseType.INT:
                    self._emit(f"{cmp} = icmp eq i32 {val}, 0")
                else:
                    self._emit(f"{cmp} = fcmp oeq float {val}, 0.0")
                res = self._new_tmp()
                self._emit(f"{res} = zext i1 {cmp} to i32")
                return res, BaseType.INT

            # Special-case `-2147483648` literal cleanly
            if expr.op == Operator.NEG and isinstance(expr.operand, IntLiteral):
                return str(to_i32(-expr.operand.value)), BaseType.INT

            val, ty = self._emit_expr(expr.operand)
            if expr.op == Operator.POS:
                return val, ty
            if expr.op == Operator.NEG:
                res = self._new_tmp()
                if ty == BaseType.INT:
                    self._emit(f"{res} = sub i32 0, {val}")
                else:
                    self._emit(f"{res} = fneg float {val}")
                return res, ty

        if isinstance(expr, BinaryExpr):
            if expr.op in (
                Operator.LT,
                Operator.LE,
                Operator.GT,
                Operator.GE,
                Operator.EQ,
                Operator.NE,
            ):
                cmp_i1 = self._emit_compare_i1(expr)
                res = self._new_tmp()
                self._emit(f"{res} = zext i1 {cmp_i1} to i32")
                return res, BaseType.INT

            if expr.op in (Operator.AND, Operator.OR):
                # Materialize boolean 0/1 with short-circuiting if used as a value
                slot = self._new_var("cond.val")
                self._entry_allocas.append(f"  {slot} = alloca i32")
                t_bb = self._new_label("cond.true")
                f_bb = self._new_label("cond.false")
                e_bb = self._new_label("cond.end")
                self._emit_cond(expr, t_bb, f_bb)
                self._emit_label(t_bb)
                self._emit(f"store i32 1, ptr {slot}")
                self._emit_br(e_bb)
                self._emit_label(f_bb)
                self._emit(f"store i32 0, ptr {slot}")
                self._emit_br(e_bb)
                self._emit_label(e_bb)
                res = self._new_tmp()
                self._emit(f"{res} = load i32, ptr {slot}")
                return res, BaseType.INT

            lval, lty = self._emit_expr(expr.lhs)
            rval, rty = self._emit_expr(expr.rhs)
            is_float = lty == BaseType.FLOAT or rty == BaseType.FLOAT
            if is_float:
                lval = self._convert(lval, lty, BaseType.FLOAT)
                rval = self._convert(rval, rty, BaseType.FLOAT)
                op_name = {
                    Operator.ADD: "fadd",
                    Operator.SUB: "fsub",
                    Operator.MUL: "fmul",
                    Operator.DIV: "fdiv",
                }[expr.op]
                res = self._new_tmp()
                self._emit(f"{res} = {op_name} float {lval}, {rval}")
                return res, BaseType.FLOAT

            op_name = {
                Operator.ADD: "add",
                Operator.SUB: "sub",
                Operator.MUL: "mul",
                Operator.DIV: "sdiv",
                Operator.MOD: "srem",
            }[expr.op]
            res = self._new_tmp()
            self._emit(f"{res} = {op_name} i32 {lval}, {rval}")
            return res, BaseType.INT

        raise ValueError(f"Unsupported expression node in IRGen: {expr}")


def generate_llvm_ir(comp_unit: CompUnit) -> str:
    """Generate textual LLVM IR (.ll) for a semantically valid CompUnit."""
    return LLVMIRGenerator().generate(comp_unit)
