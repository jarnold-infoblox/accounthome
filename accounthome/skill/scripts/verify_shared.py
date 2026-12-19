"""Hand-over checks for a built Account Home page (run after setup_app.py).

Usage: python3 verify_shared.py [--app-dir /home/user/output/account_home]
1. Two editors change the shared state at once: both edits survive and the copies agree.
2. A reload of the merged state keeps every change.
3. A Salesforce refresh leaves the typed squares untouched (shared state file hash unchanged).
4. Every linked opportunity ID resolves in Salesforce.
Also writes <app>/.verify_state.json for verify.js.
"""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
from pycrdt import Doc, Map

ROOTS = ("squares", "accounts", "settings", "meta")
ap = argparse.ArgumentParser(); ap.add_argument("--app-dir", default="/home/user/output/account_home"); a = ap.parse_args()
app = Path(a.app_dir); yjs = app / f"{app.name}.yjs"
base = yjs.read_bytes()


def replica():
    d = Doc(); r = {n: d.get(n, type=Map) for n in ROOTS}; d.apply_update(base); return d, r


results = []
A, ra = replica(); B, rb = replica()
keys = list(ra["squares"].keys()); k1, k2 = keys[0], keys[1]
acct = list(ra["accounts"].keys())[0]
sva, svb = A.get_state(), B.get_state()
with A.transaction():
    ra["squares"][k1]["who"] = "Verify person A"; ra["squares"][k2]["fit"] = "a"
with B.transaction():
    rb["squares"][k1]["nextAction"] = "Verify action B"; rb["accounts"][acct]["group"] = "Verify group"
A.apply_update(B.get_update(sva)); B.apply_update(A.get_update(svb))
ok = ra["squares"].to_py() == rb["squares"].to_py() and ra["squares"][k1]["who"] == "Verify person A" and ra["squares"][k1]["nextAction"] == "Verify action B" and ra["accounts"][acct]["group"] == "Verify group"
results.append(("Two editors at once keep both edits", ok))
C = Doc(); rc = {n: C.get(n, type=Map) for n in ROOTS}; C.apply_update(A.get_update())
results.append(("Reload keeps every change", rc["squares"].to_py() == ra["squares"].to_py()))
D0 = Doc(); r0 = {n: D0.get(n, type=Map) for n in ROOTS}; D0.apply_update(base)
(app / ".verify_state.json").write_text(json.dumps({n: m.to_py() for n, m in r0.items()}))
h0 = hashlib.sha256(yjs.read_bytes()).hexdigest()
r = subprocess.run([sys.executable, str(app / "refresh_data.py")], capture_output=True, text=True)
results.append(("Salesforce refresh runs", r.returncode == 0))
results.append(("Refresh leaves typed squares untouched", hashlib.sha256(yjs.read_bytes()).hexdigest() == h0))
data = json.loads((app / "data.json").read_text())
un = data["linked_check"]["unresolved"]
results.append((f"Linked opportunity IDs resolve ({len(data['linked_check']['checked'])} checked)", not un))
subprocess.run([sys.executable, "/home/user/skills/artifact_html_sandbox/html_gen.py", str(app)], check=True, capture_output=True)
for name, passed in results:
    print(("PASS " if passed else "FAIL ") + name)
if un:
    print("Unresolved IDs:", ", ".join(un))
sys.exit(0 if all(p for _, p in results) else 1)
