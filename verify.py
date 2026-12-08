"""Offline verifier for KSR-113 to KSR-116K. Python 3.10+, standard library only.   python3 -I verify.py [dir]
Checks file hashes, frozen-code and salt commitments, then recomputes every statistic and decision from the per-unit rows with its own arithmetic.
It shows the record is intact and the arithmetic follows from the rows. It does not re-run the science (see README for that) and is not independent review."""
import hashlib, importlib.util, json, math, sys
from pathlib import Path
D = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent); n = bad = 0
sp = importlib.util.spec_from_file_location("an", Path(__file__).resolve().parent / "ksr115/verify_stats.py"); an = importlib.util.module_from_spec(sp); sp.loader.exec_module(an); sys.modules["analyse"] = an
J = lambda f: json.loads((D / f).read_text()); WD = {w["path"]: w["sha256"] for w in json.loads((D / "SOURCE_WITHDRAWN.json").read_text())["files"]} if (D / "SOURCE_WITHDRAWN.json").exists() else {}
RN = {"ksr115/analyse.py": "ksr115/verify_stats.py", "ksr116p/analyse120.py": "ksr116p/verify_stats116p.py", "tamper.py": "verify_tamper.py"}
def sha(f):
    f = f if (D / f).exists() or f not in RN else RN[f]
    return hashlib.sha256((D / f).read_bytes()).hexdigest() if (D / f).exists() else WD.get(f, "withdrawn-but-unlisted")
mean = lambda x: sum(x) / len(x)


def ok(c, w):
    global n, bad
    n += 1
    if not c: bad += 1; print("FAIL", w)


def same(T, rep, s, tag):
    T = an.holm(T, s); ok(set(T) == set(rep), tag + " test set")
    for k in T:
        r = rep.get(k, {}); ok(r.get("decision") == T[k]["decision"] and all(abs(r.get(q, 9) - T[k][q]) < 1e-6 for q in ("mean", "lo", "hi", "mde80", "p_holm")), f"{tag} {k}")


def pr(d):
    m = mean(d)
    if max(d) - min(d) < 1e-12: return dict(n=len(d), mean=m, lo=m, hi=m, p=1. if abs(m) < 1e-12 else 0., mde80=0.)
    return an.paired(d)


def slope(v, x): x = [q - mean(x) for q in x]; return sum(a * b for a, b in zip(v, x)) / sum(q * q for q in x)


