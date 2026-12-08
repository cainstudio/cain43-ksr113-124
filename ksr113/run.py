"""KSR-113 studies S0-S4.   python3 run.py pilot | python3 run.py sealed   (sealed needs SALTS.json + PREREGISTRATION.json)"""
import hashlib, importlib.util, json, math, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy import stats as st
from core import *
H = Path(__file__).resolve().parent
DEV = ["C2", "C3", "C4", "SW24", "GROW", "L2", "L5"]
HELD = ["LONG", "VAR", "DRIFT", "NOISY", "RETURN", "ADV", "MARKOV"]
UNSEEN = ["U_INTER", "U_PING", "U_SLIP", "U_SHRINK", "U_MUTATE", "U_NEST"]
STAGES = [f"L{i}" for i in range(1, 9)]
SESOI = .05
WEAK = dict(w=.02, a=.1, L=1, b=.5, al=.9, s0=.1, c=.5, h=.3, e=.4, q=.5, k=0.)   # S2 starts here so there is something to improve


def hedge(O, gs, gam=.9, eta=2., A_=A):
    """D: online credit over several regime learners (discounted multiplicative weights on committed hits)."""
    Ps = [learner(O, g, A_=A_)[0] if isinstance(g, dict) else g for g in gs]; W, n = O.shape
    lw = np.zeros((len(Ps), W)); out = np.zeros((W, n), int); ix = np.arange(W)
    for t in range(n):
        D = np.zeros((W, A_)); e = np.exp(lw - lw.max(0))
        for i, P in enumerate(Ps): D[ix, P[:, t]] += e[i] * (1 + 1e-6 * (len(Ps) - i))
        out[:, t] = D.argmax(1)
        for i, P in enumerate(Ps): lw[i] = gam * lw[i] + eta * (P[:, t] == O[:, t])
    return out


TRIO = [MECH["A_BOCPD"], MECH["C_PARTIAL"], SUFFIX]


def score(g, fam, salt, lo, hi):
    X, S, O = batch(fam, salt, lo, hi); return float((learner(O, g)[0] == X).mean())


def paired(d, side=2):
    d = np.asarray(d, float); n = len(d); m = d.mean(); sd = d.std(ddof=1)
    if sd < 1e-12: return dict(n=n, mean=float(m), lo=float(m), hi=float(m), p=1. if abs(m) < 1e-12 else 0., mde80=0.)
    se = sd / math.sqrt(n); q = st.t.ppf(.975, n - 1)
    return dict(n=n, mean=float(m), lo=float(m - q * se), hi=float(m + q * se), p=float(2 * st.t.sf(abs(m / se), n - 1)),
                mde80=float((q + st.t.ppf(.8, n - 1)) * se))


def holm(R):
    ks = sorted(R, key=lambda k: R[k]["p"]); prev = 0
    for i, k in enumerate(ks): prev = max(prev, min(1, (len(ks) - i) * R[k]["p"])); R[k]["p_holm"] = prev
    for r in R.values():
        s = r["p_holm"] < .05
        r["decision"] = ("CONFIRMED" if s and r["mean"] >= SESOI else "SIGNIFICANT_BELOW_SESOI" if s and r["mean"] > 0 else
                         "NEGATIVE" if s and r["mean"] < 0 else "INFORMATIVE_NULL" if r["mde80"] <= SESOI else "UNDERPOWERED")
    return R


# ---------------------------------------------------------------- improver (used by dev tuning, S2 and S3)
MASK = {"FULL": np.ones(11, bool), "BAYES": np.array([n in "heqk" for n in NAMES]),
        "LAG": np.array([n in ("b", "al", "s0", "c") for n in NAMES]), "SUF": np.array([n in ("a", "L", "c") for n in NAMES])}
START = {"FULL": DEF, "BAYES": MECH["A_BOCPD"], "LAG": MECH["C_PARTIAL"], "SUF": dict(SUFFIX, a=2., L=4)}


def meta0(): return dict(cr=np.ones(11), sig=.2, lam={.25: 1., .5: 1., 1.: 1.})


