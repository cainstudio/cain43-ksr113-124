"""KSR-116 cumulative discovery · KSR-118 research planning · KSR-119 transfer to an unfamiliar algebra · KSR-122 federation · KSR-124 composition.   python3 run.py pilot|sealed"""
import json, sys, time, hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from engine import *
import exam                                                                             # the exam is read only by score(), after a library is final
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ksr115")); from analyse import paired as _pr, holm
H = Path(__file__).resolve().parent; B, TT = 30000, 30000; NAMES = [list(s) for s in exam.SETS]; TG = [[digest(exam.terms(a, t, N)) for t in NAMES[a]] for a in range(3)]
HUMAN = ["*Ibb", "Ia", ".IaIa", "*aa", "*Ib-ba", "*-ba*Ib-ba"]


def paired(d):
    d = [float(x) for x in d]
    if max(d) - min(d) < 1e-12: return dict(n=len(d), mean=d[0], lo=d[0], hi=d[0], p=1. if abs(d[0]) < 1e-12 else 0., mde80=0.)
    return _pr(d)


def score(lib, key, n=TT): return [[None if e is None else e for e in attempt(lib, a, h64("exam", key, a), n, TG[a])] for a in range(3)]
def scramble(s, g): return "".join({"a": "ab", "b": "ab", "I": "I", "*": "*.+-", ".": "*.+-", "+": "*.+-", "-": "*.+-"}[c][g.integers(2 if c in "ab" else 1 if c == "I" else 4)] for c in s)