def k113():
    p, o = J("ksr113/PREREGISTRATION.json"), J("ksr113/RESULTS.json"); ok([hashlib.sha256(s.encode()).hexdigest() for s in o["salts"]] == p["salt_commitments"], "113 salts")
    for f in ("core.py", "run.py"): ok(sha("ksr113/" + f) == p["code"][f], "113 frozen " + f)
    KN = ["LONG", "VAR", "DRIFT", "NOISY", "RETURN", "ADV", "MARKOV"]; UN = ["U_INTER", "U_PING", "U_SLIP", "U_SHRINK", "U_MUTATE", "U_NEST"]; BL = ["SUFFIX_HUMAN", "BAYES_HUMAN", "G5_LAG12", "FIXED4", "MARKOV1", "LAST", "FROZEN", "RANDOM"]
    for R in o["runs"]:
        a = R["s1"]["acc"]; ch = p["champion"]; h = lambda k, F=UN: [mean(z) for z in zip(*[a[f][k] for f in F])]; d = lambda x, y: [u - v for u, v in zip(x, y)]; M = lambda F: max(BL, key=lambda k: mean(h(k, F)))
        hu, hk = M(UN), M(KN); ok(R["champion"] == ch and R["best_human"] == hu and R["best_human_known"] == hk, "113 baseline choice"); l, r = R["s1"]["latency"]["C4"], R["s1"]["recovery"]
        T = {"H6_champion_vs_best_human_known_heldout": d(h(ch, KN), h(hk, KN)), "H7_evolved_vs_untuned_default": d(h("E_EVOLVED"), h("MIX_DEFAULT")), "H1_champion_vs_G5_heldout": d(h(ch), h("G5_KSR112")), "H2_champion_vs_best_human_heldout": d(h(ch), h(hu)), "H3_champion_vs_textbook_BOCPD_heldout": d(h(ch), h("A_BOCPD")),
             "H4_coldstart_C4_fraction_of_horizon_saved_vs_G5": [(x - y) / 48 for x, y in zip(l["G5_KSR112"], l[ch])], "H5_switch_recovery_fraction_saved_vs_G5": [(x - y) / 48 for x, y in zip(r["G5_KSR112"], r[ch])]}
        s = R["s2"]; lt = lambda x, y: [mean(d(q[x], q[y])[2:]) for q in s]; sl = lambda y: [7 * slope(d(q["INH_META"], q[y]), list(range(8))) for q in s]; c = lambda x, y: [q[x] - q[y] for q in R["s3"]]
        T |= {"M1_meta_vs_plain_inheritance": lt("INH_META", "INH_FULL"), "M2_carried_meta_only_vs_reset_meta": lt("META_ONLY", "RESET_META"), "M3_recursive_vs_reset_same_compute": lt("INH_META", "RESET"), "M4_recursive_vs_reset_3x_compute": lt("INH_META", "RESET_3N"), "M5_partial_vs_full_update": lt("INH_PARTIAL", "INH_FULL"),
              "M6_recursive_vs_frozen_stage1": lt("INH_META", "G1_STAGE1_FROZEN"), "M7_compounding_slope_vs_reset3x": sl("RESET_3N"), "M8_compounding_slope_vs_frozen_stage1": sl("G1_STAGE1_FROZEN"), "C1_collective_vs_strongest_single_3N": c("VALIDATED_COLLECTIVE", "STRONGEST_SINGLE_3N"),
              "C2_collective_vs_all_content_agent_3N": c("VALIDATED_COLLECTIVE", "ALL_CONTENT_3N"), "C3_validated_vs_trusting_claims": c("VALIDATED_COLLECTIVE", "TRUST_CLAIMS"), "C4_meta_collective_vs_collective": c("COLLECTIVE_META", "VALIDATED_COLLECTIVE"), "Z1_KSR112_audit_copy_last_minus_G5_cycle4": [q["G2_FULL"] - q["G5_PERIOD"] for q in R["s0"] if q["cond"] == "cycle4"]}
        same({k: pr(v) for k, v in T.items()}, R["tests"], .05, "113")
    w = [v for v in o["s4"].values() if "acc" in v]                                # longest-suffix matcher and Markov-1 re-implemented here and re-run on the published traces
    for v in w:
        hit = tot = 0
        for x in v["windows"]:
            q = {}
            for t in range(1, len(x)): hit += q.get(x[t - 1], x[t - 1]) == x[t]; tot += 1; q[x[t - 1]] = x[t]
        ok(abs(hit / tot - v["acc"]["MARKOV1"]) < 1e-5, "113 trace markov")
    same({k: pr([q["acc"]["D_HEDGE"] - q["acc"][k.split("_vs_")[1]] for q in w]) for k in o["s4_tests"]}, o["s4_tests"], .05, "113 traces")


def k114():
    p, o = J("ksr114/PREREGISTRATION.json"), J("ksr114/RESULTS.json"); ok([hashlib.sha256(s.encode()).hexdigest() for s in o["salts"]] == p["salt_commitments"], "114 salts")
    for f in ("engine.c", "lib.py", "run.py"): ok(sha("ksr114/" + f) == p["code"][f], "114 frozen " + f)
    for R in o["runs"]:
        L, C = R["lineages"], R["collective"]; e = lambda x, y: [q["E"][x][0] - q["E"][y][0] for q in L]; f = lambda q, k, i=0: q["arms"][k][-1][i]; u = lambda x, y, i=0: [f(q, x, i) - f(q, y, i) for q in L]; r = lambda x, i=0: [f(q, "SELF", i) - q["ref"][x][i] for q in L]; c = lambda y: [q["VERIFIED_EXCHANGE"][-1][0] - q[y][-1][0] for q in C]
        T = {"R1_E_G6_editor_vs_predecessor_editor": e("SELF_G6", "BASE"), "R2_E_G6_editor_vs_human_editor": e("SELF_G6", "HUMAN"), "R3_E_compounding_G1_to_G6_slope": [5 * slope([q["E"][f"SELF_G{g}"][0] for g in (1, 2, 3, 4, 6)], [1, 2, 3, 4, 6]) for q in L], "R4_E_G6_self_vs_G6_made_by_fixed_editor": e("SELF_G6", "FIXED_G6"),
             "U1_self_vs_weak_start": r("WEAK"), "U2_self_vs_fixed_editor_same_compute": u("SELF", "FIXED"), "U3_self_vs_fixed_3x_compute": u("SELF", "FIXED_3N"), "U4_self_vs_human_designed_operator": r("HUMAN"), "U5_self_vs_best_simple_operator": r("BASE"), "U6_self_vs_random_invention": u("SELF", "RANDOM"),
             "P1_E_proven_seat_vs_predecessor_editor": e("PROVEN_SEAT_G6", "BASE"), "P2_proven_vs_fixed_3x_same_compute": u("SELF_PROVEN", "FIXED_3N"), "P3_proven_vs_unproven_self": u("SELF_PROVEN", "SELF"), "A1_diagnosis_contribution": u("SELF", "SELF_NO_DIAGNOSIS"), "A2_memory_contribution": u("SELF", "SELF_NO_MEMORY"), "A3_heldout_gate_contribution": u("SELF", "SELF_NO_GATE"),
             "T1_transfer_self_vs_weak": r("WEAK", 1), "T2_transfer_self_vs_fixed_editor": u("SELF", "FIXED", 1), "T3_transfer_self_vs_best_simple_operator": r("BASE", 1), "C1_exchange_vs_isolated_best_of_3": c("ISOLATED_BEST_OF_3"), "C2_exchange_vs_pooled_single_3x": c("POOLED_SINGLE_3N"), "C3_verified_vs_poisoned_trust": c("TRUST_EXCHANGE_POISONED")}
        same({k: pr(v) for k, v in T.items()}, R["tests"], .02, "114")


