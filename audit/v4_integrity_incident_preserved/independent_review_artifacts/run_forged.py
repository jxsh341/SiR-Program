"""Run every forged authorization record through the V4 runner and report the
refusal stage + which checks failed. READ-ONLY with respect to the repo: every
record is expected to be refused BEFORE any execution dir is created.
"""
import json, subprocess, sys
from pathlib import Path

REPO = Path("C:/Users/user/SIR program")
SCRATCH = Path("C:/Users/user/AppData/Local/hermes/cache/scratch/v4review")
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"
RUNNER = str(REPO / "src/m1/stage3_matrix_v4.py")
EXECDIR = REPO / "results/m1_stage3_v4/execution"

files = sorted(SCRATCH.glob("forged_*.json"))
print("=== forged-record refusal matrix ===")
all_refused = True
for f in files:
    before = EXECDIR.exists()
    p = subprocess.run([PY, RUNNER, "--authorization", str(f)],
                       cwd=str(REPO), capture_output=True, text=True, timeout=600)
    after = EXECDIR.exists()
    try:
        d = json.loads(p.stdout)
    except Exception:
        d = {"_parse_error": p.stdout[-500:], "_stderr": p.stderr[-500:]}
    stage = d.get("stage"); rc = d.get("rc")
    fails = [c.get("name") for c in (d.get("authorization") or {}).get("checks", []) if not c.get("ok")]
    refused = (stage == "authorization_failed" and rc == 3)
    all_refused = all_refused and refused and not after
    print(f"\n{f.name}")
    print(f"   stage={stage} rc={rc} refused={refused} execdir_created={after} (before={before})")
    print(f"   failing_checks={fails}")
    if d.get("_parse_error"): print("   parse error:", d["_parse_error"][:300], d.get("_stderr","")[:300])

# RELATIVE path test
print("\n=== relative --authorization path ===")
rel = "C:/Users/user/AppData/Local/hermes/cache/scratch/v4review/forged_wrong_manifest_hash.json"
# Use a genuinely relative path by cd'ing to scratch
p = subprocess.run([PY, RUNNER, "--authorization", "forged_wrong_manifest_hash.json"],
                   cwd=str(SCRATCH), capture_output=True, text=True, timeout=600)
print("   rc:", p.returncode)
try:
    d = json.loads(p.stdout)
    print("   stage:", d.get("stage"), "rc:", d.get("rc"))
    print("   failing_checks:", [c.get("name") for c in (d.get("authorization") or {}).get("checks", []) if not c.get("ok")])
except Exception as e:
    print("   parse:", p.stdout[-400:], p.stderr[-400:])
print("   execdir exists after relative test:", EXECDIR.exists())

print("\n=== NON-EXISTENT authorization file ===")
p = subprocess.run([PY, RUNNER, "--authorization", str(SCRATCH/"does_not_exist.json")],
                   cwd=str(REPO), capture_output=True, text=True, timeout=600)
try:
    d = json.loads(p.stdout)
    print("   stage:", d.get("stage"), "rc:", d.get("rc"))
    print("   failing_checks:", [c.get("name") for c in (d.get("authorization") or {}).get("checks", []) if not c.get("ok")])
except Exception:
    print("   parse:", p.stdout[-300:], p.stderr[-300:])
print("   execdir exists after missing-file test:", EXECDIR.exists())

print("\n=== MALFORMED authorization file (not JSON) ===")
bad = SCRATCH/"forged_malformed.json"
bad.write_text("{not valid json", encoding="utf-8")
p = subprocess.run([PY, RUNNER, "--authorization", str(bad)],
                   cwd=str(REPO), capture_output=True, text=True, timeout=600)
try:
    d = json.loads(p.stdout)
    print("   stage:", d.get("stage"), "rc:", d.get("rc"))
    print("   failing_checks:", [c.get("name") for c in (d.get("authorization") or {}).get("checks", []) if not c.get("ok")])
except Exception:
    print("   parse:", p.stdout[-300:], p.stderr[-300:])
print("   execdir exists after malformed test:", EXECDIR.exists())

print("\nALL_FORGED_REFUSED_AND_NO_EXECDIR:", all_refused)
print("FINAL execdir exists:", EXECDIR.exists())