def discovery(a):
    salt, i = a; key = f"{salt}-{i}"; g = np.random.Generator(np.random.PCG64(h64(key, "sh"))); L = {"NONE": [], "HUMAN": HUMAN}; log = {}; gens = {}
    for h in ("RECUR", "SIMPLE", "CAUSAL", "GOAL", "META", "RANDOM"): L[h], log[h], gens[h] = lineage(h, key, [0, 0, 0, 0], B)
    L["SHUFFLED"] = [scramble(s, g) for s in L["SIMPLE"]]; L["FLAT"] = lineage("SIMPLE", key, [0, 0, 0, 0], B, flat=True)[0]; L["FEWSHOT_UNITARY"] = lineage("SIMPLE", key, [0, 0, 0, 2], B)[0]; L["FEWSHOT_SERIES"] = lineage("SIMPLE", key, [0, 0, 0, 1], B)[0]
    P = [[0] * 3, [1] * 3, [2] * 3, [0, 1, 2]]; ISO = [lineage("SIMPLE", f"{key}-f{m}", P[m], B)[0] for m in range(4)]                                         # federation: 4 lineages x 3 generations
    for arm in ("FED_VERIFIED", "FED_POISONED", "FED_RANDOM"):
        F = [[] for _ in P]
        for q in range(3):
            new = [lineage("SIMPLE", f"{key}-f{m}-{q}", [P[m][q]], B, lib=F[m])[0] for m in range(4)]; add = [x for m in range(4) for x in new[m][len(F[m]):][:1]]
            if arm == "FED_POISONED": add = lineage("RANDOM", f"{key}-x{q}", [0], 2000, k=4)[0]                                                              # forged "discoveries" accepted on signature alone
            if arm == "FED_RANDOM": add = [add[int(g.integers(len(add)))]]
            F = [list(dict.fromkeys(new[m] + add)) for m in range(4)]
        L[arm] = F[3]
    for m in range(4): L[f"ISO{m}"] = ISO[m]
    L["COMPOSED"] = list(dict.fromkeys(ISO[0] + ISO[1])); L["COMPOSED_WITH_SCRAMBLED_HALF"] = ISO[0] + [scramble(x, g) for x in ISO[1]]
    L["POOLED_4X"] = lineage("SIMPLE", f"{key}-f3", [0, 1, 2], 4 * B)[0]
    S = {k: score(v, key) for k, v in L.items()}; S |= {k: score([], key, n) for k, n in (("NONE_EQUAL", TT + 4 * B // 3), ("NONE_2X", 2 * TT + 8 * B // 3), ("NONE_3X", 3 * TT + 4 * B))}
    S |= {f"SIMPLE_G{q}": score(gens["SIMPLE"][q - 1], key) for q in (1, 2, 3)}
    return dict(i=i, lib=L, log=log, hits=S)


# ---------- KSR-118: which of 11 research areas gets the next 2,000 experiments?
SLOTS, SZ, AREAS = 30, 2000, [(a, d) for a in range(3) for d in (2, 3, 4)] + [("noise", 0), ("noise", 1)]
def environment(a):
    """hidden world: base quantity n -> a different sequence; two areas return pure noise.  -> confirmed-identity sets per area and slot"""
    salt, i = a; g = np.random.Generator(np.random.PCG64(h64("env", salt, i))); w = g.integers(1, 9, N).astype(np.uint32); out = []
    for k, (alg, dep) in enumerate(AREAS):
        seen = {}; rows = []
        for s in range(3 * SLOTS):
            if alg == "noise": rows.append([]); continue
            L = np.ones((2, N), np.uint32); L[1] = np.cumsum(w) if i % 2 else w; R = np.empty((SZ, 4), np.uint64); C.scan(u64(h64("e", salt, i, k)), u64(s * SZ), u64(SZ), alg, dep, p(L), 2, p(R)); new = []
            for f, t in R[R[:, 3] > 0][:, 1:3].tolist():
                o = seen.setdefault(f, t)
                if o != t and o != 0: seen[f] = 0; new.append((alg, f))                       # second, different derivation = confirmed
            rows.append(new)
        out.append(rows)
    return out


def play(env, th, slots, rng=None, mode="ucb"):
    """th = (memory decay, curiosity, abandon ratio, patience)"""
    n = [0] * len(env); est = [0.] * len(env); found = set(); dead = set(); wasted = 0
    for t in range(slots):
        if mode == "random": k = int(rng.integers(len(env)))
        elif mode == "fixed": k = t % len(env)
        elif mode == "human": k = t if t < len(env) else [x for x in range(9) if AREAS[x][1] == 4][t % 3]   # look at everything once, then rotate the richest-looking (deepest) areas
        elif mode == "focus": k = 2                                                                      # a person who knows depth pays: stay in one deep area from the first slot
        elif mode == "commit": k = t if t < len(env) else int(np.argmax(est))                              # textbook explore-then-commit
        else:
            un = [x for x in range(len(env)) if not n[x]]; live = [x for x in range(len(env)) if x not in dead] or [0]
            k = un[0] if un else max(live, key=lambda x: est[x] + th[1] * max(est) * (np.log(t + 1) / n[x])**.5)
        new = set(env[k][n[k]]) - found if n[k] < len(env[k]) else set(); found |= new; wasted += not new; y = len(new); est[k] = y if not n[k] else th[0] * est[k] + (1 - th[0]) * y; n[k] += 1
        if mode == "ucb" and n[k] >= th[3] and est[k] < th[2] * max(est): dead.add(k)
    return len(found), wasted, sorted(dead)


TH0 = (.5, .5, .1, 2)
def planning(a):
    salt, i = a; r = np.random.Generator(np.random.PCG64(h64("plan", salt, i))); dev = [environment((salt + "dev", 8 * i + j)) for j in range(4)]; te = [environment((salt + "test", 8 * i + j)) for j in range(4)]
    f = lambda t: float(np.mean([play(e, t, SLOTS)[0] for e in dev])); mut = lambda t, s: (float(np.clip(t[0] + s * r.normal(), 0, .95)), float(abs(t[1] + s * r.normal())), float(np.clip(t[2] + s * r.normal() * .5, 0, .9)), max(1, int(round(t[3] + 2 * s * r.normal()))))
    cur, v, s, gens = TH0, f(TH0), .3, [TH0]
    for _ in range(4):                                                                  # each generation edits the planner and, on success or failure, its own edit size
        for _ in range(10): z = s * float(np.exp(.4 * r.normal())); c = mut(cur, z); w = f(c); cur, v, s = (c, w, z) if w > v else (cur, v, s)
        gens.append(cur)
    o = {}
    for k, th, n, m in [("RANDOM", TH0, 1, "random"), ("FIXED", TH0, 1, "fixed"), ("HUMAN", TH0, 1, "human"), ("HUMAN_COMMIT", (1., 0, 0, 0), 1, "commit"), ("HUMAN_FOCUS", TH0, 1, "focus"), ("HUMAN_2X", TH0, 2, "human"), ("HUMAN_3X", TH0, 3, "human"), ("PLANNER_FROZEN", TH0, 1, "ucb"), ("PLANNER_NO_ABANDON", (*cur[:2], -1, 9), 1, "ucb")] + [(f"PLANNER_G{q}", gens[q], 1, "ucb") for q in (1, 2, 3, 4)]:
        z = [play(e, th, n * SLOTS, r, m) for e in te]; o[k] = [float(np.mean([x[0] for x in z])), float(np.mean([x[1] for x in z]))]
    return dict(i=i, arms=o, planner=gens, abandoned=[play(e, cur, SLOTS)[2] for e in te])


def tests(D, Q):
    T = sum(map(len, NAMES)); n = lambda d, k, a=None: sum(x is not None for b in (range(3) if a is None else [a]) for x in d["hits"][k][b]); f = lambda x, y, a=None: paired([(n(d, x, a) - n(d, y, a)) / (T if a is None else len(NAMES[a])) for d in D]); q = lambda x, y: paired([(d["arms"][x][0] - d["arms"][y][0]) / d["arms"]["HUMAN_3X"][0] for d in Q])
    iso = lambda d: max(range(4), key=lambda m: n(d, f"ISO{m}"))
    R = {"116_D1_best_chooser_SIMPLE_vs_no_memory": f("SIMPLE", "NONE"), "116_D2_SIMPLE_vs_no_memory_equal_total_compute": f("SIMPLE", "NONE_EQUAL"), "116_D3_GOAL_vs_no_memory": f("GOAL", "NONE"), "116_D4_META_vs_no_memory": f("META", "NONE"), "116_D5_SIMPLE_vs_human_library": f("SIMPLE", "HUMAN"), "116_D6_human_library_vs_no_memory": f("HUMAN", "NONE"),
         "116_D7_SIMPLE_vs_random_concepts": f("SIMPLE", "RANDOM"), "116_D8_SIMPLE_vs_shuffled_concepts": f("SIMPLE", "SHUFFLED"), "116_D9_cumulative_vs_one_round_same_budget": f("SIMPLE", "FLAT"), "116_D10_CAUSAL_vs_RECUR": f("CAUSAL", "RECUR"), "116_D11_G4_vs_G1": f("SIMPLE", "SIMPLE_G1"),
         "119_X1_zero_shot_series": f("SIMPLE", "NONE", 1), "119_X2_zero_shot_unitary": f("SIMPLE", "NONE", 2), "119_X3_few_shot_series_vs_zero_shot": f("FEWSHOT_SERIES", "SIMPLE", 1), "119_X4_few_shot_unitary_vs_zero_shot": f("FEWSHOT_UNITARY", "SIMPLE", 2),
         "122_F1_federation_vs_best_isolated": paired([(n(d, "FED_VERIFIED") - n(d, f"ISO{iso(d)}")) / T for d in D]), "122_F2_federation_vs_pooled_4x": f("FED_VERIFIED", "POOLED_4X"), "122_F3_federation_vs_no_memory": f("FED_VERIFIED", "NONE"), "122_F4_verified_vs_poisoned": f("FED_VERIFIED", "FED_POISONED"), "122_F5_verified_vs_random_exchange": f("FED_VERIFIED", "FED_RANDOM"),
         "124_K1_composed_vs_better_half": paired([(n(d, "COMPOSED") - max(n(d, "ISO0"), n(d, "ISO1"))) / T for d in D]), "124_K2_composed_vs_better_half_unfamiliar": paired([(n(d, "COMPOSED", 2) - max(n(d, "ISO0", 2), n(d, "ISO1", 2))) / len(NAMES[2]) for d in D]), "124_K3_composed_vs_scrambled_half": f("COMPOSED", "COMPOSED_WITH_SCRAMBLED_HALF"),
         "118_S1_evolved_planner_vs_frozen": q("PLANNER_G4", "PLANNER_FROZEN"), "118_S2_evolved_planner_vs_human_schedule": q("PLANNER_G4", "HUMAN"), "118_S8_evolved_planner_vs_human_focus": q("PLANNER_G4", "HUMAN_FOCUS"), "118_S9_vs_explore_then_commit": q("PLANNER_G4", "HUMAN_COMMIT"), "118_S3_vs_fixed_schedule": q("PLANNER_G4", "FIXED"), "118_S4_vs_random": q("PLANNER_G4", "RANDOM"), "118_S5_abandoning_dead_ends": q("PLANNER_G4", "PLANNER_NO_ABANDON"), "118_S6_G4_vs_G1": q("PLANNER_G4", "PLANNER_G1"), "118_S7_vs_human_2x_compute": q("PLANNER_G4", "HUMAN_2X")}
    return holm(R)


if __name__ == "__main__":
    t0 = time.time(); pil = sys.argv[1] == "pilot"; salts = ["pilot116"] if pil else json.loads((H / "SALTS.json").read_text())["salts"]; nd, nq = (5, 5) if pil else (60, 40); runs = []
    with ProcessPoolExecutor(7) as px:
        for s in salts:
            D = list(px.map(discovery, [(s, i) for i in range(nd)])); Q = list(px.map(planning, [(s, i) for i in range(nq)])); t = tests(D, Q); runs.append(dict(discovery=D, planning=Q, tests=t)); print(hashlib.sha256(s.encode()).hexdigest()[:8], round(time.time() - t0))
            print({k: [round(float(np.mean([sum(x is not None for x in d["hits"][k][a]) for d in D])), 2) for a in range(3)] for k in D[0]["hits"]}); print({k: np.mean([d["arms"][k] for d in Q], 0).round(1).tolist() for k in Q[0]["arms"]})
            for k, r in t.items(): print(f"{k:52s} {r['mean']:+.4f} [{r['lo']:+.4f},{r['hi']:+.4f}] mde {r['mde80']:.4f} {r['decision']}")
    ok = bad = 0
    for e, a, m in sorted({(e, a, NAMES[a][j]) for r in runs for d in r["discovery"] for k in d["hits"] for a in range(3) for j, e in enumerate(d["hits"][k][a]) if e and len(e) < 24})[:400 if pil else 4000:4]: g = exam.graded(e, a, m, 72); ok += g; bad += not g          # exact rational re-check beyond the 48 matched terms
    (H / ("PILOT.json" if pil else "RESULTS.json")).write_text(json.dumps(dict(schema="cain43.ksr116.results.v1", salts=salts, names=NAMES, seconds=round(time.time() - t0), exact_recheck=dict(passed=ok, failed=bad), runs=runs), separators=(",", ":"))); print("exact re-check", ok, bad, round(time.time() - t0))
