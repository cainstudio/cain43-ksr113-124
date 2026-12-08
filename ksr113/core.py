"""KSR-113 core: schedule worlds, regime predictors, baselines. Deterministic, numpy only, no model calls.
Protocol: at step t a policy commits a prediction of the regime symbol BEFORE observing step t."""
import hashlib
import numpy as np
A, T, PM = 24, 48, 12


def rng(*k):
    return np.random.Generator(np.random.PCG64(int.from_bytes(hashlib.sha256("|".join(map(str, k)).encode()).digest()[:8], "big")))


# ------------------------------------------------------------------ worlds
# Every generator returns (true[T], src[T]). src = index the structure oracle copies, -1 = not predictable from the past.
def _motif(r, p, distinct=True):
    if distinct:
        return list(r.choice(A, p, replace=False))
    while True:
        m = list(r.integers(0, A, p)) if p > 1 else [int(r.integers(A))]
        if p > 2:
            m[int(r.integers(p))] = m[int(r.integers(p))]
        if all(any(m[i] != m[(i + q) % p] for i in range(p)) for q in range(1, p)):
            return m


def _segs(segs):
    x, s = [], []
    for m, n in segs:
        b = len(x)
        for i in range(n):
            x.append(int(m[i % len(m)])); s.append(b + i - len(m) if i >= len(m) else -1)
    return x[:T], s[:T]


