"""Each edit below must make verify.py fail, even after the manifest hash is updated to match the edit.   python3 -I tamper.py"""
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path
D = Path(__file__).resolve().parent


def case(f, edit, rehash=True):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t) / "x"; shutil.copytree(D, t, ignore=shutil.ignore_patterns(".git")); p = t / f
        if edit is None: p.unlink()
        else: o = json.loads(p.read_text()); edit(o); p.write_text(json.dumps(o))
        if rehash and p.exists(): m = json.loads((t / "MANIFEST.json").read_text()); m["files"][f] = hashlib.sha256(p.read_bytes()).hexdigest(); (t / "MANIFEST.json").write_text(json.dumps(m))
        return subprocess.run([sys.executable, "-I", str(t / "verify.py"), str(t)], capture_output=True).returncode != 0


def s(*path):
    def e(o):
        for k in path[:-2]: o = o[k]
        o[path[-2]] = path[-1]
    return e


C = {"113 decision": ("ksr113/RESULTS.json", s("runs", 0, "tests", "M7_compounding_slope_vs_reset3x", "decision", "CONFIRMED")), "113 world row": ("ksr113/RESULTS.json", s("runs", 0, "s1", "acc", "U_PING", "D_HEDGE", 0, 2.)), "113 salt": ("ksr113/RESULTS.json", s("salts", 0, "x")),
     "114 decision": ("ksr114/RESULTS.json", s("runs", 0, "tests", "R1_E_G6_editor_vs_predecessor_editor", "decision", "CONFIRMED")), "114 lineage row": ("ksr114/RESULTS.json", s("runs", 1, "lineages", 3, "E", "SELF_G6", [.99, .99])), "114 effect": ("ksr114/RESULTS.json", s("runs", 1, "tests", "U2_self_vs_fixed_editor_same_compute", "mean", .2)),
     "114 prereg code": ("ksr114/PREREGISTRATION.json", s("code", "engine.c", "0")), "missing file": ("ksr116/RESULTS.json", None), "unlisted edit": ("ksr113/PREREGISTRATION.json", s("sesoi", .01), False)}
if (D / "ksr115/RESULTS.json").exists():
    C |= {"115 decision": ("ksr115/RESULTS.json", s("tests", "X1_G6_vs_fixed_editor_same_compute", "decision", "CONFIRMED")), "115 shard row": ("ksr115/shard0.json", s("rows", 0, 2, 0, [1., 1])), "115 beacon": ("ksr115/shard0.json", s("beacon", "randomness", "00")), "115 editors": ("ksr115/EDITORS.json", s("units", 0, "arms", "SELF_G6", ["PUT P U R", 1]))}
C |= {"116 decision": ("ksr116/RESULTS.json", s("runs", 0, "tests", "116_D2_SIMPLE_vs_no_memory_equal_total_compute", "decision", "CONFIRMED")), "116 hit": ("ksr116/RESULTS.json", s("runs", 0, "discovery", 0, "hits", "SIMPLE", 0, ["a"] * 24)), "116P decision": ("ksr116p/RESULTS.json", s("tests", "E1_G6_editor_vs_original_editor", "decision", "CONFIRMED")), "116P row": ("ksr116p/paired0.json", s("rows", 0, "paired", "SELF_G6", "point", [.99, .99])), "116K decision": ("ksr116k/RESULTS.json", s("runs", 1, "tests", "K14_G5_vs_informed_bayes", "decision", "CONFIRMED")), "116K row": ("ksr116k/RESULTS.json", s("runs", 1, "lineages", 0, "arms", "G5", 0, [1.5, 0, 0, 0]))}
r = {k: case(*v) for k, v in C.items()}; print(sum(r.values()), "of", len(r), "edits rejected", [k for k in r if not r[k]]); sys.exit(not all(r.values()))
