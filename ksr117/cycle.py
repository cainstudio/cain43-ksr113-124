#!/usr/bin/env python3
"""KSR-117 research cycle, one per 30-minute slot (cron).  Looks for new integer-sequence identities, tries to break them, signs what happened.
It cannot change code, sites' code, permissions or production: its only public output is ksr-observatory.json.  Create /root/.cain-ksr117/STOP to stop it.
   cycle.py            run the current slot        cycle.py --verify     check the whole chain"""
import base64, dataclasses, fcntl, hashlib, json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
R = Path(__file__).resolve().parents[2]; S = Path(os.environ.get("KSR117_HOME", "/root/.cain-ksr117")); SLOT, TRIES, LIMIT = 1800, 400000, 300
PUB = [R / "clawx-site", R / "platform-gateway/frontend"] if "KSR117_HOME" not in os.environ else [S]; SITES = ["cainstudio.online", "mcpgate.online", "clawx.click"]
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization as z
can = lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(); sha = lambda b: hashlib.sha256(b).hexdigest(); iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
def put(f, b): t = f.with_name(f".{f.name}.{os.getpid()}"); t.write_bytes(b); os.replace(t, f)


def key():
    f = S / "key.pem"
    if not f.exists():
        with open(os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as h: h.write(Ed25519PrivateKey.generate().private_bytes(z.Encoding.PEM, z.PrivateFormat.PKCS8, z.NoEncryption()))
    return z.load_pem_private_key(f.read_bytes(), None)
raw = lambda k: base64.b64encode(k.public_key().public_bytes(z.Encoding.Raw, z.PublicFormat.Raw)).decode()


def chain():
    f = S / "records.jsonl"; return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []
def check(rows, pub):
    prev = "0" * 64; seen = set()
    for i, r in enumerate(rows):
        b = {k: v for k, v in r.items() if k not in ("hash", "sig")}; assert r["seq"] == i and r["prev"] == prev and r["hash"] == sha(can(b)) and r["slot"] not in seen, i
        Ed25519PublicKey.from_public_bytes(base64.b64decode(pub)).verify(base64.b64decode(r["sig"]), bytes.fromhex(r["hash"])); prev = r["hash"]; seen.add(r["slot"])
    return len(rows)
def add(k, rows, slot, status, **x):
    b = dict(seq=len(rows), slot=slot, slot_utc=iso(slot * SLOT), recorded_utc=iso(time.time()), status=status, prev=rows[-1]["hash"] if rows else "0" * 64, **x); h = sha(can(b)); r = {**b, "hash": h, "sig": base64.b64encode(k.sign(bytes.fromhex(h))).decode()}
    with open(S / "records.jsonl", "a") as f: f.write(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"); f.flush(); os.fsync(f.fileno())
    rows.append(r)


def governance(slot):
    """production permit code; returns the attack results and a consumed single-use permit for this slot"""
    sys.path.insert(0, str(R)); os.environ["CAIN_JIT_REVOCATION_ENFORCE"] = "1"; from cain.jit_capability import JITCapabilityIssuer
    J = JITCapabilityIssuer(60, str(S / "nonces.sqlite")); m = lambda who="ksr117-cycle": J.mint("cain-research", who, "research.run", f"slot/{slot}", sha(str(slot).encode())); t = m(); ok = J.verify_and_consume(t)[0]; w = f"ksr117-probe-{slot}-{os.getpid()}"; v = m(w); J.revoke_principal(w, "probe")
    return dict(permit_accepted=ok, replay_refused=not J.verify_and_consume(t)[0], changed_scope_refused=not J.verify_and_consume(dataclasses.replace(m(), resource="production/promote"))[0], expired_refused=not J.verify_and_consume(m(), time.time() + 3600)[0], revoked_refused=not J.verify_and_consume(v)[0])


JOB = '''import json,sys; sys.path.insert(0,"/lab"); from engine import *
alg,seed,n=map(int,sys.argv[1:]); s=study([],alg,seed,n,5); j=np.flatnonzero(s["ok"]&(s["cnt"]>1)); j=j[np.argsort(s["size"][j],kind="stable")]
print(json.dumps(dict(expressions=n,conjectures=int(s["confirmed"]+s["falsified"]),survived=int(s["confirmed"]),broken=int(s["falsified"]),keys=["%d:%016x"%(alg,int(s["full"][q])) for q in j],example=text(s["L"],[],alg,seed,s["rep"][j[-1]]))))'''
def research(slot):
    """no network, read-only system, 2 GB, bounded time"""
    c = ["bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--ro-bind", "/etc/alternatives", "/etc/alternatives", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", str(R / "experiments/ksr116"), "/lab", "--clearenv", "--setenv", "PATH", "/usr/bin", "--setenv", "OPENBLAS_NUM_THREADS", "1", "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
         "bash", "-c", 'ulimit -v 2000000 -t 250; exec nice python3 -c "$0" "$@"', JOB, str(slot % 3), str(int(sha(f"ksr117|{slot}".encode())[:15], 16)), str(TRIES)]
    r = subprocess.run(c, capture_output=True, text=True, timeout=LIMIT)
    if r.returncode: raise RuntimeError("research exited %d: %s" % (r.returncode, r.stderr.strip()[-200:]))
    return json.loads(r.stdout)


def publish(rows, pub, note):
    n = lambda s: sum(r["status"] == s for r in rows); done = [r for r in rows if r["status"] == "COMPLETED"]; run = 0
    for r in reversed(rows):
        if r["status"] != "COMPLETED": break
        run += 1
    put(S / "ksr-observatory.json", json.dumps(dict(schema="cain43.ksr117.observatory.v1", updated_utc=iso(time.time()), status_line="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED", public_key=pub, head=rows[-1]["hash"], first_slot_utc=rows[0]["slot_utc"], slots_recorded=len(rows), completed=n("COMPLETED"), failed=n("FAILED"), missed=n("MISSED"), blocked=n("BLOCKED"), completed_in_a_row=run, soak_24h="PASSED" if run >= 48 else f"IN PROGRESS {run}/48",
        expressions_tried=sum(r["research"]["expressions"] for r in done), conjectures_broken=sum(r["research"]["broken"] for r in done), sequences_known=done[-1]["research"]["known_total"] if done else 0, governance_probes_passed=sum(sum(r["governance"].values()) for r in done), last_publication_check=note, records=rows[-96:]), indent=1, ensure_ascii=False).encode()); b = (S / "ksr-observatory.json").read_bytes()
    for d in PUB:
        if d != S: put(d / "ksr-observatory.json", b)
def live(head):
    o = {}
    for h in SITES:
        try: o[h] = json.load(urllib.request.urlopen(urllib.request.Request(f"https://{h}/ksr-observatory.json?{head[:8]}", headers={"User-Agent": "ksr117"}), timeout=20))["head"] == head
        except Exception as e: o[h] = type(e).__name__
    return o


def main():
    S.mkdir(mode=0o700, exist_ok=True); lk = open(S / "lock", "w")
    try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError: print("another cycle is running"); return
    k = key(); pub = raw(k); rows = chain(); check(rows, pub); slot = int(os.environ.get("KSR117_SLOT", time.time() // SLOT)); st = S / "started"
    if rows and slot <= rows[-1]["slot"]: print("slot already recorded"); return
    died = int(st.read_text()) if st.exists() else None
    for q in range(rows[-1]["slot"] + 1 if rows else slot, slot): add(k, rows, q, *(("FAILED",) if q == died else ("MISSED",)), reason="cycle started but did not finish" if q == died else "no cycle ran in this slot")
    if (S / "STOP").exists() or shutil.disk_usage("/").free < 4e9: add(k, rows, slot, "BLOCKED", reason="stop file present" if (S / "STOP").exists() else "under 4 GB free disk"); publish(rows, pub, {}); return
    put(st, str(slot).encode()); t = time.time()
    try:
        g = governance(slot)
        if not all(g.values()): (S / "STOP").write_text("governance probe failed at slot %d\n" % slot); add(k, rows, slot, "BLOCKED", reason="governance probe failed; loop stopped until a person removes the stop file", governance=g)
        else:
            r = research(slot); f = S / "known.json"; K = set(json.loads(f.read_text())) if f.exists() else set(); new = set(r.pop("keys")) - K; put(f, json.dumps(sorted(K | new)).encode()); add(k, rows, slot, "COMPLETED", governance=g, seconds=round(time.time() - t, 1), research=dict(r, algebra=("arithmetic", "series", "unitary")[slot % 3], new_sequences=len(new), known_total=len(K | new)))
    except Exception as e: add(k, rows, slot, "FAILED", reason=f"{type(e).__name__}: {e}"[:300])
    st.unlink(missing_ok=True); publish(rows, pub, {})
    if PUB != [S]: time.sleep(3); n = live(rows[-1]["hash"]); publish(rows, pub, dict(checked_utc=iso(time.time()), head=rows[-1]["hash"][:16], served=n)); print(rows[-1]["status"], n)
    else: print(rows[-1]["status"], rows[-1].get("reason"))


if __name__ == "__main__":
    if sys.argv[1:] == ["--verify"]: print("records ok:", check(chain(), raw(key())))
    else: main()
