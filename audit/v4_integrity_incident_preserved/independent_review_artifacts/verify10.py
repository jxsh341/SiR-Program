"""Final checks: R1 change scope, real v3 authorization rejection, and the
e2e-arm endpoint satisfiability proof (read-only, no substrate).
"""
import json, hashlib, subprocess, sys
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"
RUNNER = str(REPO/"src/m1/stage3_matrix_v4.py")
EXECDIR = REPO/"results/m1_stage3_v4/execution"

print("=== AP. R1 change scope: stage3_matrix.py diff ===")
import subprocess as sp
d = sp.run(["git","diff","--","src/m1/stage3_matrix.py"], cwd=str(REPO),
           capture_output=True, text=True).stdout
print(d)

print("=== AQ. real v3 authorization record -> must be REFUSED ===")
v3auth = REPO/"authorization/v3_execution_authorization_2026-11-14.json"
print("  exists:", v3auth.exists())
if v3auth.exists():
    rec = json.loads(v3auth.read_text())
    print("  protocol_id:", rec.get("protocol_id"), " scope keys:", sorted((rec.get('scope') or {}).keys()))
    p = sp.run([PY, RUNNER, "--authorization", str(v3auth)], cwd=str(REPO),
               capture_output=True, text=True, timeout=600)
    try:
        d2 = json.loads(p.stdout)
        print("  stage:", d2.get("stage"), "rc:", d2.get("rc"))
        print("  failing_checks:", [c.get("name") for c in (d2.get("authorization") or {}).get("checks", []) if not c.get("ok")])
    except Exception:
        print("  parse:", p.stdout[-400:], p.stderr[-400:])
    print("  execdir created:", EXECDIR.exists())

print("\n=== AR. v3 preflight source-modification auth -> must be REFUSED ===")
for nm in ["authorization/v3_r1_restore_remediation_2026-11-14.json",
           "authorization/v3_package_freeze_2026-11-14.json"]:
    f = REPO/nm
    p = sp.run([PY, RUNNER, "--authorization", str(f)], cwd=str(REPO),
               capture_output=True, text=True, timeout=600)
    try:
        d3 = json.loads(p.stdout)
        print(f"  {nm.split('/')[-1]}: stage={d3.get('stage')} rc={d3.get('rc')} "
              f"fails={[c.get('name') for c in (d3.get('authorization') or {}).get('checks',[]) if not c.get('ok')]}")
    except Exception:
        print(f"  {nm}: parse err", p.stdout[-200:], p.stderr[-200:])
print("  execdir created:", EXECDIR.exists())

print("\n=== AS. NO stray execution dirs anywhere under results/ ===")
for pth in sorted((REPO/"results").rglob("execution")):
    print("   ", pth.relative_to(REPO))
print("  v4 pkg dir listing:", sorted(x.name for x in (REPO/"results/m1_stage3_v4").iterdir()))

print("\n=== AT. R1 diff scope for real_icarus.py: ONLY restore() + blank_trials? ===")
d4 = sp.run(["git","diff","--","src/m1/real_icarus.py"], cwd=str(REPO),
            capture_output=True, text=True).stdout
hunks = [l for l in d4.splitlines() if l.startswith("@@")]
print("  diff hunks:", hunks)
print("  changed defs:", sorted(set(l.strip().split("(")[0].replace("+","").replace("-","")
      for l in d4.splitlines() if l.strip().startswith(("+def ","-def ","+    def ","-    def ")))))
