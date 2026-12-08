"""statistics for KSR-115 from shard files; standard library only.  python3 analyse.py shard*.json > RESULTS.json"""
import json, math, sys
PAIRS = {"X1_G6_vs_fixed_editor_same_compute": ("SELF_G6", "FIXED_G6"), "X2_G6_vs_best_simple_operator": ("SELF_G6", "BASE"), "X3_G6_vs_human_operator": ("SELF_G6", "HUMAN"), "X4_G6_vs_weak_start": ("SELF_G6", "WEAK"), "X5_G6_vs_G1": ("SELF_G6", "SELF_G1"),
         "X6_proven_seat_vs_fixed_3x_compute": ("SELF_PROVEN_G6", "FIXED_3N_G6"), "X7_G6_vs_random_invention": ("SELF_G6", "RANDOM_G6"), "X8_transfer_aware_vs_dev_pick": ("PICK_TRANSFER", "PICK_DEV"), "X9_adversarial_vs_dev_pick": ("PICK_ADVERSARIAL", "PICK_DEV"),
         "X10_causal_pruned_vs_dev_pick": ("PICK_CAUSAL_PRUNED", "PICK_DEV"), "X11_combined_vs_best_simple_operator": ("PICK_COMBINED", "BASE"), "X12_combined_vs_base_3x_task_compute": ("PICK_COMBINED", "BASE_3X"), "X13_recursive_pool_vs_nonrecursive_pool": ("PICK_TRANSFER", "PICK_TRANSFER_NONRECURSIVE"),
         "X14_archive_vs_shuffled_memory": ("MEMORY_ARCHIVE", "MEMORY_SHUFFLED"), "X15_exchange_vs_isolated_best": ("COL_VERIFIED_EXCHANGE", "COL_ISOLATED_BEST_OF_3"), "X16_exchange_vs_pooled_3x": ("COL_VERIFIED_EXCHANGE", "COL_POOLED_SINGLE_3N")}
SESOI = .02


def betacf(a, b, x):
    c, d = 1., 1 - (a + b) * x / (a + 1); d = 1 / (d or 1e-300); h = d
    for m in range(1, 400):
        for n in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 / ((1 + n * d) or 1e-300); c = (1 + n / c) or 1e-300; h *= d * c
        if abs(d * c - 1) < 1e-14: break
    return h


def p2(t, df):
    x = df / (df + t * t)
    if x >= 1: return 1.
    a, b = df / 2, .5; f = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)) if x > 0 else 0.
    return f * betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - f * betacf(b, a, 1 - x) / b


def tq(p, df):
    lo, hi = 0., 50.
    for _ in range(90): m = (lo + hi) / 2; lo, hi = (m, hi) if p2(m, df) > p else (lo, m)
    return lo


def paired(d):
    n = len(d); m = sum(d) / n; sd = math.sqrt(sum((x - m)**2 for x in d) / (n - 1)); se = max(sd, 1e-12) / math.sqrt(n); q = tq(.05, n - 1)
    return dict(n=n, mean=m, lo=m - q * se, hi=m + q * se, p=p2(m / se, n - 1), mde80=(q + tq(.4, n - 1)) * se)


def holm(R, s=SESOI):
    prev = 0
    for i, k in enumerate(sorted(R, key=lambda k: R[k]["p"])): prev = max(prev, min(1, (len(R) - i) * R[k]["p"])); R[k]["p_holm"] = prev
    for r in R.values(): g = r["p_holm"] < .05; r["decision"] = "CONFIRMED" if g and r["mean"] >= s else "SIGNIFICANT_BELOW_SESOI" if g and r["mean"] > 0 else "NEGATIVE" if g else "INFORMATIVE_NULL" if r["mde80"] <= s else "UNDERPOWERED"
    return R


def main(files):
    S = [json.load(open(f)) for f in files]; assert len(S) == S[0]["shards"] and len({json.dumps(s["beacon"], sort_keys=True) for s in S}) == 1 and len({s["shard"] for s in S}) == len(S)
    rows = {(u, a): r for s in S for u, a, r in s["rows"]}; U = sorted({u for u, _ in rows}); A = sorted({a for _, a in rows}); assert len(rows) == len(U) * len(A); T = S[0]["tasks"]
    m = lambda u, a, w=0: sum(x[w] for x in rows[u, a]) / len(T); tests = holm({k: paired([m(u, x) - m(u, y) for u in U]) for k, (x, y) in PAIRS.items()})
    return dict(schema="cain43.ksr115.results.v1", beacon=S[0]["beacon"], github_run_id=S[0]["run_id"], units=len(U), tasks=T, arm_means={a: round(sum(m(u, a) for u in U) / len(U), 5) for a in A}, solved={a: sum(x[1] for u in U for x in rows[u, a]) for a in A}, attempts_per_arm=len(U) * len(T),
                per_task={a: [round(sum(rows[u, a][i][0] for u in U) / len(U), 4) for i in range(len(T))] for a in A}, tests=tests)


if __name__ == "__main__": json.dump(main(sys.argv[1:]), sys.stdout, indent=1)