def k115():
    p = J("ksr115/PREREGISTRATION.json"); ok(sha("ksr115/EDITORS.json") == p["editors_sha256"], "115 editors"); ok(sha("ksr115/external_eval.py") == p["evaluator_sha256"], "115 evaluator"); ok(sha("ksr115/analyse.py") == p["analysis_sha256"], "115 analysis")
    S = sorted((D / "ksr115").glob("shard*.json")); o = an.main([str(s) for s in S]); b = o["beacon"]; ok(b["round"] == p["drand_round"] and hashlib.sha256(bytes.fromhex(b["signature"])).hexdigest() == b["randomness"], "115 beacon"); ok(json.loads(json.dumps(o)) == J("ksr115/RESULTS.json"), "115 results recomputed from shards")
    G = {u["unit"]: u for u in J("ksr115/EDITORS.json")["units"]}; R4 = J("ksr114/RESULTS.json")["runs"]
    for u, v in G.items(): s, i = map(int, u.split("-")); ok(v["arms"]["SELF_G6"][0] == R4[s]["lineages"][i]["final"]["SELF"][-1], "115 editor lineage " + u)


def k116():
    p, o = J("ksr116/PREREGISTRATION.json"), J("ksr116/RESULTS.json"); ok([hashlib.sha256(s.encode()).hexdigest() for s in o["salts"]] == p["salt_commitments"], "116 salts"); T = sum(map(len, o["names"]))
    for f in ("lab.c", "engine.py", "exam.py", "run.py"): ok(sha("ksr116/" + f) == p["code"][f], "116 frozen " + f)
    P = dict(D1_best_chooser_SIMPLE_vs_no_memory="SIMPLE NONE", D2_SIMPLE_vs_no_memory_equal_total_compute="SIMPLE NONE_EQUAL", D3_GOAL_vs_no_memory="GOAL NONE", D4_META_vs_no_memory="META NONE", D5_SIMPLE_vs_human_library="SIMPLE HUMAN", D6_human_library_vs_no_memory="HUMAN NONE", D7_SIMPLE_vs_random_concepts="SIMPLE RANDOM", D8_SIMPLE_vs_shuffled_concepts="SIMPLE SHUFFLED", D9_cumulative_vs_one_round_same_budget="SIMPLE FLAT", D10_CAUSAL_vs_RECUR="CAUSAL RECUR", D11_G4_vs_G1="SIMPLE SIMPLE_G1")
    X = dict(X1_zero_shot_series="SIMPLE NONE 1", X2_zero_shot_unitary="SIMPLE NONE 2", X3_few_shot_series_vs_zero_shot="FEWSHOT_SERIES SIMPLE 1", X4_few_shot_unitary_vs_zero_shot="FEWSHOT_UNITARY SIMPLE 2"); F = dict(F2_federation_vs_pooled_4x="POOLED_4X", F3_federation_vs_no_memory="NONE", F4_verified_vs_poisoned="FED_POISONED", F5_verified_vs_random_exchange="FED_RANDOM")
    S = dict(S1_evolved_planner_vs_frozen="PLANNER_FROZEN", S2_evolved_planner_vs_human_schedule="HUMAN", S8_evolved_planner_vs_human_focus="HUMAN_FOCUS", S9_vs_explore_then_commit="HUMAN_COMMIT", S3_vs_fixed_schedule="FIXED", S4_vs_random="RANDOM", S5_abandoning_dead_ends="PLANNER_NO_ABANDON", S6_G4_vs_G1="PLANNER_G1", S7_vs_human_2x_compute="HUMAN_2X")
    for R in o["runs"]:
        c = lambda d, k, a=None: sum(x is not None for b in (range(3) if a is None else [a]) for x in d["hits"][k][b]); D = R["discovery"]; t = {}
        for k, v in P.items(): x, y = v.split(); t["116_" + k] = [(c(d, x) - c(d, y)) / T for d in D]
        for k, v in X.items(): x, y, a = v.split(); t["119_" + k] = [(c(d, x, int(a)) - c(d, y, int(a))) / len(o["names"][int(a)]) for d in D]
        t["122_F1_federation_vs_best_isolated"] = [(c(d, "FED_VERIFIED") - max(c(d, f"ISO{m}") for m in range(4))) / T for d in D]
        for k, y in F.items(): t["122_" + k] = [(c(d, "FED_VERIFIED") - c(d, y)) / T for d in D]
        t["124_K1_composed_vs_better_half"] = [(c(d, "COMPOSED") - max(c(d, "ISO0"), c(d, "ISO1"))) / T for d in D]; t["124_K2_composed_vs_better_half_unfamiliar"] = [(c(d, "COMPOSED", 2) - max(c(d, "ISO0", 2), c(d, "ISO1", 2))) / len(o["names"][2]) for d in D]; t["124_K3_composed_vs_scrambled_half"] = [(c(d, "COMPOSED") - c(d, "COMPOSED_WITH_SCRAMBLED_HALF")) / T for d in D]
        for k, y in S.items(): t["118_" + k] = [(d["arms"]["PLANNER_G4"][0] - d["arms"][y][0]) / d["arms"]["HUMAN_3X"][0] for d in R["planning"]]
        same({k: pr(v) for k, v in t.items()}, R["tests"], .02, "116")


