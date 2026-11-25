import time as _time
from datetime import datetime
from ..values import TDec, TInt, TString, TNull, TNativeFunc, TModule


def build(interp):
    b = {}

    def native(name):
        def deco(fn):
            b[name] = TNativeFunc(name, fn)
            return fn
        return deco

    @native('now')       ; def _now(i, a): return TDec(_time.time())
    @native('time')      ; def _time_fn(i, a): return TDec(_time.time())
    @native('monotonic') ; def _mono(i, a): return TDec(_time.monotonic())
    @native('perf_counter') ; def _pc(i, a): return TDec(_time.perf_counter())
    @native('sleep')     ; def _sleep(i, a): _time.sleep(float(a[0].v)); return TNull()

    @native('format')
    def _format(i, a):
        ts = float(a[0].v)
        fmt = a[1].v if len(a) > 1 else '%Y-%m-%d %H:%M:%S'
        return TString(datetime.fromtimestamp(ts).strftime(fmt))

    @native('parse')
    def _parse(i, a):
        fmt = a[1].v if len(a) > 1 else '%Y-%m-%d %H:%M:%S'
        return TDec(datetime.strptime(a[0].v, fmt).timestamp())

    @native('year')     ; def _y(i, a): return TInt(datetime.fromtimestamp(float(a[0].v)).year)
    @native('month')    ; def _m(i, a): return TInt(datetime.fromtimestamp(float(a[0].v)).month)
    @native('day')      ; def _d(i, a): return TInt(datetime.fromtimestamp(float(a[0].v)).day)
    @native('hour')     ; def _h(i, a): return TInt(datetime.fromtimestamp(float(a[0].v)).hour)
    @native('minute')   ; def _mi(i, a): return TInt(datetime.fromtimestamp(float(a[0].v)).minute)
    @native('second')   ; def _s(i, a): return TInt(datetime.fromtimestamp(float(a[0].v)).second)
    @native('timezone') ; def _tz(i, a): return TString('local')

    return TModule('time', b)