def improve(v, meta, f, budget, r, adapt=False, lam=1., mask=MASK["FULL"], sig=None):
    """(1+1) search over the learner's own parameters. adapt=True lets it change HOW it searches. Every call of f costs 1."""
    cur = f(v); used = 1
    while used < budget:
        p = (meta["cr"] if adapt else np.ones(11)) * mask; p = p / p.sum(); j = r.choice(11, min(2, int(mask.sum())), False, p)
        s = meta["sig"] if adapt else (sig or .2); c = v.copy(); c[j] += r.normal(size=len(j)) * s * (HI - LO)[j]; c = np.clip(c, LO, HI)
        x = f(c); used += 1
        if x <= cur:
            if adapt: meta["sig"] = max(.02, meta["sig"] * .95)
            continue
        l = lam
        if adapt:
            ks = list(meta["lam"]); w = np.array([meta["lam"][k] for k in ks]); l = ks[r.choice(3, p=w / w.sum())]
        if l < 1 and used < budget:
            c2 = np.clip(v + l * (c - v), LO, HI); x2 = f(c2); used += 1
            if adapt: meta["lam"][l] = max(.2, meta["lam"][l] + (1 if x2 >= x else -.3))
            if x2 >= x: c, x = c2, x2
        if adapt:
            meta["cr"] = .97 * meta["cr"]; meta["cr"][j] += 1 + 20 * (x - cur); meta["cr"] = np.maximum(meta["cr"], .3); meta["sig"] = min(.5, meta["sig"] * 1.2)
        v, cur = c, x
    return v, cur


def tune_dev(salt):
    """dev-only tuning of the full genome; never sees a held-out family"""
    B = [batch(f, salt + "-dev", 0, 24) for f in DEV]
    f = lambda v: float(np.mean([(learner(O, dic(v))[0] == X).mean() for X, S, O in B]))
    v, s = improve(vec(DEF), meta0(), f, 150, rng("tune", salt)); return dic(v), s


def policies(ev):
    L = lambda g: (lambda O: learner(O, g)[0])
    return {"A_BOCPD": L(MECH["A_BOCPD"]), "B_HIER": L(MECH["B_HIER"]), "C_PARTIAL": L(MECH["C_PARTIAL"]), "D_HEDGE": lambda O: hedge(O, TRIO),
            "E_EVOLVED": L(ev), "MIX_DEFAULT": L(DEF), "SUFFIX_HUMAN": L(SUFFIX), "BAYES_HUMAN": L(HBAYES), "G5_KSR112": g5, "G5_LAG12": lambda O: g5(O, 12),
            "FIXED4": lambda O: simple(O, "FIXED4"), "MARKOV1": lambda O: simple(O, "MARKOV1"), "LAST": lambda O: simple(O, "LAST"),
            "FROZEN": lambda O: simple(O, "FROZEN"), "RANDOM": lambda O: simple(O, "RANDOM")}


CAND = ["A_BOCPD", "B_HIER", "C_PARTIAL", "D_HEDGE", "E_EVOLVED"]
BASEL = ["SUFFIX_HUMAN", "BAYES_HUMAN", "G5_LAG12", "FIXED4", "MARKOV1", "LAST", "FROZEN", "RANDOM"]


# ---------------------------------------------------------------- S0: audit of the KSR-112 substrate with its own code
def s0(salt, n):
    sp = importlib.util.spec_from_file_location("k112", H.parent / "ksr112/ksr112.py"); k = importlib.util.module_from_spec(sp); sp.loader.exec_module(k)
    base = int.from_bytes(hashlib.sha256(("s0" + salt).encode()).digest()[:4], "big"); out = []
    for i in range(n):
        for c in ("cycle4", "switch", "growing", "random"):
            S, b = k.build_stream(base + i, c); out.append(dict(seed=base + i, cond=c, **{a: k.run_arm(a, S, b)["overall"] for a in ("G2_FULL", "G4_KALMAN", "G5_PERIOD", "BASE_ORACLE")}))
    return out


