"""KSR-115 evaluator, committed before the KSR-114 sealed editors existed. Standard library only; shares no code with the KSR-114 engine.
Runs a frozen editor program on published genetic-programming benchmarks (Koza 1992 boolean; Nguyen and Keijzer symbolic regression).
Editor language (prefix): tree ops P M B R MEM SUB(t,n) PUT(t,n,t) PT(t,n) IF(n,t,t); number ops U 0 .25 .5 .75 BLAME(t) STALL SIZE(t) LT(n,n)."""
import math, random
AR = {"P": 0, "M": 0, "B": 0, "R": 0, "MEM": 0, "SUB": 2, "PUT": 3, "PT": 2, "IF": 3, "U": 0, "0": 0, ".25": 0, ".5": 0, ".75": 0, "BLAME": 1, "STALL": 0, "SIZE": 1, "LT": 2}
MAXN = 48


def parse(w):
    h = w.pop(0); return (h, *[parse(w) for _ in range(AR[h])])


# ---------- benchmarks (definitions from the literature)
def _bits(n, f): return sum(1 << r for r in range(2 ** n) if f([(r >> i) & 1 for i in range(n)]))
BOOL = {"koza_mux6": (6, lambda b: b[2 + b[0] + 2 * b[1]]), "koza_mux11": (11, lambda b: b[3 + b[0] + 2 * b[1] + 4 * b[2]]), "koza_even_parity4": (4, lambda b: sum(b) % 2 == 0),
        "koza_even_parity5": (5, lambda b: sum(b) % 2 == 0), "majority7": (7, lambda b: sum(b) > 3), "comparator6": (6, lambda b: b[0] + 2 * b[1] + 4 * b[2] < b[3] + 2 * b[4] + 4 * b[5])}
