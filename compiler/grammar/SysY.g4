grammar SysY;

// ============================================================
// Parser placeholder for Task 4.2 (will be expanded in Task 4.3)
// ============================================================
compUnit
    : EOF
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
