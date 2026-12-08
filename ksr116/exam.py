"""Protected exam for KSR-116: textbook sequences from their definitions. Standard library only, shares no code with the discovery engine, never imported by it.
also re-checks an expression string exactly, over the integers/rationals, on as many terms as asked"""
from fractions import Fraction as Q
from math import gcd, comb


def fac(n):
    f = {}; p = 2
    while n > 1:
        while n % p == 0: f[p] = f.get(p, 0) + 1; n //= p
        p += 1
    return f


def div(n): return [d for d in range(1, n + 1) if n % d == 0]
def mu(n): f = fac(n); return 0 if any(e > 1 for e in f.values()) else (-1)**len(f)
def phi(n): return sum(gcd(k, n) == 1 for k in range(1, n + 1))
sqf = lambda n: abs(mu(n))
ARITH = {"moebius": mu, "euler_phi": phi, "divisor_count": lambda n: len(div(n)), "divisor_sum": lambda n: sum(div(n)), "divisor_square_sum": lambda n: sum(d * d for d in div(n)), "liouville": lambda n: (-1)**sum(fac(n).values()), "squarefree_indicator": sqf,
         "square_indicator": lambda n: int(round(n**.5)**2 == n), "unitary_divisor_count": lambda n: 2**len(fac(n)), "jordan_2": lambda n: sum(1 for a in range(1, n + 1) for b in range(1, n + 1) if gcd(gcd(a, b), n) == 1), "dedekind_psi": lambda n: sum(d * sqf(n // d) for d in div(n)),
         "pillai_gcd_sum": lambda n: sum(gcd(k, n) for k in range(1, n + 1)), "ordered_triple_factorisations": lambda n: sum(len(div(d)) for d in div(n)), "identity_delta": lambda n: int(n == 1), "n_times_divisor_count": lambda n: n * len(div(n)), "divisors_of_square": lambda n: len(div(n * n)),
         "divisor_count_squared": lambda n: len(div(n))**2, "sum_squarefree_divisors": lambda n: sum(d for d in div(n) if sqf(d)), "n_phi": lambda n: n * phi(n), "inverse_of_phi": lambda n: __import__("math").prod(1 - p for p in fac(n)), "lcm_sum": lambda n: sum(n * k // gcd(n, k) for k in range(1, n + 1)), "proper_divisor_sum": lambda n: sum(div(n)) - n,
         "unitary_divisor_sum": lambda n: sum(d for d in div(n) if gcd(d, n // d) == 1), "radical": lambda n: __import__("math").prod(fac(n))}


def rec(c, a):
    a = list(a)
    return lambda n: [a.append(sum(x * y for x, y in zip(c, a[::-1]))) for _ in range(n + 1 - len(a))] and a[n] or a[n]


SERIES = {"unit_impulse": lambda n: int(n == 0), "shifted_impulse": lambda n: int(n == 1), "triangular": lambda n: (n + 1) * (n + 2) // 2, "tetrahedral": lambda n: comb(n + 3, 3), "squares": lambda n: n * n, "cubes": lambda n: n**3, "odd_numbers": lambda n: 2 * n + 1, "even_numbers": lambda n: 2 * n, "powers_of_2": lambda n: 2**n, "powers_of_3": lambda n: 3**n,
          "mersenne": lambda n: 2**n - 1, "alternating_signs": lambda n: (-1)**n, "fibonacci": rec([1, 1], [0, 1]), "lucas": rec([1, 1], [2, 1]), "pell": rec([2, 1], [0, 1]), "jacobsthal": rec([1, 2], [0, 1]), "tribonacci": rec([1, 1, 1], [0, 0, 1]), "padovan": rec([0, 1, 1], [1, 1, 1]),
          "fibonacci_bisection": rec([3, -1], [0, 1]), "square_pyramidal": lambda n: n * (n + 1) * (2 * n + 1) // 6, "parity": lambda n: n % 2, "n_times_2n": lambda n: n * 2**n, "catalan": lambda n: comb(2 * n, n) // (n + 1), "central_polygonal": lambda n: (n * n + n + 2) // 2}
om = lambda n: len(fac(n)); ud = lambda n: [d for d in div(n) if gcd(d, n // d) == 1]
UNITARY = {"unitary_moebius": lambda n: (-1)**om(n), "unitary_divisor_count": lambda n: 2**om(n), "unitary_divisor_sum": lambda n: sum(ud(n)), "unitary_totient": lambda n: __import__("math").prod(p**e - 1 for p, e in fac(n).items()), "identity_delta": lambda n: int(n == 1), "unitary_square_sum": lambda n: sum(d * d for d in ud(n)),
           "three_to_omega": lambda n: 3**om(n), "four_to_omega": lambda n: 4**om(n), "n_two_to_omega": lambda n: n * 2**om(n), "n_unitary_totient": lambda n: n * __import__("math").prod(p**e - 1 for p, e in fac(n).items()), "unitary_jordan_2": lambda n: __import__("math").prod(p**(2 * e) - 1 for p, e in fac(n).items()), "unitary_gcd_sum": lambda n: __import__("math").prod(2 * p**e - 1 for p, e in fac(n).items()),
           "proper_unitary_sum": lambda n: sum(ud(n)) - n, "unitary_sigma_phi": lambda n: __import__("math").prod(p**(2 * e) - 1 for p, e in fac(n).items()) * n, "signed_identity": lambda n: (-1)**om(n) * n, "unitary_abundance": lambda n: sum(ud(n)) - 2 * n, "minus_two_to_omega": lambda n: (-2)**om(n), "signed_unitary_sum": lambda n: (-1)**om(n) * sum(ud(n)),
           "prime_power_count_plus_one": lambda n: om(n) + 1, "euler_phi": phi, "moebius": mu, "radical": lambda n: __import__("math").prod(fac(n)), "distinct_prime_count": om, "squarefree_indicator": sqf}
SETS = [ARITH, SERIES, UNITARY]; terms = lambda alg, name, n: [SETS[alg][name](i + (alg != 1)) for i in range(n)]


def exact(expr, alg, n, lib=()):
    """value of a prefix expression (a=one, b=n, *=convolution, I=inverse, .=pointwise, +, -) over the rationals; None if not defined"""
    def cv(a, b):
        o = [Q(0)] * n
        for i in range(n):
            if a[i]:
                for j in range((n // (i + 1)) if alg != 1 else n - i):
                    if alg != 2 or gcd(i + 1, j + 1) == 1: o[(i + 1) * (j + 1) - 1 if alg != 1 else i + j] += a[i] * b[j]
        return o
    def iv(a):
        r = []
        for m in range(n):
            s = Q(int(m == 0)) - (sum((r[d - 1] * a[(m + 1) // d - 1] for d in range(1, m + 1) if (m + 1) % d == 0 and (alg == 0 or gcd(d, (m + 1) // d) == 1)), Q(0)) if alg != 1 else sum((r[j] * a[m - j] for j in range(m)), Q(0))); r.append(s / a[0])
        return r
    it = iter(expr)
    def go():
        c = next(it)
        if c == "a": return [Q(1)] * n
        if c == "b": return [Q(i + 1) for i in range(n)]
        x = go()
        if c == "I": return iv(x)
        y = go(); return cv(x, y) if c == "*" else [p * q if c == "." else p + q if c == "+" else p - q for p, q in zip(x, y)]
    try: return go()
    except ZeroDivisionError: return None


def graded(expr, alg, name, n=120): return exact(expr, alg, n) == [Q(x) for x in terms(alg, name, n)]


if __name__ == "__main__":
    for e, a, t in (("Ia", 0, "moebius"), ("*bIa", 0, "euler_phi"), ("I.IaIa", 0, "liouville"), ("*ab", 0, "divisor_sum"), ("*aa", 1, "euler")): 
        if t != "euler": assert graded(e, a, t), t
    assert not graded("*aa", 0, "divisor_sum") and graded("*a*aa", 1, "triangular") and terms(1, "fibonacci", 8) == [0, 1, 1, 2, 3, 5, 8, 13]; print("exam self-test ok", len(ARITH), len(SERIES))
