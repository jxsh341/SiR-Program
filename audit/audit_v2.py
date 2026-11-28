"""Read-only post-execution audit of the Stage 3 v2 run (WP7 sequence steps 3-6).

Does NOT modify results/m1_stage3_v2/execution/ — it only reads it. Writes only to audit/.
"""
import json, sys, hashlib
from pathlib import Path
from collections import Counter, defaultdict

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.m1.attempt_ledger import (verify_journal_block, ATTEMPT_END_STATUSES,
                                   FINAL_STATUSES, OPEN_STATUSES)
from src.m1.stage3_matrix import clopper_pearson, sha256_file, verify_authorization
from src.m1 import stage3_matrix_v2 as v2

EXEC = REPO / "results" / "m1_stage3_v2" / "execution"
V2OUT = REPO / "results" / "m1_stage3_v2"
out = {"checks": [], "warnings": []}
def ck(name, ok, detail=""):
    out["checks"].append({"check": name, "ok": bool(ok), "detail": str(detail)})

# ---- 0. process/run status is recorded by the caller; here: raw ledger parse ----
raw = (EXEC / "attempts.jsonl").read_bytes()
lines = raw.decode("utf-8", errors="replace").splitlines()
events, bad_lines = [], []
for i, l in enumerate(lines):
    if not l.strip():
        continue
    try:
        ev = json.loads(l)
        if not isinstance(ev, dict):
            bad_lines.append((i + 1, "not an object")); continue
        events.append(ev)
    except Exception as e:
        bad_lines.append((i + 1, f"unparseable: {e}"))
ck("ledger_all_lines_parse", not bad_lines, str(bad_lines[:3]))
# detect invalid attempt_end statuses (the crash signature)
invalid_ends = [e for e in events if e.get("event") == "attempt_end"
                and e.get("status") not in ATTEMPT_END_STATUSES]
ck("no_invalid_attempt_end_status", not invalid_ends,
   f"{len(invalid_ends)} invalid end(s), e.g. " +
   (f"{invalid_ends[-1].get('attempt_id')} status={invalid_ends[-1].get('status')!r}" if invalid_ends else ""))
out["invalid_attempt_ends"] = [(e.get("attempt_id"), e.get("status")) for e in invalid_ends]

# ---- ledger.load() fail-closed behaviour (expected to raise on the invalid record) ----
from src.m1.attempt_ledger import AttemptLedger, CorruptAttemptHistory
led = AttemptLedger(EXEC / "attempts.jsonl")
try:
    led.load()
    ck("ledger_load_fail_closed", False, "load() unexpectedly succeeded")
except CorruptAttemptHistory as e:
    ck("ledger_load_fail_closed", True, f"load() refused as designed: {e}")

# ---- manual (read-only) reconstruction of attempts/units from valid events ----
begins, ends, excl = {}, [], {}
for e in events:
    k = e.get("event")
    if k == "attempt_begin":
        begins[e["attempt_id"]] = e
    elif k == "attempt_end" and e.get("status") in ATTEMPT_END_STATUSES:
        ends.append(e)
    elif k == "attempt_excluded":
        excl[e["unit_id"]] = e

# journal chain verification per attempt_end
jb_bad = []
for e in ends:
    if not verify_journal_block(e.get("journal"), attempt_id=e["attempt_id"]):
        jb_bad.append(e["attempt_id"])
    sj = e.get("subsystem_journal")
    if sj is not None and not verify_journal_block(sj):
        jb_bad.append(e["attempt_id"] + ":subsystem")
ck("all_journal_blocks_verify", not jb_bad, str(jb_bad[:5]))

# provenance on every begin
prov_keys = ["protocol_id", "protocol_sha256", "seed_manifest_sha256", "runner_sha256"]
missing_prov = [b["attempt_id"] for b in begins.values()
                if any(k not in b for k in prov_keys) or not b.get("seeds") or not b.get("adapter_instance_id")]
ck("every_begin_has_full_provenance", not missing_prov, str(missing_prov[:5]))
runner_sha = sha256_file(REPO / "src/m1/stage3_matrix_v2.py")
ck("begin_runner_sha_matches_reviewed", all(b.get("runner_sha256") == runner_sha for b in begins.values()),
   runner_sha[:16])
