"""FINAL: repo-cleanliness audit + the complete evidence ledger for the review."""
import json, hashlib, subprocess, sys
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

print("=== BP. REPO CLEANLINESS: did THIS review write anything into the repo? ===")
lines = []  # git status collected via the terminal instead

# any file in the repo modified in the last 3 hours?
import time
now = time.time()
recent = []
for base in ["results/m1_stage3_v4","results/m1_stage3_v3","src/m1","docs","tests","scripts","authorization"]:
    for p in (REPO/base).rglob("*"):
        if p.is_file() and (now - p.stat().st_mtime) < 3*3600:
            recent.append((str(p.relative_to(REPO)), round((now-p.stat().st_mtime)/60,1)))
print("  files under the reviewed trees modified in the last 3h:", recent or "NONE")

print("\n=== BQ. V4 PACKAGE FINAL STATE ===")
print("  package files:", sorted(p.name for p in (REPO/"results/m1_stage3_v4").iterdir()))
print("  execution dir exists:", (REPO/"results/m1_stage3_v4/execution").exists())
print("  any v4 execution artefact:", [str(p) for p in (REPO/"results").rglob("m1_stage3_v4/**/*") if p.is_file() and "execution" in str(p)] or "NONE")

print("\n=== BR. EVIDENCE LEDGER (for the report) ===")
m4 = json.loads((REPO/"results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json").read_text())
print("  V4 manifest sha256      :", sha(REPO/"results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json"))
print("  V4 prereg sha256        :", sha(REPO/"results/m1_stage3_v4/preregistration.json"))
print("  V4 seed manifest sha256 :", sha(REPO/"results/m1_stage3_v4/seed_manifest.json"))
print("  V4 runner sha256        :", sha(REPO/"src/m1/stage3_matrix_v4.py"))
print("  coordinator sha256       :", sha(REPO/"src/m1/coordinator.py"))
print("  stage3_matrix_v2 sha256  :", sha(REPO/"src/m1/stage3_matrix_v2.py"))

print("\n=== BS. V3 EVIDENCE HASHES (independently computed) ===")
for f in ["attempts.jsonl","PLAN.json","stage3_results_v2.json","units.json"]:
    p = REPO/"results/m1_stage3_v3/execution"/f
    print(f"  {f:26s} {sha(p)}")

print("\n=== BT. SCRATCH ARTEFACTS (all OUTSIDE the repo) ===")
S = Path("C:/Users/user/AppData/Local/hermes/cache/scratch/v4review")
for p in sorted(S.rglob("*")):
    if p.is_file() and p.name != "full.patch":
        print("   ", p.relative_to(S))
