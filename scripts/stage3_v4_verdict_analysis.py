"""M1 Stage 3 V4 — verdict analysis from the recorded execution evidence.

READ-ONLY: this script reads the V4 execution evidence and the frozen V4
preregistration and PRINTS the verdict. It writes nothing.

WHY THE VERDICT IS DERIVED FROM ENDPOINTS, NOT FROM UNIT STATUS
-----------------------------------------------------------------
The frozen V3 machinery (``src/m1/stage3_matrix_v2.py``, v3-pinned and
byte-identical to its frozen hash) computes the ``e2e`` arm's acceptance as
``all(endpoints[k])`` over seven keys, one of which is
``plan_changed_after_perturbation``. That key is read from the SECOND episode
(the restored one), which ``run_task_unit_v2`` invokes WITHOUT ``perturb=True``
(stage3_matrix_v2.py:1169). ``pre_plan``/``post_plan`` are only assigned inside
``if perturb and ...`` (:817) / ``if perturbed and ...`` (:824), so
``score["plan_changed"]`` is always False in that episode and
``plan_changed_after_perturbation`` is therefore ALWAYS False. The ``e2e`` arm
can consequently never record COMPLETED, whatever the restore fix does.

This is a PRE-EXISTING defect in the frozen machinery, invisible in V3 because
all five ``e2e`` units terminated GUARD_FIRED before the endpoints block was
reached. It is NOT introduced by the R1 remediation and it is NOT repaired here:
the frozen protocol and its acceptance criteria are carried forward UNCHANGED.

THE CONSEQUENCE for interpretation
---------------------------------
The V4 unit STATUS for the primary ``e2e`` arm is not a verdict on the restore
question. The verdict must be derived from the recorded ``endpoints`` block,
specifically the restore-relevant endpoints:
  * ``complete``                — the restored episode reached the objective
  * ``boundary_resumed_complete`` — the restored episode completed WITHOUT
                                   repeating an already-completed action
  * ``retrieved``               — the acquired cue was retrieved above 41.5 Hz
                                   with a registered association
  * ``acquisition_ok_in_unit``  — the in-unit T1 acquisition satisfied its
                                   frozen acceptance
  * ``journal_chain_valid``     — the evidence chain is intact
These are exactly the endpoints that bear on "can the integrated system restore
its running cognitive state and continue the task without changing the resulting
behaviour or violating subsystem lifecycle constraints?".

V4 STILL CANNOT establish criterion E (continuity): the resume twins are not
re-run, so V3's E FAIL stands. V4 still cannot qualify M1 on its own.

Usage: python scripts/stage3_v4_verdict_analysis.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V4 = ROOT / "results" / "m1_stage3_v4"
EXEC = V4 / "execution"

#: The endpoints that bear directly on the restore question.
RESTORE_RELEVANT = ("complete", "boundary_resumed_complete", "retrieved",
                    "acquisition_ok_in_unit", "journal_chain_valid")

#: The endpoints that the frozen ``e2e`` gate requires but which are STRUCTURALLY
#: unsatisfiable in the restored episode (see the module docstring).
STRUCTURALLY_UNSATISFIABLE = ("plan_changed_after_perturbation",)


def load(p: Path):
    return json.loads(p.read_text())


def main() -> int:
    prereg = load(V4 / "preregistration.json")
    units = load(EXEC / "units.json")
    units = units.get("units", units)

    new_units = list(prereg["scope"]["new_units"])
    by_family = {}
    for uid, rec in units.items():
        by_family.setdefault(uid.rsplit("-seed", 1)[0], []).append((uid, rec))

    report = {
        "record": "V4_VERDICT_ANALYSIS",
        "protocol_id": prereg.get("protocol_id"),
        "protocol_version": prereg.get("protocol_version"),
        "derivation": "endpoints-block (the unit status is NOT the restore verdict; "
                      "the frozen e2e gate includes a structurally unsatisfiable endpoint)",
        "status_counts": {},
        "families": {},
        "restore_verdict": {},
        "m1_verdict": "M1 NOT QUALIFIED",
        "sir_maturity": "Level 1",
        "cannot_establish": list(prereg["scope"]["evidence_classes"]["not_established_by_v4"]),
        "known_limitations": list(
            prereg["scope"]["evidence_classes"].get("known_limitations_carried_into_v4", [])),
    }

    all_status = Counter()
    for fam, items in sorted(by_family.items()):
        statuses = Counter(rec.get("status") for _, rec in items)
        all_status.update(statuses)
        fam_report = {"n": len(items), "status_counts": dict(statuses), "units": {}}
        for uid, rec in sorted(items):
            endpoints = (rec.get("outcome") or {}).get("endpoints") \
                or rec.get("endpoints") or {}
            entry = {
                "status": rec.get("status"),
                "endpoints": endpoints,
                "restore_relevant_endpoints": {k: endpoints.get(k) for k in RESTORE_RELEVANT},
                "structurally_unsatisfiable": {
                    k: endpoints.get(k) for k in STRUCTURALLY_UNSATISFIABLE},
            }
            if fam == "e2e" and endpoints:
                entry["restore_verdict"] = (
                    "restore_path_satisfied" if all(
                        endpoints.get(k) for k in RESTORE_RELEVANT) else
                    "restore_path_not_satisfied")
            fam_report["units"][uid] = entry
        report["families"][fam] = fam_report
    report["status_counts"] = dict(all_status)

    # ---- the restore verdict for the primary arm -----------------------------
    primary = report["families"].get("e2e", {}).get("units", {})
    if primary:
        satisfied = [u for u, e in primary.items() if e.get("restore_verdict") == "restore_path_satisfied"]
        report["restore_verdict"] = {
            "primary_family": "e2e",
            "n_units": len(primary),
            "n_restore_path_satisfied": len(satisfied),
            "satisfied_units": sorted(satisfied),
            "criterion": "the restored episode completed the objective, did not repeat a "
                         "completed action, the acquired cue was retrieved above the frozen "
                         "41.5 Hz threshold with a registered association, the in-unit "
                         "acquisition met its frozen acceptance, and the journal chain is valid",
        }
        report["restore_verdict"]["resolved"] = len(satisfied) == len(primary)
        if not report["restore_verdict"]["resolved"]:
            report["restore_verdict"]["not_satisfied"] = sorted(
                u for u in primary if u not in satisfied)

    # ---- the comparison arm --------------------------------------------------
    comp = report["families"].get("e2e-icarus-only", {}).get("units", {})
    if comp:
        report["comparison_arm"] = {
            "family": "e2e-icarus-only",
            "n_units": len(comp),
            "n_completed": sum(1 for e in comp.values() if e.get("status") == "COMPLETED"),
            "note": "a comparison arm must NOT complete the integrated run; COMPLETED here "
                    "means the arm correctly did not complete the objective",
        }

    # ---- the structural gate, stated explicitly -------------------------------
    report["structural_gate_caveat"] = {
        "finding": "the frozen e2e acceptance gate includes plan_changed_after_perturbation, "
                   "which is read from the restored episode that runs without perturb=True; "
                   "it is therefore always False and the e2e arm can never record COMPLETED",
        "source": "src/m1/stage3_matrix_v2.py:1169 (episode 2 without perturb) vs :817/:824 "
                  "(pre_plan/post_plan assigned only under perturb) and :1195 (the all() gate)",
        "pre_existing": True,
        "introduced_by_R1": False,
        "repaired": False,
        "consequence": "the primary arm's unit status is not a verdict on the restore "
                       "question; the verdict is the restore-relevant endpoints block",
    }
    print(json.dumps(report, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
