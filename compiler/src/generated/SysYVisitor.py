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



del SysYParser