"""KSR-114: does the improver get better at inventing improvers?   python3 run.py pilot|sealed
I_k is an editor program. U(I) = results it gets on tasks. E(I) = quality of the editors it produces when IT does the editing,
from the same weak start, on fresh tasks, for the same number of evaluations. E is the recursive question."""
import json, math, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy import stats as st
from lib import *
H = Path(__file__).resolve().parent; SESOI = .02
WEAK = T("PT P U"); G, N, DEV, NEW = 6, 24, [0, 1], [2, 3]; NT, BUD, HARD = 24, 600, 6
OFF_B, OFF_M = 1 << OPS.index("BLAME"), 1 << OPS.index("MEM")
ARMS = {"SELF": {}, "FIXED": dict(ed="BASE"), "FIXED_2N": dict(ed="BASE", n=2), "FIXED_3N": dict(ed="BASE", n=3), "HUMAN_EDITOR": dict(ed="HUMAN"), "RANDOM": dict(ed=None),
        "SELF_NO_DIAGNOSIS": dict(off=OFF_B), "SELF_NO_MEMORY": dict(off=OFF_M, mem=0), "SELF_NEITHER": dict(off=OFF_B | OFF_M, mem=0), "SELF_MEMORY_WIPED": dict(mem=0), "SELF_NO_GATE": dict(gate=0), "SELF_PROVEN": dict(proven=1)}
cp = lambda t: Tree.from_buffer_copy(t)


def gen(p, who, n, key, off=0, mem=1, gate=1):
    """one generation: n charged evaluations of edited editors, then selection on separate validation tasks"""
    meta(who, p, n, suite(DEV, NT, BUD, h64("train", key), HARD), h64("meta", key), off, mem)
    if gate: sc = [U(p.p[i], suite(DEV, 40, BUD, h64("val", key), HARD))[0] for i in range(p.n)]
    else: sc = [p.f[i] for i in range(p.n)]
    b = int(np.argmax(sc)); return cp(p.p[b]), float(sc[b])


def test(t, key): return round(U(t, suite(DEV, 120, BUD, h64("test", key), HARD))[0], 6), round(U(t, suite(NEW, 120, BUD, h64("test", key), HARD))[0], 6)


def E(who, key, reps=3):
    """editor productivity: start again from the weak editor, let `who` do all the editing"""
    r = []
    for j in range(reps):
        t, _ = gen(pool([WEAK]), who, N, f"E{key}-{j}"); r.append(test(t, f"E{key}-{j}"))
    return [round(float(v), 6) for v in np.mean(r, 0)]


def trial(who, key):
    """can this editor make editors? 24 charged evaluations, scored on separate tasks"""
    return gen(pool([WEAK]), who, N, "trial" + key)[1]


def lineage(a):
    salt, i = a; key = f"{salt}-{i}"; out = dict(i=i, arms={}, E={}, final={})
    for arm, o in ARMS.items():
        p = pool([WEAK]); cur = BASE; c = []; champs = []; seat = BASE; seats = []
        for g in range(G):
            who = {"BASE": BASE, "HUMAN": HUMAN, None: None}[o["ed"]] if "ed" in o else seat if "proven" in o else cur
            t, _ = gen(p, who, N * o.get("n", 1), f"{key}-{g}", o.get("off", 0), o.get("mem", 1), o.get("gate", 1)); champs.append(S(t))
            cur = t; c.append(test(t, key))
            if "proven" in o:                                                      # the improver seat changes hands only after a head-to-head at making improvers; total cost 3N
                if trial(t, f"{key}-{g}") > trial(seat, f"{key}-{g}"): seat = t
                seats.append(S(seat))
        out["arms"][arm] = c; out["final"][arm] = champs
        if "proven" in o: out["seats"] = seats
    out["ref"] = {n: test(t, key) for n, t in (("WEAK", WEAK), ("BASE", BASE), ("HUMAN", HUMAN), ("HUMAN2", HUMAN2))}
    for n, t in (("WEAK", WEAK), ("BASE", BASE), ("HUMAN", HUMAN), ("RANDOM", None)): out["E"][n] = E(t, key)
    for g in (0, 1, 2, 3, 5): out["E"][f"SELF_G{g+1}"] = E(T(out["final"]["SELF"][g]), key)
    out["E"]["PROVEN_SEAT_G6"] = E(T(out["seats"][-1]), key); out["E"]["FIXED_G6"] = E(T(out["final"]["FIXED"][5]), key)
    return out


