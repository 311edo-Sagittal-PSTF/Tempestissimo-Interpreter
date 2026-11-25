import math as pymath
from decimal import Decimal, localcontext

from ..values import (
    TDec, TInt, TComplex, TString, TBool, TNativeFunc, TModule, TList,
    make_decimal, _to_dec, is_number,
)


def build(interp):
    b = {}

    def native(name):
        def deco(fn):
            b[name] = TNativeFunc(name, fn)
            return fn
        return deco

    def D(x):
        return TDec(make_decimal(str(x)))

    b['pi'] = D(pymath.pi)
    b['e'] = D(pymath.e)
    b['tau'] = D(pymath.tau)
    b['I'] = TComplex(TDec(0), TDec(1))

    @native('abs')
    def _abs(i, a):
        v = a[0]
        if isinstance(v, TInt): return TInt(abs(v.v))
        if isinstance(v, TDec): return TDec(abs(v.v))
        raise Exception(f"abs() on {v.type_name}")

    @native('sqrt')
    def _sqrt(i, a):
        if isinstance(a[0], TComplex):
            return a[0]
        return TDec(_to_dec(a[0]).v.sqrt())

    @native('cbrt')
    def _cbrt(i, a):
        v = float(_to_dec(a[0]).v)
        return D(v ** (1/3))

    @native('isqrt')
    def _isqrt(i, a):
        return TInt(pymath.isqrt(i._int_index(a[0])))

    @native('exp')
    def _exp(i, a):
        return D(pymath.exp(float(_to_dec(a[0]).v)))

    @native('ln')
    def _ln(i, a):
        v = _to_dec(a[0]).v
        if v <= 0: raise Exception("ln of non-positive")
        return D(pymath.log(float(v)))

    @native('log')
    def _log(i, a):
        """Generic logarithm: log(x) -> natural; log(x, base) -> base log."""
        x = float(_to_dec(a[0]).v)
        if x <= 0: raise Exception("log of non-positive")
        if len(a) > 1:
            base = float(_to_dec(a[1]).v)
            return D(pymath.log(x, base))
        return D(pymath.log(x))

    @native('log2')
    def _log2(i, a):
        return D(pymath.log2(float(_to_dec(a[0]).v)))

    @native('log10')
    def _log10(i, a):
        return D(pymath.log10(float(_to_dec(a[0]).v)))

    @native('floor')
    def _floor(i, a):
        return TInt(int(pymath.floor(_to_dec(a[0]).v)))

    @native('ceil')
    def _ceil(i, a):
        return TInt(int(pymath.ceil(_to_dec(a[0]).v)))

    @native('round')
    def _round(i, a):
        v = _to_dec(a[0]).v
        if len(a) > 1:
            return TDec(round(v, i._int_index(a[1])))
        return TInt(int(round(v)))

    @native('trunc')
    def _trunc(i, a):
        return TInt(int(_to_dec(a[0]).v))

    @native('hypot')
    def _hypot(i, a):
        return D(pymath.hypot(float(_to_dec(a[0]).v), float(_to_dec(a[1]).v)))

    @native('pow')
    def _pow(i, a):
        return i.binary_op('^', a[0], a[1])

    @native('gcd')
    def _gcd(i, a):
        return TInt(pymath.gcd(i._int_index(a[0]), i._int_index(a[1])))

    @native('lcm')
    def _lcm(i, a):
        return TInt(pymath.lcm(i._int_index(a[0]), i._int_index(a[1])))

    @native('factorial')
    def _fact(i, a):
        return TInt(pymath.factorial(i._int_index(a[0])))

    @native('comb')
    def _comb(i, a):
        return TInt(pymath.comb(i._int_index(a[0]), i._int_index(a[1])))

    @native('perm')
    def _perm(i, a):
        return TInt(pymath.perm(i._int_index(a[0]), i._int_index(a[1])))

    @native('isprime')
    def _isprime(i, a):
        n = i._int_index(a[0])
        if n < 2: return TBool(False)
        for d in range(2, int(n**0.5) + 1):
            if n % d == 0: return TBool(False)
        return TBool(True)

    @native('primes')
    def _primes(i, a):
        n = i._int_index(a[0])
        result = []
        for k in range(2, n + 1):
            if all(k % d for d in range(2, int(k**0.5) + 1)):
                result.append(TInt(k))
        return TList(result)

    @native('degrees')
    def _deg(i, a):
        return D(pymath.degrees(float(_to_dec(a[0]).v)))

    @native('radians')
    def _rad(i, a):
        return D(pymath.radians(float(_to_dec(a[0]).v)))

    for name in ('sin', 'cos', 'tan', 'asin', 'acos', 'atan',
                 'sinh', 'cosh', 'tanh', 'exp', 'log1p', 'log2', 'log10'):
        def make(fname):
            def f(i, a):
                return D(getattr(pymath, fname)(float(_to_dec(a[0]).v)))
            return f
        if name not in b:
            b[name] = TNativeFunc(name, make(name))

    @native('atan2')
    def _atan2(i, a):
        return D(pymath.atan2(float(_to_dec(a[0]).v), float(_to_dec(a[1]).v)))

    @native('real')
    def _real(i, a):
        v = a[0]
        if isinstance(v, TComplex): return v.real
        return _to_dec(v)

    @native('imag')
    def _imag(i, a):
        v = a[0]
        if isinstance(v, TComplex): return v.imag
        return TDec(0)

    @native('conj')
    def _conj(i, a):
        v = a[0]
        if isinstance(v, TComplex):
            return TComplex(v.real, TDec(-v.imag.v))
        return v

    @native('arg')
    def _arg(i, a):
        v = a[0]
        if isinstance(v, TComplex):
            return D(pymath.atan2(float(v.imag.v), float(v.real.v)))
        v = _to_dec(v)
        return TDec(0) if v.v >= 0 else D(pymath.pi)

    @native('abs_complex')
    def _absc(i, a):
        v = a[0]
        if isinstance(v, TComplex):
            return TDec((v.real.v * v.real.v + v.imag.v * v.imag.v).sqrt())
        return TDec(abs(_to_dec(v).v))

    @native('min')
    def _min(i, a): return interp.call_value(interp.globals.get('min'), a)

    @native('max')
    def _max(i, a): return interp.call_value(interp.globals.get('max'), a)

    @native('sign')
    def _sign(i, a):
        v = _to_dec(a[0]).v
        if v > 0: return TInt(1)
        if v < 0: return TInt(-1)
        return TInt(0)

    @native('clamp')
    def _clamp(i, a):
        v, lo, hi = a
        if i._val_cmp(v, lo) < 0: return lo
        if i._val_cmp(v, hi) > 0: return hi
        return v

    @native('set_precision')
    def _sp(i, a):
        return TNull()

    @native('get_precision')
    def _gp(i, a):
        return TInt(30)

    return TModule('math', b)