ck("begin_protocol_hashes_match_frozen",
   all(b.get("protocol_sha256") == sha256_file(V2OUT / "preregistration.json")
       and b.get("seed_manifest_sha256") == sha256_file(V2OUT / "seed_manifest.json") for b in begins.values()))

# recompute unit status (mirror ledger logic, on valid events)
by_unit = defaultdict(list)
for e in events:
    if e.get("event") in ("attempt_begin", "attempt_end") and e.get("status") in ATTEMPT_END_STATUSES or e.get("event") == "attempt_begin":
        by_unit[e["unit_id"]].append(e)
unit_status = {}
for uid, evs in by_unit.items():
    if uid in excl:
        unit_status[uid] = "EXCLUDED"; continue
    att = sorted([e for e in evs if e.get("event") == "attempt_begin"], key=lambda e: e.get("attempt_index", 0))
    endmap = {e["attempt_id"]: e for e in evs if e.get("event") == "attempt_end" and e.get("status") in ATTEMPT_END_STATUSES}
    st = None
    for b in att:
        e = endmap.get(b["attempt_id"])
        if e and e["status"] in ("COMPLETED", "GUARD_FIRED", "FAILED"):
            st = e["status"]; break
    if st is None and att:
        st = endmap[att[-1]["attempt_id"]]["status"] if att[-1]["attempt_id"] in endmap else "RUNNING"
    unit_status[uid] = st
out["unit_status_counts"] = dict(Counter(unit_status.values()))
out["units_total"] = len(unit_status)

# expected 93 units
plan = v2.build_plan_v2(json.loads((V2OUT/"preregistration.json").read_text()),
                        json.loads((V2OUT/"seed_manifest.json").read_text()))
units = v2.build_units_v2(plan)
expected_ids = {u["unit_id"] for u in units}
ck("expected_93_units", len(expected_ids) == 93, len(expected_ids))
out["units_never_begun"] = sorted(expected_ids - set(unit_status))
ck("all_93_have_status", not out["units_never_begun"], f"{len(out['units_never_begun'])} never begun")

# per-family status + verdict
fam = defaultdict(Counter)
verdict = defaultdict(Counter)
for uid, st in unit_status.items():
    f = uid.split("-seed")[0] if "-seed" in uid else "acq-rep"
    fam[f][st] += 1
    # find outcome verdict from its end
    for e in ends:
        if e["unit_id"] == uid:
            v = (e.get("outcome") or {}).get("verdict")
            if v: verdict[f][v] += 1
out["family_status"] = {f: dict(c) for f, c in fam.items()}
out["family_verdicts"] = {f: dict(c) for f, c in verdict.items()}

# ---- frozen package + v1 + authorization ----
pf = v2.preflight_v2(V2OUT/"preregistration.json", None, V2OUT/"seed_manifest.json", V2OUT/"FROZEN_PROTOCOL_MANIFEST.json")
ck("preflight_v2_28_28", pf["ok"] and len(pf["checks"]) == 28, f"ok={pf['ok']} n={len(pf['checks'])}")
man = json.loads((V2OUT/"FROZEN_PROTOCOL_MANIFEST.json").read_text())
ck("v2_pinned_unchanged", all(sha256_file(REPO/f) == e for f, e in man["pinned_file_sha256"].items()))
v1man = json.loads((REPO/"results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json").read_text())
ck("v1_package_immutable", all(sha256_file(REPO/f) == e for f, e in v1man["pinned_file_sha256"].items()))
auth = verify_authorization(REPO/"authorization/gate2_v2_authorization_2026-11-13.json",
                            runner_sha, pf["prereg_sha256"], pf["seeds_sha256"], pf["manifest"], frozen_outdir=V2OUT)
ck("authorization_record_valid", auth["ok"], auth.get("permitted_scope"))

# results header provenance + lock
res = json.loads((EXEC/"stage3_results_v2.json").read_text())
ck("results_header_runner_sha", res.get("runner_sha256") == runner_sha)
ck("results_header_protocol_hashes",
   res.get("protocol_sha256") == pf["prereg_sha256"] and res.get("seed_manifest_sha256") == pf["seeds_sha256"])
ck("results_lock_namespace", res.get("lock", {}).get("namespace") ==
   __import__("src.m1.stage3_lock", fromlist=["namespace_id"]).namespace_id(
       "M1-STAGE3-GATE2", pf["prereg_sha256"], pf["seeds_sha256"]))

