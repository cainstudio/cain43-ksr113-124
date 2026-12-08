"""Evaluate frozen editors. Seeds and hidden tasks come only from a drand round fixed in PREREGISTRATION.json before it existed.
   python3 run_external.py <shard> <shards>      (runs on a GitHub-hosted runner; standard library only)"""
import hashlib, json, os, sys, urllib.request
from concurrent.futures import ProcessPoolExecutor
from external_eval import BENCH, HIDDEN, parse, solve
D = os.path.dirname(os.path.abspath(__file__)); P = json.load(open(f"{D}/PREREGISTRATION.json")); raw = open(f"{D}/EDITORS.json", "rb").read()
assert hashlib.sha256(raw).hexdigest() == P["editors_sha256"], "editors changed after the freeze"
assert hashlib.sha256(open(f"{D}/external_eval.py", "rb").read()).hexdigest() == P["evaluator_sha256"], "evaluator changed after the freeze"


def beacon():
    f = f"{D}/BEACON.json"
    if os.path.exists(f): return json.load(open(f))
    with urllib.request.urlopen(f"https://api.drand.sh/{P['drand_chain']}/public/{P['drand_round']}", timeout=60) as r: b = json.load(r)
    assert b["round"] == P["drand_round"] and hashlib.sha256(bytes.fromhex(b["signature"])).hexdigest() == b["randomness"]
    return b


def one(a):
    u, arm, text, mult, rnd = a; e = parse(text.split()); out = []
    for t in BENCH + HIDDEN:
        s = int.from_bytes(hashlib.sha256(f"{rnd}|{u}|{t}".encode()).digest()[:8], "big"); v, ok = solve(e, t, P["budget"] * mult, s, rnd); out.append([round(v, 6), int(ok)])
    return [u, arm, out]


if __name__ == "__main__":
    i, n = map(int, sys.argv[1:3]); b = beacon(); jobs = [(u["unit"], arm, *x, b["randomness"]) for u in json.loads(raw)["units"] for arm, x in u["arms"].items()]
    with ProcessPoolExecutor() as px: rows = list(px.map(one, jobs[i::n]))
    json.dump(dict(beacon=b, shard=i, shards=n, tasks=BENCH + HIDDEN, runner=os.environ.get("RUNNER_NAME"), run_id=os.environ.get("GITHUB_RUN_ID"), rows=rows), open(f"shard{i}.json", "w")); print(len(rows), "rows")
