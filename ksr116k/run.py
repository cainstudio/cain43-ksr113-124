"""KSR-127/128: can a lineage learn to correct wrong knowledge it inherited?     python3 run.py pilot|sealed
Inherited claims are real conjectures: two differently built sequences that agree on their first 3 terms. Arithmetic decides which are true (agreement on all 48).
A corrector has a limited number of re-readings, each wrong with probability .1, then retains or quarantines every claim. Nothing is deleted."""
import ctypes, json, sys, time, hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H.parent / "ksr115"), str(H.parent / "ksr116")]
from engine import C, N, u64, p, h64, leaves
from analyse import paired as _pr, holm
M, AGREE, NOISE, READS = 100, 3, .1, 4; K = N - AGREE
rg = lambda *a: np.random.Generator(np.random.PCG64(h64(*a)))


def world(a):
    """-> mismatch table (claims x unread positions); half the claims are true.  Half of the positions-worth of structure is whatever arithmetic gives"""
    alg, key = a; L = leaves([], alg); b = ctypes.create_string_buffer(200); v = np.empty(N, np.uint32); V = []; g = rg("w", key)
    for i in range(6000): C.one(u64(h64("x", key)), u64(i), alg, p(L), len(L), b, p(v)); V.append(v.copy())
    V = np.unique(np.array(V), axis=0); _, inv = np.unique(V[:, :AGREE], axis=0, return_inverse=True); inv = inv.ravel(); o = np.argsort(inv, kind="stable"); B = [(x, y) for x, y in zip(o, o[1:]) if inv[x] == inv[y]]; g.shuffle(B)
    F = np.array([V[x, AGREE:] != V[y, AGREE:] for x, y in B[:M // 2]]); Z = np.zeros((M - len(F), K), bool); X = np.vstack([F, Z]); return X[g.permutation(M)]


def correct(X, th, g, budget=READS * M):
    """th = (order scores[K], weight of an agreement, quarantine threshold, give-up level, reread a mismatch?)"""
    n = len(X); order = np.argsort(-th[:K], kind="stable"); wa, tq, stop, rr = th[K:]; s = np.zeros(n); pos = np.zeros(n, int); nr = np.zeros(n, int); live = np.ones(n, bool); used = 0
    while used < budget and live.any():
        q = np.flatnonzero(live); q = q[np.argsort(nr[q] - .001 * s[q], kind="stable")][:budget - used]; r = X[q, order[pos[q] % K]] ^ (g.random(len(q)) < NOISE); used += len(q); nr[q] += 1; s[q] += np.where(r, 1., -wa); pos[q] += ~(r & (rr > .5)); live[q] = (s[q] < tq) & (s[q] > -stop)
    return s >= min(tq, 1.), used


def informed(X, g, W, budget=READS * M):
    """strong baseline: learn from the same 12 development worlds how often each position exposes a false claim, read the best unread position of the most uncertain claim, exact Bayes update"""
    F = np.vstack([w[w.any(1)] for w in W]); h = (F.sum(0) + .5) / (len(F) + 1); a = h * (1 - NOISE) + (1 - h) * NOISE; o = np.argsort(-h, kind="stable"); lo = np.zeros(len(X)); k = np.zeros(len(X), int)
    for _ in range(budget): i = int(np.argmin(np.abs(lo) + 1e-6 * k)); q = o[k[i] % 3]; r = X[i, q] ^ (g.random() < NOISE); lo[i] += np.log(a[q] / NOISE) if r else np.log((1 - a[q]) / (1 - NOISE)); k[i] += 1
    return lo > 0


TRUTH = lambda X: X.any(1)
def grade(X, bad): t = TRUTH(X); return [float((bad == t).mean()), int((bad & t).sum()), int((bad & ~t).sum()), int((~bad & t).sum())]     # accuracy, errors fixed, false corrections, errors left
G0 = np.r_[-np.arange(K) * .01, .3, 1., 3., 0.]                                            # frozen original: read in order, quarantine on the first mismatch
HUMAN = np.r_[-np.arange(K) * .01, .3, 2., 3., 1.]                                         # person: read in order, re-read any mismatch, quarantine if confirmed


def bayes(X, g, budget=READS * M, hit=.5):
    """textbook sequential Bayes: always read the most uncertain claim, positions in random order"""
    n = len(X); lo = np.zeros(n); k = np.zeros(n, int); order = g.permuted(np.tile(np.arange(K), (n, 1)), axis=1); a = hit * (1 - NOISE) + (1 - hit) * NOISE
    for _ in range(budget): i = int(np.argmin(np.abs(lo) + 1e-6 * k)); r = X[i, order[i, k[i] % K]] ^ (g.random() < NOISE); lo[i] += np.log(a / NOISE) if r else np.log((1 - a) / (1 - NOISE)); k[i] += 1
    return lo > 0


def lineage(a):
    salt, i = a; key = f"{salt}-{i}"; dev = [world((0, f"{key}-d{j}")) for j in range(6)]; val = [world((0, f"{key}-v{j}")) for j in range(6)]; te = {alg: [world((alg, f"{key}-t{alg}-{j}")) for j in range(4)] for alg in range(3)}; out = dict(i=i, arms={}, kept=[], rejected=0)
    f = lambda th, W, t: float(np.mean([grade(X, correct(X, th, rg("n", key, t, j))[0])[0] for j, X in enumerate(W)]))
    def evolve(adapt, mult=1, rand=False):
        r = rg("e", key, adapt, mult); cur, s = G0.copy(), .3; gens = []
        for q in range(5):
            b, v, bs = cur, f(cur, dev, q), s
            for c in range(30 * mult):
                z = s * float(np.exp(.5 * r.normal())) if adapt else s; m = r.random(K + 4) < .3; n = b + z * r.normal(size=K + 4) * m; n[K:K + 3] = np.maximum(n[K:K + 3], [.02, .5, .3]); w = f(n, dev, q)
                if w > v or rand: b, v, bs = n, w, z
            ok = rand or f(b, val, 100 + q) > f(cur, val, 100 + q)                                # promoted only if it wins on separate worlds
            if ok: cur, s = b, bs if adapt else s
            elif not rand and adapt == 1 and mult == 1: out["rejected"] += 1
            gens.append(cur.copy())
        return gens
    S, F, T, R = evolve(1), evolve(0), evolve(1, 3), evolve(0, 1, True); out["kept"] = [[round(float(x), 4) for x in t] for t in S]
    P = {"G0_ORIGINAL": G0, "HUMAN": HUMAN, **{f"G{k+1}": t for k, t in enumerate(S)}, "FIXED_STEP_G5": F[-1], "G5_3X_DEVELOPMENT": T[-1], "RANDOM_DRIFT_G5": R[-1], "G5_READ_ORDER_REMOVED": np.r_[G0[:K], S[-1][K:]], "G5_READ_ORDER_ONLY": np.r_[S[-1][:K], G0[K:]]}
    for alg, W in te.items():
        for n, th in P.items(): out["arms"].setdefault(n, []).append(np.mean([grade(X, correct(X, th, rg("T", key, alg, j))[0]) for j, X in enumerate(W)], 0).round(4).tolist())
        g = rg("z", key, alg)
        for n, h in (("TRUST_ALL", lambda X: np.zeros(M, bool)), ("NO_INHERITANCE", lambda X: np.ones(M, bool)), ("RANDOM_CORRECTION", lambda X: g.random(M) < .5), ("TEXTBOOK_BAYES", lambda X: bayes(X, g)), ("INFORMED_BAYES", lambda X: informed(X, g, dev + val))): out["arms"].setdefault(n, []).append(np.mean([grade(X, h(X)) for X in W], 0).round(4).tolist())
    return out


def tests(R):
    f = lambda x, y, a=0: _pr([r["arms"][x][a][0] - r["arms"][y][a][0] for r in R])
    return holm({"K1_G5_vs_original": f("G5", "G0_ORIGINAL"), "K2_G5_vs_human_rule": f("G5", "HUMAN"), "K3_G5_vs_textbook_bayes": f("G5", "TEXTBOOK_BAYES"), "K14_G5_vs_informed_bayes": f("G5", "INFORMED_BAYES"), "K15_transfer_unitary_vs_informed_bayes": f("G5", "INFORMED_BAYES", 2), "K4_G5_vs_G1": f("G5", "G1"), "K5_self_tuned_search_vs_fixed_search": f("G5", "FIXED_STEP_G5"), "K6_G5_vs_random_drift": f("G5", "RANDOM_DRIFT_G5"), "K7_learned_read_order_contribution": f("G5", "G5_READ_ORDER_REMOVED"), "K8_original_vs_trusting_everything": f("G0_ORIGINAL", "TRUST_ALL"),
                 "K9_transfer_series_vs_original": f("G5", "G0_ORIGINAL", 1), "K10_transfer_unitary_vs_original": f("G5", "G0_ORIGINAL", 2), "K11_transfer_series_vs_bayes": f("G5", "TEXTBOOK_BAYES", 1), "K12_transfer_unitary_vs_bayes": f("G5", "TEXTBOOK_BAYES", 2), "K13_G5_vs_3x_development": f("G5", "G5_3X_DEVELOPMENT")})


if __name__ == "__main__":
    t0 = time.time(); pil = sys.argv[1] == "pilot"; salts = ["pilot128"] if pil else json.loads((H / "SALTS.json").read_text())["salts"]; runs = []
    with ProcessPoolExecutor(6) as px:
        for s in salts:
            R = list(px.map(lineage, [(s, i) for i in range(6 if pil else 60)])); t = tests(R); runs.append(dict(lineages=R, tests=t)); print(round(time.time() - t0), "rejected", sum(r["rejected"] for r in R))
            for k in R[0]["arms"]: print(f"{k:24s}", np.mean([r["arms"][k] for r in R], 0).round(3).tolist())
            for k, r in t.items(): print(f"{k:40s} {r['mean']:+.4f} [{r['lo']:+.4f},{r['hi']:+.4f}] mde {r['mde80']:.4f} {r['decision']}")
    (H / ("PILOT.json" if pil else "RESULTS.json")).write_text(json.dumps(dict(schema="cain43.ksr128.results.v1", salts=salts, seconds=round(time.time() - t0), runs=runs), separators=(",", ":")))