# ---------------------------------------------------------------- S1
def s1(salt, n, ev):
    pol = policies(ev); acc, lat, rec, fc = {}, {}, {}, {}
    for f in DEV + HELD + ([] if salt.startswith("pilot") else UNSEEN) + ["IID"]:
        X, S, O = batch(f, salt, 0, n); acc[f] = {k: [round(float(v), 6) for v in (p(O) == X).mean(1)] for k, p in pol.items()}
        acc[f]["STRUCT_ORACLE"] = [round(float(v), 6) for v in (oracle(X, S) == X).mean(1)]
        if f in ("C2", "C3", "C4"): lat[f] = {k: [int(latency(h)) for h in (p(O) == X)] for k, p in pol.items()}
        if f == "SW24":
            cp = [int(np.where(s == -1)[0][2]) for s in S]; rec = {k: [int(latency(h, c)) for h, c in zip(p(O) == X, cp)] for k, p in pol.items()}
        if f == "IID":
            for k, g in (("A_BOCPD", MECH["A_BOCPD"]), ("C_PARTIAL", MECH["C_PARTIAL"]), ("E_EVOLVED", ev), ("SUFFIX_HUMAN", SUFFIX)):
                P, C = learner(O, g); fc[k] = float(((C > .5) & (P != X))[:, 8:].mean())
    return dict(acc=acc, latency=lat, recovery=rec, false_confidence_iid=fc)


# ---------------------------------------------------------------- S2: is the improver improved, and does it compound?
N2 = 24
ARMS2 = ["G0_FROZEN", "G1_STAGE1_FROZEN", "RESET", "RESET_META", "META_ONLY", "INH_FULL", "INH_PARTIAL", "INH_META", "HUMAN_META", "RANDOM_N", "RESET_2N", "RESET_3N"]


def s2_one(a):
    salt, i, stages = a; row = {k: [] for k in ARMS2}; V = {k: vec(WEAK) for k in ARMS2}; M = {k: meta0() for k in ARMS2}
    for s, fam in enumerate(stages):
        X, S, O = batch(fam, f"{salt}-tr{i}", 0, 32); Xt, St, Ot = batch(fam, f"{salt}-te{i}", 0, 96)
        f = lambda v: float((learner(O, dic(v))[0] == X).mean())
        for k in ARMS2:
            r = rng("s2", salt, i, s, "x"); v0 = vec(WEAK)
            if k == "G0_FROZEN": v = v0
            elif k == "G1_STAGE1_FROZEN": v = improve(v0, None, f, N2, r)[0] if s == 0 else V[k]
            elif k in ("RESET", "RESET_2N", "RESET_3N"): v = improve(v0, None, f, N2 * (2 if "2N" in k else 3 if "3N" in k else 1), r)[0]
            elif k == "RESET_META": v = improve(v0, meta0(), f, N2, r, True)[0]
            elif k == "META_ONLY": v = improve(v0, M[k], f, N2, r, True)[0]
            elif k == "INH_FULL": v = improve(V[k], None, f, N2, r)[0]
            elif k == "INH_PARTIAL": v = improve(V[k], None, f, N2, r, lam=.5)[0]
            elif k == "INH_META": v = improve(V[k], M[k], f, N2, r, True)[0]
            elif k == "HUMAN_META": v = improve(V[k], None, f, N2, r, sig=.2 * .8 ** s)[0]
            else:
                c = [LO + r.random(11) * (HI - LO) for _ in range(N2)]; v = c[int(np.argmax([f(x) for x in c]))]
            V[k] = v; row[k].append(round(float((learner(Ot, dic(v))[0] == Xt).mean()), 6))
        row.setdefault("ORACLE", []).append(round(float((oracle(Xt, St) == Xt).mean()), 6))
    return row


