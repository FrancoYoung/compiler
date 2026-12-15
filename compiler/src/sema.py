"""SysY2022 semantic analyzer: symbol resolution, 13-class static checks, const eval (Task 4.4)."""
from __future__ import annotations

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
    FuncParam,
    IfStmt,
    InitVal,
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
from .errors import (
    ERR_ARG_MISMATCH,
    ERR_ASSIGN_OR_TYPE,
    ERR_INDEX_NON_ARRAY,
    ERR_INVALID_FUNC_USE,
    ERR_NON_INT_INDEX,
    ERR_OPERAND_MISMATCH,
    ERR_REDEF_FUNC,
    ERR_REDEF_VAR,
    ERR_RETURN_MISMATCH,
    ERR_STATIC_CONSTRAINT,
    ERR_UNDEF_FUNC,
    ERR_UNDEF_VAR,
    ERR_VAR_AS_FUNC,
    ErrorReporter,
)
from .symtab import (
    TYPE_FLOAT,
    TYPE_INT,
    TYPE_UNKNOWN,
    TYPE_VOID,
    ScopeStack,
    Symbol,
    SymbolKind,
    Type,
    c_div_i32,
    c_mod_i32,
    can_assign_scalar,
    matches_param_type,
    to_f32,
    to_i32,
)


