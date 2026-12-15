grammar SysY;

// ============================================================
// Parser rules (Task 4.3 - SysY2022 full grammar specification)
// ============================================================

compUnit
    : (decl | funcDef)+ EOF
    ;

decl
    : constDecl
    | varDecl
    ;

constDecl
    : CONST bType constDef (COMMA constDef)* SEMI
    ;

bType
    : INT
    | FLOAT
    ;

constDef
    : IDENT (LBRACK constExp RBRACK)* ASSIGN constInitVal
    ;

constInitVal
    : constExp                                              # ScalarConstInit
    | LBRACE (constInitVal (COMMA constInitVal)*)? RBRACE   # ListConstInit
    ;

varDecl
    : bType varDef (COMMA varDef)* SEMI
    ;

varDef
    : IDENT (LBRACK constExp RBRACK)* (ASSIGN initVal)?
    ;

initVal
    : exp                                                   # ScalarInit
    | LBRACE (initVal (COMMA initVal)*)? RBRACE             # ListInit
    ;

funcDef
    : funcType IDENT LPAREN funcFParams? RPAREN block
    ;

funcType
    : VOID
    | INT
    | FLOAT
    ;

funcFParams
    : funcFParam (COMMA funcFParam)*
    ;

funcFParam
    : bType IDENT (LBRACK RBRACK (LBRACK exp RBRACK)*)?
    ;

block
    : LBRACE blockItem* RBRACE
    ;

blockItem
    : decl
    | stmt
    ;

stmt
    : lVal ASSIGN exp SEMI                                  # AssignStmt
    | exp? SEMI                                             # ExprStmt
    | block                                                 # BlockStmt
    | IF LPAREN cond RPAREN stmt (ELSE stmt)?               # IfStmt
    | WHILE LPAREN cond RPAREN stmt                         # WhileStmt
    | BREAK SEMI                                            # BreakStmt
    | CONTINUE SEMI                                         # ContinueStmt
    | RETURN exp? SEMI                                      # ReturnStmt
    ;

// Expressions: Exp strictly excludes relational/logical binary operators
exp
    : addExp
    ;

constExp
    : addExp
    ;

cond
    : lOrExp
    ;

lVal
    : IDENT (LBRACK exp RBRACK)*
    ;

primaryExp
    : LPAREN exp RPAREN                                     # ParenExpr
    | lVal                                                  # LValExpr
    | number                                                # NumberExpr
    ;

number
    : INT_CONST                                             # IntNumber
    | FLOAT_CONST                                           # FloatNumber
    ;

unaryExp
    : primaryExp                                            # PrimaryUnary
    | IDENT LPAREN funcRParams? RPAREN                      # CallUnary
    | unaryOp unaryExp                                      # OpUnary
    ;

unaryOp
    : PLUS
    | MINUS
    | NOT
    ;

funcRParams
    : exp (COMMA exp)*
    ;

mulExp
    : unaryExp                                              # MulSingle
    | mulExp op=(MUL | DIV | MOD) unaryExp                  # MulBinary
    ;

addExp
    : mulExp                                                # AddSingle
    | addExp op=(PLUS | MINUS) mulExp                       # AddBinary
    ;

// Condition hierarchy (only reachable via Cond in if/while)
condAtom
    : relExp                                                # CondRel
    | NOT condAtom                                          # CondNot
    | LPAREN cond RPAREN                                    # CondParen
    ;

relExp
    : addExp                                                # RelSingle
    | relExp op=(LT | GT | LE | GE) addExp                  # RelBinary
    ;

eqExp
    : condAtom                                              # EqSingle
    | eqExp op=(EQ | NE) condAtom                           # EqBinary
    ;

lAndExp
    : eqExp                                                 # LAndSingle
    | lAndExp AND eqExp                                     # LAndBinary
    ;

lOrExp
    : lAndExp                                               # LOrSingle
    | lOrExp OR lAndExp                                     # LOrBinary
    ;

// ============================================================
// Lexer rules (Task 4.2 - SysY2022 full lexical specification)
// ============================================================

// 1. Keywords (must precede IDENT)
CONST    : 'const' ;
INT      : 'int' ;
FLOAT    : 'float' ;
VOID     : 'void' ;
IF       : 'if' ;
ELSE     : 'else' ;
WHILE    : 'while' ;
BREAK    : 'break' ;
CONTINUE : 'continue' ;
RETURN   : 'return' ;

// 2. Multi-character operators (longest match precedes single-char ops)
LE       : '<=' ;
GE       : '>=' ;
EQ       : '==' ;
NE       : '!=' ;
AND      : '&&' ;
OR       : '||' ;

// 3. Single-character operators and delimiters
PLUS     : '+' ;
MINUS    : '-' ;
MUL      : '*' ;
DIV      : '/' ;
MOD      : '%' ;
ASSIGN   : '=' ;
LT       : '<' ;
GT       : '>' ;
NOT      : '!' ;

LPAREN   : '(' ;
RPAREN   : ')' ;
LBRACK   : '[' ;
RBRACK   : ']' ;
LBRACE   : '{' ;
RBRACE   : '}' ;
COMMA    : ',' ;
SEMI     : ';' ;

// 4. Numeric constants (FLOAT_CONST precedes INT_CONST and invalid-number rules)
FLOAT_CONST
    : DEC_FLOAT
    | HEX_FLOAT
    ;

INT_CONST
    : HEX_INT
    | OCT_INT
    | DEC_INT
    ;

// 5. Lexical error catchers for malformed numeric literals
INVALID_HEX
    : '0' [xX] [0-9a-fA-F]* '.' [0-9a-fA-F]*          // hex float missing p/P exponent
    | '0' [xX] [0-9a-fA-F]* [g-zG-Z_] [0-9a-zA-Z_]*   // invalid hex digit
    | '0' [xX]                                         // empty hex prefix
    ;

INVALID_OCTAL
    : '0' [0-7]* [89] [0-9]*
    ;

// 6. Identifiers
IDENT
    : [a-zA-Z_] [a-zA-Z0-9_]*
    ;

// 7. Whitespace and Comments
WS
    : [ \t\r\n]+ -> skip
    ;

LINE_COMMENT
    : '//' ~[\r\n]* -> skip
    ;

BLOCK_COMMENT
    : '/*' (~[*] | '*'+ ~[*/])* '*'+ '/' -> skip
    ;

// Unterminated block comment caught explicitly as a lexical error token
UNTERMINATED_BLOCK_COMMENT
    : '/*' (~[*] | '*'+ ~[*/])* '*'*
    ;

// 8. Catch-all for any unrecognized character (mapped to Error type A)
UNKNOWN_CHAR
    : .
    ;

// ============================================================
// Fragments
// ============================================================
fragment DEC_INT
    : [1-9] [0-9]*
    ;

fragment OCT_INT
    : '0' [0-7]*
    ;

fragment HEX_INT
    : '0' [xX] [0-9a-fA-F]+
    ;

fragment DEC_FLOAT
    : ([0-9]* '.' [0-9]+ | [0-9]+ '.') ([eE] [+-]? [0-9]+)?
    | [0-9]+ [eE] [+-]? [0-9]+
    ;

fragment HEX_FLOAT
    : '0' [xX] ([0-9a-fA-F]* '.' [0-9a-fA-F]+ | [0-9a-fA-F]+ '.'?) [pP] [+-]? [0-9]+
    ;