# ---------------------------------------------------------------- S3: collective
def s3_one(a):
    salt, i = a; N = 16; fams = ["L3", "L6", "GROW", "SW24"]
    B = [batch(f, f"{salt}-c{i}", 0, 10) for f in fams]; R = [batch(f, f"{salt}-cr{i}", 0, 10) for f in fams]
    ev = lambda BB: (lambda v: float(np.mean([(learner(O, dic(v))[0] == X).mean() for X, S, O in BB])))
    f = ev(B); rv = ev(R); L = {}
    for k in ("BAYES", "LAG", "SUF"):
        L[k] = improve(vec(START[k]), None, f, N, rng("s3", salt, i, k), mask=MASK[k]); L[k + "_M"] = improve(vec(START[k]), meta0(), f, N, rng("s3", salt, i, k), True, mask=MASK[k])
    byz = (vec(dict(DEF, w=0., a=0., b=0., c=.5)), .99)                          # false claim: copies the last symbol, signs 0.99
    best = max(("BAYES", "LAG", "SUF"), key=lambda k: L[k][1])
    big = improve(vec(START[best]), None, f, 3 * N, rng("s3b", salt, i), mask=MASK[best])[0]
    allc = improve(vec(DEF), None, f, 3 * N, rng("s3a", salt, i))[0]
    pool = [L["BAYES"], L["LAG"], L["SUF"], byz]; ok = [m for m in pool if rv(m[0]) >= m[1] - .1]
    rnd = pool[int(rng("s3r", salt, i).integers(4))]; bad = max(pool, key=lambda m: m[1])
    out = {k: [] for k in ("MEAN_INDIVIDUAL", "BEST_OF_3_NO_SHARING", "STRONGEST_SINGLE_3N", "ALL_CONTENT_3N", "RANDOM_EXCHANGE", "TRUST_CLAIMS", "VALIDATED_COLLECTIVE", "COLLECTIVE_META", "HAND_BUILT_HEDGE")}
    for fam in HELD:
        X, S, O = batch(fam, f"{salt}-ct{i}", 0, 24); q = lambda P: float((P == X).mean()); l = lambda v: q(learner(O, dic(v))[0])
        ind = [l(L[k][0]) for k in ("BAYES", "LAG", "SUF")]
        for k, v in dict(MEAN_INDIVIDUAL=np.mean(ind), BEST_OF_3_NO_SHARING=ind[("BAYES", "LAG", "SUF").index(best)], STRONGEST_SINGLE_3N=l(big), ALL_CONTENT_3N=l(allc), RANDOM_EXCHANGE=l(rnd[0]),
                         TRUST_CLAIMS=l(bad[0]), VALIDATED_COLLECTIVE=q(hedge(O, [dic(m[0]) for m in ok])), COLLECTIVE_META=q(hedge(O, [dic(L[k + "_M"][0]) for k in ("BAYES", "LAG", "SUF")])),
                         HAND_BUILT_HEDGE=q(hedge(O, TRIO))).items(): out[k].append(float(v))
    return dict({k: round(float(np.mean(v)), 6) for k, v in out.items()}, admitted=len(ok), byzantine_admitted=any(m is byz for m in ok))


