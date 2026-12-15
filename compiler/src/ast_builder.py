"""Convert ANTLR4 SysY2022 ParseTree into semantic AST nodes (Task 4.3)."""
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
    Decl,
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
from .errors import ERR_LEXICAL, ErrorReporter, SourcePos
from .generated.SysYParser import SysYParser
from .generated.SysYVisitor import SysYVisitor
from .lexer import parse_float_literal, parse_int_literal


_BINARY_OP_MAP: dict[int, Operator] = {
    SysYParser.PLUS: Operator.ADD,
    SysYParser.MINUS: Operator.SUB,
    SysYParser.MUL: Operator.MUL,
    SysYParser.DIV: Operator.DIV,
    SysYParser.MOD: Operator.MOD,
    SysYParser.LT: Operator.LT,
    SysYParser.LE: Operator.LE,
    SysYParser.GT: Operator.GT,
    SysYParser.GE: Operator.GE,
    SysYParser.EQ: Operator.EQ,
    SysYParser.NE: Operator.NE,
    SysYParser.AND: Operator.AND,
    SysYParser.OR: Operator.OR,
}


def _pos(ctx: Any) -> SourcePos:
    tok = ctx.start
    return SourcePos(line=tok.line, column=tok.column + 1)


def _base_type(text: str) -> BaseType:
    if text == "int":
        return BaseType.INT
    if text == "float":
        return BaseType.FLOAT
    if text == "void":
        return BaseType.VOID
    return BaseType.UNKNOWN


