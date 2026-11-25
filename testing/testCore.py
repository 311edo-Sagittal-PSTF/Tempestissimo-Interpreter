import unittest
from tempestissimo.interpreter import Interpreter
from tempestissimo.errors import TempestError
from tempestissimo.values import TInt, TDec, TString, TList, TDict, TPair, TComplex, TBool, TNull


def run(src):
    return Interpreter().run_source(src)


class TestNumbers(unittest.TestCase):
    def test_int_arith(self):
        self.assertEqual(run("1 + 2").v, 3)
        self.assertEqual(run("2 ^ 10").v, 1024)
        self.assertEqual(run("2 ^ 100").v, 2 ** 100)

    def test_dec_exact(self):
        # The killer test: 1.1 + 2.2 == 3.3 exactly
        self.assertTrue(run("1.1 + 2.2 = 3.3").v)

    def test_dec_division(self):
        result = run("1 / 3")
        self.assertIsInstance(result, TDec)
        # 30 fractional digits
        s = format(result.v, 'f')
        self.assertEqual(len(s.split('.')[1]), 30)

    def test_dec_30_places(self):
        self.assertEqual(run("4 / 2").v, run("2.0").v)
        self.assertEqual(run("10 ^ -2").v, run("0.01").v)

    def test_complex(self):
        z = run("3 + 4i")
        self.assertIsInstance(z, TComplex)
        self.assertEqual(z.real.v, run("3.0").v)
        self.assertEqual(z.imag.v, run("4.0").v)

    def test_complex_mult(self):
        result = run("(1 + 2i) * (3 + 4i)")
        # (1+2i)(3+4i) = 3+4i+6i+8i² = 3+10i-8 = -5+10i
        self.assertEqual(result.real.v, run("-5.0").v)
        self.assertEqual(result.imag.v, run("10.0").v)


class TestBitwiseAndLogic(unittest.TestCase):
    def test_xor_backtick(self):
        self.assertEqual(run("12 ` 10").v, 6)

    def test_shift(self):
        self.assertEqual(run("1 << 10").v, 1024)
        self.assertEqual(run("1024 >> 3").v, 128)

    def test_logic_words(self):
        self.assertTrue(run("true and true").v)
        self.assertTrue(run("false or true").v)
        self.assertTrue(run("true xor false").v)
        self.assertFalse(run("not true").v)


class TestAssignVsEquality(unittest.TestCase):
    def test_arrow(self):
        self.assertEqual(run("let x <- 5\nx").v, 5)

    def test_equality(self):
        self.assertTrue(run("let x <- 5\nx = 5").v)
        self.assertFalse(run("let x <- 5\nx = 6").v)


class TestCollections(unittest.TestCase):
    def test_list(self):
        r = run("[1, 2, 3]")
        self.assertIsInstance(r, TList)
        self.assertEqual(len(r.items), 3)

    def test_dict(self):
        r = run('{"a": 1, "b": 2}')
        self.assertIsInstance(r, TDict)
        self.assertEqual(r.get(TString('a')).v, 1)

    def test_pair(self):
        r = run('(1, "one")')
        self.assertIsInstance(r, TPair)
        self.assertEqual(r.first.v, 1)
        self.assertEqual(r.second.v, "one")

    def test_slice(self):
        r = run("[1, 2, 3, 4, 5][1:3]")
        self.assertEqual([x.v for x in r.items], [2, 3])

    def test_negative_index(self):
        self.assertEqual(run("[1, 2, 3][-1]").v, 3)


class TestFunctions(unittest.TestCase):
    def test_recursion(self):
        src = """
fn fact(n) {
    if n <= 1 { return 1 }
    return n * fact(n - 1)
}
fact(10)
"""
        self.assertEqual(run(src).v, 3628800)

    def test_closure(self):
        src = """
fn counter() {
    let n <- 0
    return fn() { n <- n + 1; return n }
}
let c <- counter()
c()
c()
"""
        self.assertEqual(run(src).v, 2)

    def test_lambda(self):
        self.assertEqual(run("(fn(x) -> x * 2)(21)").v, 42)

    def test_map(self):
        r = run("[1, 2, 3].map(fn(x) -> x ^ 2)")
        self.assertEqual([x.v for x in r.items], [1, 4, 9])


class TestOOP(unittest.TestCase):
    def test_class_basic(self):
        src = """
class Point {
    fn init(x, y) { this.x <- x; this.y <- y }
    fn sum() { return this.x + this.y }
}
let p <- Point(3, 4)
p.sum()
"""
        self.assertEqual(run(src).v, 7)

    def test_inheritance(self):
        src = """
class Animal {
    fn speak() { return "..." }
}
class Dog extends Animal {
    fn speak() { return "Woof" }
}
Dog().speak()
"""
        self.assertEqual(run(src).v, "Woof")

    def test_is_instance(self):
        src = """
class A {}
class B extends A {}
let b <- B()
b is A
"""
        self.assertTrue(run(src).v)

    def test_operator_overload(self):
        src = """
class Vec {
    fn init(x) { this.x <- x }
    operator +(o) { return Vec(this.x + o.x) }
}
let v <- Vec(3) + Vec(4)
v.x
"""
        self.assertEqual(run(src).v, 7)


class TestString(unittest.TestCase):
    def test_concat(self):
        self.assertEqual(run('"hello" + " " + "world"').v, "hello world")

    def test_etoc_ctoe(self):
        self.assertEqual(run("etoc(65)").v, "A")
        self.assertEqual(run("ctoe(\"A\")").v, 65)
        self.assertEqual(run("etoc(0x1F600)").v, "😀")

    def test_base64(self):
        self.assertEqual(run('string.base64_encode("hello")').v, "aGVsbG8=")
        self.assertEqual(run('string.base64_decode("aGVsbG8=")').v, "hello")

    def test_fstring(self):
        self.assertEqual(run('let x <- 5\nf"x={x}"').v, "x=5")


class TestStdlib(unittest.TestCase):
    def test_math(self):
        self.assertEqual(run("math.sqrt(16)").v, run("4.0").v)
        self.assertEqual(run("math.log(math.e)").v, run("1.0").v)
        self.assertEqual(run("math.log(8, 2)").v, run("3.0").v)

    def test_etoc_range(self):
        self.assertEqual(run("string.to_int(\"42\")").v, 42)


class TestTernaryAndMatch(unittest.TestCase):
    def test_ternary(self):
        self.assertEqual(run('1 < 2 ? "yes" : "no"').v, "yes")
        self.assertEqual(run('1 > 2 ? "yes" : "no"').v, "no")

    def test_match(self):
        src = """
let x <- 2
match x {
    case 1 { "one" }
    case 2 { "two" }
    default { "other" }
}
"""
        self.assertEqual(run(src).v, "two")


if __name__ == '__main__':
    unittest.main()