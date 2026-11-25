import random as _random
import uuid as _uuid
from ..values import (
    TInt, TDec, TList, TString, TNativeFunc, TModule,
)


def build(interp):
    b = {}

    def native(name):
        def deco(fn):
            b[name] = TNativeFunc(name, fn)
            return fn
        return deco

    @native('seed')      ; def _s(i, a): _random.seed(i._int_index(a[0])); return TInt(0)
    @native('random')    ; def _r(i, a): return TDec(_random.random())
    @native('randint')   ; def _ri(i, a): return TInt(_random.randint(i._int_index(a[0]), i._int_index(a[1])))
    @native('randrange') ; def _rr(i, a): return TInt(_random.randrange(*[i._int_index(x) for x in a]))
    @native('uniform')   ; def _u(i, a): return TDec(_random.uniform(float(a[0].v), float(a[1].v)))
    @native('gauss')     ; def _g(i, a): return TDec(_random.gauss(float(a[0].v), float(a[1].v)))
    @native('normal')    ; def _n(i, a): return TDec(_random.normalvariate(float(a[0].v), float(a[1].v)))

    @native('choice')
    def _c(i, a):
        return _random.choice(i._iterate(a[0]))

    @native('choices')
    def _cs(i, a):
        return TList(_random.choices(i._iterate(a[0]), k=i._int_index(a[1])))

    @native('shuffle')
    def _sh(i, a):
        lst = i._iterate(a[0])
        _random.shuffle(lst)
        a[0].items[:] = lst
        return a[0]

    @native('sample')
    def _sm(i, a):
        return TList(_random.sample(i._iterate(a[0]), i._int_index(a[1])))

    @native('uuid4')
    def _uu(i, a):
        return TString(str(_uuid.uuid4()))

    return TModule('random', b)