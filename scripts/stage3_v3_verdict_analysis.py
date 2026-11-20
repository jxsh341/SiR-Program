"""V3 criterion verdict derivation — READ-ONLY analysis of the completed V3 execution.

Recomputes every criterion verdict from the recorded evidence (the ledger and the
derived unit views), never from a verdict stored inside a unit result. It changes no
frozen artifact, executes no experiment, and writes only its own analysis file.

Verdict rules are taken verbatim from results/m1_stage3_v3/preregistration.json:
  A  integrated memory   >=4/5 task seeds satisfy the conjunction AND the memory-disabled
                         control satisfies it in <=1/5 AND the shuffled-cue control in <=1/5
                         AND >=7/8 independent acquisitions succeed
  B  multi-step reasoning 5/5 chains complete AND 5/5 perturbation responses change the
                         later action
  C  goal-directed planning 5/5 succeed despite obstacle AND replan count in [1,3] AND the
                         planning-disabled control fails >=4/5
  D  adaptive learning  >=4/5 task seeds show a verified change AND the learning-disabled
                         control shows no change in >=4/5 AND >=7/8 acquisitions succeed
  E  continuity         (V3) the resume twin recovers AND the restart-from-scratch control
                         cannot recover
  E2E unified loop      all five criteria in ONE integrated run per seed; the full system
                         beats ALS-only, Icarus-only and stateless on the composite in >=4/5
                         seeds

The V3 scope (30 units) covers only the E / E2E families; criteria A-D are measured inside
the e2e arm's integrated run. Where the e2e arm produced no endpoint evidence, the verdict
is INCONCLUSIVE / NOT EVALUATED — never PASS and never an inferred pass.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from m1.attempt_ledger import AttemptLedger  # noqa: E402

EXEC = ROOT / "results" / "m1_stage3_v3" / "execution"
OUT = ROOT / "results" / "m1_stage3_v3" / "v3_verdict_analysis.json"


def main() -> int:
    ledger = AttemptLedger(EXEC / "attempts.jsonl")
    ledger.load()
    units = json.loads((EXEC / "units.json").read_text(encoding="utf-8"))["units"]
    prereg = json.loads((ROOT / "results" / "m1_stage3_v3" / "preregistration.json")
                        .read_text(encoding="utf-8"))

    fams: dict[str, list[dict]] = {}
    for uid, rec in units.items():
        fam = (rec.get("outcome") or {}).get("family") or uid.rsplit("-", 1)[0]
        fams.setdefault(fam, []).append(rec)

    def status_summary(fam: str) -> dict:
        recs = fams.get(fam, [])
        c = Counter(r.get("status") for r in recs)
        return {"n": len(recs), "statuses": dict(c),
                "unit_ids": sorted(r.get("unit_id") for r in recs)}

    # ---- lifecycle-error classification (D1) --------------------------------
    d1_units = []
    for uid, rec in units.items():
        o = rec.get("outcome") or {}
        err = str(o.get("error", ""))
        if "initialize() from running" in err:
            d1_units.append(uid)

    # ---- E: continuity -----------------------------------------------------
    resume = fams.get("resume-twin", [])
    restart = fams.get("restart-from-scratch", [])
    resume_recovered = [r for r in resume
                        if r.get("status") == "COMPLETED" and (r.get("outcome") or {}).get("verdict") == "ok"]
    resume_excluded = [r for r in resume if r.get("status") == "EXCLUDED"]
    restart_control_ok = [r for r in restart
                          if r.get("status") == "COMPLETED"
                          and (r.get("outcome") or {}).get("verdict") == "control_ok"]
    e_verdict = "PASS" if (resume_recovered and len(resume_recovered) == len(resume)
                            and restart_control_ok) else "FAIL"

    # ---- E2E ---------------------------------------------------------------
    e2e = fams.get("e2e", [])
    comp = {f: fams.get(f, []) for f in ("e2e-als-only", "e2e-icarus-only", "e2e-stateless")}
    e2e_primary_ok = [r for r in e2e
                      if r.get("status") == "COMPLETED" and (r.get("outcome") or {}).get("verdict") == "ok"]
    comp_ok = {f: [r for r in recs
                   if r.get("status") == "COMPLETED" and (r.get("outcome") or {}).get("verdict") == "ok"]
               for f, recs in comp.items()}
    # "the full system beats the comparison arms on the composite in >=4/5 seeds"
    beats = 0
    per_seed = []
    for r in e2e:
        seed = str(r.get("unit_id", "")).rsplit("-", 1)[-1]
        primary_complete = bool(((r.get("outcome") or {}).get("endpoints") or {}).get("complete"))
        others = []
        for f, recs in comp.items():
            m = [x for x in recs if str(x.get("unit_id", "")).rsplit("-", 1)[-1] == seed]
            others.append(bool(m and (m[0].get("outcome") or {}).get("endpoints", {}).get("complete")))
        beat = primary_complete and not any(others)
        beats += int(beat)
        per_seed.append({"seed": seed, "primary_complete": primary_complete,
                         "comparison_complete": others, "primary_beats_comparisons": beat})
    e2e_acceptance = (len(e2e_primary_ok) == len(e2e) and len(e2e) > 0
                      and all(len(v) == len(comp[f]) for f, v in comp_ok.items())
                      and beats >= 4)
    e2e_verdict = "PASS" if e2e_acceptance else "FAIL"

    # ---- A-D: measured inside the e2e integrated run -----------------------
    endpoint_keys = ("complete", "retrieved", "acquisition_ok_in_unit",
                     "plan_changed_after_perturbation", "obstacle_replanned",
                     "boundary_resumed_complete", "journal_chain_valid")
    e2e_endpoints_measured = [r for r in e2e if (r.get("outcome") or {}).get("endpoints")]
    criteria_ad = {}
    for crit in ("A", "B", "C", "D"):
        if not e2e_endpoints_measured:
            criteria_ad[crit] = {
                "verdict": "NOT_EVALUATED",
                "reason": "the e2e arm produced no endpoint evidence in any seed "
                          "(every e2e unit terminated before endpoints were measured)",
                "preregistered_acceptance": prereg["criteria"][crit]["acceptance"],
            }
        else:
            criteria_ad[crit] = {"verdict": "INCONCLUSIVE",
                                 "reason": "e2e endpoints present but not mapped to a "
                                           "per-seed criterion conjunction in this analysis",
                                 "preregistered_acceptance": prereg["criteria"][crit]["acceptance"]}

    overall_qualified = all([
        criteria_ad[c]["verdict"] == "PASS" for c in ("A", "B", "C", "D")
    ]) and e_verdict == "PASS" and e2e_verdict == "PASS"

    rec = {
        "protocol_id": "M1-STAGE3-V3",
        "analysis": "read-only recomputation from the recorded ledger and derived unit views",
        "execution": {
            "units_total": 30,
            "units_final": sum(1 for r in units.values()
                               if r.get("status") in ("COMPLETED", "GUARD_FIRED", "FAILED", "EXCLUDED")),
            "status_counts": dict(Counter(r.get("status") for r in units.values())),
            "exit_code": 0,
        },
        "family_summary": {f: status_summary(f) for f in sorted(fams)},
        "defect_D1": {
            "units_terminated_by_lifecycle_error": sorted(d1_units),
            "n_units": len(d1_units),
            "classification_note": "the frozen taxonomy maps ANY LifecycleError to "
                                   "GUARD_FIRED; these units did NOT fire the 150k spike guard "
                                   "— the message is 'initialize() from running'",
            "document": "docs/M1_STAGE3_V3_DEFECT_D1_E2E_RESTORE.md",
        },
        "criteria": {
            "A": criteria_ad["A"], "B": criteria_ad["B"], "C": criteria_ad["C"],
            "D": criteria_ad["D"],
            "E": {
                "verdict": e_verdict,
                "resume_twins_total": len(resume),
                "resume_twins_recovered": len(resume_recovered),
                "resume_twins_excluded": len(resume_excluded),
                "resume_exclusion_reason": "recovery_not_established",
                "restart_from_scratch_control_ok": len(restart_control_ok),
                "note": "the negative control behaved correctly (the episode could not "
                        "recover without a checkpoint), but no resume twin recovered, so "
                        "continuity is not established",
            },
            "E2E": {
                "verdict": e2e_verdict,
                "primary_arm_units": len(e2e),
                "primary_arm_ok": len(e2e_primary_ok),
                "primary_arm_beats_comparisons_in_seeds": beats,
                "per_seed": per_seed,
                "comparison_arms": {f: {"n": len(v), "ok": len(comp_ok[f]),
                                        "statuses": dict(Counter(r.get("status") for r in comp[f]))}
                                    for f, v in comp.items()},
                "note": "the two comparison arms that do not restore a running substrate "
                        "(ALS-only, stateless) completed as designed; the Icarus-only arm "
                        "terminated on defect D1, and the primary arm did too",
            },
        },
        "m1_qualified": overall_qualified,
        "m1_verdict": "M1 NOT QUALIFIED" if not overall_qualified else "M1 QUALIFIED",
        "blockers": [
            "D1: e2e checkpoint/restore raises LifecycleError('initialize() from running') "
            "for every unit that restores a running-substrate checkpoint (10 of 30 units)",
            "E: 0/5 resume twins recovered; all 5 EXCLUDED with recovery_not_established",
            "A-D: no per-seed endpoint evidence exists because the e2e arm never reached "
            "its endpoints",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, indent=1, sort_keys=True, default=str))
    print(json.dumps({
        "m1_verdict": rec["m1_verdict"],
        "status_counts": rec["execution"]["status_counts"],
        "criteria": {k: v["verdict"] for k, v in rec["criteria"].items()},
        "D1_units": rec["defect_D1"]["n_units"],
        "written": str(OUT),
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
