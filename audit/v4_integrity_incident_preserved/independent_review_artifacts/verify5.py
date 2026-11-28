import json, hashlib, sys, importlib.util
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(REPO/"src"))
from m1.attempt_ledger import AttemptLedger, FINAL_STATUSES

def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

print("=== X. V3 LEDGER VALIDATION via the real AttemptLedger ===")
led = AttemptLedger(REPO/"results/m1_stage3_v3/execution/attempts.jsonl")
led.load()          # raises CorruptAttemptHistory on any problem
led._validate()
print("  load()+_validate(): PASSED (no CorruptAttemptHistory)")
uids = led.unit_ids()
print("  unit_ids:", len(uids))
statuses = {u: led.unit_status(u) for u in uids}
from collections import Counter
print("  status histogram:", dict(Counter(statuses.values())))
nonfinal = {u:s for u,s in statuses.items() if s not in FINAL_STATUSES}
print("  units NOT final:", nonfinal)
print("  all 30 final:", len(uids)==30 and not nonfinal)
print("  exclusion reasons:", {u: led.exclusion(u).get('reason') for u in uids if led.exclusion(u)})

print("\n=== Y. v3 freeze-check via the R3 freezer's own implementation ===")
spec = importlib.util.spec_from_file_location("fz4", REPO/"scripts/stage3_freeze_v4.py")
fz4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fz4)     # module import only; main() is guarded
mism, missing = fz4.v3_mismatches()
print("  v3 pinned mismatches:", mism)
print("  v3 pinned missing   :", missing)
print("  AUTHORIZED_V3_MISMATCHES:", sorted(fz4.AUTHORIZED_V3_MISMATCHES))
print("  EXACT MATCH:", mism == sorted(fz4.AUTHORIZED_V3_MISMATCHES) and not missing)
ok, bad = fz4.v3_evidence_intact()
print("  v3 execution evidence intact:", ok, bad)
print("  V3_EVIDENCE_BASELINE == runner citations:",
      fz4.V3_EVIDENCE_BASELINE == json.loads((REPO/"results/m1_stage3_v4/seed_manifest.json").read_text())["v3_evidence_citations"]["files"])

print("\n=== Z. V4 ANALYSIS-SCRIPT AVAILABILITY (post-execution verdict derivation) ===")
man = load(REPO/"results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json")
pins = set(man["pinned_file_sha256"])
analysis_pins = [p for p in pins if "analysis" in p.lower() or "verdict" in p.lower()]
print("  pinned analysis/verdict scripts in V4 manifest:", analysis_pins)
print("  scripts/stage3_v3_verdict_analysis.py pinned:", "scripts/stage3_v3_verdict_analysis.py" in pins)
print("  any stage3_v4* script in scripts/:", sorted(p.name for p in (REPO/"scripts").iterdir() if "v4" in p.name))
# can the frozen v2 analyze_v2 consume a V4-style output dir?
import inspect
from m1 import stage3_matrix_v2 as v2
src = inspect.getsource(v2.analyze_v2)
print("  v2 analyze_v2 reads 'results.json':", 'results.json' in src)
print("  execute_v2 writes 'results.json':", '"results.json"' in inspect.getsource(v2._execute_locked_v2))

print("\n=== AA. REPO CLEANLINESS (no writes by this review) ===")
print("  v4 execution dir exists:", (REPO/"results/m1_stage3_v4/execution").exists())
print("  v3 execution dir file count:", len(list((REPO/"results/m1_stage3_v3/execution").rglob("*"))))
print("  v4 package listing:", sorted(p.name for p in (REPO/"results/m1_stage3_v4").iterdir()))
print("  lock dir listing:", sorted(p.name for p in (REPO/"results/.m1_stage3_locks").iterdir()))