# ---- criteria recomputation (raw counts + CP CIs), frozen acceptance strings ----
def ci(k, n):
    return clopper_pearson(k, n) if n else (None, None)
def cnt(f, status="COMPLETED", verd=None):
    n = 0
    for uid, st in unit_status.items():
        f2 = uid.split("-seed")[0] if "-seed" in uid else "acq-rep"
        if f2 != f: continue
        if st != status: continue
        if verd is not None:
            ok = False
            for e in ends:
                if e["unit_id"] == uid and (e.get("outcome") or {}).get("verdict") in verd:
                    ok = True
            if not ok: continue
        n += 1
    return n

acq_total = sum(1 for u in expected_ids if u.startswith("acq-rep"))
acq_ok = sum(1 for uid, st in unit_status.items() if uid.startswith("acq-rep") and st == "COMPLETED"
             and any((e.get("outcome") or {}).get("acquisition_ok") for e in ends if e["unit_id"] == uid))
crit = {}
crit["A_acq"] = {"ok": acq_ok, "n": acq_total, "ci": ci(acq_ok, acq_total)}
crit["A_t1t2_ok"] = {"ok": cnt("t1t2", "COMPLETED", ("t2_ok",)), "n": 5, "ci": ci(cnt("t1t2", "COMPLETED", ("t2_ok",)), 5)}
crit["A_mem_disabled_pass"] = {"n": 5, "count_objective_complete": sum(
    1 for uid, st in unit_status.items() if uid.startswith("t1t2-memory-disabled")
    and any((e.get("outcome") or {}).get("t2", {}).get("objective_complete") for e in ends if e["unit_id"] == uid))}
crit["A_shuffled_accepted"] = {"n": 5, "count_accepted": cnt("t1t2-shuffled-cue", "COMPLETED", ("SHUFFLED_CUE_ACCEPTED",))}
crit["B_chain_ok"] = {"ok": cnt("chain", "COMPLETED", ("ok",)), "n": 5, "ci": ci(cnt("chain", "COMPLETED", ("ok",)), 5)}
crit["B_perturb_ok"] = {"ok": cnt("perturbation", "COMPLETED", ("ok",)), "n": 5, "ci": ci(cnt("perturbation", "COMPLETED", ("ok",)), 5)}
crit["C_obstacle_ok"] = {"ok": cnt("obstacle", "COMPLETED", ("ok",)), "n": 5, "ci": ci(cnt("obstacle", "COMPLETED", ("ok",)), 5)}
crit["C_planning_disabled_fail"] = {"n": 5, "count_failed": sum(1 for uid, st in unit_status.items()
    if uid.startswith("planning-disabled") and st == "FAILED")}
crit["D_learning_disabled_control"] = {"n": 5, "verdicts": dict(verdict.get("learning-disabled", {}))}
crit["E_resume_twin_ok"] = {"ok": cnt("resume-twin", "COMPLETED", ("ok",)), "n": 5}
crit["E_restart_control_fail"] = {"n": 5, "verdicts": dict(verdict.get("restart-from-scratch", {}))}
crit["E_impossible"] = {"n": 5, "verdicts": dict(verdict.get("impossible", {}))}
crit["E2E_e2e_ok"] = {"ok": cnt("e2e", "COMPLETED", ("ok",)), "n": 5}
out["criteria_raw"] = crit
out["guard_fired_units"] = sorted(u for u, s in unit_status.items() if s == "GUARD_FIRED")
out["failed_units"] = sorted(u for u, s in unit_status.items() if s == "FAILED")
out["excluded_units"] = sorted(u for u, s in unit_status.items() if s == "EXCLUDED")

Path("audit").mkdir(exist_ok=True)
Path("audit/v2_audit_results.json").write_text(json.dumps(out, indent=1, default=str)[:200000])
print(json.dumps({k: v for k, v in out.items() if k in (
    "unit_status_counts", "units_total", "units_never_begun", "family_status",
    "family_verdicts", "guard_fired_units", "failed_units", "invalid_attempt_ends", "criteria_raw")},
    indent=1, default=str))
print("CHECKS:", [(c["check"], c["ok"]) for c in out["checks"]])