class AstBuilder(SysYVisitor):
    """ANTLR4 visitor that constructs a clean semantic AST."""

    def __init__(self, reporter: ErrorReporter) -> None:
        super().__init__()
        self._reporter = reporter

    # ---------- Compilation Unit & Declarations ----------

    def visitCompUnit(self, ctx: SysYParser.CompUnitContext) -> CompUnit:
        items: list[Decl | FuncDef] = []
        for child in ctx.children[:-1]:  # exclude trailing EOF
            node = self.visit(child)
            if node is not None:
                items.append(node)
        return CompUnit(pos=_pos(ctx), items=items)

    def visitDecl(self, ctx: SysYParser.DeclContext) -> VarDecl:
        if ctx.constDecl() is not None:
            return self.visit(ctx.constDecl())
        return self.visit(ctx.varDecl())

    def visitConstDecl(self, ctx: SysYParser.ConstDeclContext) -> VarDecl:
        btype = _base_type(ctx.bType().getText())
        defs = [self._build_const_def(d, btype) for d in ctx.constDef()]
        return VarDecl(pos=_pos(ctx), base_type=btype, is_const=True, defs=defs)

    def _build_const_def(
        self, ctx: SysYParser.ConstDefContext, btype: BaseType
    ) -> VarDef:
        name = ctx.IDENT().getText()
        dims = [self.visit(ce) for ce in ctx.constExp()]
        init = self.visit(ctx.constInitVal())
        return VarDef(
            pos=_pos(ctx),
            name=name,
            dims=dims,
            init=init,
            is_const=True,
            base_type=btype,
        )

    def visitScalarConstInit(self, ctx: SysYParser.ScalarConstInitContext) -> InitVal:
        return InitVal(pos=_pos(ctx), expr=self.visit(ctx.constExp()))

    def visitListConstInit(self, ctx: SysYParser.ListConstInitContext) -> InitVal:
        items = [self.visit(child) for child in ctx.constInitVal()]
        return InitVal(pos=_pos(ctx), items=items)

    def visitVarDecl(self, ctx: SysYParser.VarDeclContext) -> VarDecl:
        btype = _base_type(ctx.bType().getText())
        defs = [self._build_var_def(d, btype) for d in ctx.varDef()]
        return VarDecl(pos=_pos(ctx), base_type=btype, is_const=False, defs=defs)

    def _build_var_def(
        self, ctx: SysYParser.VarDefContext, btype: BaseType
    ) -> VarDef:
        name = ctx.IDENT().getText()
        dims = [self.visit(ce) for ce in ctx.constExp()]
        init = self.visit(ctx.initVal()) if ctx.initVal() is not None else None
        return VarDef(
            pos=_pos(ctx),
            name=name,
            dims=dims,
            init=init,
            is_const=False,
            base_type=btype,
        )

    def visitScalarInit(self, ctx: SysYParser.ScalarInitContext) -> InitVal:
        return InitVal(pos=_pos(ctx), expr=self.visit(ctx.exp()))

    def visitListInit(self, ctx: SysYParser.ListInitContext) -> InitVal:
        items = [self.visit(child) for child in ctx.initVal()]
        return InitVal(pos=_pos(ctx), items=items)

    # ---------- Functions ----------

    def visitFuncDef(self, ctx: SysYParser.FuncDefContext) -> FuncDef:
        ret_type = _base_type(ctx.funcType().getText())
        name = ctx.IDENT().getText()
        params = self.visit(ctx.funcFParams()) if ctx.funcFParams() is not None else []
        body = self.visit(ctx.block())
        return FuncDef(
            pos=_pos(ctx),
            return_type=ret_type,
            name=name,
            params=params,
            body=body,
        )

    def visitFuncFParams(self, ctx: SysYParser.FuncFParamsContext) -> list[FuncParam]:
        return [self.visit(p) for p in ctx.funcFParam()]

    def visitFuncFParam(self, ctx: SysYParser.FuncFParamContext) -> FuncParam:
        btype = _base_type(ctx.bType().getText())
        name = ctx.IDENT().getText()
        is_array = len(ctx.LBRACK()) > 0
        dims = [self.visit(e) for e in ctx.exp()] if is_array else []
        return FuncParam(
            pos=_pos(ctx),
            base_type=btype,
            name=name,
            is_array=is_array,
            dims=dims,
        )

    # ---------- Blocks & Statements ----------

    def visitBlock(self, ctx: SysYParser.BlockContext) -> Block:
        items = [self.visit(bi) for bi in ctx.blockItem()]
        return Block(pos=_pos(ctx), items=items)

    def visitBlockItem(self, ctx: SysYParser.BlockItemContext) -> Decl | Stmt:
        if ctx.decl() is not None:
            return self.visit(ctx.decl())
        return self.visit(ctx.stmt())

    def visitAssignStmt(self, ctx: SysYParser.AssignStmtContext) -> AssignStmt:
        return AssignStmt(
            pos=_pos(ctx),
            target=self.visit(ctx.lVal()),
            value=self.visit(ctx.exp()),
        )

    def visitExprStmt(self, ctx: SysYParser.ExprStmtContext) -> ExprStmt:
        expr = self.visit(ctx.exp()) if ctx.exp() is not None else None
        return ExprStmt(pos=_pos(ctx), expr=expr)

    def visitBlockStmt(self, ctx: SysYParser.BlockStmtContext) -> Block:
        return self.visit(ctx.block())

    def visitIfStmt(self, ctx: SysYParser.IfStmtContext) -> IfStmt:
        stmts = ctx.stmt()
        then_branch = self.visit(stmts[0])
        else_branch = self.visit(stmts[1]) if len(stmts) > 1 else None
        return IfStmt(
            pos=_pos(ctx),
            cond=self.visit(ctx.cond()),
            then_branch=then_branch,
            else_branch=else_branch,
        )

    def visitWhileStmt(self, ctx: SysYParser.WhileStmtContext) -> WhileStmt:
        return WhileStmt(
            pos=_pos(ctx),
            cond=self.visit(ctx.cond()),
            body=self.visit(ctx.stmt()),
        )

    def visitBreakStmt(self, ctx: SysYParser.BreakStmtContext) -> BreakStmt:
        return BreakStmt(pos=_pos(ctx))

    def visitContinueStmt(self, ctx: SysYParser.ContinueStmtContext) -> ContinueStmt:
        return ContinueStmt(pos=_pos(ctx))

    def visitReturnStmt(self, ctx: SysYParser.ReturnStmtContext) -> ReturnStmt:
        val = self.visit(ctx.exp()) if ctx.exp() is not None else None
        return ReturnStmt(pos=_pos(ctx), value=val)

    # ---------- Expressions & Conditions ----------

    def visitExp(self, ctx: SysYParser.ExpContext) -> Expr:
        return self.visit(ctx.addExp())

    def visitConstExp(self, ctx: SysYParser.ConstExpContext) -> Expr:
        return self.visit(ctx.addExp())

    def visitCond(self, ctx: SysYParser.CondContext) -> Expr:
        return self.visit(ctx.lOrExp())

    def visitLVal(self, ctx: SysYParser.LValContext) -> LVal:
        name = ctx.IDENT().getText()
        indices = [self.visit(e) for e in ctx.exp()]
        return LVal(pos=_pos(ctx), name=name, indices=indices)

    def visitParenExpr(self, ctx: SysYParser.ParenExprContext) -> Expr:
        return self.visit(ctx.exp())

    def visitLValExpr(self, ctx: SysYParser.LValExprContext) -> LVal:
        return self.visit(ctx.lVal())

    def visitNumberExpr(self, ctx: SysYParser.NumberExprContext) -> Expr:
        return self.visit(ctx.number())

    def visitIntNumber(self, ctx: SysYParser.IntNumberContext) -> IntLiteral:
        text = ctx.INT_CONST().getText()
        pos = _pos(ctx)
        try:
            value, base = parse_int_literal(text)
        except (ValueError, OverflowError) as exc:
            self._reporter.report(ERR_LEXICAL, pos.line, str(exc), pos.column)
            value, base = 0, 10
        return IntLiteral(pos=pos, text=text, value=value, base=base)

    def visitFloatNumber(self, ctx: SysYParser.FloatNumberContext) -> FloatLiteral:
        text = ctx.FLOAT_CONST().getText()
        pos = _pos(ctx)
        try:
            value, base = parse_float_literal(text)
        except (ValueError, OverflowError) as exc:
            self._reporter.report(ERR_LEXICAL, pos.line, str(exc), pos.column)
            value, base = 0.0, 10
        return FloatLiteral(pos=pos, text=text, value=value, base=base)

    def visitPrimaryUnary(self, ctx: SysYParser.PrimaryUnaryContext) -> Expr:
        return self.visit(ctx.primaryExp())

    def visitCallUnary(self, ctx: SysYParser.CallUnaryContext) -> CallExpr:
        callee = ctx.IDENT().getText()
        args = self.visit(ctx.funcRParams()) if ctx.funcRParams() is not None else []
        return CallExpr(pos=_pos(ctx), callee=callee, args=args)

    def visitFuncRParams(self, ctx: SysYParser.FuncRParamsContext) -> list[Expr]:
        return [self.visit(e) for e in ctx.exp()]

    def visitOpUnary(self, ctx: SysYParser.OpUnaryContext) -> UnaryExpr:
        op_text = ctx.unaryOp().getText()
        op = {"+": Operator.POS, "-": Operator.NEG, "!": Operator.NOT}[op_text]
        return UnaryExpr(pos=_pos(ctx), op=op, operand=self.visit(ctx.unaryExp()))

    def visitMulSingle(self, ctx: SysYParser.MulSingleContext) -> Expr:
        return self.visit(ctx.unaryExp())

    def visitMulBinary(self, ctx: SysYParser.MulBinaryContext) -> BinaryExpr:
        return BinaryExpr(
            pos=_pos(ctx),
            op=_BINARY_OP_MAP[ctx.op.type],
            lhs=self.visit(ctx.mulExp()),
            rhs=self.visit(ctx.unaryExp()),
        )

    def visitAddSingle(self, ctx: SysYParser.AddSingleContext) -> Expr:
        return self.visit(ctx.mulExp())

    def visitAddBinary(self, ctx: SysYParser.AddBinaryContext) -> BinaryExpr:
        return BinaryExpr(
            pos=_pos(ctx),
            op=_BINARY_OP_MAP[ctx.op.type],
            lhs=self.visit(ctx.addExp()),
            rhs=self.visit(ctx.mulExp()),
        )

    def visitCondRel(self, ctx: SysYParser.CondRelContext) -> Expr:
        return self.visit(ctx.relExp())

    def visitCondNot(self, ctx: SysYParser.CondNotContext) -> UnaryExpr:
        return UnaryExpr(
            pos=_pos(ctx),
            op=Operator.NOT,
            operand=self.visit(ctx.condAtom()),
        )

    def visitCondParen(self, ctx: SysYParser.CondParenContext) -> Expr:
        return self.visit(ctx.cond())

    def visitRelSingle(self, ctx: SysYParser.RelSingleContext) -> Expr:
        return self.visit(ctx.addExp())

    def visitRelBinary(self, ctx: SysYParser.RelBinaryContext) -> BinaryExpr:
        return BinaryExpr(
            pos=_pos(ctx),
            op=_BINARY_OP_MAP[ctx.op.type],
            lhs=self.visit(ctx.relExp()),
            rhs=self.visit(ctx.addExp()),
        )

    def visitEqSingle(self, ctx: SysYParser.EqSingleContext) -> Expr:
        return self.visit(ctx.condAtom())

    def visitEqBinary(self, ctx: SysYParser.EqBinaryContext) -> BinaryExpr:
        return BinaryExpr(
            pos=_pos(ctx),
            op=_BINARY_OP_MAP[ctx.op.type],
            lhs=self.visit(ctx.eqExp()),
            rhs=self.visit(ctx.condAtom()),
        )

    def visitLAndSingle(self, ctx: SysYParser.LAndSingleContext) -> Expr:
        return self.visit(ctx.eqExp())

    def visitLAndBinary(self, ctx: SysYParser.LAndBinaryContext) -> BinaryExpr:
        return BinaryExpr(
            pos=_pos(ctx),
            op=Operator.AND,
            lhs=self.visit(ctx.lAndExp()),
            rhs=self.visit(ctx.eqExp()),
        )

    def visitLOrSingle(self, ctx: SysYParser.LOrSingleContext) -> Expr:
        return self.visit(ctx.lAndExp())

    def visitLOrBinary(self, ctx: SysYParser.LOrBinaryContext) -> BinaryExpr:
        return BinaryExpr(
            pos=_pos(ctx),
            op=Operator.OR,
            lhs=self.visit(ctx.lOrExp()),
            rhs=self.visit(ctx.lAndExp()),
        )
