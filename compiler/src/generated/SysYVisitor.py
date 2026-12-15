# Generated from compiler/grammar/SysY.g4 by ANTLR 4.13.2
from antlr4 import *
if "." in __name__:
    from .SysYParser import SysYParser
else:
    from SysYParser import SysYParser

# This class defines a complete generic visitor for a parse tree produced by SysYParser.

class SysYVisitor(ParseTreeVisitor):

    # Visit a parse tree produced by SysYParser#compUnit.
    def visitCompUnit(self, ctx:SysYParser.CompUnitContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#decl.
    def visitDecl(self, ctx:SysYParser.DeclContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#constDecl.
    def visitConstDecl(self, ctx:SysYParser.ConstDeclContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#bType.
    def visitBType(self, ctx:SysYParser.BTypeContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#constDef.
    def visitConstDef(self, ctx:SysYParser.ConstDefContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ScalarConstInit.
    def visitScalarConstInit(self, ctx:SysYParser.ScalarConstInitContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ListConstInit.
    def visitListConstInit(self, ctx:SysYParser.ListConstInitContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#varDecl.
    def visitVarDecl(self, ctx:SysYParser.VarDeclContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#varDef.
    def visitVarDef(self, ctx:SysYParser.VarDefContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ScalarInit.
    def visitScalarInit(self, ctx:SysYParser.ScalarInitContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ListInit.
    def visitListInit(self, ctx:SysYParser.ListInitContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#funcDef.
    def visitFuncDef(self, ctx:SysYParser.FuncDefContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#funcType.
    def visitFuncType(self, ctx:SysYParser.FuncTypeContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#funcFParams.
    def visitFuncFParams(self, ctx:SysYParser.FuncFParamsContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#funcFParam.
    def visitFuncFParam(self, ctx:SysYParser.FuncFParamContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#block.
    def visitBlock(self, ctx:SysYParser.BlockContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#blockItem.
    def visitBlockItem(self, ctx:SysYParser.BlockItemContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#AssignStmt.
    def visitAssignStmt(self, ctx:SysYParser.AssignStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ExprStmt.
    def visitExprStmt(self, ctx:SysYParser.ExprStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#BlockStmt.
    def visitBlockStmt(self, ctx:SysYParser.BlockStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#IfStmt.
    def visitIfStmt(self, ctx:SysYParser.IfStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#WhileStmt.
    def visitWhileStmt(self, ctx:SysYParser.WhileStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#BreakStmt.
    def visitBreakStmt(self, ctx:SysYParser.BreakStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ContinueStmt.
    def visitContinueStmt(self, ctx:SysYParser.ContinueStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ReturnStmt.
    def visitReturnStmt(self, ctx:SysYParser.ReturnStmtContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#exp.
    def visitExp(self, ctx:SysYParser.ExpContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#constExp.
    def visitConstExp(self, ctx:SysYParser.ConstExpContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#cond.
    def visitCond(self, ctx:SysYParser.CondContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#lVal.
    def visitLVal(self, ctx:SysYParser.LValContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#ParenExpr.
    def visitParenExpr(self, ctx:SysYParser.ParenExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#LValExpr.
    def visitLValExpr(self, ctx:SysYParser.LValExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#NumberExpr.
    def visitNumberExpr(self, ctx:SysYParser.NumberExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#IntNumber.
    def visitIntNumber(self, ctx:SysYParser.IntNumberContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#FloatNumber.
    def visitFloatNumber(self, ctx:SysYParser.FloatNumberContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#PrimaryUnary.
    def visitPrimaryUnary(self, ctx:SysYParser.PrimaryUnaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#CallUnary.
    def visitCallUnary(self, ctx:SysYParser.CallUnaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#OpUnary.
    def visitOpUnary(self, ctx:SysYParser.OpUnaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#unaryOp.
    def visitUnaryOp(self, ctx:SysYParser.UnaryOpContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#funcRParams.
    def visitFuncRParams(self, ctx:SysYParser.FuncRParamsContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#MulSingle.
    def visitMulSingle(self, ctx:SysYParser.MulSingleContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#MulBinary.
    def visitMulBinary(self, ctx:SysYParser.MulBinaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#AddSingle.
    def visitAddSingle(self, ctx:SysYParser.AddSingleContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#AddBinary.
    def visitAddBinary(self, ctx:SysYParser.AddBinaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#CondRel.
    def visitCondRel(self, ctx:SysYParser.CondRelContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#CondNot.
    def visitCondNot(self, ctx:SysYParser.CondNotContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#CondParen.
    def visitCondParen(self, ctx:SysYParser.CondParenContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#RelSingle.
    def visitRelSingle(self, ctx:SysYParser.RelSingleContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#RelBinary.
    def visitRelBinary(self, ctx:SysYParser.RelBinaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#EqBinary.
    def visitEqBinary(self, ctx:SysYParser.EqBinaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#EqSingle.
    def visitEqSingle(self, ctx:SysYParser.EqSingleContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#LAndBinary.
    def visitLAndBinary(self, ctx:SysYParser.LAndBinaryContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#LAndSingle.
    def visitLAndSingle(self, ctx:SysYParser.LAndSingleContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#LOrSingle.
    def visitLOrSingle(self, ctx:SysYParser.LOrSingleContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SysYParser#LOrBinary.
    def visitLOrBinary(self, ctx:SysYParser.LOrBinaryContext):
        return self.visitChildren(ctx)



del SysYParser