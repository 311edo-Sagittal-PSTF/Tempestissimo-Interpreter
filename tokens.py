from enum import Enum, auto
from dataclasses import dataclass
from typing import Any


class TT(Enum):
    INT = auto(); DEC = auto(); STRING = auto(); FSTRING = auto(); COMPLEX = auto()
    IDENT = auto()
    LET = auto(); CONST = auto(); FN = auto(); CLASS = auto(); EXTENDS = auto()
    STATIC = auto(); OPERATOR = auto()
    IF = auto(); ELIF = auto(); ELSE = auto(); WHILE = auto(); FOR = auto(); IN = auto()
    BREAK = auto(); CONTINUE = auto(); RETURN = auto()
    TRY = auto(); CATCH = auto(); FINALLY = auto(); THROW = auto()
    IMPORT = auto(); FROM = auto(); AS = auto()
    TRUE = auto(); FALSE = auto(); NULL = auto()
    AND = auto(); OR = auto(); NOT = auto(); XOR = auto()
    THIS = auto(); SUPER = auto(); IS = auto()
    MATCH = auto(); CASE = auto(); DEFAULT = auto()
    PLUS = auto(); MINUS = auto(); STAR = auto(); SLASH = auto(); DSLASH = auto(); PERCENT = auto()
    CARET = auto(); BACKTICK = auto(); AMP = auto(); PIPE = auto(); TILDE = auto()
    SHL = auto(); SHR = auto()
    ARROW = auto(); EQ = auto(); NEQ = auto()
    LT = auto(); LE = auto(); GT = auto(); GE = auto()
    PLUS_ASSIGN = auto(); MINUS_ASSIGN = auto(); STAR_ASSIGN = auto()
    SLASH_ASSIGN = auto(); DSLASH_ASSIGN = auto(); PERCENT_ASSIGN = auto()
    CARET_ASSIGN = auto()
    LPAREN = auto(); RPAREN = auto(); LBRACE = auto(); RBRACE = auto()
    LBRACKET = auto(); RBRACKET = auto()
    COMMA = auto(); COLON = auto(); DOT = auto(); SEMICOLON = auto()
    QUESTION = auto()
    NEWLINE = auto(); EOF = auto()


KEYWORDS = {
    'let': TT.LET, 'const': TT.CONST, 'fn': TT.FN, 'class': TT.CLASS, 'extends': TT.EXTENDS,
    'static': TT.STATIC, 'operator': TT.OPERATOR,
    'if': TT.IF, 'elif': TT.ELIF, 'else': TT.ELSE, 'while': TT.WHILE, 'for': TT.FOR, 'in': TT.IN,
    'break': TT.BREAK, 'continue': TT.CONTINUE, 'return': TT.RETURN,
    'try': TT.TRY, 'catch': TT.CATCH, 'finally': TT.FINALLY, 'throw': TT.THROW,
    'import': TT.IMPORT, 'from': TT.FROM, 'as': TT.AS,
    'true': TT.TRUE, 'false': TT.FALSE, 'null': TT.NULL,
    'and': TT.AND, 'or': TT.OR, 'not': TT.NOT, 'xor': TT.XOR,
    'this': TT.THIS, 'super': TT.SUPER, 'is': TT.IS,
    'match': TT.MATCH, 'case': TT.CASE, 'default': TT.DEFAULT,
}


@dataclass
class Token:
    type: TT
    value: Any
    line: int
    col: int

    def __repr__(self):
        return f"Token({self.type.name}, {self.value!r})"