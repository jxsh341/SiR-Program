"""Test the V4 runner against the REAL repository authorization records.
Read-only: each is expected to be refused BEFORE any execution dir is created.
"""
import json, subprocess
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"
RUNNER = str(REPO/"src/m1/stage3_matrix_v4.py")
EXECDIR = REPO/"results/m1_stage3_v4/execution"

print("=== AQ. real v3 authorization record -> must be REFUSED ===")
v3auth = REPO/"authorization/v3_execution_authorization_2026-11-14.json"
print("  exists:", v3auth.exists())
rec = json.loads(v3auth.read_text())
print("  protocol_id:", rec.get("protocol_id"))
print("  scope:", json.dumps(rec.get("scope"))[:300])
p = subprocess.run([PY, RUNNER, "--authorization", str(v3auth)], cwd=str(REPO),
                   capture_output=True, text=True, timeout=900)
try:
    d = json.loads(p.stdout)
    print("  stage:", d.get("stage"), "rc:", d.get("rc"))
    print("  failing_checks:", [c.get("name") for c in (d.get("authorization") or {}).get("checks", []) if not c.get("ok")])
except Exception:
    print("  parse:", p.stdout[-400:], p.stderr[-400:])
print("  execdir created:", EXECDIR.exists())

print("\n=== AR. other real authorization records -> must all be REFUSED ===")
for nm in ["authorization/v3_r1_restore_remediation_2026-11-14.json",
           "authorization/v3_package_freeze_2026-11-14.json",
           "authorization/gate2_v2_authorization_2026-11-13.json"]:
    f = REPO/nm
    p = subprocess.run([PY, RUNNER, "--authorization", str(f)], cwd=str(REPO),
                       capture_output=True, text=True, timeout=900)
    try:
        d = json.loads(p.stdout)
        print(f"  {nm.split('/')[-1]}: stage={d.get('stage')} rc={d.get('rc')}")
        print(f"     fails={[c.get('name') for c in (d.get('authorization') or {}).get('checks',[]) if not c.get('ok')]}")
    except Exception:
        print(f"  {nm}: parse err", p.stdout[-200:], p.stderr[-200:])
print("  execdir created:", EXECDIR.exists())

print("\n=== AS. NO stray execution dirs under results/ ===")
for pth in sorted((REPO/"results").rglob("execution")):
    print("   ", pth.relative_to(REPO))
print("  v4 pkg dir listing:", sorted(x.name for x in (REPO/"results/m1_stage3_v4").iterdir()))