G20 = [-1 + 2 * i / 19 for i in range(20)]; G2 = [(-1 + 2 * (i % 5) / 4, -1 + 2 * (i // 5) / 4) for i in range(25)]; P20 = [2 * i / 19 for i in range(20)]
REG = {"nguyen1": (G20, lambda x: x**3 + x**2 + x), "nguyen2": (G20, lambda x: x**4 + x**3 + x**2 + x), "nguyen3": (G20, lambda x: x**5 + x**4 + x**3 + x**2 + x), "nguyen4": (G20, lambda x: sum(x**k for k in range(1, 7))),
       "nguyen5": (G20, lambda x: math.sin(x * x) * math.cos(x) - 1), "nguyen6": (G20, lambda x: math.sin(x) + math.sin(x + x * x)), "nguyen7": (P20, lambda x: math.log(x + 1) + math.log(x * x + 1)),
       "nguyen9": (G2, lambda x, y: math.sin(x) + math.sin(y * y)), "nguyen10": (G2, lambda x, y: 2 * math.sin(x) * math.cos(y)), "nguyen12": (G2, lambda x, y: x**4 - x**3 + y * y / 2 - y),
       "keijzer4": (P20, lambda x: x**3 * math.exp(-x) * math.cos(x) * math.sin(x) * (math.sin(x)**2 * math.cos(x) - 1)), "keijzer11": (G2, lambda x, y: x * y + math.sin((x - 1) * (y - 1)))}
BENCH = list(BOOL) + list(REG)


# ---------- hidden tasks: instance = beacon value, so nobody can know them before the round is published
HIDDEN = [f"{k}{i}" for k in ("plan", "csat", "alloc", "fault", "text") for i in (1, 2)]


def hidden(name, beacon):
    """-> leaves, ops, apply(op,args), fitness(value)"""
    r = random.Random(f"{beacon}|{name}"); kind = name[:-1]
    if kind == "plan":                                   # write a move program that walks a 9x9 maze
        while True:
            wall = {(x, y) for x in range(9) for y in range(9) if r.random() < .28} - {(0, 0), (8, 8)}; d = {(8, 8): 0}; q = [(8, 8)]
            for x, y in q:
                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    z = (x + a, y + b)
                    if 0 <= z[0] < 9 and 0 <= z[1] < 9 and z not in wall and z not in d: d[z] = d[x, y] + 1; q.append(z)
            if d.get((0, 0), 0) > 16: break
        mv = {"R": (1, 0), "L": (-1, 0), "D": (0, 1), "U": (0, -1)}
        def fit(v):
            p = (0, 0); m = d[p]
            for c in v:
                z = (p[0] + mv[c][0], p[1] + mv[c][1]); p = z if z in d else p; m = min(m, d[p])
            return 1 - m / d[0, 0]
        return list("RLDU"), [("seq", 2), ("twice", 1)], lambda o, a: (a[0] + (a[1] if o == "seq" else a[0]))[:80], fit
    if kind == "csat":                                   # planted 3-SAT, 20 variables, 88 clauses
        sol = [r.random() < .5 for _ in range(20)]; C = []
        while len(C) < 88:
            c = [(v, r.random() < .5) for v in r.sample(range(20), 3)]
            if any(sol[v] == b for v, b in c): C.append(c)
        def fit(v):
            m = dict(v); return max(0., 1 - 8 * sum(not any(m.get(x, False) == b for x, b in c) for c in C) / 88)
        return [((v, b),) for v in range(20) for b in (True, False)], [("then", 2)], lambda o, a: (a[0] + a[1])[-60:], fit
    if kind == "alloc":                                  # fill a fixed capacity by an order of items
        it = [(r.randint(5, 40), r.randint(5, 40)) for _ in range(18)]; cap = sum(w for w, _ in it) * 2 // 5; dp = [0] * (cap + 1)
        for w, v in it:
            for c in range(cap, w - 1, -1): dp[c] = max(dp[c], dp[c - w] + v)
        def fit(v):
            c, t, seen = cap, 0, set()
            for i in v:
                if i not in seen and it[i][0] <= c: seen.add(i); c -= it[i][0]; t += it[i][1]
            return t / dp[cap]
        return [(i,) for i in range(18)], [("then", 2), ("rev", 1)], lambda o, a: (a[0] + a[1])[:60] if o == "then" else a[0][::-1], fit
    if kind == "fault":                                  # explain the observed output of a circuit with one stuck wire
        n = 6; full = (1 << 64) - 1; x = [_bits(n, lambda b, i=i: b[i]) for i in range(n)]
        while True:
            w = list(x); bad = r.randrange(n, n + 9)
            for g in range(n, n + 12):
                a, b = r.sample(range(max(0, g - 7), g), 2); w.append(full ^ (w[a] & w[b]))
                if g == bad: w[-1] = r.choice([0, full])
            y = w[-1]
            if 12 < bin(y).count("1") < 52 and all(8 < bin(y ^ q).count("1") < 56 for q in x): break
        return x, [("nand", 2), ("and", 2), ("or", 2)], lambda o, a: a[0] & a[1] if o == "and" else a[0] | a[1] if o == "or" else full ^ (a[0] & a[1]), lambda v: max(0., 1 - 2 * bin(v ^ y).count("1") / 64)
    W = [["".join(r.choice("abcdefgh") for _ in range(6)) for _ in range(4)] for _ in range(2)]     # text: recover a string transformation from 4 examples
    ops = [("cat", 2), ("rev", 1), ("head", 1), ("tail", 1), ("rot", 1), ("zip", 2)]
    f1 = {"cat": lambda a, b: a + b, "rev": lambda a: a[::-1], "head": lambda a: a[:len(a) // 2 or 1], "tail": lambda a: a[len(a) // 2:], "rot": lambda a: a[1:] + a[:1], "zip": lambda a, b: "".join(p + q for p, q in zip(a, b))}
    ap = lambda o, a: tuple(f1[o](*z)[:24] for z in zip(*a))
    def mk(d):
        if d == 0: return tuple(r.choice(W))
        o, n = r.choice(ops); return ap(o, [mk(d - 1) for _ in range(n)])
    while True:
        y = mk(4)
        if all(6 <= len(q) <= 20 for q in y): break
    return [tuple(w) for w in W], ops, ap, lambda v: sum(sum(p == q for p, q in zip(a, b)) / max(len(a), len(b), 1) for a, b in zip(v, y)) / 4


class Task:
    def __init__(s, name, beacon=None):
        s.name = name
        if name in HIDDEN:
            s.leaf, s.ops, s.ap, s.hf = hidden(name, beacon); s.prim = [(("x", i), 0) for i in range(len(s.leaf))] + s.ops; s.used = 0; return
        if name in BOOL:
            n, f = BOOL[name]; s.N = 2 ** n; s.full = (1 << s.N) - 1; s.leaf = [_bits(n, lambda b, i=i: b[i]) for i in range(n)]; s.y = _bits(n, f); s.ops = [("and", 2), ("or", 2), ("nand", 2), ("nor", 2)]
        else:
            X, f = REG[name]; X = [x if isinstance(x, tuple) else (x,) for x in X]; s.y = [f(*x) for x in X]; s.N = len(X); s.leaf = [list(c) for c in zip(*X)] + [[1.] * s.N]; s.ops = [("add", 2), ("sub", 2), ("mul", 2), ("div", 2), ("sin", 1), ("cos", 1), ("exp", 1), ("log", 1)]
        s.prim = [(("x", i), 0) for i in range(len(s.leaf))] + s.ops; s.used = 0

    def value(s, t):
        o = t[0]
        if isinstance(o, tuple): return s.leaf[o[1]]
        if s.name in HIDDEN: return s.ap(o, [s.value(c) for c in t[1:]])
        a = s.value(t[1]); b = s.value(t[2]) if len(t) > 2 else None
        if o == "and": return a & b
        if o == "or": return a | b
        if o == "nand": return s.full ^ (a & b)
        if o == "nor": return s.full ^ (a | b)
        c = lambda v: max(-1e6, min(1e6, v))
        if o == "add": return [c(p + q) for p, q in zip(a, b)]
        if o == "sub": return [c(p - q) for p, q in zip(a, b)]
        if o == "mul": return [c(p * q) for p, q in zip(a, b)]
        if o == "div": return [c(p / q) if abs(q) > 1e-6 else 1. for p, q in zip(a, b)]
        if o == "sin": return [math.sin(p) for p in a]
        if o == "cos": return [math.cos(p) for p in a]
        if o == "exp": return [math.exp(min(p, 10)) for p in a]
        return [math.log(abs(p)) if abs(p) > 1e-9 else 0. for p in a]

    def fit(s, t):
        """1 = exact. Boolean: rows correct, rescaled so 50% is 0. Regression: 1/(1+mean abs error*4); exact below 0.01 error on every point (Koza hits)."""
        s.used += 1; v = s.value(t)
        if s.name in HIDDEN: return s.hf(v)
        if s.name in BOOL: return 1 - 2 * bin(v ^ s.y).count("1") / s.N
        e = [abs(p - q) for p, q in zip(v, s.y)]; return 1. if max(e) < .01 else min(.999, 1 / (1 + 4 * sum(e) / s.N))


# ---------- tree utilities on nested tuples
def size(t): return 1 + sum(size(c) for c in t[1:])
def at(t, i):
    if i == 0: return t
    i -= 1
    for c in t[1:]:
        n = size(c)
        if i < n: return at(c, i)
        i -= n
def put(t, i, s):
    if i == 0: return s
    i -= 1; out = [t[0]]
    for c in t[1:]:
        n = size(c); out.append(put(c, i, s) if 0 <= i < n else c); i -= n
    return tuple(out)
def rand(k, r, d):
    c = [p for p in k.prim if (p[1] == 0 if d <= 0 else (p[1] or r.random() < .4))]; o, a = r.choice(c or [p for p in k.prim if p[1] == 0]); return (o, *[rand(k, r, d - 1) for _ in range(a)])


def solve(editor, name, budget, seed, beacon=None):
    k = Task(name, beacon); r = random.Random(seed); n = 12; pop = [rand(k, r, 3) for _ in range(n)]; f = [k.fit(t) for t in pop]; mem = []; last = 0; st = {}
    pos = lambda t, v: min(size(t) - 1, int(max(0., v) * size(t)))
    def ex(e):
        st["steps"] += 1; o = e[0]
        if st["steps"] > 400: return st["P"]
        if o in ("P", "M", "B"): return st[o]
        if o == "R": return rand(k, r, r.randint(1, 3))
        if o == "MEM": return r.choice(mem) if mem else rand(k, r, 2)
        if o == "U": return r.random()
        if o in ("0", ".25", ".5", ".75"): return float(o)
        if o == "STALL": return (k.used - last) / budget
        if o == "IF": return ex(e[2]) if ex(e[1]) < .5 else ex(e[3])
        a = ex(e[1])
        if o == "SIZE": return size(a) / MAXN
        if o == "BLAME":
            best, bp = -9, 0
            for _ in range(3):
                if k.used >= budget: break
                p = r.randrange(size(a)); q = k.fit(put(a, p, rand(k, r, 0)))
                if q > best: best, bp = q, p
            return (bp + .5) / size(a)
        b = ex(e[2])
        if o == "LT": return 0. if a < b else 1.
        if o == "SUB": return at(a, pos(a, b))
        if o == "PT":
            p = pos(a, b); s = at(a, p); c = [q for q in k.prim if q[1] == len(s) - 1 and q[0] != s[0]]; return put(a, p, (r.choice(c)[0], *s[1:])) if c else a
        d = ex(e[3]); st["ins"] = d; z = put(a, pos(a, b), d); return z if size(z) <= MAXN else a
    while k.used < budget and max(f) < 1 - 1e-9:
        i, j = r.randrange(n), r.randrange(n); i = j if f[j] > f[i] else i; best = f.index(max(f)); st.update(P=pop[i], M=pop[r.randrange(n)], B=pop[best], ins=None, steps=0)
        c = ex(editor)
        if k.used >= budget: break
        x = k.fit(c)
        if c in pop: continue
        if x > f[i] and st["ins"]: mem.append(st["ins"]) if len(mem) < 32 else mem.__setitem__(r.randrange(32), st["ins"])
        w = min((r.randrange(n) for _ in range(4)), key=lambda q: f[q])
        if w == best and x <= f[best]: continue
        if x >= f[w]:
            if x > f[best]: last = k.used
            pop[w], f[w] = c, x
    assert k.used <= budget + 3
    return max(0., max(f)), max(f) >= 1 - 1e-9
