"""Validation of the SLIC-R5 Stage B1 implementation.

These tests validate the B1 ARTEFACTS: that the executor and the analyser are
fail-closed, that every refusal path holds, that no experimental measurement was
performed, that the Stage B2 request is still unsigned and unresolved, and that
the Stage A construction defect is detected and quantified rather than hidden.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

B1_DIR = SIR / "results/slic_r5_stage_b1"
AUTH = SIR / "authorization/slic_r5_stage_b1_implementation_2026-11-25.json"
B2_REQUEST = SIR / "docs/SLIC_R5_STAGE_B2_EXECUTION_AUTHORIZATION_REQUEST.json"
EXECUTOR = SIR / "prototypes/reasoning/slic_r5_executor.py"
ANALYSER = SIR / "prototypes/reasoning/slic_r5_analyser.py"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def test_b01_authorization_separates_implementation_from_execution():
    record = load(AUTH)
    assert record["implementation_authorized"] is True
    assert record["validation_execution_authorized"] is True
    for key in ("execution_authorized", "experiment_execution_authorized",
                "experimental_execution_authorized", "label_access_authorized",
                "production_change_authorized", "inference_semantics_change_authorized",
                "b2_execution_authorized"):
        assert record[key] is False, f"{key} must remain false"


def test_b02_the_binding_correction_is_recorded_with_the_owner_confirmation():
    record = load(AUTH)
    correction = record["binding_correction"]
    assert correction["status"] == "OWNER-CONFIRMED"
    assert correction["confirmed_by"] == "owner"
    assert correction["digest_in_the_prepared_request"] != correction["corrected_digest"]
    for rel, digest_value in record["bindings"].items():
        assert sha256(SIR / rel) == digest_value, rel


def test_b03_every_bound_digest_matches_the_live_files():
    record = load(AUTH)
    assert record["bindings"], "the grant must bind artefacts"
    for rel, digest_value in record["bindings"].items():
        assert (SIR / rel).exists(), rel
        assert sha256(SIR / rel) == digest_value, rel
    # the B1 implementation freeze is the PRODUCT of this grant and is bound BY the
    # freeze, never the other way round
    assert "results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json" not in record["bindings"]


def test_b04_the_executor_refuses_the_experimental_population_under_the_b1_grant():
    result = subprocess.run(
        [sys.executable, str(EXECUTOR), "--authorization", str(AUTH), "--population", "experimental",
         "--outdir", str(B1_DIR / "refuse_experimental_test")],
        capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 2
    assert "experimental_population_not_authorized" in result.stdout
    assert not (B1_DIR / "refuse_experimental_test").exists()


def test_b05_the_executor_refuses_without_an_authorization():
    result = subprocess.run(
        [sys.executable, str(EXECUTOR), "--population", "validation",
         "--outdir", str(B1_DIR / "refuse_no_auth_test")],
        capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 2
    assert "REFUSED" in result.stdout


def test_b06_the_executor_refuses_a_tampered_authorization():
    tampered = B1_DIR / "tampered_test.json"
    record = load(AUTH)
    record["bindings"] = dict(record["bindings"])
    first = sorted(record["bindings"])[0]
    record["bindings"][first] = "0" * 64
    tampered.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(EXECUTOR), "--authorization", str(tampered), "--population", "validation",
         "--outdir", str(B1_DIR / "refuse_tampered_test")],
        capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 2
    assert "binding_digest_mismatch" in result.stdout


def test_b07_the_executor_refuses_to_overwrite_an_existing_directory():
    existing = B1_DIR / "existing_test"
    existing.mkdir(parents=True, exist_ok=True)
    (existing / "stale.txt").write_text("stale\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(EXECUTOR), "--authorization", str(AUTH), "--population", "validation",
         "--outdir", str(existing)],
        capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 2
    assert "output_directory_exists" in result.stdout


def test_b08_the_analyser_refuses_without_a_binding_and_on_a_wrong_digest():
    run_dir = B1_DIR / "validation_run"
    result = subprocess.run([sys.executable, str(ANALYSER), "--rundir", str(run_dir)],
                            capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 2 and "implementation_binding_absent" in result.stdout
    result = subprocess.run(
        [sys.executable, str(ANALYSER), "--rundir", str(run_dir), "--implementation-digest", "0" * 64],
        capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 2 and "implementation_digest_mismatch" in result.stdout


def test_b09_no_experimental_measurement_was_performed():
    report = load(B1_DIR / "B1_VALIDATION_REPORT.json")
    assert report["experimental_measurement_performed"] is False
    assert report["labels_read"] is False
    assert report["production_state_modified"] is False
    assert report["validation_population"]["is_the_experimental_population"] is False
    for rel in ["results/slic_r5_run", "results/slic_r5_run_2", "results/slic_r5_run_3"]:
        assert not (SIR / rel).exists(), rel


def test_b10_every_refusal_path_passed():
    report = load(B1_DIR / "B1_VALIDATION_REPORT.json")
    assert report["refusal_tests"]
    for test_case in report["refusal_tests"]:
        assert test_case["pass"], test_case["test"]
    assert len(report["refusal_tests"]) == 6


def test_b11_the_construction_reproduction_gate_passed():
    log = load(B1_DIR / "validation_run/execution_log.json")
    assert log["construction_reproduced"] is True
    assert log["labels_read"] is False
    assert log["production_state_modified"] is False


def test_b12_the_ledger_covers_every_candidate_exactly_once():
    admission = load(B1_DIR / "validation_run/admission_arm.json")["answers"]
    ledger = load(B1_DIR / "validation_run/ledger.json")
    assert ledger["chain_valid"] is True
    assert sorted(record["candidate_id"] for record in admission) == \
        sorted(record["candidate_id"] for record in ledger["records"])


def test_b13_the_corrected_construction_carries_no_defect():
    analysis = load(B1_DIR / "validation_run/analysis.json")
    assert analysis["verdict"] == "ADMISSION_INCOMPLETE"
    assert analysis["evidence_integrity_failures"] == []
    assert analysis["construction_provenance_unexpected_mismatches"] == 0
    assert analysis["construction_context_id_collisions"] == []
    assert analysis["construction_provenance_designed_mismatches"] > 0


def test_b14_the_defect_impact_is_zero_on_the_experimental_population():
    impact = load(B1_DIR / "STAGE_A_DEFECT_IMPACT.json")
    experimental = impact["experimental_population"]
    assert experimental["n_candidates"] == 2992
    assert experimental["D1_provenance_records_that_cannot_match"] == 0
    assert experimental["D2_colliding_context_ids"] == 0
    # the 203 deliberately forged-origin fixtures still mismatch, by design
    assert experimental["D1_designed_fixture_mismatches"] == 203


def test_b15_h1_false_admissions_are_zero_and_the_threshold_is_reported_as_not_evaluable():
    analysis = load(B1_DIR / "validation_run/analysis.json")
    h1 = analysis["endpoints"]["H1_SELECTIVE_ADMISSION"]
    assert h1["false_admissions_total"] == 0
    assert h1["false_admission_component"] is True
    assert h1["true_admission_threshold_evaluable"] is False
    assert h1["status"] == "NOT_EVALUABLE_AT_THIS_POPULATION_SIZE"
    assert h1["minimum_n_for_the_threshold"] == 35


def test_b16_the_other_endpoints_pass_on_the_validation_population():
    analysis = load(B1_DIR / "validation_run/analysis.json")
    for name in ("H2_SOUND_RECOVERY", "H3_NON_INTERFERENCE", "H4_GATE_NECESSITY"):
        assert analysis["endpoints"][name]["pass"] is True, name


def test_b17_the_stage_b2_request_is_unsigned_unflagged_and_unresolved():
    request = load(B2_REQUEST)
    for key, value in request["authorization_fields"].items():
        if key in ("approved_by", "approved_at", "decision_id"):
            assert value is None, key
        else:
            assert value is False, key
    for key, value in request["bindings_to_verify_immediately_before_execution"].items():
        if key.startswith("PLACEHOLDER"):
            assert value is None, key


def test_b18_the_b1_freeze_check_passes_and_reports_the_derived_readiness():
    result = subprocess.run(
        [sys.executable, str(SIR / "scripts/slic_r5_b1_freeze_check.py"), "--check"],
        capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS" in result.stdout
    assert "STAGE B2 READINESS: READY_FOR_A_STAGE_B2_AUTHORIZATION" in result.stdout


def test_b19_the_b2_gate_opens_on_the_construction_but_permission_is_still_required():
    result = subprocess.run(
        [sys.executable, str(SIR / "scripts/slic_r5_b1_freeze_check.py"), "--check",
         "--require-b2-ready"],
        capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "STAGE B2 GATE OPEN ON THE CONSTRUCTION" in result.stdout
    assert "STILL REQUIRED" in result.stdout


def test_b20_the_frozen_baselines_still_pass():
    for script in ("scripts/slic_r4_final_freeze_check.py",
                   "scripts/slic_r3_freeze_check.py"):
        result = subprocess.run([sys.executable, str(SIR / script), "--check"],
                                capture_output=True, text=True, cwd=SIR)
        assert result.returncode == 0, script


def test_b21_the_stage_a_package_is_intact_despite_its_stage_scoped_assertion():
    """The Stage A checker asserts that no executor or analyser exists: true at the
    Stage A freeze, superseded by THIS authorized Stage B1 implementation. Its package
    must still be byte-identical, and only that transition may be reported."""
    import hashlib
    manifest = json.loads((SIR / "results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json")
                          .read_text(encoding="utf-8"))
    for entry in manifest["artefacts"]:
        assert (SIR / entry["path"]).exists(), entry["path"]
        assert hashlib.sha256((SIR / entry["path"]).read_bytes()).hexdigest() == entry["sha256"], entry["path"]
    result = subprocess.run(
        [sys.executable, str(SIR / "scripts/slic_r5_stage_a_freeze_check.py"), "--check"],
        capture_output=True, text=True, cwd=SIR)
    if result.returncode == 0:
        return
    tolerated = ("prototypes/reasoning/slic_r5_executor.py",
                 "prototypes/reasoning/slic_r5_analyser.py")
    failures = [line.strip() for line in result.stdout.splitlines() if line.strip().startswith("- ")]
    assert failures
    for line in failures:
        assert any(path in line for path in tolerated), line


def test_b22_the_authorization_loader_accepts_an_execution_stage_record():
    """A Stage B2 EXECUTION grant authorizes execution and deliberately carries
    implementation_authorized false: the loader must accept it, and the population
    gate must still decide what it may touch."""
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))
    import slic_r5_executor as X
    record = {"stage": "STAGE_B2_EXECUTION", "approved_by": "owner",
              "implementation_authorized": False, "execution_authorized": True,
              "experiment_execution_authorized": True, "experimental_execution_authorized": True}
    scratch = B1_DIR / "loader_probe.json"
    scratch.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    loaded = X.load_authorization(scratch)
    assert loaded["stage"] == "STAGE_B2_EXECUTION"
    # an unsigned record is refused
    record["approved_by"] = None
    scratch.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(X.Refused) as excinfo:
        X.load_authorization(scratch)
    assert excinfo.value.reason == "authorization_unsigned"
    # a record for a non-executable stage is refused
    record["stage"] = "PROPOSAL"
    record["approved_by"] = "owner"
    scratch.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(X.Refused) as excinfo:
        X.load_authorization(scratch)
    assert excinfo.value.reason == "authorization_stage_mismatch"


def test_b23_the_population_gate_still_binds_the_execution_to_the_right_population():
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))
    import slic_r5_executor as X
    b1 = load(AUTH)
    with pytest.raises(X.Refused) as excinfo:
        X.gate_population(b1, "experimental")
    assert excinfo.value.reason == "experimental_population_not_authorized"
    b2_record = {"experiment_execution_authorized": True,
                 "experimental_execution_authorized": True,
                 "validation_execution_authorized": False}
    X.gate_population(b2_record, "experimental")  # permitted: no exception
    with pytest.raises(X.Refused) as excinfo:
        X.gate_population(b2_record, "validation")
    assert excinfo.value.reason == "validation_population_not_authorized"
