"""writes GATES.md, REGISTRY.json and MANIFEST.json"""
import hashlib, json, sys
from pathlib import Path
D = Path(__file__).resolve().parent; W = {"P": "PASS", "R": "PARTIAL", "F": "FAIL", "B": "BLOCKED"}
M = {"114": "PPPRFFPPPPRPPPP", "115": "PPPPRPPRPRPPPRPPPP", "116": "PRPPPFPFFPPRPPRPPP", "117": "PPPPPRPFRRRRPPPPRPBPRP", "118": "PPPFFFRPPPFPPPRPPPPPR", "119": "PRRPRPPPPPRPPPPRPPPP", "120": "PRPFPRPPPPPPRPRRRPPPP", "121": "RRRPRPPPPPPRPRPPRPPPPPPPP", "122": "PPFPFRPFPRPPPPPFPPPRRPPPP", "123": "PPPPPPRRFRFPPRPBBFPBPP", "124": "PRRPRRPPPPPPPPPPPRRPPP", "125": "RRPRPPPRPRPRPPPPPPRRPPPPP", "126": "PFFFRFRPPFFFFFFRFRRPRPPPP"}
if len(sys.argv) > 1:
    G = json.load(open(sys.argv[1])); o = ["# Acceptance gates, by owner brief", "", "Self-graded by the AI coding session that ran the work. PASS on a \"measured\" or \"tested\" gate means the test ran, not that CAIN won it. FAIL includes work not done.", "Briefs 118 to 126 were answered by KSR-113 to KSR-116K; those numbers belong to another session's campaigns.", ""]
    for k, m in M.items():
        g = {int(a): b for a, b in G[k].items() if int(a) > 0}; assert len(g) == len(m), (k, len(g), len(m)); o += [f"## Brief {k}: " + ", ".join(f"{m.count(c)} {W[c]}" for c in "PRFB"), "", "| Gate | Requirement | Status |", "|---|---|---|"] + [f"| G{i} | {g[i]} | {W[m[i-1]]} |" for i in sorted(g)] + [""]
    (D / "GATES.md").write_text("\n".join(o))
T = {}
for k, f, pr in (("KSR-113", "ksr113", 0), ("KSR-114", "ksr114", 0), ("KSR-115", "ksr115", 1), ("KSR-116", "ksr116", 0), ("KSR-116P", "ksr116p", 1), ("KSR-116K", "ksr116k", 0)):
    r = json.loads((D / f / "RESULTS.json").read_text()); t = [r["tests"]] if pr else [x["tests"] for x in r["runs"]]
    for n in t[0]: d = [x[n]["decision"] for x in t]; T[f"{k}/{n}"] = dict(effect=[round(x[n]["mean"], 4) for x in t], ci95=[[round(x[n]["lo"], 4), round(x[n]["hi"], 4)] for x in t], decisions=d, verdict="SUPPORTED" if set(d) == {"CONFIRMED"} else "PARTIAL" if "CONFIRMED" in d else "NOT SUPPORTED", runs="one beacon, GitHub-hosted machines" if pr else "two committed salts, CAIN host", evidence=f + "/RESULTS.json", internal_execution="DONE", offline_recomputation="verify.py", independent_verification=0, independent_reproduction=0, independent_replication=0)
(D / "REGISTRY.json").write_text(json.dumps(dict(schema="cain43.registry.v1", status_line="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED", newest_experiment="KSR-116K", newest_validated_capability="KSR-113 H1/H3/H4: regime learner beats its predecessor and a textbook change detector on unseen schedules (constructed tasks)", external_participants=0, claims=T), indent=1, ensure_ascii=False))
F = sorted(str(p.relative_to(D)) for p in D.rglob("*") if p.is_file() and ".git" not in p.relative_to(D).parts and "__pycache__" not in p.parts and p.suffix not in (".so", ".pyc") and p.name != "MANIFEST.json"); (D / "MANIFEST.json").write_text(json.dumps(dict(files={f: hashlib.sha256((D / f).read_bytes()).hexdigest() for f in F}), indent=1)); print(len(F), "files", len(T), "claims", sum(x["verdict"] == "SUPPORTED" for x in T.values()), "supported")
