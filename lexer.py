from .tokens import TT, Token, KEYWORDS
from .errors import LexError


class Lexer:
    def __init__(self, source: str):
        self.src = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens: list[Token] = []

    def error(self, msg):
        raise LexError(msg, self.line, self.col)

    def peek(self, off=0):
        i = self.pos + off
        return self.src[i] if i < len(self.src) else ''

    def advance(self):
        if self.pos >= len(self.src):
            return ''
        c = self.src[self.pos]
        self.pos += 1
        if c == '\n':
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return c

    def add(self, t, v=None):
        self.tokens.append(Token(t, v, self.line, self.col))

    def tokenize(self):
        while self.pos < len(self.src):
            c = self.peek()
            if c in ' \t\r':
                self.advance()
            elif c == '\n':
                self.add(TT.NEWLINE, '\n'); self.advance()
            elif c == '#':
                if self.peek(1) == '*':
                    self.advance(); self.advance()
                    while self.pos < len(self.src):
                        if self.peek() == '*' and self.peek(1) == '#':
                            self.advance(); self.advance(); break
                        self.advance()
                else:
                    while self.pos < len(self.src) and self.peek() != '\n':
                        self.advance()
            elif c.isdigit():
                self.lex_number()
            elif (c == 'f' or c == 'r') and self.peek(1) in ('"', "'"):
                prefix = self.advance()
                self.lex_string(prefix)
            elif c.isalpha() or c == '_' or ord(c) > 127:
                self.lex_ident()
            elif c in ('"', "'"):
                self.lex_string()
            elif c == '<':
                if self.peek(1) == '-':
                    self.add(TT.ARROW, '<-'); self.advance(); self.advance()
                elif self.peek(1) == '=':
                    self.add(TT.LE, '<='); self.advance(); self.advance()
                elif self.peek(1) == '<':
                    self.add(TT.SHL, '<<'); self.advance(); self.advance()
                else:
                    self.add(TT.LT, '<'); self.advance()
            elif c == '>':
                if self.peek(1) == '=':
                    self.add(TT.GE, '>='); self.advance(); self.advance()
                elif self.peek(1) == '>':
                    self.add(TT.SHR, '>>'); self.advance(); self.advance()
                else:
                    self.add(TT.GT, '>'); self.advance()
            elif c == '=':
                if self.peek(1) == '=':
                    self.error("'==' is not an operator; use '=' for equality")
                self.add(TT.EQ, '='); self.advance()
            elif c == '!':
                if self.peek(1) == '=':
                    self.add(TT.NEQ, '!='); self.advance(); self.advance()
                else:
                    self.error("unexpected '!'; use 'not' for logical negation")
            elif c == '+':
                if self.peek(1) == '=':
                    self.add(TT.PLUS_ASSIGN, '+='); self.advance(); self.advance()
                else:
                    self.add(TT.PLUS, '+'); self.advance()
            elif c == '-':
                if self.peek(1) == '=':
                    self.add(TT.MINUS_ASSIGN, '-='); self.advance(); self.advance()
                else:
                    self.add(TT.MINUS, '-'); self.advance()
            elif c == '*':
                if self.peek(1) == '*':
                    self.error("'**' is not an operator; use '^' for exponentiation")
                if self.peek(1) == '=':
                    self.add(TT.STAR_ASSIGN, '*='); self.advance(); self.advance()
                else:
                    self.add(TT.STAR, '*'); self.advance()
            elif c == '/':
                if self.peek(1) == '/':
                    if self.peek(2) == '=':
                        self.add(TT.DSLASH_ASSIGN, '//='); self.advance(); self.advance(); self.advance()
                    else:
                        self.add(TT.DSLASH, '//'); self.advance(); self.advance()
                elif self.peek(1) == '=':
                    self.add(TT.SLASH_ASSIGN, '/='); self.advance(); self.advance()
                else:
                    self.add(TT.SLASH, '/'); self.advance()
            elif c == '%':
                if self.peek(1) == '=':
                    self.add(TT.PERCENT_ASSIGN, '%='); self.advance(); self.advance()
                else:
                    self.add(TT.PERCENT, '%'); self.advance()
            elif c == '^':
                if self.peek(1) == '=':
                    self.add(TT.CARET_ASSIGN, '^='); self.advance(); self.advance()
                else:
                    self.add(TT.CARET, '^'); self.advance()
            elif c == '`': self.add(TT.BACKTICK, '`'); self.advance()
            elif c == '&': self.add(TT.AMP, '&'); self.advance()
            elif c == '|': self.add(TT.PIPE, '|'); self.advance()
            elif c == '~': self.add(TT.TILDE, '~'); self.advance()
            elif c == '(': self.add(TT.LPAREN, '('); self.advance()
            elif c == ')': self.add(TT.RPAREN, ')'); self.advance()
            elif c == '{': self.add(TT.LBRACE, '{'); self.advance()
            elif c == '}': self.add(TT.RBRACE, '}'); self.advance()
            elif c == '[': self.add(TT.LBRACKET, '['); self.advance()
            elif c == ']': self.add(TT.RBRACKET, ']'); self.advance()
            elif c == ',': self.add(TT.COMMA, ','); self.advance()
            elif c == ':': self.add(TT.COLON, ':'); self.advance()
            elif c == '.': self.add(TT.DOT, '.'); self.advance()
            elif c == ';': self.add(TT.SEMICOLON, ';'); self.advance()
            elif c == '?': self.add(TT.QUESTION, '?'); self.advance()
            else:
                self.error(f"unexpected character {c!r}")
        self.add(TT.EOF, None)
        return self.tokens

    def lex_number(self):
        sl, sc = self.line, self.col
        if self.peek() == '0' and self.peek(1) in 'xXoObB':
            pref = self.peek(1).lower()
            self.advance(); self.advance()
            buf = ''
            while self.pos < len(self.src) and (self.peek().isalnum() or self.peek() == '_'):
                buf += self.advance()
            buf = buf.replace('_', '')
            base = {'x': 16, 'o': 8, 'b': 2}[pref]
            self.tokens.append(Token(TT.INT, int(buf, base), sl, sc))
            return
        digits, has_dot, has_exp = '', False, False
        while self.pos < len(self.src):
            c = self.peek()
            if c.isdigit() or c == '_':
                digits += c; self.advance()
            elif c == '.' and not has_dot and not has_exp:
                if self.peek(1).isdigit() or not self.peek(1).isalnum():
                    has_dot = True; digits += c; self.advance()
                else:
                    break
            elif c in 'eE' and not has_exp:
                nxt = self.peek(1)
                if nxt.isdigit() or (nxt in '+-' and self.peek(2).isdigit()):
                    has_exp = True; digits += c; self.advance()
                    if self.peek() in '+-':
                        digits += self.advance()
                else:
                    break
            else:
                break
        digits = digits.replace('_', '')
        if self.peek() == 'i' and not (self.peek(1).isalnum() or self.peek(1) == '_'):
            self.advance()
            self.tokens.append(Token(TT.COMPLEX, ('0', digits), sl, sc))
            return
        if has_dot or has_exp:
            self.tokens.append(Token(TT.DEC, digits, sl, sc))
        else:
            self.tokens.append(Token(TT.INT, int(digits), sl, sc))

    def lex_ident(self):
        sl, sc = self.line, self.col
        start = self.pos
        while self.pos < len(self.src):
            c = self.peek()
            if c.isalnum() or c == '_' or ord(c) > 127:
                self.advance()
            else:
                break
        word = self.src[start:self.pos]
        if word in KEYWORDS:
            self.tokens.append(Token(KEYWORDS[word], word, sl, sc))
        else:
            self.tokens.append(Token(TT.IDENT, word, sl, sc))

    def lex_string(self, prefix=''):
        sl, sc = self.line, self.col
        q = self.peek()
        self.advance()
        is_triple = False
        if self.peek() == q and self.peek(1) == q:
            is_triple = True; self.advance(); self.advance()
        parts = []
        while self.pos < len(self.src):
            if is_triple:
                if self.peek() == q and self.peek(1) == q and self.peek(2) == q:
                    self.advance(); self.advance(); self.advance(); break
            else:
                if self.peek() == q:
                    self.advance(); break
                if self.peek() == '\n':
                    self.error("unterminated string")
            c = self.peek()
            if c == '\\' and prefix != 'r':
                self.advance(); esc = self.advance()
                m = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '"': '"', "'": "'", '0': '\0'}
                if esc in m:
                    parts.append(m[esc])
                elif esc == 'u':
                    h = ''.join(self.advance() for _ in range(4))
                    parts.append(chr(int(h, 16)))
                elif esc == 'x':
                    h = ''.join(self.advance() for _ in range(2))
                    parts.append(chr(int(h, 16)))
                else:
                    parts.append('\\' + esc)
            elif c == '\\' and prefix == 'r':
                parts.append(self.advance())
                if self.pos < len(self.src):
                    parts.append(self.advance())
            else:
                parts.append(self.advance())
        s = ''.join(parts)
        self.tokens.append(Token(TT.FSTRING if prefix == 'f' else TT.STRING, s, sl, sc))