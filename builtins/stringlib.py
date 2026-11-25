import base64 as _b64
from ..values import TString, TList, TInt, TBool, TNativeFunc, TModule


def build(interp):
    b = {}

    def native(name):
        def deco(fn):
            b[name] = TNativeFunc(name, fn)
            return fn
        return deco

    @native('upper')       ; def _u(i, a): return TString(a[0].v.upper())
    @native('lower')       ; def _l(i, a): return TString(a[0].v.lower())
    @native('title')       ; def _t(i, a): return TString(a[0].v.title())
    @native('strip')       ; def _s(i, a): return TString(a[0].v.strip(a[1].v if len(a) > 1 else None))
    @native('split')       ; def _sp(i, a): return TList([TString(x) for x in (a[0].v.split(a[1].v) if len(a) > 1 else a[0].v.split())])
    @native('join')        ; def _j(i, a):  return TString(a[0].v.join(i.to_display(x) for x in i._iterate(a[1])))
    @native('replace')     ; def _r(i, a): return TString(a[0].v.replace(a[1].v, a[2].v))
    @native('find')        ; def _f(i, a): return TInt(a[0].v.find(a[1].v))
    @native('startswith')  ; def _sw(i, a): return TBool(a[0].v.startswith(a[1].v))
    @native('endswith')    ; def _ew(i, a): return TBool(a[0].v.endswith(a[1].v))
    @native('repeat')      ; def _rp(i, a): return TString(a[0].v * i._int_index(a[1]))
    @native('chars')       ; def _ch(i, a): return TList([TString(c) for c in a[0].v])
    @native('pad_left')    ; def _pl(i, a): return TString(a[0].v.rjust(i._int_index(a[1]), a[2].v if len(a) > 2 else ' '))
    @native('pad_right')   ; def _pr(i, a): return TString(a[0].v.ljust(i._int_index(a[1]), a[2].v if len(a) > 2 else ' '))
    @native('is_digit')    ; def _id(i, a): return TBool(a[0].v.isdigit())
    @native('is_alpha')    ; def _ia(i, a): return TBool(a[0].v.isalpha())
    @native('is_space')    ; def _is(i, a): return TBool(a[0].v.isspace())
    @native('to_int')      ; def _ti(i, a): return TInt(int(a[0].v))
    @native('to_dec')      ; def _td(i, a): return TDec(a[0].v)

    @native('etoc')
    def _etoc(i, a):
        cp = i._int_index(a[0])
        if cp < 0 or cp > 0x10FFFF:
            raise Exception(f"encoding point {cp} out of range")
        return TString(chr(cp))

    @native('ctoe')
    def _ctoe(i, a):
        s = a[0].v
        if len(s) != 1:
            raise Exception("ctoe expects a single code point")
        return TInt(ord(s))

    @native('base64_encode')
    def _b64e(i, a):
        raw = a[0].v.encode('utf-8')
        return TString(_b64.b64encode(raw).decode('ascii'))

    @native('base64_decode')
    def _b64d(i, a):
        try:
            raw = _b64.b64decode(a[0].v)
            return TString(raw.decode('utf-8'))
        except Exception as e:
            raise Exception(f"base64 decode failed: {e}")

    @native('format')
    def _fmt(i, a):
        # very simple: first arg is template, remaining args positional
        template = a[0].v
        for j, arg in enumerate(a[1:], start=1):
            template = template.replace('{' + str(j - 1) + '}', i.to_display(arg))
        return TString(template)

    return TModule('string', b)


# re-import TDec where needed
from ..values import TDec