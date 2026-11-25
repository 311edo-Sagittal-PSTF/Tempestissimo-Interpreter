import decimal
from decimal import Decimal, ROUND_HALF_EVEN, localcontext, InvalidOperation


DEC_PRECISION = 30
_DEC_QUANT = Decimal(1).scaleb(-DEC_PRECISION)


def make_decimal(x):
    if isinstance(x, Decimal):
        d = x
    elif isinstance(x, int):
        d = Decimal(x)
    elif isinstance(x, str):
        d = Decimal(x)
    else:
        d = Decimal(str(x))
    return _quantize(d)


def _quantize(d):
    if not d.is_finite():
        return d
    sign, digits, exp = d.as_tuple()
    int_digits = max(0, len(digits) + exp)
    needed = int_digits + DEC_PRECISION + 10
    with localcontext() as ctx:
        ctx.prec = max(100, needed)
        try:
            return d.quantize(_DEC_QUANT, rounding=ROUND_HALF_EVEN)
        except InvalidOperation:
            return d


def format_dec(d):
    s = format(d, 'f')
    if '.' in s:
        s = s.rstrip('0')
        if s.endswith('.'):
            s += '0'
    else:
        s += '.0'
    return s


# ---------- base ----------
class TValue:
    type_name = "Value"

    def truthy(self): return True
    def equals(self, other): return self is other
    def repr_str(self): return f"<{self.type_name}>"
    def hash_key(self):
        raise TypeError(f"{self.type_name} is not hashable")


# ---------- primitives ----------
class TNull(TValue):
    type_name = "Null"
    _inst = None
    def __new__(cls):
        if cls._inst is None:
            cls._inst = super().__new__(cls)
        return cls._inst
    def truthy(self): return False
    def equals(self, other): return isinstance(other, TNull)
    def repr_str(self): return "null"
    def hash_key(self): return ('null',)


class TBool(TValue):
    type_name = "Bool"
    def __init__(self, v): self.v = bool(v)
    def truthy(self): return self.v
    def equals(self, other):
        return isinstance(other, TBool) and self.v == other.v
    def repr_str(self): return "true" if self.v else "false"
    def hash_key(self): return ('bool', self.v)


class TInt(TValue):
    type_name = "Int"
    def __init__(self, v): self.v = int(v)
    def truthy(self): return self.v != 0
    def equals(self, other):
        if isinstance(other, TInt): return self.v == other.v
        if isinstance(other, TDec): return Decimal(self.v) == other.v
        return False
    def repr_str(self): return str(self.v)
    def hash_key(self): return ('int', self.v)


class TDec(TValue):
    type_name = "Dec"
    def __init__(self, v): self.v = make_decimal(v)
    def truthy(self): return self.v != 0
    def equals(self, other):
        if isinstance(other, TDec): return self.v == other.v
        if isinstance(other, TInt): return self.v == Decimal(other.v)
        return False
    def repr_str(self): return format_dec(self.v)
    def hash_key(self): return ('dec', self.v)


class TComplex(TValue):
    type_name = "Complex"
    def __init__(self, real, imag):
        self.real = real if isinstance(real, TDec) else TDec(real)
        self.imag = imag if isinstance(imag, TDec) else TDec(imag)
    def truthy(self): return self.real.v != 0 or self.imag.v != 0
    def equals(self, other):
        return (isinstance(other, TComplex)
                and self.real.v == other.real.v and self.imag.v == other.imag.v)
    def repr_str(self):
        r, i = format_dec(self.real.v), format_dec(self.imag.v)
        if self.imag.v >= 0:
            return f"{r}+{i}i"
        return f"{r}{i}i"
    def hash_key(self): return ('complex', self.real.v, self.imag.v)