def k116p():
    p = J("ksr116p/PREREGISTRATION.json")
    for f, h in p["files"].items(): ok(sha("ksr116p/" + f) == h, "116P frozen " + f)
    sp = importlib.util.spec_from_file_location("a2", Path(__file__).resolve().parent / "ksr116p/verify_stats116p.py"); a = importlib.util.module_from_spec(sp); sp.loader.exec_module(a); o = a.main([str(s) for s in sorted((D / "ksr116p").glob("paired[0-9]*.json"))]); ok(json.loads(json.dumps(o)) == J("ksr116p/RESULTS.json"), "116P results recomputed from shards")
    b = o["beacon"]; ok(b["round"] == p["drand_round"] and hashlib.sha256(bytes.fromhex(b["signature"])).hexdigest() == b["randomness"], "116P beacon"); L = [x for r in J("ksr114/RESULTS.json")["runs"] for x in r["lineages"]]; ok(all(u["SELF_G6"] == x["final"]["SELF"][-1] for u, x in zip(J("ksr116p/EDITORS.json")["units"], L)) and len(L) == o["units"], "116P editors come from KSR-114")


def k116k():
    p, o = J("ksr116k/PREREGISTRATION.json"), J("ksr116k/RESULTS.json"); ok([hashlib.sha256(s.encode()).hexdigest() for s in o["salts"]] == p["salt_commitments"], "116K salts"); ok(sha("ksr116k/run.py") == p["code"]["run.py"], "116K frozen run.py")
    P = dict(K1_G5_vs_original="G0_ORIGINAL", K2_G5_vs_human_rule="HUMAN", K3_G5_vs_textbook_bayes="TEXTBOOK_BAYES", K14_G5_vs_informed_bayes="INFORMED_BAYES", K15_transfer_unitary_vs_informed_bayes="INFORMED_BAYES 2", K4_G5_vs_G1="G1", K5_self_tuned_search_vs_fixed_search="FIXED_STEP_G5", K6_G5_vs_random_drift="RANDOM_DRIFT_G5", K7_learned_read_order_contribution="G5_READ_ORDER_REMOVED", K9_transfer_series_vs_original="G0_ORIGINAL 1", K10_transfer_unitary_vs_original="G0_ORIGINAL 2", K11_transfer_series_vs_bayes="TEXTBOOK_BAYES 1", K12_transfer_unitary_vs_bayes="TEXTBOOK_BAYES 2", K13_G5_vs_3x_development="G5_3X_DEVELOPMENT")
    for R in o["runs"]:
        f = lambda x, y, a=0: pr([r["arms"][x][a][0] - r["arms"][y][a][0] for r in R["lineages"]]); t = {k: f("G5", *[int(q) if q.isdigit() else q for q in v.split()]) for k, v in P.items()}; t["K8_original_vs_trusting_everything"] = f("G0_ORIGINAL", "TRUST_ALL"); same(t, R["tests"], .02, "116K")


if __name__ == "__main__":
    M = J("MANIFEST.json")["files"]
    for f, h in M.items(): ok(sha(f) == h, "hash " + f)
    k113(); k114(); k115(); k116(); k116p(); k116k()
    print(f"{n - bad}/{n} checks passed"); sys.exit(bool(bad))
