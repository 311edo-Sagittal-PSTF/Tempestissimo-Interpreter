from .tokens import TT, Token
from .ast_nodes import *
from .errors import ParseError
from .lexer import Lexer


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self, off=0):
        i = self.pos + off
        return self.tokens[i] if i < len(self.tokens) else self.tokens[-1]

    def at(self, *types):
        return self.peek().type in types

    def advance(self):
        tok = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def expect(self, t, msg=''):
        if self.peek().type == t:
            return self.advance()
        tok = self.peek()
        raise ParseError(msg or f"expected {t.name}, got {tok.type.name}", tok.line, tok.col)

    def skip_newlines(self):
        while self.at(TT.NEWLINE, TT.SEMICOLON):
            self.advance()

    def parse_program(self):
        statements = []
        self.skip_newlines()
        while not self.at(TT.EOF):
            statements.append(self.parse_statement())
            if self.at(TT.NEWLINE, TT.SEMICOLON):
                self.skip_newlines()
            elif self.at(TT.EOF, TT.RBRACE):
                pass
            else:
                tok = self.peek()
                raise ParseError(f"expected newline after statement, got {tok.type.name}", tok.line, tok.col)
        return Program(statements)

    def parse_block(self):
        self.expect(TT.LBRACE, "expected '{'")
        self.skip_newlines()
        statements = []
        while not self.at(TT.RBRACE, TT.EOF):
            statements.append(self.parse_statement())
            if self.at(TT.NEWLINE, TT.SEMICOLON):
                self.skip_newlines()
            elif self.at(TT.RBRACE, TT.EOF):
                pass
            else:
                tok = self.peek()
                raise ParseError(f"expected newline or '}}'", tok.line, tok.col)
        self.expect(TT.RBRACE, "expected '}'")
        return statements

    def parse_statement(self):
        tt = self.peek().type
        if tt == TT.LET or tt == TT.CONST: return self.parse_let()
        if tt == TT.STATIC:
            self.advance()
            if not self.at(TT.FN):
                raise ParseError("expected 'fn' after 'static'", *self._pos())
            return self.parse_fn_def(is_static=True)
        if tt == TT.OPERATOR: return self.parse_operator_def()
        if tt == TT.FN: return self.parse_fn_def()
        if tt == TT.CLASS: return self.parse_class_def()
        if tt == TT.IF: return self.parse_if()
        if tt == TT.WHILE: return self.parse_while()
        if tt == TT.FOR: return self.parse_for()
        if tt == TT.BREAK: self.advance(); return Break()
        if tt == TT.CONTINUE: self.advance(); return Continue()
        if tt == TT.RETURN:
            self.advance()
            if self.at(TT.NEWLINE, TT.SEMICOLON, TT.RBRACE, TT.EOF):
                return Return(None)
            return Return(self.parse_expression())
        if tt == TT.TRY: return self.parse_try()
        if tt == TT.THROW: self.advance(); return Throw(self.parse_expression())
        if tt == TT.IMPORT: return self.parse_import()
        if tt == TT.FROM: return self.parse_from_import()
        if tt == TT.MATCH: return self.parse_match()
        return self.parse_expr_statement()

    def _pos(self):
        t = self.peek()
        return t.line, t.col

    def parse_let(self):
        is_const = self.at(TT.CONST)
        self.advance()
        if self.at(TT.LPAREN):
            self.advance()
            n1 = self.expect(TT.IDENT).value
            self.expect(TT.COMMA, "expected ',' in pattern")
            n2 = self.expect(TT.IDENT).value
            self.expect(TT.RPAREN)
            self.expect(TT.ARROW, "expected '<-'")
            value = self.parse_expression()
            return Let(name='', pattern=('pair', n1, n2), value=value, is_const=is_const)
        name = self.expect(TT.IDENT, "expected name after 'let'").value
        self.expect(TT.ARROW, "expected '<-' in let")
        value = self.parse_expression()
        return Let(name=name, value=value, is_const=is_const)

    def parse_fn_def(self, is_static=False):
        self.expect(TT.FN)
        name = self.expect(TT.IDENT, "expected function name").value
        self.expect(TT.LPAREN)
        params = self.parse_params()
        self.expect(TT.RPAREN)
        if self.at(TT.COLON):
            self.advance()
            self.parse_type_ann()
        body = self.parse_block()
        return FnDef(name=name, params=params, body=body, is_static=is_static)

    def parse_operator_def(self):
        self.expect(TT.OPERATOR)
        op_tok = self.peek()
        op_map = {
            TT.PLUS: ('__add__', '+'), TT.MINUS: ('__sub__', '-'),
            TT.STAR: ('__mul__', '*'), TT.SLASH: ('__div__', '/'),
            TT.DSLASH: ('__floordiv__', '//'), TT.PERCENT: ('__mod__', '%'),
            TT.CARET: ('__pow__', '^'), TT.BACKTICK: ('__xor__', '`'),
            TT.AMP: ('__and__', '&'), TT.PIPE: ('__or__', '|'),
            TT.TILDE: ('__invert__', '~'), TT.SHL: ('__shl__', '<<'),
            TT.SHR: ('__shr__', '>>'), TT.EQ: ('__eq__', '='),
            TT.NEQ: ('__ne__', '!='), TT.LT: ('__lt__', '<'),
            TT.GT: ('__gt__', '>'), TT.LE: ('__le__', '<='), TT.GE: ('__ge__', '>='),
        }
        if op_tok.type not in op_map:
            raise ParseError("invalid operator", op_tok.line, op_tok.col)
        method_name, sym = op_map[op_tok.type]
        self.advance()
        if self.at(TT.LBRACKET):
            self.advance(); self.expect(TT.RBRACKET)
            method_name, sym = '__getitem__', '[]'
        self.expect(TT.LPAREN)
        params = self.parse_params()
        self.expect(TT.RPAREN)
        if op_tok.type == TT.MINUS and len(params) == 0:
            method_name = '__neg__'
        body = self.parse_block()
        return FnDef(name=method_name, params=params, body=body,
                     is_operator=True, operator_sym=sym)

    def parse_type_ann(self):
        if self.at(TT.IDENT):
            self.advance()
            while self.at(TT.LBRACKET):
                self.advance()
                if not self.at(TT.RBRACKET):
                    self.parse_type_ann()
                self.expect(TT.RBRACKET)

    def parse_params(self):
        params = []
        while not self.at(TT.RPAREN, TT.EOF):
            if self.at(TT.STAR):
                self.advance()
                name = self.expect(TT.IDENT).value
                params.append(('*', name))
            else:
                name = self.expect(TT.IDENT, "expected parameter name").value
                if self.at(TT.COLON):
                    self.advance()
                    self.parse_type_ann()
                default = None
                if self.at(TT.ARROW):
                    self.advance()
                    default = self.parse_expression()
                params.append((name, default))
            if self.at(TT.COMMA):
                self.advance()
            else:
                break
        return params

    def parse_class_def(self):
        self.expect(TT.CLASS)
        name = self.expect(TT.IDENT).value
        parent = None
        if self.at(TT.EXTENDS):
            self.advance()
            parent = self.parse_postfix()
        body = self.parse_block()
        return ClassDef(name=name, parent=parent, body=body)

    def parse_if(self):
        self.expect(TT.IF)
        cond = self.parse_expression()
        then = self.parse_block()
        elifs = []
        while self.at(TT.ELIF):
            self.advance()
            c = self.parse_expression()
            b = self.parse_block()
            elifs.append((c, b))
        else_body = None
        if self.at(TT.ELSE):
            self.advance()
            else_body = self.parse_block()
        return If(condition=cond, then_body=then, elifs=elifs, else_body=else_body)

    def parse_while(self):
        self.expect(TT.WHILE)
        cond = self.parse_expression()
        body = self.parse_block()
        return While(condition=cond, body=body)

    def parse_for(self):
        self.expect(TT.FOR)
        if self.at(TT.LPAREN):
            self.advance()
            n1 = self.expect(TT.IDENT).value
            self.expect(TT.COMMA)
            n2 = self.expect(TT.IDENT).value
            self.expect(TT.RPAREN)
            pattern = ('pair', n1, n2)
        else:
            pattern = ('name', self.expect(TT.IDENT).value)
        self.expect(TT.IN)
        iterable = self.parse_expression()
        body = self.parse_block()
        return For(pattern=pattern, iterable=iterable, body=body)

    def parse_try(self):
        self.expect(TT.TRY)
        body = self.parse_block()
        catch_var, catch_body, finally_body = None, None, None
        if self.at(TT.CATCH):
            self.advance()
            catch_var = self.expect(TT.IDENT).value
            catch_body = self.parse_block()
        if self.at(TT.FINALLY):
            self.advance()
            finally_body = self.parse_block()
        if catch_body is None and finally_body is None:
            raise ParseError("try needs catch or finally", *self._pos())
        return Try(body=body, catch_var=catch_var, catch_body=catch_body, finally_body=finally_body)

    def parse_import(self):
        self.expect(TT.IMPORT)
        module = self.expect(TT.IDENT).value
        while self.at(TT.DOT):
            self.advance()
            module += '.' + self.expect(TT.IDENT).value
        alias = None
        if self.at(TT.AS):
            self.advance(); alias = self.expect(TT.IDENT).value
        return Import(module=module, alias=alias)

    def parse_from_import(self):
        self.expect(TT.FROM)
        module = self.expect(TT.IDENT).value
        while self.at(TT.DOT):
            self.advance()
            module += '.' + self.expect(TT.IDENT).value
        self.expect(TT.IMPORT)
        names = []
        while True:
            name = self.expect(TT.IDENT).value
            alias = None
            if self.at(TT.AS):
                self.advance(); alias = self.expect(TT.IDENT).value
            names.append((name, alias))
            if self.at(TT.COMMA):
                self.advance()
            else:
                break
        return FromImport(module=module, names=names)

    def parse_match(self):
        self.expect(TT.MATCH)
        value = self.parse_expression()
        self.expect(TT.LBRACE)
        self.skip_newlines()
        cases = []
        while self.at(TT.CASE):
            self.advance()
            if self.at(TT.DEFAULT):
                self.advance(); pattern = ('default',)
            elif self.at(TT.LPAREN):
                self.advance()
                n1 = self.expect(TT.IDENT).value
                self.expect(TT.COMMA)
                n2 = self.expect(TT.IDENT).value
                self.expect(TT.RPAREN)
                pattern = ('pair', n1, n2)
            elif self.at(TT.LBRACKET):
                self.advance()
                names = []
                while not self.at(TT.RBRACKET, TT.EOF):
                    names.append(self.expect(TT.IDENT).value)
                    if self.at(TT.COMMA):
                        self.advance()
                    else:
                        break
                self.expect(TT.RBRACKET)
                pattern = ('list', names)
            else:
                pattern = ('expr', self.parse_expression())
            body = self.parse_block()
            cases.append((pattern, body))
            self.skip_newlines()
        self.expect(TT.RBRACE)
        return Match(value=value, cases=cases)

    def parse_expr_statement(self):
        expr = self.parse_expression()
        if self.at(TT.ARROW):
            self.advance()
            value = self.parse_expression()
            return Assign(target=expr, op=None, value=value)
        if self.at(TT.PLUS_ASSIGN, TT.MINUS_ASSIGN, TT.STAR_ASSIGN, TT.SLASH_ASSIGN,
                  TT.DSLASH_ASSIGN, TT.PERCENT_ASSIGN, TT.CARET_ASSIGN):
            op_tok = self.advance()
            op_map = {TT.PLUS_ASSIGN: '+', TT.MINUS_ASSIGN: '-', TT.STAR_ASSIGN: '*',
                      TT.SLASH_ASSIGN: '/', TT.DSLASH_ASSIGN: '//',
                      TT.PERCENT_ASSIGN: '%', TT.CARET_ASSIGN: '^'}
            value = self.parse_expression()
            return Assign(target=expr, op=op_map[op_tok.type], value=value)
        return ExprStmt(expr)

    # ---- expressions ----
    def parse_expression(self):
        return self.parse_ternary()

    def parse_ternary(self):
        cond = self.parse_or()
        if self.at(TT.QUESTION):
            self.advance()
            then = self.parse_expression()
            self.expect(TT.COLON, "expected ':' in ternary")
            else_ = self.parse_ternary()
            return Ternary(condition=cond, then_expr=then, else_expr=else_)
        return cond

    def parse_or(self):
        left = self.parse_xor()
        while self.at(TT.OR):
            self.advance(); right = self.parse_xor()
            left = Binary(left=left, op='or', right=right)
        return left

    def parse_xor(self):
        left = self.parse_and()
        while self.at(TT.XOR):
            self.advance(); right = self.parse_and()
            left = Binary(left=left, op='xor', right=right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.at(TT.AND):
            self.advance(); right = self.parse_not()
            left = Binary(left=left, op='and', right=right)
        return left

    def parse_not(self):
        if self.at(TT.NOT):
            self.advance()
            return Unary(op='not', operand=self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_bitor()
        while self.at(TT.EQ, TT.NEQ, TT.LT, TT.LE, TT.GT, TT.GE, TT.IS, TT.IN):
            op_tok = self.advance()
            op_map = {TT.EQ: '=', TT.NEQ: '!=', TT.LT: '<', TT.LE: '<=',
                      TT.GT: '>', TT.GE: '>=', TT.IS: 'is', TT.IN: 'in'}
            right = self.parse_bitor()
            left = Binary(left=left, op=op_map[op_tok.type], right=right)
        return left

    def parse_bitor(self):
        left = self.parse_bitxor()
        while self.at(TT.PIPE):
            self.advance(); right = self.parse_bitxor()
            left = Binary(left=left, op='|', right=right)
        return left

    def parse_bitxor(self):
        left = self.parse_bitand()
        while self.at(TT.BACKTICK):
            self.advance(); right = self.parse_bitand()
            left = Binary(left=left, op='`', right=right)
        return left

    def parse_bitand(self):
        left = self.parse_shift()
        while self.at(TT.AMP):
            self.advance(); right = self.parse_shift()
            left = Binary(left=left, op='&', right=right)
        return left

    def parse_shift(self):
        left = self.parse_additive()
        while self.at(TT.SHL, TT.SHR):
            op_tok = self.advance()
            right = self.parse_additive()
            left = Binary(left=left, op='<<' if op_tok.type == TT.SHL else '>>', right=right)
        return left

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.at(TT.PLUS, TT.MINUS):
            op_tok = self.advance()
            right = self.parse_multiplicative()
            left = Binary(left=left, op='+' if op_tok.type == TT.PLUS else '-', right=right)
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.at(TT.STAR, TT.SLASH, TT.DSLASH, TT.PERCENT):
            op_tok = self.advance()
            right = self.parse_unary()
            m = {TT.STAR: '*', TT.SLASH: '/', TT.DSLASH: '//', TT.PERCENT: '%'}
            left = Binary(left=left, op=m[op_tok.type], right=right)
        return left

    def parse_unary(self):
        if self.at(TT.MINUS):
            self.advance()
            return Unary(op='-', operand=self.parse_unary())
        if self.at(TT.PLUS):
            self.advance()
            return self.parse_unary()
        if self.at(TT.TILDE):
            self.advance()
            return Unary(op='~', operand=self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        left = self.parse_postfix()
        if self.at(TT.CARET):
            self.advance()
            if self.at(TT.MINUS):
                self.advance()
                right = Unary(op='-', operand=self.parse_power())
            else:
                right = self.parse_power()
            return Binary(left=left, op='^', right=right)
        return left

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            if self.at(TT.LPAREN):
                self.advance()
                args = []
                if not self.at(TT.RPAREN):
                    args.append(self.parse_expression())
                    while self.at(TT.COMMA):
                        self.advance()
                        if self.at(TT.RPAREN):
                            break
                        args.append(self.parse_expression())
                self.expect(TT.RPAREN)
                expr = Call(callee=expr, args=args)
            elif self.at(TT.LBRACKET):
                self.advance()
                start = None if self.at(TT.COLON) else self.parse_expression()
                if self.at(TT.COLON):
                    self.advance()
                    end = None if self.at(TT.COLON, TT.RBRACKET) else self.parse_expression()
                    step = None
                    if self.at(TT.COLON):
                        self.advance()
                        if not self.at(TT.RBRACKET):
                            step = self.parse_expression()
                    self.expect(TT.RBRACKET)
                    expr = Slice(obj=expr, start=start, end=end, step=step)
                else:
                    self.expect(TT.RBRACKET)
                    expr = Index(obj=expr, index=start)
            elif self.at(TT.DOT):
                self.advance()
                name = self.expect(TT.IDENT, "expected attribute name").value
                expr = Member(obj=expr, name=name)
            else:
                break
        return expr

    def parse_primary(self):
        tok = self.peek()
        tt = tok.type
        if tt == TT.INT: self.advance(); return Literal(('int', tok.value))
        if tt == TT.DEC: self.advance(); return Literal(('dec', tok.value))
        if tt == TT.COMPLEX: self.advance(); return Literal(('complex', tok.value))
        if tt == TT.STRING: self.advance(); return Literal(('str', tok.value))
        if tt == TT.FSTRING: self.advance(); return self.parse_fstring(tok.value)
        if tt == TT.TRUE: self.advance(); return Literal(('bool', True))
        if tt == TT.FALSE: self.advance(); return Literal(('bool', False))
        if tt == TT.NULL: self.advance(); return Literal(('null', None))
        if tt == TT.IDENT: self.advance(); return Ident(tok.value)
        if tt == TT.THIS: self.advance(); return This()
        if tt == TT.SUPER: self.advance(); return Super()
        if tt == TT.LPAREN:
            self.advance()
            first = self.parse_expression()
            if self.at(TT.COMMA):
                self.advance()
                second = self.parse_expression()
                self.expect(TT.RPAREN, "expected ')' to close pair")
                return PairLit(first=first, second=second)
            self.expect(TT.RPAREN)
            return first
        if tt == TT.LBRACKET:
            self.advance()
            elements = []
            if not self.at(TT.RBRACKET):
                elements.append(self.parse_expression())
                while self.at(TT.COMMA):
                    self.advance()
                    if self.at(TT.RBRACKET): break
                    elements.append(self.parse_expression())
            self.expect(TT.RBRACKET)
            return ListLit(elements=elements)
        if tt == TT.LBRACE:
            self.advance()
            self.skip_newlines()
            pairs = []
            if not self.at(TT.RBRACE):
                k = self.parse_expression(); self.expect(TT.COLON); v = self.parse_expression()
                pairs.append((k, v))
                while self.at(TT.COMMA):
                    self.advance(); self.skip_newlines()
                    if self.at(TT.RBRACE): break
                    k = self.parse_expression(); self.expect(TT.COLON); v = self.parse_expression()
                    pairs.append((k, v))
            self.skip_newlines()
            self.expect(TT.RBRACE)
            return DictLit(pairs=pairs)
        if tt == TT.FN:
            self.advance()
            self.expect(TT.LPAREN)
            params = self.parse_params()
            self.expect(TT.RPAREN)
            if self.at(TT.ARROW):
                self.advance()
                body = self.parse_expression()
                return Lambda(params=params, body=body, is_expr=True)
            body = self.parse_block()
            return Lambda(params=params, body=body, is_expr=False)
        raise ParseError(f"unexpected token {tt.name}", tok.line, tok.col)

    def parse_fstring(self, s):
        parts = []
        buf = ''
        i = 0
        while i < len(s):
            c = s[i]
            if c == '{':
                if i + 1 < len(s) and s[i+1] == '{':
                    buf += '{'; i += 2; continue
                depth = 1
                j = i + 1
                while j < len(s) and depth > 0:
                    if s[j] == '{': depth += 1
                    elif s[j] == '}': depth -= 1
                    j += 1
                if depth != 0:
                    raise ParseError("unmatched '{' in f-string", *self._pos())
                if buf:
                    parts.append(('lit', buf)); buf = ''
                sub = Parser(Lexer(s[i+1:j-1]).tokenize())
                sub.skip_newlines()
                parts.append(('expr', sub.parse_expression()))
                i = j
            elif c == '}':
                if i + 1 < len(s) and s[i+1] == '}':
                    buf += '}'; i += 2; continue
                raise ParseError("unmatched '}' in f-string", *self._pos())
            else:
                buf += c; i += 1
        if buf:
            parts.append(('lit', buf))
        return InterpolatedString(parts=parts)