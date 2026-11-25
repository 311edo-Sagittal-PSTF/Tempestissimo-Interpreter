import decimal
from decimal import Decimal, ROUND_HALF_EVEN, localcontext, InvalidOperation
import math as pymath

from .errors import TempestRuntimeError, TempestThrow
from .environment import Environment
from .ast_nodes import *
from . import values as V
from .values import (
    TValue, TNull, TBool, TInt, TDec, TComplex, TString, TList, TDict, TPair,
    TRange, TFunc, TNativeFunc, TNativeMethod, TClass, TInstance, TBoundMethod,
    TModule, TSuper, TError, promote, _to_dec, _to_complex, is_number,
    DEC_PRECISION, make_decimal, format_dec,
)


class _Return(Exception):
    def __init__(self, value): self.value = value
class _Break(Exception): pass
class _Continue(Exception): pass


class Interpreter:
    def __init__(self):
        self.globals = Environment()
        self.module_cache = {}
        self.interrupt_flag = False
        self._install_builtins()

    # ---------------- entry points ----------------
    def run_source(self, source, env=None):
        from .lexer import Lexer
        from .parser import Parser
        tokens = Lexer(source).tokenize()
        program = Parser(tokens).parse_program()
        if env is None:
            env = self.globals
        return self.exec_program(program, env)

    def exec_program(self, program, env):
        result = TNull()
        for stmt in program.statements:
            r = self.exec_stmt(stmt, env)
            if r is not None:
                result = r
        return result

    # ---------------- statements ----------------
    def exec_stmt(self, node, env):
        if isinstance(node, Let):
            val = self.eval(node.value, env)
            if node.pattern:
                self._bind_pattern(node.pattern, val, env, node.is_const)
            else:
                env.declare(node.name, val, node.is_const)
            return None
        if isinstance(node, Assign):
            val = self.eval(node.value, env)
            if node.op:
                current = self.eval(node.target, env)
                val = self.binary_op(node.op, current, val)
            self._assign(node.target, val, env)
            return None
        if isinstance(node, FnDef):
            f = TFunc(name=node.name, params=node.params, body=node.body, closure=env)
            env.declare(node.name, f)
            return None
        if isinstance(node, ClassDef):
            return self._exec_class_def(node, env)
        if isinstance(node, If):
            if self.eval(node.condition, env).truthy():
                return self.exec_block(node.then_body, Environment(parent=env))
            for cond, body in node.elifs:
                if self.eval(cond, env).truthy():
                    return self.exec_block(body, Environment(parent=env))
            if node.else_body is not None:
                return self.exec_block(node.else_body, Environment(parent=env))
            return None
        if isinstance(node, While):
            result = TNull()
            while self.eval(node.condition, env).truthy():
                self._tick()
                try:
                    r = self.exec_block(node.body, Environment(parent=env))
                    if r is not None: result = r
                except _Break: break
                except _Continue: continue
            return result
        if isinstance(node, For):
            iterable = self.eval(node.iterable, env)
            result = TNull()
            for item in self._iterate(iterable):
                self._tick()
                loop_env = Environment(parent=env)
                self._bind_pattern(node.pattern, item, loop_env, False)
                try:
                    r = self.exec_block(node.body, loop_env)
                    if r is not None: result = r
                except _Break: break
                except _Continue: continue
            return result
        if isinstance(node, Break):
            raise _Break()
        if isinstance(node, Continue):
            raise _Continue()
        if isinstance(node, Return):
            val = self.eval(node.value, env) if node.value else TNull()
            raise _Return(val)
        if isinstance(node, Throw):
            raise TempestThrow(self.eval(node.value, env))
        if isinstance(node, Try):
            try:
                try:
                    self.exec_block(node.body, Environment(parent=env))
                except TempestThrow as e:
                    if node.catch_body is not None:
                        catch_env = Environment(parent=env)
                        catch_env.declare(node.catch_var, e.value)
                        self.exec_block(node.catch_body, catch_env)
                    elif node.finally_body is None:
                        raise
                except TempestRuntimeError as e:
                    if node.catch_body is not None:
                        catch_env = Environment(parent=env)
                        catch_env.declare(node.catch_var,
                                          TError(str(e), 'RuntimeError'))
                        self.exec_block(node.catch_body, catch_env)
                    elif node.finally_body is None:
                        raise
            finally:
                if node.finally_body is not None:
                    self.exec_block(node.finally_body, Environment(parent=env))
            return None
        if isinstance(node, Import):
            mod = self._load_module(node.module)
            env.declare(node.alias or node.module.split('.')[0], mod)
            return None
        if isinstance(node, FromImport):
            mod = self._load_module(node.module)
            for name, alias in node.names:
                if name not in mod.bindings:
                    raise TempestRuntimeError(f"'{name}' not found in module '{node.module}'")
                env.declare(alias or name, mod.bindings[name])
            return None
        if isinstance(node, Match):
            val = self.eval(node.value, env)
            for pattern, body in node.cases:
                ok, bindings = self._match_pattern(pattern, val, env)
                if ok:
                    menv = Environment(parent=env)
                    for k, v in bindings.items():
                        menv.declare(k, v)
                    return self.exec_block(body, menv)
            return None
        if isinstance(node, ExprStmt):
            return self.eval(node.expr, env)
        raise TempestRuntimeError(f"cannot execute {type(node).__name__}")

    def exec_block(self, body, env):
        result = TNull()
        for stmt in body:
            r = self.exec_stmt(stmt, env)
            if r is not None:
                result = r
        return result

    def _tick(self):
        if self.interrupt_flag:
            self.interrupt_flag = False
            raise TempestRuntimeError("execution interrupted")

    def _bind_pattern(self, pattern, value, env, is_const):
        if pattern[0] == 'name':
            env.declare(pattern[1], value, is_const)
        elif pattern[0] == 'pair':
            if not isinstance(value, TPair):
                raise TempestRuntimeError(f"cannot unpack {value.type_name} into pair")
            env.declare(pattern[1], value.first, is_const)
            env.declare(pattern[2], value.second, is_const)
        else:
            raise TempestRuntimeError(f"unknown pattern {pattern}")

    def _assign(self, target, value, env):
        if isinstance(target, Ident):
            env.set(target.name, value)
        elif isinstance(target, Index):
            obj = self.eval(target.obj, env)
            idx = self.eval(target.index, env)
            self._set_index(obj, idx, value)
        elif isinstance(target, Member):
            obj = self.eval(target.obj, env)
            if isinstance(obj, TInstance):
                obj.fields[target.name] = value
            elif isinstance(obj, TModule):
                obj.bindings[target.name] = value
            else:
                raise TempestRuntimeError(f"cannot set attribute on {obj.type_name}")
        else:
            raise TempestRuntimeError("invalid assignment target")

    def _set_index(self, obj, idx, value):
        if isinstance(obj, TList):
            i = self._int_index(idx)
            n = len(obj.items)
            if i < 0: i += n
            if i < 0 or i >= n:
                raise TempestRuntimeError(f"list index {i} out of range")
            obj.items[i] = value
        elif isinstance(obj, TDict):
            obj.set(idx, value)
        else:
            raise TempestRuntimeError(f"cannot index-assign {obj.type_name}")

    def _exec_class_def(self, node, env):
        parent = None
        if node.parent is not None:
            p = self.eval(node.parent, env)
            if not isinstance(p, TClass):
                raise TempestRuntimeError("parent must be a class")
            parent = p
        methods, statics, fields = {}, {}, []
        for stmt in node.body:
            if isinstance(stmt, Let):
                fields.append(stmt.name)
            elif isinstance(stmt, FnDef):
                f = TFunc(name=stmt.name, params=stmt.params,
                          body=stmt.body, closure=env)
                if stmt.is_static:
                    statics[stmt.name] = f
                else:
                    methods[stmt.name] = f
            else:
                raise TempestRuntimeError("class body may only contain let/fn declarations")
        cls = TClass(node.name, parent, methods, statics, fields, env)
        env.declare(node.name, cls)
        return None

    # ---------------- expressions ----------------
    def eval(self, node, env):
        if isinstance(node, Literal):
            kind, val = node.value
            if kind == 'int': return TInt(val)
            if kind == 'dec': return TDec(val)
            if kind == 'complex':
                real, imag = val
                return TComplex(TDec(real), TDec(imag))
            if kind == 'str': return TString(val)
            if kind == 'bool': return TBool(val)
            if kind == 'null': return TNull()
        if isinstance(node, Ident):
            return env.get(node.name)
        if isinstance(node, This):
            return env.get('this')
        if isinstance(node, Super):
            return env.get('super')
        if isinstance(node, Binary):
            return self._eval_binary(node, env)
        if isinstance(node, Unary):
            return self._eval_unary(node, env)
        if isinstance(node, Call):
            callee = self.eval(node.callee, env)
            args = [self.eval(a, env) for a in node.args]
            return self.call_value(callee, args)
        if isinstance(node, Index):
            obj = self.eval(node.obj, env)
            idx = self.eval(node.index, env)
            return self._get_index(obj, idx)
        if isinstance(node, Slice):
            return self._eval_slice(node, env)
        if isinstance(node, Member):
            obj = self.eval(node.obj, env)
            return self._get_member(obj, node.name)
        if isinstance(node, Lambda):
            return TFunc(name='<lambda>', params=node.params, body=node.body,
                         closure=env, is_expr=node.is_expr)
        if isinstance(node, ListLit):
            return TList([self.eval(e, env) for e in node.elements])
        if isinstance(node, DictLit):
            d = TDict()
            for k, v in node.pairs:
                d.set(self.eval(k, env), self.eval(v, env))
            return d
        if isinstance(node, PairLit):
            return TPair(self.eval(node.first, env), self.eval(node.second, env))
        if isinstance(node, Ternary):
            cond = self.eval(node.condition, env)
            return self.eval(node.then_expr if cond.truthy() else node.else_expr, env)
        if isinstance(node, InterpolatedString):
            out = []
            for kind, part in node.parts:
                if kind == 'lit':
                    out.append(part)
                else:
                    v = self.eval(part, env)
                    out.append(self.to_display(v))
            return TString(''.join(out))
        raise TempestRuntimeError(f"cannot eval {type(node).__name__}")

    def _eval_binary(self, node, env):
        op = node.op
        if op == 'and':
            left = self.eval(node.left, env)
            return self.eval(node.right, env) if left.truthy() else left
        if op == 'or':
            left = self.eval(node.left, env)
            return left if left.truthy() else self.eval(node.right, env)
        left = self.eval(node.left, env)
        right = self.eval(node.right, env)
        return self.binary_op(op, left, right)

    def _eval_unary(self, node, env):
        val = self.eval(node.operand, env)
        if node.op == 'not':
            return TBool(not val.truthy())
        if node.op == '-':
            if isinstance(val, TInt): return TInt(-val.v)
            if isinstance(val, TDec): return TDec(-val.v)
            if isinstance(val, TComplex):
                return TComplex(TDec(-val.real.v), TDec(-val.imag.v))
            if isinstance(val, TBool): return TInt(-(1 if val.v else 0))
            if isinstance(val, TInstance):
                m = val.cls.find_method('__neg__')
                if m: return self.call_method(val, m, [])
            raise TempestRuntimeError(f"cannot negate {val.type_name}")
        if node.op == '~':
            if isinstance(val, TInt): return TInt(~val.v)
            if isinstance(val, TBool): return TBool(not val.v)
            if isinstance(val, TInstance):
                m = val.cls.find_method('__invert__')
                if m: return self.call_method(val, m, [])
            raise TempestRuntimeError(f"cannot bitwise-invert {val.type_name}")
        raise TempestRuntimeError(f"unknown unary {node.op}")

    # ---------------- binary dispatch ----------------
    def binary_op(self, op, left, right):
        # user overload
        if isinstance(left, TInstance):
            mname = {
                '+': '__add__', '-': '__sub__', '*': '__mul__', '/': '__div__',
                '//': '__floordiv__', '%': '__mod__', '^': '__pow__',
                '`': '__xor__', '&': '__and__', '|': '__or__',
                '<<': '__shl__', '>>': '__shr__',
                '=': '__eq__', '!=': '__ne__', '<': '__lt__', '>': '__gt__',
                '<=': '__le__', '>=': '__ge__',
            }.get(op)
            if mname:
                m = left.cls.find_method(mname)
                if m:
                    r = self.call_method(left, m, [right])
                    if op == '=': return TBool(r.truthy())
                    if op == '!=': return TBool(not r.truthy())
                    return r
        if op == '+': return self._op_add(left, right)
        if op == '-': return self._op_sub(left, right)
        if op == '*': return self._op_mul(left, right)
        if op == '/': return self._op_div(left, right)
        if op == '//': return self._op_floordiv(left, right)
        if op == '%': return self._op_mod(left, right)
        if op == '^': return self._op_pow(left, right)
        if op == '&': return self._op_bit('&', left, right)
        if op == '|': return self._op_bit('|', left, right)
        if op == '`': return self._op_bit('`', left, right)
        if op == '<<': return self._op_bit('<<', left, right)
        if op == '>>': return self._op_bit('>>', left, right)
        if op == '=': return TBool(self._val_eq(left, right))
        if op == '!=': return TBool(not self._val_eq(left, right))
        if op == '<': return TBool(self._val_cmp(left, right) < 0)
        if op == '>': return TBool(self._val_cmp(left, right) > 0)
        if op == '<=': return TBool(self._val_cmp(left, right) <= 0)
        if op == '>=': return TBool(self._val_cmp(left, right) >= 0)
        if op == 'is':
            if isinstance(left, TInstance) and isinstance(right, TClass):
                return TBool(self._is_instance(left, right))
            return TBool(left is right)
        if op == 'in': return TBool(self._contains(right, left))
        if op == 'xor': return TBool(left.truthy() != right.truthy())
        raise TempestRuntimeError(f"unknown operator {op}")

    def _op_add(self, a, b):
        if isinstance(a, TString) and isinstance(b, TString): return TString(a.v + b.v)
        if isinstance(a, TList) and isinstance(b, TList): return TList(a.items + b.items)
        if is_number(a) and is_number(b):
            a, b = promote(a, b)
            if isinstance(a, TInt): return TInt(a.v + b.v)
            if isinstance(a, TDec): return TDec(a.v + b.v)
            return TComplex(TDec(a.real.v + b.real.v), TDec(a.imag.v + b.imag.v))
        raise TempestRuntimeError(f"cannot add {a.type_name} and {b.type_name}")

    def _op_sub(self, a, b):
        if is_number(a) and is_number(b):
            a, b = promote(a, b)
            if isinstance(a, TInt): return TInt(a.v - b.v)
            if isinstance(a, TDec): return TDec(a.v - b.v)
            return TComplex(TDec(a.real.v - b.real.v), TDec(a.imag.v - b.imag.v))
        raise TempestRuntimeError(f"cannot subtract {b.type_name} from {a.type_name}")

    def _op_mul(self, a, b):
        if isinstance(a, TString) and isinstance(b, TInt): return TString(a.v * b.v)
        if isinstance(a, TInt) and isinstance(b, TString): return TString(b.v * a.v)
        if isinstance(a, TList) and isinstance(b, TInt): return TList(a.items * b.v)
        if is_number(a) and is_number(b):
            a, b = promote(a, b)
            if isinstance(a, TInt): return TInt(a.v * b.v)
            if isinstance(a, TDec): return TDec(a.v * b.v)
            # complex * complex
            r = a.real.v * b.real.v - a.imag.v * b.imag.v
            i = a.real.v * b.imag.v + a.imag.v * b.real.v
            return TComplex(TDec(r), TDec(i))
        raise TempestRuntimeError(f"cannot multiply {a.type_name} and {b.type_name}")

    def _op_div(self, a, b):
        if is_number(a) and is_number(b):
            a, b = promote(a, b)
            if isinstance(a, TInt): a, b = _to_dec(a), _to_dec(b)
            if isinstance(a, TDec):
                if b.v == 0: raise TempestRuntimeError("division by zero")
                with localcontext() as ctx:
                    ctx.prec = 100
                    return TDec(a.v / b.v)
            # complex division
            if b.real.v == 0 and b.imag.v == 0:
                raise TempestRuntimeError("division by zero")
            denom = b.real.v * b.real.v + b.imag.v * b.imag.v
            r = (a.real.v * b.real.v + a.imag.v * b.imag.v) / denom
            i = (a.imag.v * b.real.v - a.real.v * b.imag.v) / denom
            return TComplex(TDec(r), TDec(i))
        raise TempestRuntimeError(f"cannot divide {a.type_name} by {b.type_name}")

    def _op_floordiv(self, a, b):
        if is_number(a) and is_number(b):
            a, b = promote(a, b)
            if isinstance(a, TInt): return TInt(a.v // b.v)
            if isinstance(a, TDec):
                if b.v == 0: raise TempestRuntimeError("division by zero")
                return TDec((a.v / b.v).to_integral_value(rounding='ROUND_FLOOR'))
        raise TempestRuntimeError(f"cannot // {a.type_name} and {b.type_name}")

    def _op_mod(self, a, b):
        if is_number(a) and is_number(b):
            a, b = promote(a, b)
            if isinstance(a, TInt): return TInt(a.v % b.v)
            if isinstance(a, TDec): return TDec(a.v % b.v)
        raise TempestRuntimeError(f"cannot % {a.type_name} and {b.type_name}")

    def _op_pow(self, a, b):
        if is_number(a) and is_number(b):
            a, b = promote(a, b)
            if isinstance(a, TInt) and isinstance(b, TInt):
                if b.v >= 0:
                    return TInt(a.v ** b.v)
                return TDec(_dec_pow(Decimal(a.v), b.v))
            if isinstance(a, TInt): a = _to_dec(a)
            if isinstance(b, TInt): b = _to_dec(b)
            if isinstance(a, TDec) and isinstance(b, TDec):
                return TDec(_dec_pow(a.v, b.v))
        raise TempestRuntimeError(f"cannot ^ {a.type_name} and {b.type_name}")

    def _op_bit(self, op, a, b):
        if isinstance(a, TInt) and isinstance(b, TInt):
            if op == '&': return TInt(a.v & b.v)
            if op == '|': return TInt(a.v | b.v)
            if op == '`': return TInt(a.v ^ b.v)
            if op == '<<': return TInt(a.v << b.v)
            if op == '>>': return TInt(a.v >> b.v)
        if op == '&' and isinstance(a, TBool) and isinstance(b, TBool):
            return TBool(a.v & b.v)
        if op == '|' and isinstance(a, TBool) and isinstance(b, TBool):
            return TBool(a.v | b.v)
        if op == '`' and isinstance(a, TBool) and isinstance(b, TBool):
            return TBool(a.v ^ b.v)
        raise TempestRuntimeError(f"cannot {op} {a.type_name} and {b.type_name}")

    def _val_eq(self, a, b):
        return a.equals(b)

    def _val_cmp(self, a, b):
        if is_number(a) and is_number(b):
            if isinstance(a, TComplex) or isinstance(b, TComplex):
                raise TempestRuntimeError("complex numbers are not ordered")
            a, b = promote(a, b)
            if isinstance(a, TInt): return (a.v > b.v) - (a.v < b.v)
            if isinstance(a, TDec): return (a.v > b.v) - (a.v < b.v)
        if isinstance(a, TString) and isinstance(b, TString):
            return (a.v > b.v) - (a.v < b.v)
        raise TempestRuntimeError(f"cannot compare {a.type_name} and {b.type_name}")

    def _contains(self, container, item):
        if isinstance(container, TList):
            return any(x.equals(item) for x in container.items)
        if isinstance(container, TString):
            return isinstance(item, TString) and item.v in container.v
        if isinstance(container, TDict):
            try:
                return container.get(item) is not None
            except Exception:
                return False
        if isinstance(container, TPair):
            return container.first.equals(item) or container.second.equals(item)
        raise TempestRuntimeError(f"'in' not supported for {container.type_name}")

    def _is_instance(self, inst, cls):
        c = inst.cls
        while c is not None:
            if c is cls: return True
            c = c.parent
        return False

    # ---------------- indexing / slicing ----------------
    def _int_index(self, idx):
        if isinstance(idx, TInt): return idx.v
        if isinstance(idx, TBool): return int(idx.v)
        raise TempestRuntimeError(f"index must be Int, got {idx.type_name}")

    def _get_index(self, obj, idx):
        if isinstance(obj, TList):
            i = self._int_index(idx)
            n = len(obj.items)
            if i < 0: i += n
            if i < 0 or i >= n:
                raise TempestRuntimeError(f"list index {i} out of range")
            return obj.items[i]
        if isinstance(obj, TString):
            i = self._int_index(idx)
            n = len(obj.v)
            if i < 0: i += n
            if i < 0 or i >= n:
                raise TempestRuntimeError(f"string index {i} out of range")
            return TString(obj.v[i])
        if isinstance(obj, TDict):
            v = obj.get(idx)
            if v is None:
                raise TempestRuntimeError(f"key {idx.repr_str()} not found")
            return v
        if isinstance(obj, TPair):
            i = self._int_index(idx)
            if i == 0 or i == -2: return obj.first
            if i == 1 or i == -1: return obj.second
            raise TempestRuntimeError(f"pair index {i} out of range")
        if isinstance(obj, TRange):
            i = self._int_index(idx)
            r = list(range(obj.start, obj.end, obj.step))
            n = len(r)
            if i < 0: i += n
            return TInt(r[i])
        if isinstance(obj, TInstance):
            m = obj.cls.find_method('__getitem__')
            if m:
                return self.call_method(obj, m, [idx])
        raise TempestRuntimeError(f"cannot index {obj.type_name}")

    def _eval_slice(self, node, env):
        obj = self.eval(node.obj, env)
        start = self.eval(node.start, env).v if node.start else None
        end = self.eval(node.end, env).v if node.end else None
        step = self.eval(node.step, env).v if node.step else None
        if isinstance(obj, (TList, TString)):
            seq = obj.items if isinstance(obj, TList) else list(obj.v)
            result = seq[start:end:step]
            if isinstance(obj, TList): return TList(result)
            return TString(''.join(result))
        raise TempestRuntimeError(f"cannot slice {obj.type_name}")

    # ---------------- member access ----------------
    def _get_member(self, obj, name):
        if isinstance(obj, TModule):
            if name in obj.bindings:
                return obj.bindings[name]
            raise TempestRuntimeError(f"module '{obj.name}' has no attribute '{name}'")
        if isinstance(obj, TInstance):
            if name in obj.fields:
                return obj.fields[name]
            m = obj.cls.find_method(name)
            if m: return TBoundMethod(m, obj)
            sm = obj.cls.find_static(name)
            if sm: return sm
            raise TempestRuntimeError(f"'{obj.cls.name}' has no attribute '{name}'")
        if isinstance(obj, TClass):
            sm = obj.find_static(name)
            if sm: return sm
            m = obj.find_method(name)
            if m: return m
            raise TempestRuntimeError(f"class '{obj.name}' has no attribute '{name}'")
        if isinstance(obj, TSuper):
            if obj.parent_class is None:
                raise TempestRuntimeError("'super' has no parent class")
            m = obj.parent_class.find_method(name)
            if m: return TBoundMethod(m, obj.instance)
            raise TempestRuntimeError(f"no method '{name}' on super")
        if isinstance(obj, TError):
            if name == 'message': return TString(obj.message)
            if name == 'kind': return TString(obj.kind)
            raise TempestRuntimeError(f"Error has no attribute '{name}'")
        if isinstance(obj, TPair):
            if name == 'first': return obj.first
            if name == 'second': return obj.second
        if isinstance(obj, TList) and name in self.native_methods['List']:
            return TNativeMethod(name, obj, self.native_methods['List'][name])
        if isinstance(obj, TString) and name in self.native_methods['String']:
            return TNativeMethod(name, obj, self.native_methods['String'][name])
        if isinstance(obj, TDict) and name in self.native_methods['Dict']:
            return TNativeMethod(name, obj, self.native_methods['Dict'][name])
        if isinstance(obj, TRange) and name == 'length':
            return TInt(len(range(obj.start, obj.end, obj.step)))
        if isinstance(obj, TList) and name == 'length':
            return TInt(len(obj.items))
        if isinstance(obj, TString) and name == 'length':
            return TInt(len(obj.v))
        if isinstance(obj, TDict) and name == 'length':
            return TInt(len(obj.entries))
        raise TempestRuntimeError(f"{obj.type_name} has no attribute '{name}'")

    # ---------------- calls ----------------
    def call_value(self, callee, args):
        if isinstance(callee, TFunc):
            return self.call_function(callee, args)
        if isinstance(callee, TBoundMethod):
            return self.call_method(callee.instance, callee.func, args)
        if isinstance(callee, TNativeFunc):
            return callee.fn(self, args)
        if isinstance(callee, TNativeMethod):
            return callee.fn(self, callee.target, args)
        if isinstance(callee, TClass):
            return self.instantiate(callee, args)
        raise TempestRuntimeError(f"{callee.type_name} is not callable")

    def call_function(self, func, args):
        env = Environment(parent=func.closure)
        self._bind_args(func.params, args, env, func.closure)
        if func.is_expr:
            return self.eval(func.body, env)
        try:
            self.exec_block(func.body, env)
        except _Return as r:
            return r.value
        return TNull()

    def call_method(self, instance, func, args):
        env = Environment(parent=func.closure)
        env.declare('this', instance)
        env.declare('super', TSuper(instance, instance.cls.parent))
        self._bind_args(func.params, args, env, func.closure)
        try:
            self.exec_block(func.body, env)
        except _Return as r:
            return r.value
        return TNull()

    def call_static(self, func, args):
        env = Environment(parent=func.closure)
        self._bind_args(func.params, args, env, func.closure)
        try:
            self.exec_block(func.body, env)
        except _Return as r:
            return r.value
        return TNull()

    def _bind_args(self, params, args, env, closure):
        arg_idx = 0
        for pname, pdefault in params:
            if pname == '*':
                env.declare(pdefault, TList(list(args[arg_idx:])))
                arg_idx = len(args)
            else:
                if arg_idx < len(args):
                    val = args[arg_idx]; arg_idx += 1
                elif pdefault is not None:
                    val = self.eval(pdefault, closure)
                else:
                    raise TempestRuntimeError(f"missing argument '{pname}'")
                env.declare(pname, val)

    def instantiate(self, cls, args):
        inst = TInstance(cls)
        init = cls.find_method('init')
        if init is not None:
            self.call_method(inst, init, args)
        return inst

    # ---------------- iteration ----------------
    def _iterate(self, val):
        if isinstance(val, TList): return list(val.items)
        if isinstance(val, TString): return [TString(c) for c in val.v]
        if isinstance(val, TDict): return [TPair(k, v) for k, v in val.entries.values()]
        if isinstance(val, TPair): return [val.first, val.second]
        if isinstance(val, TRange): return [TInt(i) for i in range(val.start, val.end, val.step)]
        raise TempestRuntimeError(f"cannot iterate over {val.type_name}")

    # ---------------- match patterns ----------------
    def _match_pattern(self, pattern, value, env):
        kind = pattern[0]
        if kind == 'default':
            return True, {}
        if kind == 'pair':
            if not isinstance(value, TPair): return False, {}
            return True, {pattern[1]: value.first, pattern[2]: value.second}
        if kind == 'list':
            if not isinstance(value, TList) or len(value.items) != len(pattern[1]):
                return False, {}
            return True, {n: v for n, v in zip(pattern[1], value.items)}
        if kind == 'expr':
            pat = self.eval(pattern[1], env)
            return pat.equals(value), {}
        return False, {}

    # ---------------- display / repr ----------------
    def to_display(self, v):
        if isinstance(v, TString): return v.v
        return v.repr_str()

    def repr_of(self, v):
        return v.repr_str()

    # ---------------- modules ----------------
    def _load_module(self, name):
        if name in self.module_cache:
            return self.module_cache[name]
        from .builtins import BUILTIN_MODULES
        if name not in BUILTIN_MODULES:
            raise TempestRuntimeError(f"unknown module '{name}'")
        mod = BUILTIN_MODULES[name](self)
        self.module_cache[name] = mod
        return mod

    # ---------------- builtins installation ----------------
    def _install_builtins(self):
        from .builtins.core import install_core
        install_core(self)
        self.native_methods = self._make_native_methods()

    def _make_native_methods(self):
        return {
            'List': {
                'append': lambda i, xs, a: (xs.items.append(a[0]), TNull())[1],
                'extend': lambda i, xs, a: (xs.items.extend(i._iterate(a[0])), TNull())[1],
                'pop':    lambda i, xs, a: xs.items.pop(i._int_index(a[0])) if a else xs.items.pop(),
                'insert': lambda i, xs, a: (xs.items.insert(i._int_index(a[0]), a[1]), TNull())[1],
                'remove': lambda i, xs, a: (xs.items.remove(next(x for x in xs.items if x.equals(a[0]))), TNull())[1],
                'index':  lambda i, xs, a: TInt(next(j for j, x in enumerate(xs.items) if x.equals(a[0]))),
                'count':  lambda i, xs, a: TInt(sum(1 for x in xs.items if x.equals(a[0]))),
                'map':    lambda i, xs, a: TList([i.call_value(a[0], [x]) for x in xs.items]),
                'filter': lambda i, xs, a: TList([x for x in xs.items if i.call_value(a[0], [x]).truthy()]),
                'each':   lambda i, xs, a: [i.call_value(a[0], [x]) for x in xs.items] and TNull(),
                'reverse':lambda i, xs, a: (xs.items.reverse(), TNull())[1],
                'sort':   lambda i, xs, a: self._list_sort(xs, a),
                'copy':   lambda i, xs, a: TList(list(xs.items)),
                'join':   lambda i, xs, a: TString((a[0].v if a else '').join(
                    i.to_display(x) for x in xs.items)),
                'slice':  lambda i, xs, a: TList(xs.items[i._int_index(a[0]):i._int_index(a[1])]),
            },
            'String': {
                'upper':     lambda i, s, a: TString(s.v.upper()),
                'lower':     lambda i, s, a: TString(s.v.lower()),
                'title':     lambda i, s, a: TString(s.v.title()),
                'strip':     lambda i, s, a: TString(s.v.strip(a[0].v if a else None)),
                'lstrip':    lambda i, s, a: TString(s.v.lstrip(a[0].v if a else None)),
                'rstrip':    lambda i, s, a: TString(s.v.rstrip(a[0].v if a else None)),
                'split':     lambda i, s, a: TList([TString(x) for x in
                                                     (s.v.split(a[0].v) if a else s.v.split())]),
                'replace':   lambda i, s, a: TString(s.v.replace(a[0].v, a[1].v)),
                'find':      lambda i, s, a: TInt(s.v.find(a[0].v)),
                'startswith':lambda i, s, a: TBool(s.v.startswith(a[0].v)),
                'endswith':  lambda i, s, a: TBool(s.v.endswith(a[0].v)),
                'repeat':    lambda i, s, a: TString(s.v * i._int_index(a[0])),
                'chars':     lambda i, s, a: TList([TString(c) for c in s.v]),
                'pad_left':  lambda i, s, a: TString(s.v.rjust(i._int_index(a[0]),
                                                               a[1].v if len(a) > 1 else ' ')),
                'pad_right': lambda i, s, a: TString(s.v.ljust(i._int_index(a[0]),
                                                               a[1].v if len(a) > 1 else ' ')),
                'to_int':    lambda i, s, a: TInt(int(s.v)),
                'to_dec':    lambda i, s, a: TDec(s.v),
                'is_digit':  lambda i, s, a: TBool(s.v.isdigit()),
                'is_alpha':  lambda i, s, a: TBool(s.v.isalpha()),
                'is_space':  lambda i, s, a: TBool(s.v.isspace()),
            },
            'Dict': {
                'get':     lambda i, d, a: d.get(a[0]) if len(a) == 1 or d.get(a[0]) is not None else a[1],
                'has':     lambda i, d, a: TBool(a[0].hash_key() in d.entries),
                'keys':    lambda i, d, a: TList(d.keys()),
                'values':  lambda i, d, a: TList(d.values()),
                'items':   lambda i, d, a: TList([TPair(k, v) for k, v in d.entries.values()]),
                'remove':  lambda i, d, a: (d.remove(a[0]), TNull())[1],
                'copy':    lambda i, d, a: self._dict_copy(d),
            },
        }

    def _list_sort(self, xs, args):
        key = args[0] if args else None
        if key is None:
            xs.items.sort(key=lambda v: (v.v if hasattr(v, 'v') else 0, v.type_name))
        else:
            xs.items.sort(key=lambda v: self.call_value(key, [v]).v)
        return TNull()

    def _dict_copy(self, d):
        nd = TDict()
        for k, v in d.entries.values():
            nd.set(k, v)
        return nd


def _dec_pow(base: Decimal, exp):
    if isinstance(exp, Decimal):
        if exp == exp.to_integral_value():
            exp = int(exp)
        else:
            return make_decimal(str(pymath.exp(float(exp) * pymath.log(float(base)))))
    if exp < 0:
        with localcontext() as ctx:
            ctx.prec = 100
            return (Decimal(1) / (base ** -exp))
    with localcontext() as ctx:
        ctx.prec = 100
        return base ** exp