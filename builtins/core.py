from ..values import (
    TValue, TNull, TBool, TInt, TDec, TComplex, TString, TList, TDict,
    TPair, TRange, TFunc, TNativeFunc, TClass, TInstance, TError,
    TModule, is_number, promote, _to_dec, _to_complex, make_decimal,
)


def install_core(interp):
    env = interp.globals

    def native(name):
        def deco(fn):
            env.declare(name, TNativeFunc(name, fn))
            return fn
        return deco

    @native('print')
    def _print(i, args):
        print(' '.join(i.to_display(a) for a in args))
        return TNull()

    @native('input')
    def _input(i, args):
        if args:
            print(i.to_display(args[0]), end='')
        try:
            return TString(input())
        except EOFError:
            return TNull()

    @native('repr')
    def _repr(i, args):
        return TString(args[0].repr_str())

    @native('str')
    def _str(i, args):
        return TString(i.to_display(args[0]))

    @native('int')
    def _int(i, args):
        v = args[0]
        if isinstance(v, TInt): return v
        if isinstance(v, TBool): return TInt(1 if v.v else 0)
        if isinstance(v, TDec): return TInt(int(v.v))
        if isinstance(v, TString): return TInt(int(v.v))
        raise Exception(f"cannot convert {v.type_name} to Int")

    @native('dec')
    def _dec(i, args):
        v = args[0]
        if isinstance(v, TDec): return v
        if isinstance(v, TInt): return TDec(v.v)
        if isinstance(v, TString): return TDec(v.v)
        if isinstance(v, TBool): return TDec(1 if v.v else 0)
        raise Exception(f"cannot convert {v.type_name} to Dec")

    @native('complex')
    def _complex(i, args):
        if len(args) == 1: return _to_complex(args[0])
        return TComplex(_to_dec(args[0]), _to_dec(args[1]))

    @native('bool')
    def _bool(i, args):
        return TBool(args[0].truthy())

    @native('type')
    def _type(i, args):
        return TString(args[0].type_name)

    @native('isinstance')
    def _isinstance(i, args):
        v, cls = args
        if isinstance(cls, TClass) and isinstance(v, TInstance):
            return TBool(i._is_instance(v, cls))
        return TBool(v.type_name == cls.name if isinstance(cls, TClass) else False)

    @native('len')
    def _len(i, args):
        v = args[0]
        if isinstance(v, (TString, TList, TDict)): return TInt(len(v.v) if isinstance(v, TString) else len(v.items) if isinstance(v, TList) else len(v.entries))
        if isinstance(v, TRange): return TInt(len(range(v.start, v.end, v.step)))
        raise Exception(f"len() on {v.type_name}")

    @native('range')
    def _range(i, args):
        nums = [i._int_index(a) for a in args]
        if len(nums) == 1: return TRange(0, nums[0], 1)
        if len(nums) == 2: return TRange(nums[0], nums[1], 1)
        return TRange(nums[0], nums[1], nums[2])

    @native('abs')
    def _abs(i, args):
        v = args[0]
        if isinstance(v, TInt): return TInt(abs(v.v))
        if isinstance(v, TDec): return TDec(abs(v.v))
        if isinstance(v, TComplex):
            return TDec((v.real.v * v.real.v + v.imag.v * v.imag.v).sqrt())
        raise Exception(f"abs() on {v.type_name}")

    @native('min')
    def _min(i, args):
        if len(args) == 1 and isinstance(args[0], TList):
            items = args[0].items
        else:
            items = args
        result = items[0]
        for x in items[1:]:
            if i._val_cmp(x, result) < 0: result = x
        return result

    @native('max')
    def _max(i, args):
        if len(args) == 1 and isinstance(args[0], TList):
            items = args[0].items
        else:
            items = args
        result = items[0]
        for x in items[1:]:
            if i._val_cmp(x, result) > 0: result = x
        return result

    @native('sum')
    def _sum(i, args):
        total = TInt(0)
        for x in i._iterate(args[0]):
            total = i.binary_op('+', total, x)
        return total

    @native('sorted')
    def _sorted(i, args):
        items = list(i._iterate(args[0]))
        key = args[1] if len(args) > 1 else None
        if key:
            items.sort(key=lambda v: i.to_display(i.call_value(key, [v])))
        else:
            items.sort(key=lambda v: (v.v if hasattr(v, 'v') else 0, v.type_name))
        return TList(items)

    @native('reversed')
    def _reversed(i, args):
        return TList(list(reversed(list(i._iterate(args[0])))))

    @native('enumerate')
    def _enumerate(i, args):
        return TList([TPair(TInt(j), v) for j, v in enumerate(i._iterate(args[0]))])

    @native('zip')
    def _zip(i, args):
        lists = [i._iterate(a) for a in args]
        return TList([TList(list(tup)) for tup in zip(*lists)])

    @native('map')
    def _map(i, args):
        fn, it = args
        return TList([i.call_value(fn, [x]) for x in i._iterate(it)])

    @native('filter')
    def _filter(i, args):
        fn, it = args
        return TList([x for x in i._iterate(it) if i.call_value(fn, [x]).truthy()])

    @native('any')
    def _any(i, args):
        return TBool(any(x.truthy() for x in i._iterate(args[0])))

    @native('all')
    def _all(i, args):
        return TBool(all(x.truthy() for x in i._iterate(args[0])))

    @native('assert')
    def _assert(i, args):
        if not args[0].truthy():
            msg = i.to_display(args[1]) if len(args) > 1 else "assertion failed"
            raise Exception(msg)
        return TNull()

    @native('hash')
    def _hash(i, args):
        return TInt(hash(args[0].hash_key()))

    @native('error')
    def _error(i, args):
        return TError(i.to_display(args[0]))

    @native('exit')
    def _exit(i, args):
        code = args[0].v if args else 0
        raise SystemExit(code)

    # classes exposed as values so `Error(...)` works
    env.declare('Error', TNativeFunc('Error', _error))