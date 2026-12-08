"""drills in a scratch directory: duplicate slot, missed slot, crash recovery, overlap, stop file, tampered history"""
import fcntl, json, os, subprocess, sys, tempfile
from pathlib import Path
C = str(Path(__file__).with_name("cycle.py")); d = Path(tempfile.mkdtemp()); run = lambda s, *a: subprocess.run([sys.executable, C, *a], env={**os.environ, "KSR117_HOME": str(d), "KSR117_SLOT": str(s)}, capture_output=True, text=True)
R = lambda: [json.loads(x) for x in (d / "records.jsonl").read_text().splitlines()]; out = {}
a = run(1000); out["completes"] = R()[-1]["status"] == "COMPLETED" or a.stdout + a.stderr; run(1000); out["duplicate_slot_ignored"] = len(R()) == 1
run(1003); out["missed_slots_recorded"] = [r["status"] for r in R()] == ["COMPLETED", "MISSED", "MISSED", "COMPLETED"]
(d / "started").write_text("1004"); run(1005); out["crash_recorded_as_failed"] = [r["status"] for r in R()][-2:] == ["FAILED", "COMPLETED"]
with open(d / "lock", "w") as f: fcntl.flock(f, fcntl.LOCK_EX); run(1006); out["overlap_refused"] = len(R()) == 6
(d / "STOP").write_text(""); run(1007); out["stop_file_blocks"] = R()[-1]["status"] == "BLOCKED"; (d / "STOP").unlink(); out["chain_verifies"] = run(0, "--verify").returncode == 0
t = (d / "records.jsonl").read_text(); (d / "records.jsonl").write_text(t.replace('"MISSED"', '"COMPLETED"', 1)); out["tampered_history_refused"] = run(1008).returncode != 0 and len(R()) == len(t.splitlines()); print(json.dumps(out, indent=1)); sys.exit(not all(v is True for v in out.values()))