class TString(TValue):
    type_name = "String"
    def __init__(self, v): self.v = str(v)
    def truthy(self): return len(self.v) > 0
    def equals(self, other):
        return isinstance(other, TString) and self.v == other.v
    def repr_str(self):
        esc = (self.v.replace('\\', '\\\\').replace('"', '\\"')
               .replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r'))
        return f'"{esc}"'
    def hash_key(self): return ('str', self.v)


# ---------- collections ----------
class TList(TValue):
    type_name = "List"
    def __init__(self, items=None): self.items = items if items is not None else []
    def truthy(self): return len(self.items) > 0
    def equals(self, other):
        if not isinstance(other, TList) or len(self.items) != len(other.items):
            return False
        return all(a.equals(b) for a, b in zip(self.items, other.items))
    def repr_str(self):
        return '[' + ', '.join(x.repr_str() for x in self.items) + ']'


class TDict(TValue):
    type_name = "Dict"
    def __init__(self): self.entries = {}
    def truthy(self): return len(self.entries) > 0
    def get(self, key):
        hk = key.hash_key()
        if hk in self.entries:
            return self.entries[hk][1]
        return None
    def set(self, key, value):
        self.entries[key.hash_key()] = (key, value)
    def remove(self, key):
        hk = key.hash_key()
        if hk in self.entries:
            del self.entries[hk]
    def keys(self): return [k for k, _ in self.entries.values()]
    def values(self): return [v for _, v in self.entries.values()]
    def items(self): return list(self.entries.values())
    def repr_str(self):
        parts = [f"{k.repr_str()}: {v.repr_str()}" for k, v in self.entries.values()]
        return '{' + ', '.join(parts) + '}'


class TPair(TValue):
    type_name = "Pair"
    def __init__(self, first, second):
        self.first = first
        self.second = second
    def truthy(self): return True
    def equals(self, other):
        return (isinstance(other, TPair)
                and self.first.equals(other.first)
                and self.second.equals(other.second))
    def repr_str(self):
        return f"({self.first.repr_str()}, {self.second.repr_str()})"
    def hash_key(self):
        return ('pair', self.first.hash_key(), self.second.hash_key())


class TRange(TValue):
    type_name = "Range"
    def __init__(self, start, end, step=1):
        self.start, self.end, self.step = start, end, step
    def truthy(self): return len(range(self.start, self.end, self.step)) > 0
    def repr_str(self):
        return f"range({self.start}, {self.end}, {self.step})"


# ---------- callables & OOP ----------
class TFunc(TValue):
    type_name = "Function"
    def __init__(self, name, params, body, closure, is_expr=False):
        self.name = name
        self.params = params
        self.body = body
        self.closure = closure
        self.is_expr = is_expr
    def repr_str(self): return f"<fn {self.name or 'lambda'}>"


class TNativeFunc(TValue):
    type_name = "Function"
    def __init__(self, name, fn): self.name, self.fn = name, fn
    def repr_str(self): return f"<native {self.name}>"


class TNativeMethod(TValue):
    type_name = "Method"
    def __init__(self, name, target, fn):
        self.name, self.target, self.fn = name, target, fn
    def repr_str(self): return f"<bound native {self.name}>"


class TClass(TValue):
    type_name = "Class"
    def __init__(self, name, parent, methods, static_methods, fields, closure):
        self.name = name
        self.parent = parent
        self.methods = methods
        self.static_methods = static_methods
        self.fields = fields
        self.closure = closure
    def find_method(self, name):
        if name in self.methods: return self.methods[name]
        if self.parent: return self.parent.find_method(name)
        return None
    def find_static(self, name):
        if name in self.static_methods: return self.static_methods[name]
        if self.parent: return self.parent.find_static(name)
        return None
    def repr_str(self): return f"<class {self.name}>"


class TInstance(TValue):
    type_name = "Instance"
    def __init__(self, cls):
        self.cls = cls
        self.fields = {f: TNull() for f in cls.fields}
    def repr_str(self): return f"<{self.cls.name} instance>"


class TBoundMethod(TValue):
    type_name = "Function"
    def __init__(self, func, instance):
        self.func, self.instance = func, instance
    def repr_str(self): return f"<bound {self.func.name}>"


class TModule(TValue):
    type_name = "Module"
    def __init__(self, name, bindings):
        self.name, self.bindings = name, bindings
    def repr_str(self): return f"<module {self.name}>"


class TSuper(TValue):
    type_name = "Super"
    def __init__(self, instance, parent_class):
        self.instance, self.parent_class = instance, parent_class
    def repr_str(self): return "<super>"


class TError(TValue):
    type_name = "Error"
    def __init__(self, message, kind='Error'):
        self.message, self.kind = message, kind
    def equals(self, other):
        return isinstance(other, TError) and self.message == other.message
    def repr_str(self): return f"{self.kind}({self.message!r})"


# ---------- numeric promotion helpers ----------
def promote(a, b):
    if isinstance(a, TComplex) or isinstance(b, TComplex):
        return _to_complex(a), _to_complex(b)
    if isinstance(a, TDec) or isinstance(b, TDec):
        return _to_dec(a), _to_dec(b)
    return a, b


def _to_dec(v):
    if isinstance(v, TDec): return v
    if isinstance(v, TInt): return TDec(Decimal(v.v))
    if isinstance(v, TBool): return TDec(Decimal(1 if v.v else 0))
    raise TypeError(f"cannot promote {v.type_name} to Dec")


def _to_complex(v):
    if isinstance(v, TComplex): return v
    if isinstance(v, TInt): return TComplex(TDec(Decimal(v.v)), TDec(Decimal(0)))
    if isinstance(v, TDec): return TComplex(v, TDec(Decimal(0)))
    if isinstance(v, TBool): return TComplex(TDec(Decimal(1 if v.v else 0)), TDec(Decimal(0)))
    raise TypeError(f"cannot promote {v.type_name} to Complex")


def is_number(v):
    return isinstance(v, (TInt, TDec, TComplex))