"""KSR-115 development side: turn KSR-114's sealed editors into frozen candidates. Sees only the four KSR-114 domains, never external_eval tasks."""
import json, sys, hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "ksr114"))
from lib import *
BUD, HARD = 600, 6; NONREC = ["FIXED", "FIXED_2N", "FIXED_3N", "HUMAN_EDITOR", "RANDOM"]


def prof(t, key, n=60): return np.array([U(t, suite([d], n, BUD, h64("ksr115", key, d), HARD))[0] for d in range(4)])


def kids(w):
    """split prefix tokens into (head, children)"""
    out = []; i = 1
    for _ in range(AR[OPS.index(w[0])]):
        j, k = i, 1
        while k: k += AR[OPS.index(w[j])] - 1; j += 1
        out.append(w[i:j]); i = j
    return out


def prune(s, key):
    """causal attribution: delete every part whose removal does not cost performance on any evidence we hold"""
    cur = s.split(); ref = prof(T(s), key).mean(); go = True
    while go:
        go = False
        for i in range(len(cur)):
            j, k = i, 1
            while k: k += AR[OPS.index(cur[j])] - 1; j += 1
            node = cur[i:j]
            if len(node) == 1: continue
            num = OPS.index(node[0]) >= 9
            for c in sorted([x for x in kids(node) if (OPS.index(x[0]) >= 9) == num] + [["U"] if num else ["P"]], key=len):
                z = cur[:i] + c + cur[j:]
                v = prof(T(" ".join(z)), key).mean()
                if v >= ref - .003: cur, ref, go = z, max(ref, v), True; break
            if go: break
    return " ".join(cur)


def unit(a):
    si, i, L = a; key = f"{si}-{i}"; F = {k: v[-1] for k, v in L["final"].items()}; names = sorted(F); P = {k: prof(T(F[k]), key) for k in names}; base = prof(BASE, key)
    dev = max(names, key=lambda k: P[k][:2].mean()); tr = max(names, key=lambda k: P[k][2:].mean()); adv = max(names, key=lambda k: (P[k] - base).min()); nr = max(NONREC, key=lambda k: P[k][2:].mean())
    q = np.random.Generator(np.random.PCG64(h64("pick", key))); return dict(si=si, i=i, dev=F[dev], transfer=F[tr], adversarial=F[adv], nonrec=F[nr], random=F[names[int(q.integers(len(names)))]], tscore=float(P[tr][2:].mean()),
        picked=dict(dev=dev, transfer=tr, adversarial=adv, nonrec=nr), causal=prune(F[dev], key), combined=prune(F[adv], key), predicted={k: [round(float(x), 5) for x in P[k]] for k in names})


if __name__ == "__main__":
    R = json.loads((H.parent / "ksr114/RESULTS.json").read_text())["runs"]; n = len(R[0]["collective"]); J = [(s, i, r["lineages"][i]) for s, r in enumerate(R) for i in range(n)]
    with ProcessPoolExecutor(7) as px: D = list(px.map(unit, J))
    out = []
    for (s, i, L), d in zip(J, D):
        f, C = L["final"], R[s]["collective"][i]; nb = [x for x in D if x["si"] == s and x["i"] // 6 == i // 6]
        A = {"WEAK": ("PT P U", 1), "BASE": (S(BASE), 1), "BASE_2X": (S(BASE), 2), "BASE_3X": (S(BASE), 3), "HUMAN": (S(HUMAN), 1), **{f"SELF_G{g}": (f["SELF"][g - 1], 1) for g in (1, 2, 3, 6)}}
        A |= {k + "_G6": (f[k][-1], 1) for k in ("FIXED", "FIXED_3N", "RANDOM", "HUMAN_EDITOR", "SELF_PROVEN", "SELF_NO_DIAGNOSIS", "SELF_NO_MEMORY")}
        A |= {"PICK_DEV": (d["dev"], 1), "PICK_TRANSFER": (d["transfer"], 1), "PICK_ADVERSARIAL": (d["adversarial"], 1), "PICK_CAUSAL_PRUNED": (d["causal"], 1), "PICK_COMBINED": (d["combined"], 1), "PICK_RANDOM": (d["random"], 1), "PICK_TRANSFER_NONRECURSIVE": (d["nonrec"], 1),
              "MEMORY_ARCHIVE": (max(nb, key=lambda x: x["tscore"])["transfer"], 1), "MEMORY_SHUFFLED": (nb[(i + 1) % 6 % len(nb)]["random"], 1)}
        A |= {"COL_" + k: (C["champ_" + k], 1) for k in ("ISOLATED_BEST_OF_3", "VERIFIED_EXCHANGE", "POOLED_SINGLE_3N")}
        out.append(dict(unit=f"{s}-{i}", arms=A, picked=d["picked"], predicted=d["predicted"]))
    (H / "EDITORS.json").write_text(json.dumps(dict(schema="cain43.ksr115.editors.v1", units=out), separators=(",", ":"))); print(len(out), len(out[0]["arms"]), hashlib.sha256((H / "EDITORS.json").read_bytes()).hexdigest())
    for u in out[:3]: print(u["arms"]["PICK_DEV"][0], "=>", u["arms"]["PICK_CAUSAL_PRUNED"][0])