POISON = T("P")
def collective(a):
    salt, i = a; out = {}
    for arm in ("ISOLATED_BEST_OF_3", "VERIFIED_EXCHANGE", "TRUST_EXCHANGE_POISONED", "POOLED_SINGLE_3N"):
        k = 1 if arm.startswith("POOLED") else 3; P = [pool([WEAK]) for _ in range(k)]; C = [BASE] * k; V = [0.] * k; c = []
        for g in range(G):
            for l in range(k): C[l], V[l] = gen(P[l], C[l], N * (3 // k), f"c{salt}-{i}-{g}-{l if k > 1 else 0}")
            if "EXCHANGE" in arm:
                for l in range(k):                                                 # the receiver's worst slot takes a neighbour's champion
                    d = C[(l + 1) % k]
                    if "POISON" in arm: d = POISON; C[l] = d                        # a forged 1.00 claim is adopted without re-evaluation
                    q = P[l]; s = suite(DEV, 40, BUD, h64("rx", salt, i, g, l), HARD)
                    if "POISON" in arm or U(d, s)[0] > U(C[l], s)[0]: j = q.n if q.n < 6 else 5; q.p[j] = d; q.n = max(q.n, j + 1); C[l] = d
            b = int(np.argmax([U(t, suite(DEV, 40, BUD, h64("pick", salt, i, g), HARD))[0] for t in C])) if k > 1 else 0
            c.append(test(C[b], f"c{salt}-{i}"))
        out[arm] = c; out["champ_" + arm] = S(C[b])
    return out


def paired(d):
    d = np.asarray(d, float); n = len(d); m = d.mean(); se = max(d.std(ddof=1), 1e-12) / math.sqrt(n); q = st.t.ppf(.975, n - 1)
    return dict(n=n, mean=float(m), lo=float(m - q * se), hi=float(m + q * se), p=float(2 * st.t.sf(abs(m / se), n - 1)), mde80=float((q + st.t.ppf(.8, n - 1)) * se))


def holm(R):
    prev = 0
    for i, k in enumerate(sorted(R, key=lambda k: R[k]["p"])): prev = max(prev, min(1, (len(R) - i) * R[k]["p"])); R[k]["p_holm"] = prev
    for r in R.values():
        s = r["p_holm"] < .05; r["decision"] = "CONFIRMED" if s and r["mean"] >= SESOI else "SIGNIFICANT_BELOW_SESOI" if s and r["mean"] > 0 else "NEGATIVE" if s else "INFORMATIVE_NULL" if r["mde80"] <= SESOI else "UNDERPOWERED"
    return R


def analyse(R, C):
    a = lambda k, d=0: np.array([[g[d] for g in r["arms"][k]] for r in R]); f = lambda k, d=0: a(k, d)[:, -1]; e = lambda k, d=0: np.array([r["E"][k][d] for r in R]); ref = lambda k, d=0: np.array([r["ref"][k][d] for r in R])
    c = lambda k, d=0: np.array([r[k][-1][d] for r in C]); x = np.array([1, 2, 3, 4, 6.]); x = x - x.mean(); es = np.array([e(f"SELF_G{k}") for k in (1, 2, 3, 4, 6)]).T
    return holm({"R1_E_G6_editor_vs_predecessor_editor": paired(e("SELF_G6") - e("BASE")), "R2_E_G6_editor_vs_human_editor": paired(e("SELF_G6") - e("HUMAN")), "R3_E_compounding_G1_to_G6_slope": paired(5 * (es * x).sum(1) / (x * x).sum()),
                 "R4_E_G6_self_vs_G6_made_by_fixed_editor": paired(e("SELF_G6") - e("FIXED_G6")), "U1_self_vs_weak_start": paired(f("SELF") - ref("WEAK")), "U2_self_vs_fixed_editor_same_compute": paired(f("SELF") - f("FIXED")),
                 "U3_self_vs_fixed_3x_compute": paired(f("SELF") - f("FIXED_3N")), "U4_self_vs_human_designed_operator": paired(f("SELF") - ref("HUMAN")), "U5_self_vs_best_simple_operator": paired(f("SELF") - ref("BASE")), "U6_self_vs_random_invention": paired(f("SELF") - f("RANDOM")),
                 "P1_E_proven_seat_vs_predecessor_editor": paired(e("PROVEN_SEAT_G6") - e("BASE")), "P2_proven_vs_fixed_3x_same_compute": paired(f("SELF_PROVEN") - f("FIXED_3N")), "P3_proven_vs_unproven_self": paired(f("SELF_PROVEN") - f("SELF")),
                 "A1_diagnosis_contribution": paired(f("SELF") - f("SELF_NO_DIAGNOSIS")), "A2_memory_contribution": paired(f("SELF") - f("SELF_NO_MEMORY")), "A3_heldout_gate_contribution": paired(f("SELF") - f("SELF_NO_GATE")),
                 "T1_transfer_self_vs_weak": paired(f("SELF", 1) - ref("WEAK", 1)), "T2_transfer_self_vs_fixed_editor": paired(f("SELF", 1) - f("FIXED", 1)), "T3_transfer_self_vs_best_simple_operator": paired(f("SELF", 1) - ref("BASE", 1)),
                 "C1_exchange_vs_isolated_best_of_3": paired(c("VERIFIED_EXCHANGE") - c("ISOLATED_BEST_OF_3")), "C2_exchange_vs_pooled_single_3x": paired(c("VERIFIED_EXCHANGE") - c("POOLED_SINGLE_3N")), "C3_verified_vs_poisoned_trust": paired(c("VERIFIED_EXCHANGE") - c("TRUST_EXCHANGE_POISONED"))})


def show(o):
    for r in o["runs"]:
        R, C = r["lineages"], r["collective"]
        for k in ARMS: m = np.mean([x["arms"][k] for x in R], 0); print("%-19s dev" % k, np.round(m[:, 0], 4), "new", np.round(m[:, 1], 4))
        print("ref", {k: np.round(np.mean([x["ref"][k] for x in R], 0), 4).tolist() for k in R[0]["ref"]}); print("E  ", {k: np.round(np.mean([x["E"][k] for x in R], 0), 4).tolist() for k in R[0]["E"]})
        print("col", {k: np.round(np.mean([x[k][-1] for x in C], 0), 4).tolist() for k in C[0] if not k.startswith("champ")})
        for k, v in r["tests"].items(): print("%-44s %+.4f [%+.4f,%+.4f] holm %.2g mde %.4f %s" % (k, v["mean"], v["lo"], v["hi"], v["p_holm"], v["mde80"], v["decision"]))
        for x in R[:4]: print("   ", x["final"]["SELF"][-1])
    print(o["seconds"])


def main(mode):
    t0 = time.time(); pil = mode == "pilot"; salts = ["pilot114"] if pil else json.loads((H / "SALTS.json").read_text())["salts"]; n, nc = (2, 2) if pil else (72, 36)
    o = dict(schema="cain43.ksr114.results.v1", mode=mode, salts=salts, model_calls=0, runs=[])
    with ProcessPoolExecutor(3 if pil else 7) as px:
        for s in salts:
            R = list(px.map(lineage, [(s, i) for i in range(n)])); C = list(px.map(collective, [(s, i) for i in range(nc)]))
            o["runs"].append(dict(salt=s, lineages=R, collective=C, tests=analyse(R, C))); print(s[:8], round(time.time() - t0), flush=True)
    o["seconds"] = round(time.time() - t0, 1); (H / ("PILOT.json" if pil else "RESULTS.json")).write_text(json.dumps(o, separators=(",", ":"))); show(o)


if __name__ == "__main__": main(sys.argv[1])
