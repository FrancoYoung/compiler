# Generated from compiler/grammar/SysY.g4 by ANTLR 4.13.2
# encoding: utf-8
from antlr4 import *
from io import StringIO
import sys
if sys.version_info[1] > 5:
	from typing import TextIO
else:
	from typing.io import TextIO

def serializedATN():
    return [
        4,1,43,5,2,0,7,0,1,0,1,0,1,0,0,0,1,0,0,0,3,0,2,1,0,0,0,2,3,5,0,0,
        1,3,1,1,0,0,0,0
    ]

class SysYParser ( Parser ):

    grammarFileName = "SysY.g4"

    atn = ATNDeserializer().deserialize(serializedATN())

    decisionsToDFA = [ DFA(ds, i) for i, ds in enumerate(atn.decisionToState) ]

    sharedContextCache = PredictionContextCache()

    literalNames = [ "<INVALID>", "'const'", "'int'", "'float'", "'void'", 
                     "'if'", "'else'", "'while'", "'break'", "'continue'", 
                     "'return'", "'<='", "'>='", "'=='", "'!='", "'&&'", 
                     "'||'", "'+'", "'-'", "'*'", "'/'", "'%'", "'='", "'<'", 
                     "'>'", "'!'", "'('", "')'", "'['", "']'", "'{'", "'}'", 
                     "','", "';'" ]

    symbolicNames = [ "<INVALID>", "CONST", "INT", "FLOAT", "VOID", "IF", 
                      "ELSE", "WHILE", "BREAK", "CONTINUE", "RETURN", "LE", 
                      "GE", "EQ", "NE", "AND", "OR", "PLUS", "MINUS", "MUL", 
                      "DIV", "MOD", "ASSIGN", "LT", "GT", "NOT", "LPAREN", 
                      "RPAREN", "LBRACK", "RBRACK", "LBRACE", "RBRACE", 
                      "COMMA", "SEMI", "FLOAT_CONST", "INT_CONST", "INVALID_HEX", 
                      "INVALID_OCTAL", "IDENT", "WS", "LINE_COMMENT", "BLOCK_COMMENT", 
                      "UNTERMINATED_BLOCK_COMMENT", "UNKNOWN_CHAR" ]

    RULE_compUnit = 0

    ruleNames =  [ "compUnit" ]

    EOF = Token.EOF
    CONST=1
    INT=2
    FLOAT=3
    VOID=4
    IF=5
    ELSE=6
    WHILE=7
    BREAK=8
    CONTINUE=9
    RETURN=10
    LE=11
    GE=12
    EQ=13
    NE=14
    AND=15
    OR=16
    PLUS=17
    MINUS=18
    MUL=19
    DIV=20
    MOD=21
    ASSIGN=22
    LT=23
    GT=24
    NOT=25
    LPAREN=26
    RPAREN=27
    LBRACK=28
    RBRACK=29
    LBRACE=30
    RBRACE=31
    COMMA=32
    SEMI=33
    FLOAT_CONST=34
    INT_CONST=35
    INVALID_HEX=36
    INVALID_OCTAL=37
    IDENT=38
    WS=39
    LINE_COMMENT=40
    BLOCK_COMMENT=41
    UNTERMINATED_BLOCK_COMMENT=42
    UNKNOWN_CHAR=43

    def __init__(self, input:TokenStream, output:TextIO = sys.stdout):
        super().__init__(input, output)
        self.checkVersion("4.13.2")
        self._interp = ParserATNSimulator(self, self.atn, self.decisionsToDFA, self.sharedContextCache)
        self._predicates = None




    class CompUnitContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def EOF(self):
            return self.getToken(SysYParser.EOF, 0)

        def getRuleIndex(self):
            return SysYParser.RULE_compUnit

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitCompUnit" ):
                return visitor.visitCompUnit(self)
            else:
                return visitor.visitChildren(self)




    def compUnit(self):

        localctx = SysYParser.CompUnitContext(self, self._ctx, self.state)
        self.enterRule(localctx, 0, self.RULE_compUnit)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 2
            self.match(SysYParser.EOF)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx





