import os
import sys
from ..values import (
    TString, TList, TDict, TInt, TBool, TNull, TNativeFunc, TModule,
)


def build(interp):
    b = {}

    def native(name):
        def deco(fn):
            b[name] = TNativeFunc(name, fn)
            return fn
        return deco

    b['name'] = TString(os.name)
    b['platform'] = TString(sys.platform)

    @native('getcwd')     ; def _cwd(i, a): return TString(os.getcwd())
    @native('chdir')      ; def _cd(i, a): return (os.chdir(a[0].v), TNull())[1]
    @native('listdir')    ; def _ls(i, a): return TList([TString(x) for x in
                                                          sorted(os.listdir(a[0].v if a else '.'))])
    @native('mkdir')      ; def _md(i, a): return (os.mkdir(a[0].v), TNull())[1]
    @native('makedirs')   ; def _mds(i, a): return (os.makedirs(a[0].v, exist_ok=True), TNull())[1]
    @native('rmdir')      ; def _rm(i, a): return (os.rmdir(a[0].v), TNull())[1]
    @native('remove')     ; def _r(i, a): return (os.remove(a[0].v), TNull())[1]
    @native('rename')     ; def _mv(i, a): return (os.rename(a[0].v, a[1].v), TNull())[1]
    @native('exists')     ; def _ex(i, a): return TBool(os.path.exists(a[0].v))
    @native('isfile')     ; def _if(i, a): return TBool(os.path.isfile(a[0].v))
    @native('isdir')      ; def _id(i, a): return TBool(os.path.isdir(a[0].v))
    @native('getenv')     ; def _ge(i, a): return TString(os.getenv(a[0].v) or '')
    @native('setenv')     ; def _se(i, a): os.environ[a[0].v] = a[1].v; return TNull()

    @native('stat')
    def _st(i, a):
        s = os.stat(a[0].v)
        d = TDict()
        for k, v in [('size', TInt(s.st_size)), ('mode', TInt(s.st_mode)),
                     ('mtime', TInt(int(s.st_mtime)))]:
            d.set(TString(k), v)
        return d

    @native('exit')
    def _exit(i, a):
        raise SystemExit(a[0].v if a else 0)

    path = {}
    def path_native(name, fn):
        path[name] = TNativeFunc(name, fn)
    path_native('join', lambda i, a: TString(os.path.join(*[x.v for x in a])))
    path_native('split', lambda i, a: TList([TString(x) for x in os.path.split(a[0].v)]))
    path_native('dirname', lambda i, a: TString(os.path.dirname(a[0].v)))
    path_native('basename', lambda i, a: TString(os.path.basename(a[0].v)))
    path_native('ext', lambda i, a: TString(os.path.splitext(a[0].v)[1]))
    path_native('abspath', lambda i, a: TString(os.path.abspath(a[0].v)))
    path_native('normpath', lambda i, a: TString(os.path.normpath(a[0].v)))

    b['path'] = TModule('os.path', path)

    @native('environ')
    def _env(i, a):
        d = TDict()
        for k, v in os.environ.items():
            d.set(TString(k), TString(v))
        return d

    return TModule('os', b)