# ---------------------------------------------------------------- S4: real execution traces of CPython standard-library programs
def programs():
    import ast, base64, bisect, calendar, colorsys, csv, difflib, fnmatch, fractions, graphlib, heapq, html.parser, io, ipaddress, json as js, pprint, random as rd, shlex, statistics, string, textwrap, tokenize, urllib.parse, configparser, decimal, gettext, quopri, plistlib
    R = rd.Random(7); txt = (string.__doc__ + textwrap.__doc__ + difflib.__doc__ + heapq.__doc__ + js.__doc__) * 2; w = txt.split(); xs = [R.random() for _ in range(400)]
    src = Path(textwrap.__file__).read_text()
    def hp():
        p = html.parser.HTMLParser(); p.feed("".join(f"<p class='a{i}'>{x}</p>" for i, x in enumerate(w[:250])))
    def topo():
        g = graphlib.TopologicalSorter({i: {R.randrange(i) for _ in range(3)} for i in range(1, 300)}); list(g.static_order())
    return {"difflib": lambda: list(difflib.ndiff(w[:120], w[40:170])), "textwrap": lambda: [textwrap.fill(txt, k) for k in range(30, 70, 4)], "json_enc": lambda: "".join(js.JSONEncoder(indent=1).iterencode({x: [i, x] for i, x in enumerate(w)})),
            "shlex": lambda: shlex.split(" ".join(x.replace("'", "").replace('"', "").replace("\\", "") for x in w)), "html": hp, "topo": topo, "statistics": lambda: (statistics.median(xs), statistics.stdev(xs), statistics.quantiles(xs)),
            "fractions": lambda: sum(fractions.Fraction(i, i + 3) for i in range(1, 60)), "calendar": lambda: calendar.TextCalendar().formatyear(2026), "pprint": lambda: pprint.pformat({x: [len(x), {i: x}] for i, x in enumerate(w[:200])}),
            "tokenize": lambda: list(tokenize.generate_tokens(io.StringIO(src).readline)), "ast_dump": lambda: ast.dump(ast.parse(src), indent=1), "ast_unparse": lambda: ast.unparse(ast.parse(src)), "ipaddress": lambda: list(ipaddress.collapse_addresses(ipaddress.ip_network(f"10.{i}.{j}.0/24") for i in range(4) for j in range(40))),
            "heapq_merge": lambda: list(heapq.merge(sorted(xs[:150]), sorted(xs[150:260]), sorted(xs[260:]))), "nsmallest": lambda: heapq.nsmallest(40, w, key=len), "urllib": lambda: [urllib.parse.urlsplit("http://h/" + urllib.parse.quote(x) + "?" + urllib.parse.urlencode({"a": x})) for x in w[:150]],
            "configparser": lambda: configparser.ConfigParser(interpolation=None).read_string("".join(f"[s{i}]\nk{i} = v\nz: {i}\n" for i in range(200))), "quopri": lambda: __import__("email.quoprimime", fromlist=["x"]).body_encode(txt), "plist": lambda: plistlib.dumps({f"k{i}": [i, x] for i, x in enumerate(w[:200])}),
            "colorsys": lambda: [colorsys.rgb_to_hsv(*colorsys.hls_to_rgb(a, b, a)) for a, b in zip(xs, xs[1:])], "shuffle": lambda: R.shuffle(list(range(1500))), "sample": lambda: [R.sample(range(500), 20) for _ in range(60)], "unified": lambda: list(difflib.unified_diff(w, w[::2]))}


def trace(fn, cap=20000):
    ev, ids = [], {}
    class Stop(Exception): pass
    def t(fr, e, a):
        if e == "line":
            ev.append(ids.setdefault((fr.f_code.co_filename, fr.f_lineno), len(ids)))
            if len(ev) >= cap: raise Stop
        return t
    old = sys.gettrace(); sys.settrace(t)
    try: fn()
    except Stop: pass
    finally: sys.settrace(old)
    return ev


def s4(ev, nw=12, n=256):
    out = {}
    for name, fn in programs().items():
        e = trace(fn)
        if len(e) < 2 * n: out[name] = dict(skipped=len(e)); continue
        O = []
        for s in np.linspace(0, len(e) - n, nw).astype(int):
            d = {}; O.append([d.setdefault(x, len(d)) for x in e[s:s + n]])
        O = np.array(O); L = lambda g: learner(O, g, A_=n)[0]
        P = {"A_BOCPD": L(MECH["A_BOCPD"]), "B_HIER": L(MECH["B_HIER"]), "C_PARTIAL": L(MECH["C_PARTIAL"]), "D_HEDGE": hedge(O, TRIO, A_=n), "E_EVOLVED": L(ev), "SUFFIX_HUMAN": L(SUFFIX), "G5_KSR112": g5(O), "G5_LAG12": g5(O, 12), "MARKOV1": simple(O, "MARKOV1"), "LAST": simple(O, "LAST")}
        out[name] = dict(events=len(e), windows=O.tolist(), acc={k: round(float((p == O)[:, 1:].mean()), 6) for k, p in P.items()})
    return out


