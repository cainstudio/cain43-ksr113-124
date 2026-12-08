"""KSR-116 discovery engine. It never sees the exam: it looks for coincidences among its own expressions, tries to break them, and keeps survivors as new leaves."""
import ctypes, hashlib
from pathlib import Path
import numpy as np
from math import gcd
N, MOD = 48, 2**31 - 1
C = ctypes.CDLL(str(Path(__file__).resolve().parent / "lab.so")); u64 = ctypes.c_uint64; p = lambda a: a.ctypes.data_as(ctypes.c_void_p); C.vhash.restype = u64
h64 = lambda *a: int.from_bytes(hashlib.sha256("|".join(map(str, a)).encode()).digest()[:8], "little")
AR = {"*": 2, "I": 1, ".": 2, "+": 2, "-": 2}


def expand(s, lib): return "".join(lib[ord(c) - 99] if c.islower() and c > "b" else c for c in s)


def value(s, alg):
    """vector of a library-free expression (None if not invertible), via the C conv/inverse"""
    L = np.ones((2, N), np.uint32); L[1] = np.arange(1, N + 1); st = []
    for c in reversed(s):
        if c in "ab": st.append(L[ord(c) - 97].astype(np.uint64)); continue
        x = st.pop()
        if c == "I":
            if not x[0]: return None
            r = [0] * N; k = pow(int(x[0]), MOD - 2, MOD); X = [int(q) for q in x]
            for m in range(N):
                acc = int(m == 0) - (sum(r[d - 1] * X[(m + 1) // d - 1] for d in range(1, m + 1) if (m + 1) % d == 0 and (alg == 0 or gcd(d, (m + 1) // d) == 1)) if alg != 1 else sum(r[j] * X[m - j] for j in range(m))); r[m] = acc * k % MOD
            st.append(np.array(r, np.uint64)); continue
        y = st.pop()
        if c == "*":
            X, Y = [int(q) for q in x], [int(q) for q in y]; o = [0] * N
            for i in range(N):
                for j in range(N // (i + 1) if alg != 1 else N - i):
                    if alg != 2 or gcd(i + 1, j + 1) == 1: o[(i + 1) * (j + 1) - 1 if alg != 1 else i + j] += X[i] * Y[j]
            st.append(np.array([q % MOD for q in o], np.uint64))
        else: st.append((x * y if c == "." else x + y if c == "+" else x + np.uint64(MOD) - y) % np.uint64(MOD))
    return st[0]


def leaves(lib, alg):
    """base leaves + concepts; a concept undefined in this algebra becomes 'one'"""
    L = np.ones((2 + len(lib), N), np.uint32); L[1] = np.arange(1, N + 1)
    for i, s in enumerate(lib):
        v = value(s, alg)
        if v is not None: L[2 + i] = v
    return L


def explore(lib, alg, seed, n, dep=4):
    L = leaves(lib, alg); out = np.empty((n, 4), np.uint64); C.scan(u64(seed), u64(0), u64(n), alg, dep, p(L), len(L), p(out)); return L, out


def text(L, lib, alg, seed, i):
    b = ctypes.create_string_buffer(200); v = np.empty(N, np.uint32); C.one(u64(seed), u64(int(i)), alg, p(L), len(L), b, p(v)); return expand(b.value.decode(), lib)


def study(lib, alg, seed, n, dep=4):
    """conjecture = two differently built expressions agree on 8 terms; prediction = they agree on the next 40"""
    L, R = explore(lib, alg, seed, n, dep); idx = np.flatnonzero(R[:, 3] > 0); R = R[idx]; _, f = np.unique(R[:, 2], return_index=True); idx, R = idx[f], R[f]                # distinct structures only
    full, fi, inv, cnt = np.unique(R[:, 1], return_index=True, return_inverse=True, return_counts=True); npre = len(np.unique(R[:, 0])); size = np.full(len(full), 99, np.int64); np.minimum.at(size, inv, R[:, 3].astype(np.int64))
    o = np.lexsort((idx, R[:, 3], inv)); first = o[np.r_[True, np.diff(inv[o]) > 0]]                                                                                     # shortest derivation of each behaviour
    known = {int(C.vhash(p(x.copy()), N)) for x in L}; z = int(C.vhash(p(np.zeros(N, np.uint32)), N)); ok = np.array([int(q) not in known and int(q) != z for q in full])
    return dict(full=full, L=L, seed=seed, rep=idx[first], cnt=cnt, size=size, ok=ok, confirmed=int((cnt > 1).sum()), falsified=int(len(full) - npre), tried=n)


def choose(how, S, lib, alg, k, key, cost):
    gain = np.where(S["ok"] & (S["cnt"] > 1), S["cnt"] * (S["size"] - 1.), -1); name = lambda j: text(S["L"], lib, alg, S["seed"], S["rep"][j])
    if how == "RECUR": j = np.argsort(-gain, kind="stable")[:k]                                  # what keeps coming back, weighted by how much writing it saves
    elif how == "SIMPLE": j = np.lexsort((-S["cnt"], np.where(gain > 0, S["size"], 99)))[:k]
    elif how == "RANDOM": q = np.flatnonzero(S["ok"]); j = np.random.Generator(np.random.PCG64(h64(key, "r"))).choice(q, min(k, len(q)), replace=False)
    elif how == "GOAL":                                                                         # self-set goals: behaviours confirmed but rarely reached.  a concept enters only if it makes them easier to reach, net of what it crowds out; admitting nothing is allowed
        G = []; add = []; cand = list(dict.fromkeys([name(x) for x in np.argsort(-gain, kind="stable")[:k]] + [name(x) for x in np.lexsort((-S["cnt"], np.where(gain > 0, S["size"], 99)))[:2 * k]]))[:3 * k]
        for a in (0, 1):
            s = study([], a, h64(key, "goal", a), cost * 4, 6); G.append(s["full"][s["ok"] & (s["cnt"] > 1) & (s["cnt"] < 5)])                                   # goals come from deeper expressions than the daily search writes
        reach = lambda l, r: sum(np.isin(G[a], explore(l, a, h64(key, "try", r, a), cost)[1][:, 1]).mean() for a in (0, 1))
        now = reach(lib, 0); e = sorted(((reach(lib + [c], 0), c) for c in cand), reverse=True)
        for v, c in e[:k]:
            if v > now and reach(lib + add + [c], 1) > reach(lib + add, 1): add.append(c)             # must replicate on a fresh stream
        return add
    else:                                                                                       # CAUSAL: add each candidate alone, same random stream, and count how many more conjectures get confirmed
        q = np.argsort(-gain, kind="stable")[:4 * k]; base = study(lib, alg, h64(key, "c"), cost)["confirmed"]; e = [study(lib + [name(x)], alg, h64(key, "c"), cost)["confirmed"] - base for x in q]; j = q[np.argsort(-np.array(e), kind="stable")[:k]]
    return [name(x) for x in j]


def lineage(how, key, plan, B, k=3, lib=(), flat=False):
    """plan = algebra per generation.  CAUSAL spends half its budget on interventions.  META picks, per generation, the chooser that has paid best so far"""
    lib = list(lib); log = []; pay = {}; libs = []
    if flat: plan, B, k = plan[:1], B * len(plan), k * len(plan)
    for g, alg in enumerate(plan):
        h = how
        if how == "META": h = ["SIMPLE", "GOAL", "CAUSAL"][g] if g < 3 else max(pay, key=pay.get)
        n = B // 2 if h in ("CAUSAL", "GOAL") else B; S = study(lib, alg, h64(key, g), n); new = choose(h, S, lib, alg, k, f"{key}-{g}", (B - n) // (26 + 2 * k * 3 if h == "GOAL" else 4 * k + 1))
        if log: pay[log[-1]["chooser"]] = S["confirmed"] / n
        lib += [s for s in new if s not in lib]; libs.append(list(lib)); log.append(dict(g=g + 1, algebra=alg, chooser=h, tried=B, confirmed=S["confirmed"], falsified=S["falsified"], added=new))
    return lib, log, libs


def attempt(lib, alg, seed, n, T):
    L = leaves(lib, alg); hit = np.empty(len(T), np.int64); T = np.array(T, np.uint64); C.solve(u64(seed), u64(n), alg, p(L), len(L), p(T), len(T), p(hit)); return [None if i < 0 else text(L, lib, alg, seed, i) for i in hit]


def digest(x): return int(C.vhash(p(np.array([q % MOD for q in x], np.uint32)), N))
