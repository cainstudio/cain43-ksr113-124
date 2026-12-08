"""KSR-120/125/126 on GitHub-hosted runners.  Same targets, same budget, same seeds: who makes better editors?
   python3 paired.py <shard> <shards>      needs engine.so (gcc -O3 -march=x86-64-v2 -shared -fPIC engine.c -o engine.so -lm)"""
import hashlib, json, os, sys
from concurrent.futures import ProcessPoolExecutor
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from lib import *
P = json.load(open(f"{D}/PREREGISTRATION.json")); W = json.load(open(f"{D}/EDITORS.json"))
for f, h in P["files"].items(): assert hashlib.sha256(open(f"{D}/{f}", "rb").read()).hexdigest() == h, f
N, G, DEV, NEW, OB, OM = 24, 6, [0, 1], [2, 3], 1 << OPS.index("BLAME"), 1 << OPS.index("MEM")
TARGETS = {"point": "PT P U", "parent_copy_mix": "PUT P U M", "best_copy": "PUT P U B"}
ARCH = {f"{'D' if d else '-'}{'M' if m else '-'}{'V' if v else '-'}": ((0 if d else OB) | (0 if m else OM), m, v) for d in (1, 0) for m in (1, 0) for v in (1, 0)}   # diagnosis, memory, separate validation


def gen(p, who, n, key, off=0, mem=1, gate=1):
    meta(who, p, n, suite(DEV, 24, 600, h64("train", key), 6), h64("meta", key), off, mem); sc = [U(p.p[i], suite(DEV, 40, 600, h64("val", key), 6))[0] if gate else p.f[i] for i in range(p.n)]
    return Tree.from_buffer_copy(p.p[max(range(p.n), key=lambda i: sc[i])])
def test(t, key): return [round(U(t, suite(d, 120, 600, h64("test", key), 6))[0], 6) for d in (DEV, NEW)]


def unit(a):
    i, rnd = a; w = W["units"][i]; o = dict(i=i, paired={}, arch={}, start={})
    for tn, tt in TARGETS.items():
        o["start"][tn] = test(T(tt), f"{rnd}-{i}-{tn}")
        for arm, (text, n) in dict(BASE=("PUT P U R", 1), HUMAN=(S(HUMAN), 1), RANDOM=(None, 1), BASE_3X=("PUT P U R", 3), **{k: (v, 1) for k, v in w.items()}).items(): o["paired"].setdefault(arm, {})[tn] = test(gen(pool([T(tt)]), text and T(text), n * N, f"{rnd}-{i}-{tn}"), f"{rnd}-{i}-{tn}")
    for an, (off, mem, v) in ARCH.items():
        p = pool([T("PT P U")]); cur = BASE
        for g in range(G): cur = gen(p, cur, N, f"A{rnd}-{i}-{g}", off, mem, v)
        o["arch"][an] = test(cur, f"A{rnd}-{i}")
    return o


if __name__ == "__main__":
    sys.path.insert(0, f"{D}/../ksr115"); import run_external; s, n = map(int, sys.argv[1:3]); assert all(P[k] == run_external.P[k] for k in ("drand_chain", "drand_round")); b = run_external.beacon()
    with ProcessPoolExecutor() as px: R = list(px.map(unit, [(i, b["randomness"]) for i in range(s, len(W["units"]), n)]))
    json.dump(dict(beacon=b, shard=s, shards=n, run_id=os.environ.get("GITHUB_RUN_ID"), rows=R), open(f"paired{s}.json", "w")); print(len(R))