def analyse(R):
    """all gated hypotheses for one salt"""
    a = R["s1"]["acc"]; H_ = {}; dev = {k: float(np.mean([np.mean(a[f][k]) for f in DEV])) for k in CAND}; ch = R["champion"]
    FM = UNSEEN if UNSEEN[0] in a else HELD; hm = lambda k, F=FM: np.mean([a[f][k] for f in F], 0); hum = R["best_human"]; g = lambda x, y: paired(hm(x) - hm(y))
    H_["H6_champion_vs_best_human_known_heldout"] = paired(hm(ch, HELD) - hm(R["best_human_known"], HELD)); H_["H7_evolved_vs_untuned_default"] = g("E_EVOLVED", "MIX_DEFAULT")
    H_["H1_champion_vs_G5_heldout"] = g(ch, "G5_KSR112"); H_["H2_champion_vs_best_human_heldout"] = g(ch, hum); H_["H3_champion_vs_textbook_BOCPD_heldout"] = g(ch, "A_BOCPD") if ch != "A_BOCPD" else paired([0., 0.])
    l = R["s1"]["latency"]["C4"]; r = R["s1"]["recovery"]
    H_["H4_coldstart_C4_fraction_of_horizon_saved_vs_G5"] = paired((np.array(l["G5_KSR112"]) - l[ch]) / T); H_["H5_switch_recovery_fraction_saved_vs_G5"] = paired((np.array(r["G5_KSR112"]) - r[ch]) / T)
    s = {k: np.array([q[k] for q in R["s2"]]) for k in ARMS2}; lt = lambda x, y: paired((s[x] - s[y])[:, 2:].mean(1))
    H_["M1_meta_vs_plain_inheritance"] = lt("INH_META", "INH_FULL"); H_["M2_carried_meta_only_vs_reset_meta"] = lt("META_ONLY", "RESET_META"); H_["M3_recursive_vs_reset_same_compute"] = lt("INH_META", "RESET")
    H_["M4_recursive_vs_reset_3x_compute"] = lt("INH_META", "RESET_3N"); H_["M5_partial_vs_full_update"] = lt("INH_PARTIAL", "INH_FULL"); H_["M6_recursive_vs_frozen_stage1"] = lt("INH_META", "G1_STAGE1_FROZEN")
    x = np.arange(8) - 3.5; sl = lambda d: paired(7 * (d * x).sum(1) / (x * x).sum())
    H_["M7_compounding_slope_vs_reset3x"] = sl(s["INH_META"] - s["RESET_3N"]); H_["M8_compounding_slope_vs_frozen_stage1"] = sl(s["INH_META"] - s["G1_STAGE1_FROZEN"])
    c = {k: np.array([q[k] for q in R["s3"]], float) for k in R["s3"][0] if k not in ("admitted", "byzantine_admitted")}
    for n_, (u, v) in dict(C1_collective_vs_strongest_single_3N=("VALIDATED_COLLECTIVE", "STRONGEST_SINGLE_3N"), C2_collective_vs_all_content_agent_3N=("VALIDATED_COLLECTIVE", "ALL_CONTENT_3N"), C3_validated_vs_trusting_claims=("VALIDATED_COLLECTIVE", "TRUST_CLAIMS"), C4_meta_collective_vs_collective=("COLLECTIVE_META", "VALIDATED_COLLECTIVE")).items(): H_[n_] = paired(c[u] - c[v])
    z = {}
    for q in R["s0"]: z.setdefault(q["cond"], []).append(q["G2_FULL"] - q["G5_PERIOD"])
    H_["Z1_KSR112_audit_copy_last_minus_G5_cycle4"] = paired(z["cycle4"])
    return dev, holm(H_)