def gen(fam, r):
    """returns true, src, corruption rate"""
    if fam[0] == "C" and fam[1:].isdigit():
        return (*_segs([(_motif(r, int(fam[1:])), T)]), 0.0)
    if fam == "SW24":
        c = int(r.integers(16, 33)); return (*_segs([(_motif(r, 2), c), (_motif(r, 4), T - c)]), 0.0)
    if fam == "GROW":
        m = _motif(r, 4); return (*_segs([(m[:2], 12), (m[:3], 15), (m, 21)]), 0.0)
    if fam == "LONG":
        return (*_segs([(_motif(r, int(r.integers(5, 10)), False), T)]), 0.0)
    if fam == "VAR":
        g, n = [], 0
        while n < T:
            k = int(r.integers(8, 21)); g.append((_motif(r, int(r.integers(2, 8)), False), k)); n += k
        return (*_segs(g), 0.0)
    if fam == "DRIFT":   # a b | a b c | a b c d | ... the period grows by one every completed cycle
        m = _motif(r, 10); x, s, p = [], [], 2
        while len(x) < T:
            b = len(x)
            for i in range(p):
                x.append(int(m[i])); s.append(b - (p - 1) + i if (b and i < p - 1) else -1)
            p = min(p + 1, 10)
        return x[:T], s[:T], 0.0
    if fam == "NOISY":
        return (*_segs([(_motif(r, int(r.integers(3, 7))), T)]), 0.15)
    if fam == "RETURN":
        lib = [_motif(r, int(r.integers(2, 6))) for _ in range(3)]; g, n, last, first = [], 0, -1, {}
        x, s = [], []
        while len(x) < T:
            j = int(r.choice([i for i in range(3) if i != last])); last = j; k = int(r.integers(6, 12)); b = len(x); m = lib[j]
            for i in range(k):
                x.append(int(m[i % len(m)]))
                s.append(b + i - len(m) if i >= len(m) else (first[j] + i if (j in first and i > 0) else -1))
            first.setdefault(j, b)
        return x[:T], s[:T], 0.0
    if fam == "ADV":     # the schedule changes as soon as the KSR-112 rule (2p observations) locks on
        g, n = [], 0
        while n < T:
            p = int(r.integers(2, 6)); g.append((_motif(r, p), 2 * p + 1)); n += 2 * p + 1
        return (*_segs(g), 0.0)
    if fam == "MARKOV":  # unseen structure: stochastic first-order map over 8 symbols, 85% modal successor
        al = r.choice(A, 8, replace=False); nx = r.integers(0, 8, 8); c = int(r.integers(8)); x, s, last = [], [], {}
        for t in range(T):
            x.append(int(al[c])); n = int(nx[c]) if r.random() < .85 else int(r.integers(8)); c = n
        seen = {}
        for t in range(T):
            s.append(seen.get(x[t - 1], -1) if t else -1)
            if t: seen[x[t - 1]] = t
        return x, s, 0.0
    # ---- families written after the pilot and never run with any policy before the freeze
    if fam == "U_INTER":  # two interleaved cycles with different periods
        a, b = _motif(r, int(r.integers(2, 4))), _motif(r, int(r.integers(4, 7))); x = [int(a[(t // 2) % len(a)] if t % 2 == 0 else b[(t // 2) % len(b)]) for t in range(T)]
        return x, [t - 2 * len(a if t % 2 == 0 else b) if t - 2 * len(a if t % 2 == 0 else b) >= 0 else -1 for t in range(T)], 0.0
    if fam == "U_PING":   # sweep up and down a range that widens: 1 2 3 2 | 1 2 3 4 3 2 | ...
        m = _motif(r, 8); x, s, k, last = [], [], 3, {}
        while len(x) < T:
            for i in list(range(k)) + list(range(k - 2, 0, -1)):
                s.append(last.get(i, -1)); last[i] = len(x); x.append(int(m[i]))
            k = min(k + 1, 8)
        return x[:T], s[:T], 0.0
    if fam == "U_SLIP":   # a cycle that randomly skips a phase (8% per step)
        p = int(r.integers(3, 8)); m = _motif(r, p); x, s, last, i = [], [], {}, 0
        for t in range(T):
            x.append(int(m[i])); s.append(last.get(i, -1)); last[i] = t; i = (i + (2 if r.random() < .08 else 1)) % p
        return x, s, 0.0
    if fam == "U_SHRINK": # the period shrinks 7 to 2, two cycles each
        m = _motif(r, 7); x, s, last = [], [], {}
        while len(x) < T:
            for p in (7, 6, 5, 4, 3, 2, 2, 2, 2):
                for i in list(range(p)) * 2: s.append(last.get(i, -1)); last[i] = len(x); x.append(int(m[i]))
        return x[:T], s[:T], 0.0
    if fam == "U_MUTATE": # one slot of the motif is replaced every cycle and a half
        p = int(r.integers(3, 8)); m = _motif(r, p); x, s, last = [], [], {}
        for t in range(T):
            if t and t % (3 * p // 2) == 0: j = int(r.integers(p)); m[j] = int(r.integers(A)); last.pop(j, None)
            i = t % p; x.append(int(m[i])); s.append(last.get(i, -1)); last[i] = t
        return x, s, 0.05
    if fam == "U_NEST":   # phrases of phrases: each phrase repeats 2 or 3 times, then the next phrase, then the whole tune again
        ph = [(_motif(r, int(r.integers(2, 4))), int(r.integers(2, 4))) for _ in range(2)]; tune = [int(v) for m, k in ph for _ in range(k) for v in m]
        x = [tune[t % len(tune)] for t in range(T)]; return x, [t - len(tune) if t >= len(tune) else -1 for t in range(T)], 0.0
    if fam == "IID":
        return [int(v) for v in r.integers(0, A, T)], [-1] * T, 0.0
    if fam[0] == "L":    # complexity ladder L1..L8: longer periods, shorter segments, more corruption, reused motifs
        k = int(fam[1:]); lib, x, s = [], [], []
        while len(x) < T:
            b = len(x); n = int(r.integers(max(8, 26 - 2 * k), max(12, 34 - 2 * k)))
            if lib and r.random() < .06 * k: m = lib[int(r.integers(len(lib)))]
            else: m = _motif(r, int(r.integers(2, 3 + k)), k < 3); lib.append(m)
            for i in range(n):
                x.append(int(m[i % len(m)])); s.append(b + i - len(m) if i >= len(m) else -1)
        return x[:T], s[:T], .015 * k
    raise ValueError(fam)


def batch(fam, salt, lo, hi):
    X, S, O = [], [], []
    for i in range(lo, hi):
        r = rng("ksr113", salt, fam, i); x, s, c = gen(fam, r); x = np.array(x)
        bad = r.random(T) < c; o = np.where(bad, r.integers(0, A, T), x)
        X.append(x); S.append(s); O.append(o)
    return np.array(X), np.array(S), np.array(O)


# ------------------------------------------------------------------ the parametric regime learner
# genome: w  mix weight of the Bayesian expert     a  weight per step of unbroken lag agreement   L  cap on that run
#         b  weight of the partial-update score    al partial-update step                         s0 score of an untested lag
#         c  penalty per unit of lag               h  change hazard     e  observation error      q  geometric period prior
#         k  rate at which the period prior is re-learned from earlier regimes (hierarchical transfer)
NAMES = ["w", "a", "L", "b", "al", "s0", "c", "h", "e", "q", "k"]
LO = np.array([0, 0, 1, 0, .02, 0, 0, .001, .005, .5, 0.])
HI = np.array([1, 4, 12, 12, 1, 1, .5, .4, .4, 1, 1.])
DEF = dict(w=.5, a=1., L=4, b=4., al=.3, s0=.5, c=.05, h=.05, e=.05, q=.9, k=0.)
MECH = {"A_BOCPD": dict(DEF, w=1.), "B_HIER": dict(DEF, w=1., k=.3), "C_PARTIAL": dict(DEF, w=0., a=0.)}


def vec(g): return np.array([g[n] for n in NAMES], float)
def dic(v): return {n: float(x) for n, x in zip(NAMES, v)}


def learner(O, g, smax=48, A_=A):
    """returns committed predictions [W,T] and their confidence"""
    W, n = O.shape; al = g["al"]; L = int(round(g["L"])); idx = np.arange(W)
    run = np.zeros((W, n + 1)); sc = np.full((W, n + 1), g["s0"]); lag = np.arange(n + 1)
    useB, useL = g["w"] > 0, g["w"] < 1
    per = np.arange(1, PM + 1); pri = np.tile(g["q"] ** per / (g["q"] ** per).sum(), (W, 1)); base = pri.copy()
    B = np.zeros((W, 0, PM)); st = np.zeros(0, int)
    P = np.zeros((W, n), int); C = np.zeros((W, n))
    for t in range(n):
        D = np.zeros((W, A_))
        if useB:
            tot = B.sum((1, 2), keepdims=True) if B.shape[1] else None
            new = pri[:, None, :] * (1. if tot is None else g["h"])
            B = np.concatenate([B * (1 - g["h"]) / tot, new], 1) if tot is not None else new
            st = np.append(st, t)
            if len(st) > smax: B = B[:, 1:]; st = st[1:]
            B = B / B.sum((1, 2), keepdims=True)
            live = (t - st)[:, None] >= per[None]                       # [S,P] hypotheses able to predict
            m = min(t, PM)
            if m:
                mp = (B * live[None]).sum(1)[:, :m]
                for j in range(m): D[idx, O[:, t - 1 - j]] += g["w"] * mp[:, j]
        if useL and t:
            z = g["a"] * np.minimum(run[:, 1:t + 1], L) + g["b"] * sc[:, 1:t + 1] - g["c"] * lag[1:t + 1]
            z = np.exp(z - z.max(1, keepdims=True)); z /= z.sum(1, keepdims=True)
            np.add.at(D, (idx[:, None], O[:, t - lag[1:t + 1]]), (1 - g["w"]) * z)
        P[:, t] = D.argmax(1); C[:, t] = D.max(1)
        o = O[:, t]
        if useB:
            lik = np.full((W, PM), 1. / A_); hit = np.zeros((W, PM))
            if m:
                hit[:, :m] = O[:, t - np.arange(1, m + 1)] == o[:, None]
            lk = np.where(hit > 0, 1 - g["e"], g["e"] / (A_ - 1))
            B = B * np.where(live[None], lk[:, None, :], lik[:, None, :])
            if g["k"] > 0:
                post = B.sum(1); post /= post.sum(1, keepdims=True)
                pri = (1 - .1 * g["k"]) * pri + .1 * g["k"] * (.5 * post + .5 * base)
        if useL and t:
            eq = O[:, t - lag[1:t + 1]] == o[:, None]
            run[:, 1:t + 1] = np.where(eq, run[:, 1:t + 1] + 1, 0); sc[:, 1:t + 1] += al * (eq - sc[:, 1:t + 1])
    return P, C


# ------------------------------------------------------------------ baselines
def g5(O, pmax=4):
    """KSR-112 detect_period on symbols: needs 2p observations; ties go to the shorter lag; default lag 1."""
    W, n = O.shape; P = np.zeros((W, n), int)
    for t in range(1, n):
        best, bs = np.ones(W, int), np.full(W, np.inf)
        for p in range(1, pmax + 1):
            if t < 2 * p: continue
            s = (O[:, t - p:t] != O[:, t - 2 * p:t - p]).mean(1); u = s < bs; best[u] = p; bs[u] = s[u]
        P[:, t] = O[np.arange(W), t - best]
    return P


def simple(O, kind, salt=0):
    W, n = O.shape; P = np.zeros((W, n), int)
    if kind == "FIXED4": P[:, 4:] = O[:, :-4]
    elif kind == "LAST": P[:, 1:] = O[:, :-1]
    elif kind == "FROZEN": P[:] = O[:, :1]
    elif kind == "RANDOM": P = rng("rnd", salt).integers(0, A, O.shape)
    elif kind == "MARKOV1":
        for i in range(W):
            d = {}
            for t in range(1, n):
                P[i, t] = d.get(O[i, t - 1], O[i, t - 1]); d[O[i, t - 1]] = O[i, t]
    return P


SUFFIX = dict(DEF, w=0., a=20., L=12, b=0., c=.01)         # longest-suffix match, most recent wins ties (human-designed)
HBAYES = dict(DEF, w=1., h=1e-9, e=.05, q=1.)              # textbook Bayesian period posterior, no change points


def oracle(X, S):
    W = len(X); P = np.where(S >= 0, X[np.arange(W)[:, None], np.maximum(S, 0)], -1); return P


def latency(hit, start=0, k=4):
    """first step (relative to start) that opens k consecutive hits; T-start if never"""
    for t in range(start, len(hit) - k + 1):
        if hit[t:t + k].all(): return t - start
    return len(hit) - start
