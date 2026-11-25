import json as _json
from ..values import (
    TNull, TBool, TInt, TDec, TString, TList, TDict, TPair,
    TNativeFunc, TModule, make_decimal,
)


def build(interp):
    b = {}

    def native(name):
        def deco(fn):
            b[name] = TNativeFunc(name, fn)
            return fn
        return deco

    def py_to_t(pv):
        if pv is None: return TNull()
        if isinstance(pv, bool): return TBool(pv)
        if isinstance(pv, int): return TInt(pv)
        if isinstance(pv, float): return TDec(pv)
        if isinstance(pv, str): return TString(pv)
        if isinstance(pv, list): return TList([py_to_t(x) for x in pv])
        if isinstance(pv, dict):
            d = TDict()
            for k, v in pv.items():
                d.set(TString(str(k)), py_to_t(v))
            return d
        return TNull()

    def t_to_py(tv):
        if isinstance(tv, TNull): return None
        if isinstance(tv, TBool): return tv.v
        if isinstance(tv, TInt): return tv.v
        if isinstance(tv, TDec): return float(tv.v)
        if isinstance(tv, TString): return tv.v
        if isinstance(tv, TList): return [t_to_py(x) for x in tv.items]
        if isinstance(tv, TDict):
            return {k.v: t_to_py(v) for k, v in tv.entries.values()}
        if isinstance(tv, TPair):
            return [t_to_py(tv.first), t_to_py(tv.second)]
        return str(tv)

    @native('parse')
    def _parse(i, a):
        return py_to_t(_json.loads(a[0].v))

    @native('stringify')
    def _stringify(i, a):
        return TString(_json.dumps(t_to_py(a[0])))

    @native('pretty')
    def _pretty(i, a):
        return TString(_json.dumps(t_to_py(a[0]), indent=2))

    return TModule('json', b)