def main(mode):
    t0 = time.time(); pil = mode == "pilot"; salts = ["pilotA"] if pil else json.loads((H / "SALTS.json").read_text())["salts"]
    n1, n2, n3, n0 = (60, 12, 6, 8) if pil else (240, 48, 48, 48); tune = "pilotA" if pil else "dev-fixed"
    ev, ds = tune_dev(tune) if pil or not (H / "EVOLVED.json").exists() else json.loads((H / "EVOLVED.json").read_text()).values()
    out = dict(schema="cain43.ksr113.results.v1", mode=mode, evolved=ev, evolved_dev_score=ds, salts=salts, model_calls=0, runs=[])
    pre = None if pil else json.loads((H / "PREREGISTRATION.json").read_text())
    with ProcessPoolExecutor(6) as px:
        for s in salts:
            R = dict(salt=s); R["s0"] = s0(s, n0); R["s1"] = s1(s, n1, ev); a = R["s1"]["acc"]
            dm = lambda k: np.mean([np.mean(a[f][k]) for f in DEV]); FM = HELD if pil else UNSEEN; hm = lambda k, F: np.mean([np.mean(a[f][k]) for f in F])
            R["champion"] = "D_HEDGE" if pil else pre["champion"]; R["best_human"] = max(BASEL, key=lambda k: hm(k, FM)); R["best_human_known"] = max(BASEL, key=lambda k: hm(k, HELD))   # strongest baseline chosen on held-out data: favours the baseline
            R["s2"] = list(px.map(s2_one, [(s, i, STAGES) for i in range(n2)])); R["s3"] = list(px.map(s3_one, [(s, i) for i in range(n3)]))
            R["dev_means"], R["tests"] = analyse(R); out["runs"].append(R); print(s[:8], round(time.time() - t0), "s", flush=True)
    out["s4"] = s4(ev); out["seconds"] = round(time.time() - t0, 1)
    ok = [v["acc"] for v in out["s4"].values() if "acc" in v]; ch = out["runs"][0]["champion"]
    out["s4_tests"] = holm({f"T_{ch}_vs_{b}": paired([q[ch] - q[b] for q in ok]) for b in ("SUFFIX_HUMAN", "MARKOV1", "G5_LAG12", "A_BOCPD") if b != ch})
    (H / ("PILOT.json" if pil else "RESULTS.json")).write_text(json.dumps(out, separators=(",", ":"))); show(out)


def show(out):
    for R in out["runs"]:
        a = R["s1"]["acc"]; print("champion", R["champion"], "human", R["best_human"], {k: round(v, 3) for k, v in R["dev_means"].items()}, R["s1"]["false_confidence_iid"])
        for k in a["C2"]: print("%-14s" % k, *["%6.3f" % np.mean(a[f][k]) for f in DEV + HELD + [u for u in UNSEEN if u in a] + ["IID"]], "| held %.3f" % np.mean([np.mean(a[f][k]) for f in HELD]), "| lat", *[("%.1f" % np.mean(R["s1"]["latency"][c][k]) if k in R["s1"]["latency"][c] else "") for c in ("C2", "C3", "C4")], "rec", "%.1f" % np.mean(R["s1"]["recovery"].get(k, [0])))
        for k in ARMS2 + ["ORACLE"]: print("%-17s" % k, *["%6.3f" % v for v in np.mean([q[k] for q in R["s2"]], 0)])
        print({k: round(float(np.mean([q[k] for q in R["s3"]])), 3) for k in R["s3"][0]})
        for k, v in R["tests"].items(): print("%-52s %+.4f [%+.4f,%+.4f] holm %.2g mde %.3f %s" % (k, v["mean"], v["lo"], v["hi"], v["p_holm"], v["mde80"], v["decision"]))
    for k, v in out["s4_tests"].items(): print("%-40s %+.4f [%+.4f,%+.4f] n=%d %s" % (k, v["mean"], v["lo"], v["hi"], v["n"], v["decision"]))
    ok = [v["acc"] for v in out["s4"].values() if "acc" in v]; print({k: round(float(np.mean([q[k] for q in ok])), 3) for k in ok[0]}, len(ok), [k for k, v in out["s4"].items() if "skipped" in v]); print(out["evolved"], out["seconds"])


if __name__ == "__main__": main(sys.argv[1])
