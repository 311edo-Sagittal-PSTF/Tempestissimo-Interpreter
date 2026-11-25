import sys
from ..values import TString, TList, TNull, TNativeFunc, TModule


def build(interp):
    b = {}

    def native(name):
        def deco(fn):
            b[name] = TNativeFunc(name, fn)
            return fn
        return deco

    @native('print')
    def _print(i, a):
        print(' '.join(i.to_display(x) for x in a))
        return TNull()

    @native('input')
    def _input(i, a):
        try:
            return TString(input())
        except EOFError:
            return TNull()

    @native('read_file')
    def _rf(i, a):
        with open(a[0].v, 'r', encoding='utf-8') as f:
            return TString(f.read())

    @native('write_file')
    def _wf(i, a):
        with open(a[0].v, 'w', encoding='utf-8') as f:
            f.write(i.to_display(a[1]))
        return TNull()

    @native('append_file')
    def _af(i, a):
        with open(a[0].v, 'a', encoding='utf-8') as f:
            f.write(i.to_display(a[1]))
        return TNull()

    @native('read_lines')
    def _rl(i, a):
        with open(a[0].v, 'r', encoding='utf-8') as f:
            return TList([TString(line.rstrip('\n')) for line in f])

    b['stdout'] = TString('<stdout>')
    b['stderr'] = TString('<stderr>')
    b['stdin'] = TString('<stdin>')

    return TModule('io', b)