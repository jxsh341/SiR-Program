import json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
recs = [json.loads(l) for l in (REPO/"results/m1_stage3_v3/execution/attempts.jsonl").read_text().splitlines() if l.strip()]

print("=== AE. V3 resume-twin EXCLUSION DETAIL (was it the SAME restore bug?) ===")
for r in recs:
    if r.get("event")=="attempt_end" and r.get("unit_id")=="resume-twin-seed200":
        o = r.get("outcome") or {}
        rc2 = o.get("resume_child") or {}
        print("  status:", r["status"])
        print("  verdict:", o.get("verdict"))
        print("  exclusion_reason:", o.get("exclusion_reason"))
        print("  resume_child keys:", sorted(rc2.keys()))
        for k in sorted(rc2.keys()):
            v = rc2[k]
            s = json.dumps(v) if not isinstance(v,str) else v
            print(f"    {k}: {s[:600]}")
print("\n  --- ALL resume-twin units' exclusion reason ---")
for r in recs:
    if r.get("event")=="attempt_excluded":
        print("   ", r["unit_id"], "->", r.get("reason"))

print("\n=== AF. Was the resume-twin failure a LifecycleError/initialize-from-running? ===")
allrc = {}
for r in recs:
    if r.get("event")=="attempt_end":
        o = r.get("outcome") or {}
        rc2 = o.get("resume_child") or {}
        for k in ("restore_error","recovery_established","env_matches_checkpoint","objective_retained","stderr","rc"):
            if k in rc2:
                allrc.setdefault(k, []).append(str(rc2[k])[:300])
for k, vals in allrc.items():
    uniq = sorted(set(vals))
    print(f"  {k}: n={len(vals)} unique={len(uniq)}")
    for u in uniq[:4]: print("     ", u)

print("\n=== AG. V3 manifest: is stage3_v3_verdict_analysis.py pinned? ===")
m3 = json.loads((REPO/"results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json").read_text())
print("  pinned in v3 manifest:", "scripts/stage3_v3_verdict_analysis.py" in m3["pinned_file_sha256"])
m4 = json.loads((REPO/"results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json").read_text())
print("  pinned in v4 manifest:", "scripts/stage3_v3_verdict_analysis.py" in m4["pinned_file_sha256"])
print("  v3 manifest n_pinned:", m3.get("n_pinned_files"), " v4:", m4.get("n_pinned_files"))
print("  v3 manifest pinned files:", sorted(m3["pinned_file_sha256"].keys()))

print("\n=== AH. stage3_resume_v2.py: the cross-process restore path (separate from real_icarus.restore?) ===")
src = (REPO/"src/m1/stage3_resume_v2.py").read_text(encoding="utf-8")
import re
for kw in ["restore", "import_state", "initialize", "recovery_established", "restore_error"]:
    hits = [i+1 for i,l in enumerate(src.splitlines()) if kw in l]
    print(f"  '{kw}' at lines: {hits[:14]}")
