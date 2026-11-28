"""Determine the CONSEQUENCE of the plan_changed wiring for V4's question.

V4's question: "Can the integrated system restore its running cognitive state and
continue the task without changing the resulting behaviour or violating subsystem
lifecycle constraints?"

Which endpoints actually measure THAT question, vs. which measure other criteria?
"""
import sys, json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(REPO/"src"))
from m1 import stage3_matrix_v2 as v2

# The 7 endpoints gating fam=="e2e" (stage3_matrix_v2.py:1194-1197)
GATE = ("complete", "retrieved", "acquisition_ok_in_unit",
        "plan_changed_after_perturbation", "obstacle_replanned",
        "boundary_resumed_complete", "journal_chain_valid")

# Which endpoint corresponds to which V4 question clause?
MAP = {
  "restore running cognitive state + continue task": ["boundary_resumed_complete", "complete"],
  "without changing the resulting behaviour":         ["plan_changed_after_perturbation", "obstacle_replanned"],
  "without violating subsystem lifecycle constraints": ["journal_chain_valid", "retrieved", "acquisition_ok_in_unit"],
}

print("=== AU. THE V4 QUESTION vs THE FROZEN e2e GATE ===")
print("  frozen e2e gate (all 7 must be True for ok):")
for k in GATE: print("     -", k)
print("\n  mapping to the V4 question:")
for clause, eps in MAP.items():
    print(f"     {clause:48s} -> {eps}")
print("""
  KEY OBSERVATION:
   'plan_changed_after_perturbation' and 'obstacle_replanned' are criterion-B/C
   endpoints (perturbation response, obstacle replanning) — they are NOT restore
   endpoints. The V4 question's 'without changing the resulting behaviour' is
   operationalised by the frozen gate as those two B/C endpoints.

   'plan_changed_after_perturbation' is READ FROM THE RESTORED EPISODE (episode 2),
   WHICH IS NEVER RUN WITH perturb=True. It is therefore STRUCTURALLY FALSE.
   'obstacle_replanned' requires 1 <= replans <= 3, and the known v2 C failure
   (documented in docs/M1_STAGE3_V3_R2_BC_FAILURE_INVESTIGATION.md) is that
   replans==0 in 5/5 obstacle units.

   => The e2e arm's `ok` gate CANNOT be satisfied even if the restore defect is
      perfectly fixed. All 5 `e2e` units will record FAILED (verdict "fail"),
      for reasons unrelated to the restore question.
""")

print("=== AV. What the e2e arm WOULD still record (the restore evidence) ===")
print("""  Even when ok=False, `out["endpoints"]` is persisted in the ledger outcome,
  and `out["episode"]` carries objective_complete/state_hash/replans/
  repeated_successful_actions/journal_chain_valid. The V4-specific restore
  evidence (boundary_resumed_complete, complete, retrieved,
  acquisition_ok_in_unit, journal_chain_valid) IS therefore captured and
  independently readable from the raw ledger, even though the frozen
  all-of-7 gate returns False.

  => V4 can still answer its narrow question from the recorded endpoints, but
     the frozen UNIT STATUS will be FAILED for all 5 e2e units, and the frozen
     `end_to_end.acceptance` (>=4/5 seeds, primary beats comparisons) will
     read as FAIL. The verdict must be derived from the endpoints, not the
     unit status. NOTE: no V4 verdict-analysis script is pinned in the V4
     manifest, so this derivation is not yet frozen.
""")

print("=== AW. e2e-icarus-only arm: the OTHER comparison arm ===")
print("""  For fam != 'e2e' the ok rule is `ok = not endpoints["complete"]`
  (stage3_matrix_v2.py:1199-1200): a comparison arm must NOT complete the
  integrated run. e2e-icarus-only has ALS OFF (als_on = arm not in
  ('-icarus-only','-stateless') -> False) and Icarus ON, so it exercises the
  Icarus restore path and should NOT complete -> ok=True -> COMPLETED.
  Its verdict is therefore expected to be satisfiable after the fix.

  This is consistent with V3, where e2e-icarus-only was GUARD_FIRED 5/5 for
  the restore defect (so its 'not complete' was accidental, not measured).
""")

print("=== AX. Does the carried-forward e2e-als-only/e2e-stateless evidence still support")
print("       the E2E 'primary beats comparisons' clause after V4? ===")
print("""  V3 carried forward: e2e-als-only 5/5 COMPLETED, e2e-stateless 5/5 COMPLETED.
  In V3's analysis (scripts/stage3_v3_verdict_analysis.py:98) a comparison arm
  counts as 'complete' when its endpoints.complete is True. For the comparison
  arms the frozen rule is ok = NOT complete, so a COMPLETED comparison arm has
  endpoints.complete == False -> it does NOT beat the primary. Good: the
  carried-forward evidence is consistent with 'primary beats comparisons'.
""")