class SemanticAnalyzer:
    """Walks the AST to resolve symbols, check all 13 static rules, and fold constants."""

    def __init__(self, reporter: ErrorReporter | None = None) -> None:
        self.reporter = reporter if reporter is not None else ErrorReporter()
        self.scopes = ScopeStack()
        self.scopes.register_builtins()
        self._current_func: FuncDef | None = None
        self._loop_depth: int = 0

    def analyze(self, comp_unit: CompUnit) -> ScopeStack:
        for item in comp_unit.items:
            if isinstance(item, VarDecl):
                self._check_var_decl(item, is_global=True)
            elif isinstance(item, FuncDef):
                self._check_func_def(item)
        return self.scopes

    # ============================================================
    # Declarations & Initializers
    # ============================================================

    def _eval_dim_expr(self, expr: Expr) -> int | None:
        """Evaluate a dimension expression; must be a positive compile-time int constant."""
        ty = self._check_expr(expr, in_cond=False)
        if ty.is_unknown:
            return None
        if not ty.is_int or expr.const_val is None:
            self.reporter.report(
                ERR_STATIC_CONSTRAINT,
                expr.pos.line,
                "array dimension must be a compile-time integer constant.",
                expr.pos.column,
            )
            return None
        val = int(expr.const_val)
        if val <= 0:
            self.reporter.report(
                ERR_STATIC_CONSTRAINT,
                expr.pos.line,
                f"array dimension must be positive, got {val}.",
                expr.pos.column,
            )
            return None
        return val

    def _check_var_decl(self, decl: VarDecl, is_global: bool) -> None:
        for vdef in decl.defs:
            self._check_var_def(vdef, is_global=is_global)

    def _check_var_def(self, vdef: VarDef, is_global: bool) -> None:
        dims: list[int] = []
        dims_ok = True
        for dim_expr in vdef.dims:
            d = self._eval_dim_expr(dim_expr)
            if d is None:
                dims_ok = False
                dims.append(1)
            else:
                dims.append(d)

        var_type = Type(
            base=vdef.base_type,
            dims=tuple(dims),
            is_const=vdef.is_const,
        )
        sym = Symbol(
            name=vdef.name,
            kind=SymbolKind.CONST if vdef.is_const else SymbolKind.VAR,
            sym_type=var_type,
            pos=vdef.pos,
            is_global=is_global,
        )

        # Evaluate initializer BEFORE or AFTER declaration?
        # In SysY/C, check initializer first (or declare first for error recovery),
        # here we check duplicate declaration right away.
        if not self.scopes.declare(sym):
            self.reporter.report(
                ERR_REDEF_VAR,
                vdef.pos.line,
                f'redefined variable "{vdef.name}".',
                vdef.pos.column,
            )
            # Still inspect initializer to catch additional errors if present
            if vdef.init is not None:
                self._check_init_ignoring_store(vdef.init, var_type, is_global or vdef.is_const)
            return

        vdef.symbol = sym

        if vdef.init is None:
            if vdef.is_const:
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    vdef.pos.line,
                    f'const variable "{vdef.name}" must be initialized.',
                    vdef.pos.column,
                )
            elif is_global:
                if var_type.is_scalar:
                    sym.flat_init = [0 if var_type.base == BaseType.INT else 0.0]
                elif dims_ok:
                    zero = 0 if var_type.base == BaseType.INT else 0.0
                    sym.flat_init = [zero] * var_type.total_elements
            return

        must_be_const = vdef.is_const or is_global
        if var_type.is_scalar:
            if vdef.init.is_list:
                self.reporter.report(
                    ERR_ASSIGN_OR_TYPE,
                    vdef.init.pos.line,
                    f'cannot initialize scalar "{vdef.name}" with an initializer list.',
                    vdef.init.pos.column,
                )
                return
            assert vdef.init.expr is not None
            init_ty = self._check_expr(vdef.init.expr, in_cond=False)
            if not init_ty.is_unknown and not can_assign_scalar(init_ty, var_type.base):
                self.reporter.report(
                    ERR_ASSIGN_OR_TYPE,
                    vdef.init.pos.line,
                    f'cannot initialize scalar "{vdef.name}" with type "{init_ty.format()}".',
                    vdef.init.pos.column,
                )
                return
            if must_be_const:
                if vdef.init.expr.const_val is None:
                    self.reporter.report(
                        ERR_STATIC_CONSTRAINT,
                        vdef.init.pos.line,
                        f'initializer for {"const" if vdef.is_const else "global"} "{vdef.name}" must be a constant expression.',
                        vdef.init.pos.column,
                    )
                    return
                cval = (
                    to_i32(vdef.init.expr.const_val)
                    if var_type.base == BaseType.INT
                    else to_f32(vdef.init.expr.const_val)
                )
                sym.flat_init = [cval]
                if vdef.is_const:
                    sym.const_scalar = cval
            else:
                sym.flat_init = [vdef.init.expr]
        else:
            if not vdef.init.is_list:
                self.reporter.report(
                    ERR_ASSIGN_OR_TYPE,
                    vdef.init.pos.line,
                    f'array "{vdef.name}" must be initialized with a brace-enclosed list.',
                    vdef.init.pos.column,
                )
                return
            if not dims_ok:
                return
            flat = self._flatten_array_init(
                vdef.init,
                tuple(dims),
                vdef.base_type,
                must_be_const=must_be_const,
            )
            if flat is not None:
                sym.flat_init = flat
                if vdef.is_const:
                    sym.const_array = [
                        to_i32(v) if var_type.base == BaseType.INT else to_f32(v)
                        for v in flat
                    ]

    def _check_init_ignoring_store(self, init: InitVal, ty: Type, must_be_const: bool) -> None:
        if init.is_list and init.items is not None:
            for item in init.items:
                self._check_init_ignoring_store(item, ty, must_be_const)
        elif init.expr is not None:
            self._check_expr(init.expr, in_cond=False)

    def _flatten_array_init(
        self,
        init: InitVal,
        dims: tuple[int, ...],
        base: BaseType,
        must_be_const: bool,
    ) -> list[Any] | None:
        """Flatten a SysY2022 nested initializer list into row-major order with zero padding."""
        assert init.is_list and init.items is not None
        total = 1
        for d in dims:
            total *= d
        zero: int | float = 0 if base == BaseType.INT else 0.0

        # Precompute suffix sub-array sizes (excluding the full array itself)
        sub_specs: list[tuple[int, tuple[int, ...]]] = []
        for idx in range(1, len(dims)):
            sub_dims = dims[idx:]
            sz = 1
            for d in sub_dims:
                sz *= d
            sub_specs.append((sz, sub_dims))

        out: list[Any] = []
        ok = True

        for item in init.items:
            if not item.is_list:
                assert item.expr is not None
                ety = self._check_expr(item.expr, in_cond=False)
                if not ety.is_unknown and not can_assign_scalar(ety, base):
                    self.reporter.report(
                        ERR_ASSIGN_OR_TYPE,
                        item.pos.line,
                        f'cannot initialize array element of type "{base.value}" with "{ety.format()}".',
                        item.pos.column,
                    )
                    ok = False
                    out.append(zero)
                    continue
                if must_be_const:
                    if item.expr.const_val is None:
                        self.reporter.report(
                            ERR_STATIC_CONSTRAINT,
                            item.pos.line,
                            "array initializer element must be a constant expression.",
                            item.pos.column,
                        )
                        ok = False
                        out.append(zero)
                    else:
                        cval = to_i32(item.expr.const_val) if base == BaseType.INT else to_f32(item.expr.const_val)
                        out.append(cval)
                else:
                    if item.expr.const_val is not None:
                        cval = to_i32(item.expr.const_val) if base == BaseType.INT else to_f32(item.expr.const_val)
                        out.append(cval)
                    else:
                        out.append(item.expr)
            else:
                if len(dims) == 1:
                    self.reporter.report(
                        ERR_STATIC_CONSTRAINT,
                        item.pos.line,
                        "excess nested braces in 1D array initializer.",
                        item.pos.column,
                    )
                    ok = False
                    continue
                # Find the largest sub-array aligned at current position len(out)
                matched_sub: tuple[int, tuple[int, ...]] | None = None
                cur_pos = len(out)
                for sub_sz, sub_dims in sub_specs:
                    if cur_pos % sub_sz == 0:
                        matched_sub = (sub_sz, sub_dims)
                        break
                if matched_sub is None:
                    self.reporter.report(
                        ERR_STATIC_CONSTRAINT,
                        item.pos.line,
                        "nested initializer list is not aligned to any sub-array boundary.",
                        item.pos.column,
                    )
                    ok = False
                    continue
                _, sub_dims = matched_sub
                sub_flat = self._flatten_array_init(item, sub_dims, base, must_be_const)
                if sub_flat is None:
                    ok = False
                else:
                    out.extend(sub_flat)

        if len(out) > total:
            self.reporter.report(
                ERR_STATIC_CONSTRAINT,
                init.pos.line,
                f"too many elements in array initializer (expected at most {total}, got {len(out)}).",
                init.pos.column,
            )
            return None

        if len(out) < total:
            out.extend([zero] * (total - len(out)))
        return out if ok else None

    # ============================================================
    # Functions & Blocks
    # ============================================================

    def _check_func_def(self, func: FuncDef) -> None:
        param_types: list[Type] = []
        for param in func.params:
            if param.is_array:
                trailing: list[int | None] = [None]
                for dim_expr in param.dims:
                    d = self._eval_dim_expr(dim_expr)
                    trailing.append(d if d is not None else 1)
                param_types.append(Type(base=param.base_type, dims=tuple(trailing)))
            else:
                param_types.append(Type(base=param.base_type))

        ret_type = Type(base=func.return_type)
        fn_sym = Symbol(
            name=func.name,
            kind=SymbolKind.FUNC,
            sym_type=ret_type,
            pos=func.pos,
            is_global=True,
            param_types=param_types,
            ir_name=f"@{func.name}",
        )

        if not self.scopes.declare(fn_sym):
            self.reporter.report(
                ERR_REDEF_FUNC,
                func.pos.line,
                f'redefined function "{func.name}".',
                func.pos.column,
            )
        func.symbol = fn_sym

        prev_func = self._current_func
        self._current_func = func

        # Function parameters live in the same scope as the function body's outermost block
        self.scopes.push_scope()
        for param, ptype in zip(func.params, param_types):
            psym = Symbol(
                name=param.name,
                kind=SymbolKind.PARAM,
                sym_type=ptype,
                pos=param.pos,
                is_global=False,
                is_ptr_param=ptype.is_array,
            )
            if not self.scopes.declare(psym):
                self.reporter.report(
                    ERR_REDEF_VAR,
                    param.pos.line,
                    f'redefined parameter "{param.name}".',
                    param.pos.column,
                )
            else:
                param.symbol = psym

        self._check_block_items(func.body)
        self.scopes.pop_scope()
        self._current_func = prev_func

    def _check_block_items(self, block: Block) -> None:
        for item in block.items:
            if isinstance(item, VarDecl):
                self._check_var_decl(item, is_global=False)
            else:
                self._check_stmt(item)

    def _check_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, Block):
            self.scopes.push_scope()
            self._check_block_items(stmt)
            self.scopes.pop_scope()
            return

        if isinstance(stmt, AssignStmt):
            lhs_ty = self._check_lval(stmt.target, for_write=True)
            rhs_ty = self._check_expr(stmt.value, in_cond=False)
            if lhs_ty.is_unknown or rhs_ty.is_unknown:
                return
            if lhs_ty.is_array:
                self.reporter.report(
                    ERR_ASSIGN_OR_TYPE,
                    stmt.target.pos.line,
                    f'cannot assign to array "{stmt.target.name}".',
                    stmt.target.pos.column,
                )
                return
            if lhs_ty.is_const:
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    stmt.target.pos.line,
                    f'cannot modify const variable "{stmt.target.name}".',
                    stmt.target.pos.column,
                )
                return
            if not can_assign_scalar(rhs_ty, lhs_ty.base):
                self.reporter.report(
                    ERR_ASSIGN_OR_TYPE,
                    stmt.value.pos.line,
                    f'cannot assign type "{rhs_ty.format()}" to "{lhs_ty.format()}".',
                    stmt.value.pos.column,
                )
            return

        if isinstance(stmt, ExprStmt):
            if stmt.expr is not None:
                self._check_expr(stmt.expr, in_cond=False)
            return

        if isinstance(stmt, IfStmt):
            cond_ty = self._check_expr(stmt.cond, in_cond=True)
            if not cond_ty.is_unknown and not cond_ty.is_numeric:
                self.reporter.report(
                    ERR_OPERAND_MISMATCH,
                    stmt.cond.pos.line,
                    f'condition expression must be numeric, got "{cond_ty.format()}".',
                    stmt.cond.pos.column,
                )
            self._check_stmt(stmt.then_branch)
            if stmt.else_branch is not None:
                self._check_stmt(stmt.else_branch)
            return

        if isinstance(stmt, WhileStmt):
            cond_ty = self._check_expr(stmt.cond, in_cond=True)
            if not cond_ty.is_unknown and not cond_ty.is_numeric:
                self.reporter.report(
                    ERR_OPERAND_MISMATCH,
                    stmt.cond.pos.line,
                    f'while condition must be numeric, got "{cond_ty.format()}".',
                    stmt.cond.pos.column,
                )
            self._loop_depth += 1
            self._check_stmt(stmt.body)
            self._loop_depth -= 1
            return

        if isinstance(stmt, BreakStmt):
            if self._loop_depth <= 0:
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    stmt.pos.line,
                    '"break" statement not within a loop.',
                    stmt.pos.column,
                )
            return

        if isinstance(stmt, ContinueStmt):
            if self._loop_depth <= 0:
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    stmt.pos.line,
                    '"continue" statement not within a loop.',
                    stmt.pos.column,
                )
            return

        if isinstance(stmt, ReturnStmt):
            assert self._current_func is not None
            expected = self._current_func.return_type
            if expected == BaseType.VOID:
                if stmt.value is not None:
                    self._check_expr(stmt.value, in_cond=False)
                    self.reporter.report(
                        ERR_RETURN_MISMATCH,
                        stmt.pos.line,
                        "void function returns a value.",
                        stmt.pos.column,
                    )
            else:
                if stmt.value is None:
                    self.reporter.report(
                        ERR_RETURN_MISMATCH,
                        stmt.pos.line,
                        f'non-void function "{self._current_func.name}" must return a value.',
                        stmt.pos.column,
                    )
                else:
                    val_ty = self._check_expr(stmt.value, in_cond=False)
                    if not val_ty.is_unknown and not can_assign_scalar(val_ty, expected):
                        self.reporter.report(
                            ERR_RETURN_MISMATCH,
                            stmt.pos.line,
                            f'return type "{val_ty.format()}" incompatible with "{expected.value}".',
                            stmt.pos.column,
                        )

    # ============================================================
    # Expressions & Compile-Time Constant Folding
    # ============================================================

    def _check_lval(self, lval: LVal, for_write: bool) -> Type:
        sym = self.scopes.lookup(lval.name)
        if sym is None:
            self.reporter.report(
                ERR_UNDEF_VAR,
                lval.pos.line,
                f'undefined variable "{lval.name}".',
                lval.pos.column,
            )
            lval.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        if sym.kind == SymbolKind.FUNC:
            self.reporter.report(
                ERR_INVALID_FUNC_USE,
                lval.pos.line,
                f'invalid use of function "{lval.name}".',
                lval.pos.column,
            )
            lval.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        lval.symbol = sym

        # Validate every subscript expression
        idx_const_vals: list[int] = []
        all_idx_const = True
        for idx_expr in lval.indices:
            idx_ty = self._check_expr(idx_expr, in_cond=False)
            if not idx_ty.is_unknown and not idx_ty.is_int:
                label = (
                    f'"{idx_expr.text}"'
                    if isinstance(idx_expr, (FloatLiteral, IntLiteral))
                    else f'type "{idx_ty.format()}"'
                )
                self.reporter.report(
                    ERR_NON_INT_INDEX,
                    idx_expr.pos.line,
                    f"{label} is not an integer.",
                    idx_expr.pos.column,
                )
                all_idx_const = False
            elif idx_expr.const_val is not None and idx_ty.is_int:
                idx_const_vals.append(int(idx_expr.const_val))
            else:
                all_idx_const = False

        if len(lval.indices) > sym.sym_type.rank:
            self.reporter.report(
                ERR_INDEX_NON_ARRAY,
                lval.pos.line,
                f'"{lval.name}" is not an array of rank >= {len(lval.indices)}.',
                lval.pos.column,
            )
            lval.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        res_type = sym.sym_type.subscript(len(lval.indices))
        lval.inferred_type = res_type

        # Compile-time constant propagation for const variables / const arrays (read context)
        if not for_write and sym.kind == SymbolKind.CONST and res_type.is_scalar:
            if sym.sym_type.is_scalar and sym.const_scalar is not None:
                lval.const_val = sym.const_scalar
            elif (
                sym.sym_type.is_array
                and sym.const_array is not None
                and all_idx_const
                and len(idx_const_vals) == sym.sym_type.rank
            ):
                # Compute row-major flat offset if in-bounds
                offset = 0
                in_bounds = True
                for idx_val, dim in zip(idx_const_vals, sym.sym_type.dims):
                    assert dim is not None
                    if idx_val < 0 or idx_val >= dim:
                        in_bounds = False
                        break
                    offset = offset * dim + idx_val
                if in_bounds:
                    lval.const_val = sym.const_array[offset]

        return res_type

    def _check_expr(self, expr: Expr, in_cond: bool, under_neg: bool = False) -> Type:
        if isinstance(expr, IntLiteral):
            # Signed 32-bit max is 2147483647; 2147483648 is only valid directly under unary '-'
            if expr.value > 0x7FFFFFFF and not (under_neg and expr.value == 0x80000000):
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    expr.pos.line,
                    f'integer literal "{expr.text}" exceeds signed 32-bit range.',
                    expr.pos.column,
                )
            expr.inferred_type = TYPE_INT
            expr.const_val = expr.value if under_neg else to_i32(expr.value)
            return TYPE_INT

        if isinstance(expr, FloatLiteral):
            expr.inferred_type = TYPE_FLOAT
            expr.const_val = to_f32(expr.value)
            return TYPE_FLOAT

        if isinstance(expr, LVal):
            return self._check_lval(expr, for_write=False)

        if isinstance(expr, CallExpr):
            return self._check_call(expr)

        if isinstance(expr, UnaryExpr):
            if expr.op == Operator.NOT and not in_cond:
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    expr.pos.line,
                    'logical NOT "!" can only be used in condition expressions.',
                    expr.pos.column,
                )
            is_neg_int_lit = expr.op == Operator.NEG and isinstance(expr.operand, IntLiteral)
            op_ty = self._check_expr(
                expr.operand,
                in_cond=in_cond if expr.op == Operator.NOT else False,
                under_neg=is_neg_int_lit,
            )
            if op_ty.is_unknown:
                expr.inferred_type = TYPE_UNKNOWN
                return TYPE_UNKNOWN
            if not op_ty.is_numeric:
                msg = (
                    "void value used as operand."
                    if op_ty.is_void
                    else f'invalid operand type "{op_ty.format()}" for unary "{expr.op.value}".'
                )
                self.reporter.report(ERR_OPERAND_MISMATCH, expr.pos.line, msg, expr.pos.column)
                expr.inferred_type = TYPE_UNKNOWN
                return TYPE_UNKNOWN

            if expr.op == Operator.NOT:
                expr.inferred_type = TYPE_INT
                if expr.operand.const_val is not None:
                    expr.const_val = 1 if expr.operand.const_val == 0 else 0
                return TYPE_INT

            res_ty = op_ty.without_const()
            expr.inferred_type = res_ty
            if expr.operand.const_val is not None:
                v = expr.operand.const_val
                if expr.op == Operator.POS:
                    expr.const_val = to_i32(v) if res_ty.is_int else to_f32(v)
                elif expr.op == Operator.NEG:
                    expr.const_val = to_i32(-v) if res_ty.is_int else to_f32(-v)
            return res_ty

        if isinstance(expr, BinaryExpr):
            return self._check_binary(expr, in_cond=in_cond)

        expr.inferred_type = TYPE_UNKNOWN
        return TYPE_UNKNOWN

    def _check_call(self, call: CallExpr) -> Type:
        sym = self.scopes.lookup(call.callee)
        if sym is None:
            self.reporter.report(
                ERR_UNDEF_FUNC,
                call.pos.line,
                f'undefined function "{call.callee}".',
                call.pos.column,
            )
            for arg in call.args:
                self._check_expr(arg, in_cond=False)
            call.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        if sym.kind != SymbolKind.FUNC:
            self.reporter.report(
                ERR_VAR_AS_FUNC,
                call.pos.line,
                f'"{call.callee}" is not a function.',
                call.pos.column,
            )
            for arg in call.args:
                self._check_expr(arg, in_cond=False)
            call.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        call.symbol = sym
        arg_types = [self._check_expr(arg, in_cond=False) for arg in call.args]

        if len(arg_types) != len(sym.param_types):
            n = len(sym.param_types)
            unit = "one argument" if n == 1 else f"{n} arguments"
            self.reporter.report(
                ERR_ARG_MISMATCH,
                call.pos.line,
                f'function "{call.callee}" expects {unit}, got {len(arg_types)}.',
                call.pos.column,
            )
        else:
            for idx, (aty, pty) in enumerate(zip(arg_types, sym.param_types)):
                if not matches_param_type(aty, pty):
                    self.reporter.report(
                        ERR_ARG_MISMATCH,
                        call.args[idx].pos.line,
                        f'argument {idx + 1} of "{call.callee}" expects "{pty.format()}", got "{aty.format()}".',
                        call.args[idx].pos.column,
                    )

        call.inferred_type = sym.sym_type
        return sym.sym_type

    def _check_binary(self, expr: BinaryExpr, in_cond: bool) -> Type:
        is_logical = expr.op in (Operator.AND, Operator.OR)
        is_cmp = expr.op in (
            Operator.LT,
            Operator.LE,
            Operator.GT,
            Operator.GE,
            Operator.EQ,
            Operator.NE,
        )
        child_cond = in_cond if (is_logical or is_cmp) else False
        lty = self._check_expr(expr.lhs, in_cond=child_cond)
        rty = self._check_expr(expr.rhs, in_cond=child_cond)

        if lty.is_unknown or rty.is_unknown:
            expr.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        if not lty.is_numeric or not rty.is_numeric:
            if lty.is_void or rty.is_void:
                msg = "void value used as operand."
            else:
                msg = f'invalid operand types "{lty.format()}" and "{rty.format()}" for "{expr.op.value}".'
            self.reporter.report(ERR_OPERAND_MISMATCH, expr.pos.line, msg, expr.pos.column)
            expr.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        if expr.op == Operator.MOD and (not lty.is_int or not rty.is_int):
            self.reporter.report(
                ERR_OPERAND_MISMATCH,
                expr.pos.line,
                'modulo operator "%" requires integer operands.',
                expr.pos.column,
            )
            expr.inferred_type = TYPE_UNKNOWN
            return TYPE_UNKNOWN

        if is_logical or is_cmp:
            res_ty = TYPE_INT
        elif lty.is_float or rty.is_float:
            res_ty = TYPE_FLOAT
        else:
            res_ty = TYPE_INT

        expr.inferred_type = res_ty

        # Compile-time constant folding
        if expr.lhs.const_val is not None and expr.rhs.const_val is not None:
            lv = expr.lhs.const_val
            rv = expr.rhs.const_val
            expr.const_val = self._fold_binary(expr, lv, rv, lty.is_float or rty.is_float)

        return res_ty

    def _fold_binary(
        self,
        expr: BinaryExpr,
        lv: int | float,
        rv: int | float,
        is_float_op: bool,
    ) -> int | float | None:
        op = expr.op
        if op == Operator.AND:
            return 1 if (lv != 0 and rv != 0) else 0
        if op == Operator.OR:
            return 1 if (lv != 0 or rv != 0) else 0

        if is_float_op:
            a = to_f32(lv)
            b = to_f32(rv)
            if op == Operator.ADD:
                return to_f32(a + b)
            if op == Operator.SUB:
                return to_f32(a - b)
            if op == Operator.MUL:
                return to_f32(a * b)
            if op == Operator.DIV:
                if b == 0.0:
                    return None
                return to_f32(a / b)
            if op == Operator.LT:
                return 1 if a < b else 0
            if op == Operator.LE:
                return 1 if a <= b else 0
            if op == Operator.GT:
                return 1 if a > b else 0
            if op == Operator.GE:
                return 1 if a >= b else 0
            if op == Operator.EQ:
                return 1 if a == b else 0
            if op == Operator.NE:
                return 1 if a != b else 0
            return None

        a_i = to_i32(lv)
        b_i = to_i32(rv)
        if op == Operator.ADD:
            return to_i32(a_i + b_i)
        if op == Operator.SUB:
            return to_i32(a_i - b_i)
        if op == Operator.MUL:
            return to_i32(a_i * b_i)
        if op == Operator.DIV:
            if b_i == 0:
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    expr.pos.line,
                    "division by zero in constant expression.",
                    expr.pos.column,
                )
                return None
            return c_div_i32(a_i, b_i)
        if op == Operator.MOD:
            if b_i == 0:
                self.reporter.report(
                    ERR_STATIC_CONSTRAINT,
                    expr.pos.line,
                    "modulo by zero in constant expression.",
                    expr.pos.column,
                )
                return None
            return c_mod_i32(a_i, b_i)
        if op == Operator.LT:
            return 1 if a_i < b_i else 0
        if op == Operator.LE:
            return 1 if a_i <= b_i else 0
        if op == Operator.GT:
            return 1 if a_i > b_i else 0
        if op == Operator.GE:
            return 1 if a_i >= b_i else 0
        if op == Operator.EQ:
            return 1 if a_i == b_i else 0
        if op == Operator.NE:
            return 1 if a_i != b_i else 0
        return None


def analyze(
    comp_unit: CompUnit,
    reporter: ErrorReporter | None = None,
) -> tuple[ScopeStack, ErrorReporter]:
    """Run semantic analysis on a parsed CompUnit AST."""
    analyzer = SemanticAnalyzer(reporter)
    scopes = analyzer.analyze(comp_unit)
    return scopes, analyzer.reporter


def format_symbol_table(scopes: ScopeStack) -> str:
    """Render all declared symbols as a readable table for `--sema` inspection."""
    header = f"{'Scope':<8} {'Kind':<8} {'Name':<20} {'Type':<24} {'Pos'}"
    sep = "-" * 70
    lines = [header, sep]
    for sym in scopes.all_symbols:
        if sym.is_builtin:
            continue
        scope_tag = "global" if sym.is_global else "local"
        if sym.kind == SymbolKind.FUNC:
            params = ", ".join(p.format() for p in sym.param_types)
            ty_str = f"{sym.sym_type.format()}({params})"
        else:
            ty_str = sym.sym_type.format()
        lines.append(
            f"{scope_tag:<8} {sym.kind.value:<8} {sym.name:<20} {ty_str:<24} {sym.pos}"
        )
    return "\n".join(lines)
