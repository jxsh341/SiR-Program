"""Build FORGED V4 authorization records in SCRATCH (never in the repo).
Each record is deliberately defective in one way to test the runner's refusal path.
"""
import json, hashlib
from pathlib import Path

REPO = Path("C:/Users/user/SIR program")
SCRATCH = Path("C:/Users/user/AppData/Local/hermes/cache/scratch/v4review")
SCRATCH.mkdir(parents=True, exist_ok=True)

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

prereg_sha = sha(REPO/"results/m1_stage3_v4/preregistration.json")
seeds_sha  = sha(REPO/"results/m1_stage3_v4/seed_manifest.json")
man_sha    = sha(REPO/"results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json")
runner_sha = sha(REPO/"src/m1/stage3_matrix_v4.py")
coord_sha  = sha(REPO/"src/m1/coordinator.py")

GOOD_SCOPE = {
    "outdir": str((REPO/"results/m1_stage3_v4/execution").resolve()),
    "n_units": 10,
    "families": ["e2e", "e2e-icarus-only"],
    "no_v3_execution_rewrite": True,
    "known_limitations_acknowledged": True,
}

def base(**over):
    r = {
        "record": "V4_EXECUTION_AUTHORIZATION",
        "protocol_id": "M1-STAGE3-V4",
        "protocol_version": "4.0.0",
        "authorized": True,
        "execution_authorized": True,
        "manifest_sha256": man_sha,
        "prereg_sha256": prereg_sha,
        "seed_manifest_sha256": seeds_sha,
        "runner_sha256": runner_sha,
        "coordinator_sha256": coord_sha,
        "scope": dict(GOOD_SCOPE),
        "author": "FORGED-TEST",
        "created": "2026-11-15T00:00:00+00:00",
        "statement": "M1-STAGE3-V4 ten-unit targeted execution (FORGED TEST)",
    }
    r.update(over)
    return r

cases = {}

# 1. wrong manifest hash
cases["forged_wrong_manifest_hash.json"] = base(manifest_sha256="0"*64)
# 2. wrong prereg hash
cases["forged_wrong_prereg_hash.json"] = base(prereg_sha256="1"*64)
# 3. wrong seed-manifest hash
cases["forged_wrong_seed_hash.json"] = base(seed_manifest_sha256="2"*64)
# 4. wrong runner hash
cases["forged_wrong_runner_hash.json"] = base(runner_sha256="3"*64)
# 5. wrong coordinator hash
cases["forged_wrong_coord_hash.json"] = base(coordinator_sha256="4"*64)
# 6. wrong outdir
s = dict(GOOD_SCOPE); s["outdir"] = str((REPO/"results/m1_stage3_v3/execution").resolve())
cases["forged_wrong_outdir.json"] = base(scope=s)
# 7. non-ten-unit scope
s = dict(GOOD_SCOPE); s["n_units"] = 30
cases["forged_30_units.json"] = base(scope=s)
# 8. families include a carry-forward family
s = dict(GOOD_SCOPE); s["families"] = ["e2e","e2e-icarus-only","e2e-als-only"]
cases["forged_extra_family.json"] = base(scope=s)
# 9. unacknowledged known limitation
s = dict(GOOD_SCOPE); s["known_limitations_acknowledged"] = False
cases["forged_unack_limit.json"] = base(scope=s)
# 10. v3 protocol id (v3 record replay)
s = dict(GOOD_SCOPE); s["outdir"] = str((REPO/"results/m1_stage3_v3/execution").resolve())
cases["forged_v3_record.json"] = base(protocol_id="M1-STAGE3-V3", scope=s)
# 11. authorized false
cases["forged_not_authorized.json"] = base(authorized=False, execution_authorized=False)
# 12. no author
r = base(); r.pop("author")
cases["forged_no_author.json"] = r
# 13. no statement / wrong statement
r = base(); r["statement"] = "nothing here"
cases["forged_no_statement.json"] = r
# 14. gate2-style record with gate2_execution_authorized
cases["forged_gate2_flag.json"] = base(gate2_execution_authorized=True)
# 15. scope mentions m1_stage3_v3
s = dict(GOOD_SCOPE); s["note"] = "reuse m1_stage3_v3 evidence"
cases["forged_scope_v3.json"] = base(scope=s)

for name, rec in cases.items():
    p = SCRATCH/name
    p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("wrote", p)

print("\nFor a relative-path test, also write one file to use with a RELATIVE path arg.")
print("scratch:", SCRATCH)
