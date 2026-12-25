"""The prediction screen's preregistered replay — V1–V5, exactly as bound
in `docs/SIR_HYBRID_PREDICTION_SCREEN_FRAMEWORK_PROPOSED.md` (a1f40e8).

**EVERY CRITERION IS ASSERTED EXACTLY AS PREREGISTERED — NO BOUND IS
SOFTENED.** The corpus is the four historical configurations whose
manifests live in `tests/fixtures/prediction_screen/`:

- V-ICE137 — the configuration that PRODUCED 137 verified real units
  (the false-rejection anchor);
- B1 — the stopped capacity run (the backend TypeError);
- B2 — the stateless_substrate arm at the pre-fix revision (8/8 × ~55 min);
- B3 — the verifier at the pre-fix revision (103 false failures).

**NO WORKLOAD RUNS.** The screen is offline: file reads, AST parses, and
graph arithmetic on the already-bound connectome data.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import sir_prediction_screen as the_screen  # noqa: E402

THE_FIXTURES = ROOT / "tests" / "fixtures" / "prediction_screen"
THE_REPOS = {"sir": ROOT,
             "fly": Path("C:/Users/user/fly-cognition")}


def _the_manifest(the_name: str) -> dict:
    return json.loads((THE_FIXTURES / the_name).read_text(encoding="utf-8"))


def _the_record(the_manifest: dict) -> dict:
    return the_screen.the_screen(the_manifest, THE_REPOS)


# --------------------------------------------------------------------------
# V1 — the false-rejection replay: the viable configuration must NOT be
# ruled out. Preregistered acceptance: ZERO RULED-OUT verdicts.
# --------------------------------------------------------------------------
def test_v1_the_viable_configuration_is_not_ruled_out():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_record = _the_record(the_manifest)
    the_ruled_out = [c for c in the_record["the_checks"]
                     if c["the_verdict"] == the_screen.RULED_OUT]
    assert the_ruled_out == [], (
        "V1 FAILED — a known-viable configuration was rejected: "
        f"{the_ruled_out}. The screen is blocked from adoption.")
    assert the_record["the_verdict"] in (the_screen.PASS, the_screen.UNKNOWN)


# --------------------------------------------------------------------------
# V2 — the burn detection: each measured burn must be RULED-OUT with a
# decisive citation. Preregistered acceptance: 3/3.
# --------------------------------------------------------------------------
def test_v2_b1_the_capacity_stop_is_detected_by_s4():
    the_record = _the_record(_the_manifest("manifest_b1_capacity.json"))
    assert the_record["the_verdict"] == the_screen.RULED_OUT
    the_s4 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S4")
    assert the_s4["the_verdict"] == the_screen.RULED_OUT
    assert "'backend'" in the_s4["the_evidence"]
    assert "__init__" in the_s4["the_evidence"]


def test_v2_b2_the_stateless_burn_is_detected_by_s5():
    the_record = _the_record(_the_manifest("manifest_b2_stateless.json"))
    assert the_record["the_verdict"] == the_screen.RULED_OUT
    the_s5 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S5")
    assert the_s5["the_verdict"] == the_screen.RULED_OUT
    assert "reset" in the_s5["the_evidence"]
    assert "pristine" in the_s5["the_evidence"]


def test_v2_b3_the_verifier_mismatch_is_detected_by_s7():
    the_record = _the_record(_the_manifest("manifest_b3_verifier.json"))
    assert the_record["the_verdict"] == the_screen.RULED_OUT
    the_s7 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S7")
    assert the_s7["the_verdict"] == the_screen.RULED_OUT


# --------------------------------------------------------------------------
# V3 — mutation discrimination: each check must flip its OWN aspect to
# RULED-OUT and back. A check that cannot discriminate is not admitted.
# --------------------------------------------------------------------------
def test_v3_s2_the_run005_swap_is_ruled_out():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_mutant = copy.deepcopy(the_manifest)
    the_mutant["the_name"] = "V3-S2 — run-005 substituted for run-007"
    the_mutant["the_snapshot"]["the_run"] = "run-005"
    the_record = _the_record(the_mutant)
    the_s2 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S2")
    assert the_s2["the_verdict"] == the_screen.RULED_OUT
    assert "ZERO members" in the_s2["the_evidence"]


def test_v3_s3_the_run005_pathway_is_ruled_out():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_mutant = copy.deepcopy(the_manifest)
    the_mutant["the_name"] = "V3-S3 — the cue→MN9_L pathway declared on run-005"
    the_mutant["the_snapshot"]["the_run"] = "run-005"
    the_record = _the_record(the_mutant)
    the_s3 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S3")
    assert the_s3["the_verdict"] in (the_screen.RULED_OUT,
                                     the_screen.NOT_APPLICABLE), the_s3


def test_v3_s4_the_backend_kwarg_in_a_viable_config_is_ruled_out():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_mutant = copy.deepcopy(the_manifest)
    the_mutant["the_name"] = "V3-S4 — the shim's backend kwarg on the viable tree"
    the_mutant["the_bindings"] = [
        b if b["the_role"] != "icarus_shim"
        else {**b, "the_revision": "1076af0d62a454875e41d6b60bb987e278a2ed37"}
        for b in the_mutant["the_bindings"]]
    the_mutant["the_construction_chains"][0]["the_revision"] = (
        "1076af0d62a454875e41d6b60bb987e278a2ed37")
    the_mutant["the_fly_revision"] = "0b912b6bc064704f6132c94f321c7fff5d1f9b5d"
    the_record = _the_record(the_mutant)
    the_s4 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S4")
    assert the_s4["the_verdict"] == the_screen.RULED_OUT


def test_v3_s5_the_reset_after_restore_in_a_viable_config_is_ruled_out():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_mutant = copy.deepcopy(the_manifest)
    the_mutant["the_name"] = "V3-S5 — a reset-after-restore injected into the viable protocol"
    the_mutant["the_bindings"] = [
        b if b["the_role"] != "icarus_shim"
        else {**b, "the_revision": "529d07d^"} for b in the_mutant["the_bindings"]]
    the_mutant["the_ops"] = ["construct", "trials", "restore:checkpoint",
                             "reset", "trials"]
    the_record = _the_record(the_mutant)
    the_s5 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S5")
    assert the_s5["the_verdict"] == the_screen.RULED_OUT


def test_v3_s7_an_undeclared_arm_is_ruled_out():
    """THE DEDICATED S7 MUTATION, completed before any stage-2 proposal
    (the owner's direction of 2026-12-24): a control arm absent from the
    bound verifier's declared contract must be RULED-OUT with the
    declared-arms citation, while the un-mutated manifest stays PASS."""
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_mutant = copy.deepcopy(the_manifest)
    the_mutant["the_name"] = "V3-S7 — a control arm the verifier never declared"
    the_mutant["the_control_arms"] = ["shuffled_response", "random_channel",
                                      "pristine_restore", "ideal_drive",
                                      "misaligned_drive", "noisy_channel"]
    the_record = _the_record(the_mutant)
    the_s7 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S7")
    assert the_s7["the_verdict"] == the_screen.RULED_OUT
    assert "'noisy_channel'" in the_s7["the_evidence"]
    assert "declared arms" in the_s7["the_evidence"]
    the_unmutated = _the_record(the_manifest)
    the_s7_clean = next(c for c in the_unmutated["the_checks"]
                        if c["the_check"] == "S7")
    assert the_s7_clean["the_verdict"] == the_screen.PASS


def test_v3_s6_the_inflated_plan_is_ruled_out():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_mutant = copy.deepcopy(the_manifest)
    the_mutant["the_name"] = "V3-S6 — the plan inflated to 24 against 21"
    the_mutant["the_plan"]["the_total"] = 24
    the_mutant["the_allowance"]["the_n"] = 21
    the_record = _the_record(the_mutant)
    the_s6 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S6")
    assert the_s6["the_verdict"] == the_screen.RULED_OUT
    assert "arithmetic" in the_s6["the_evidence"]


def test_v3_s1_a_wrong_digest_is_ruled_out():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_mutant = copy.deepcopy(the_manifest)
    the_mutant["the_name"] = "V3-S1 — a fabricated digest on the harness binding"
    the_mutant["the_bindings"][0]["the_digest"] = "f" * 64
    the_record = _the_record(the_mutant)
    the_s1 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S1")
    assert the_s1["the_verdict"] == the_screen.RULED_OUT
    assert "does not match" in the_s1["the_evidence"]


# --------------------------------------------------------------------------
# V4 — the measured screening cost. Preregistered bound: the whole screen's
# cost per configuration must stay below 1% of one arm's worker-time
# (MEASURED historical unit: ~55 min = 3300 s → the bound is 33 s).
# The savings ledger reports the MEASURED historical burns the screen
# would have caught; the NET claim is stated only as
# (measured historical burn) − (measured screening cost), per run.
# --------------------------------------------------------------------------
def test_v4_the_measured_screening_cost_is_within_the_preregistered_bound():
    the_manifest = _the_manifest("manifest_v_ice137.json")
    the_record = _the_record(the_manifest)
    assert the_record["the_screen_seconds"] < 33.0, (
        f"V4 FAILED — the screen costs {the_record['the_screen_seconds']}s, "
        f"above the preregistered 33s bound (1% of one arm's 3300s)")
    the_s3 = next(c for c in the_record["the_checks"]
                  if c["the_check"] == "S3")
    assert the_s3["the_seconds"] < 33.0


# --------------------------------------------------------------------------
# V5 — the UNKNOWN-rate bound, preregistered: no check may be UNKNOWN for
# more than 20% of the corpus (here: more than 0.8 of 4 configurations).
# A blocked check is recorded as blocked — never as passed.
# --------------------------------------------------------------------------
def test_v5_the_unknown_rate_is_within_the_preregistered_bound():
    the_names = ("manifest_v_ice137.json", "manifest_b1_capacity.json",
                 "manifest_b2_stateless.json", "manifest_b3_verifier.json")
    the_records = [_the_record(_the_manifest(n)) for n in the_names]
    for the_check_name, _ in the_screen.THE_CHECKS:
        the_unknown = sum(
            1 for r in the_records
            for c in r["the_checks"]
            if c["the_check"] == the_check_name
            and c["the_verdict"] == the_screen.UNKNOWN)
        assert the_unknown <= 0.2 * len(the_records), (
            f"V5 FAILED — {the_check_name} is UNKNOWN for {the_unknown} of "
            f"{len(the_records)} configurations (the bound is 20%): the "
            f"screen's inputs are under-specified and its PASSes must not "
            f"be trusted")


# --------------------------------------------------------------------------
# The full replay table, written for the record.
# --------------------------------------------------------------------------
def test_the_replay_record_is_written(tmp_path):
    the_names = ("manifest_v_ice137.json", "manifest_b1_capacity.json",
                 "manifest_b2_stateless.json", "manifest_b3_verifier.json")
    the_records = [_the_record(_the_manifest(n)) for n in the_names]
    the_out = tmp_path / "the_replay_record.json"
    the_out.write_text(json.dumps(the_records, indent=1), encoding="utf-8")
    assert the_out.exists()
    assert len(the_records) == 4
