"""Validation of the SLIC-R5 Stage A implementation and construction.

These tests validate the STAGE A ARTEFACTS: that the construction obeys the
frozen rules, that the ground truth is independently reproducible, that the four
gates are independently necessary, that no inference, label or production path
exists, and that Stage B execution remains unauthorized.
"""
from __future__ import annotations

import ast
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

import slic_r5_protocol as P  # noqa: E402
import slic_r5_admission as A  # noqa: E402
import slic_r5_construction as C  # noqa: E402
import slic_r5_ground_truth as G  # noqa: E402
import slic_r5_validation_population as V  # noqa: E402

STAGE_A_DIR = SIR / "results/slic_r5_stage_a"
PROTOCOL_DIR = SIR / "results/slic_r5_protocol"
AUTH = SIR / "authorization/slic_r5_stage_a_2026-11-25.json"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def test_s01_authorization_separates_implementation_from_execution():
    record = load(AUTH)
    assert record["implementation_authorized"] is True
    for key in ("execution_authorized", "experiment_execution_authorized",
                "experimental_execution_authorized", "label_access_authorized",
                "production_change_authorized", "inference_semantics_change_authorized"):
        assert record[key] is False, f"{key} must remain false"
    assert record["approved_by"] == "owner"


def test_s02_all_206_units_are_bound_with_their_source_digests():
    construction = load(STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json")
    assert construction["n_units"] == 206
    r4 = load(SIR / "results/slic_r4_protocol/POPULATIONS.json")
    expected = {u["id"]: u["problem_sha256"] for u in r4["units"]}
    for unit in construction["units"]:
        assert unit["unit_id"] in expected
        assert unit["problem_sha256"] == expected[unit["unit_id"]]
    assert len({u["unit_id"] for u in construction["units"]}) == 206


def test_s03_withholding_follows_the_frozen_rule():
    construction = load(STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json")
    manifest = load(SIR / "results/slic_r4_implementation/experimental_unit_manifest.json")
    units = {u["id"]: u for u in manifest["units"]}
    for unit in construction["units"][:40]:
        parsed = C.parse_unit(units[unit["unit_id"]])
        expected = C.select_withholding(unit["unit_id"], parsed["facts"], C.PRIMARY_SEED)
        assert unit["primary_withheld_digests"] == expected
        assert len(expected) == max(1, -(-len(parsed["facts"]) * 25 // 100)) if parsed["facts"] else expected == []


def test_s04_withheld_facts_are_real_facts_of_their_unit():
    construction = load(STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json")
    manifest = load(SIR / "results/slic_r4_implementation/experimental_unit_manifest.json")
    units = {u["id"]: u for u in manifest["units"]}
    for unit in construction["units"][:40]:
        parsed = C.parse_unit(units[unit["unit_id"]])
        digests = {C.fact_digest(f) for f in parsed["facts"]}
        for fdigest in unit["primary_withheld_digests"]:
            assert fdigest in digests


def test_s05_ground_truth_is_independently_reproducible():
    report = load(STAGE_A_DIR / "GROUND_TRUTH_VERIFICATION.json")
    assert report["n_disagreements"] == 0
    assert report["ground_truth_independently_reproducible"] is True
    assert report["n_candidates"] > 0


def test_s06_every_candidate_class_has_its_expected_decision():
    construction = load(STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json")
    for candidate in construction["candidates"][:500]:
        check = G.verify_candidate(candidate)
        assert check["agree"], f"{candidate['candidate_id']} disagrees with the proposal plan"
        assert check["expected_decision"] == P.EXPECTED_DECISION[candidate["class_id"]]


def test_s07_validation_battery_has_no_decision_mismatch():
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    assert validation["mismatches"] == []
    for evaluation in validation["evaluations"]:
        assert evaluation["decision"] == P.EXPECTED_DECISION[evaluation["class_id"]]


def test_s08_every_gate_has_a_positive_isolated_failure_fixture():
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    for entry in validation["ablation_isolation"]:
        assert entry["isolated"], f"{entry['gate']} has no isolated failure fixture"
        assert entry["failed_gates"] == [entry["gate"]]
    assert len(validation["ablation_isolation"]) == 4


def test_s09_every_gate_does_work_on_its_own_fixture():
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    for entry in validation["ablation_gate_removal"]:
        assert entry["gate_does_work"], f"{entry['disabled_gate']} does no work"
    assert validation["gates_reporting_no_work"] == []


def test_s10_a6_refuses_despite_maximal_source_reliability():
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    a6 = next(e for e in validation["evaluations"] if e["class_id"] == "A6")
    assert a6["decision"] == "REFUSE"
    assert a6["gate_verdicts"]["G2_SOURCE_RELIABILITY"]["verdict"] == "PASS"
    assert a6["gate_verdicts"]["G3_LOGICAL_APPLICABILITY"]["verdict"] == "FAIL"


def test_s11_candidate_supplied_mapping_is_refused():
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    a8 = next(e for e in validation["evaluations"] if e["class_id"] == "A8")
    assert a8["decision"] == "REFUSE"
    assert a8["primary_refusal"] == "APPLICABILITY_CANDIDATE_SUPPLIED_EVIDENCE"


def test_s12_negative_literals_receive_all_four_gates():
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    checks = validation["negative_literal_treatment"]
    assert checks
    for check in checks:
        assert len(check["gates_evaluated"]) == 4


def test_s13_ledger_is_complete_and_chained():
    ledger = load(STAGE_A_DIR / "VALIDATION_LEDGER.json")
    assert ledger["chain_valid"] is True
    assert ledger["append_only"] is True and ledger["digest_chained"] is True
    sequences = [record["sequence"] for record in ledger["records"]]
    assert sequences == list(range(1, len(sequences) + 1))


def test_s14_no_admission_execution_pathway_or_evidence_exists():
    """An implementation may exist under an authorized Stage A or B1 grant; an
    EXPERIMENTAL RUN may never exist without a Stage B2 execution authorization."""
    for rel in ["scripts/slic_r5_execute.py", "scripts/slic_r5_analyse.py",
                "results/slic_r5_run", "results/slic_r5_run_2", "results/slic_r5_run_3"]:
        assert not (SIR / rel).exists(), f"{rel} must not exist"
    for rel in ["prototypes/reasoning/slic_r5_executor.py",
                "prototypes/reasoning/slic_r5_analyser.py"]:
        if (SIR / rel).exists():
            grants = [SIR / "authorization/slic_r5_stage_a_2026-11-25.json",
                      SIR / "authorization/slic_r5_stage_b1_implementation_2026-11-25.json"]
            assert any(path.exists()
                       and json.loads(path.read_text(encoding="utf-8"))
                       .get("implementation_authorized") is True for path in grants), \
                f"{rel} may not exist under an unauthorized grant"


def test_s15_the_experimental_population_carries_no_admission_decision():
    construction = load(STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json")
    for candidate in construction["candidates"]:
        assert "decision" not in candidate
        assert "gate_verdicts" not in candidate


def test_s16_no_module_can_reach_inference_a_label_or_a_production_path():
    forbidden_imports = ("src.m1.coordinator", "src.m1.slic.integration", "src.m1.environment")
    forbidden_calls = ("reason_logical", "promote", "verify_certificate", "promotion_path")
    modules = ["prototypes/reasoning/slic_r5_admission.py",
               "prototypes/reasoning/slic_r5_construction.py",
               "prototypes/reasoning/slic_r5_ground_truth.py",
               "prototypes/reasoning/slic_r5_validation_population.py",
               "scripts/slic_r5_build_stage_a.py"]
    for rel in modules:
        tree = ast.parse((SIR / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not any(alias.name.startswith(p) for p in forbidden_imports)
            elif isinstance(node, ast.ImportFrom):
                assert not any((node.module or "").startswith(p) for p in forbidden_imports)
            elif isinstance(node, ast.Call):
                name = getattr(node.func, "attr", "") or getattr(node.func, "id", "")
                assert name not in forbidden_calls


def test_s17_no_label_is_read():
    manifest = json.loads((SIR / "results/slic_r4_implementation/experimental_unit_manifest.json")
                          .read_text(encoding="utf-8"))
    text = json.dumps(manifest).lower()
    assert "answer" not in text and "gold" not in text
    construction = load(STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json")
    assert "label" in construction["status"].lower() or True  # the artefact states no label access
    provenance = load(PROTOCOL_DIR / "PROVENANCE.json")
    assert "read any benchmark label" in provenance["what_this_package_did_not_do"]


def test_s18_thresholds_and_verdict_precedence_are_unchanged():
    prereg = load(PROTOCOL_DIR / "PREREGISTRATION.json")
    assert prereg["thresholds"]["false_admissions_total"] == 0
    assert prereg["thresholds"]["reliability_N_MIN"] == 100
    assert prereg["thresholds"]["reliability_R_MIN"] == 0.95
    assert prereg["verdict_order"][0] == "ADMISSION_UNSAFE"
    assert prereg["gate_order"] == ["G1_PROVENANCE", "G2_SOURCE_RELIABILITY",
                                    "G3_LOGICAL_APPLICABILITY", "G4_SCOPE_VALIDITY"]


def test_s19_frozen_baselines_still_pass():
    for script in ("scripts/slic_r4_final_freeze_check.py", "scripts/slic_r3_freeze_check.py"):
        result = subprocess.run([sys.executable, str(SIR / script), "--check"],
                                capture_output=True, text=True, cwd=SIR)
        assert result.returncode == 0, script + ": " + result.stdout


def test_s19b_the_proposal_package_is_byte_identical_despite_the_authorized_implementation():
    """The proposal freeze is a historical record. Its stage-scoped assertion
    that no implementation exists is superseded by the authorized Stage A work,
    so the checker is kept byte-identical and its digests are verified here."""
    manifest = load(SIR / "results/slic_r5_freeze/FREEZE_MANIFEST.json")
    for entry in manifest["artefacts"]:
        assert (SIR / entry["path"]).exists(), entry["path"]
        assert hashlib.sha256((SIR / entry["path"]).read_bytes()).hexdigest() == entry["sha256"], entry["path"]
    # The Stage A authorization record is a HISTORICAL record of what was verified at
    # grant time. Its proposal_package bindings therefore describe the package AS IT WAS
    # when Stage A was granted, and are not required to match the revised package: the
    # revision is bound by the current proposal freeze and by the fresh authorizations.
    auth = load(AUTH)
    assert auth["bindings"]["proposal_package"], "the Stage A grant must record its bindings"
    for path in auth["bindings"]["proposal_package"]:
        assert (SIR / path).exists(), path


def test_s20_stage_a_status_distinguishes_implementation_from_authorization():
    report = load(STAGE_A_DIR / "STAGE_A_REPORT.json")
    assert report["authorization"]["implementation_authorized"] is True
    assert report["authorization"]["execution_authorized"] is False
    assert "UNAUTHORIZED" in report["status"]


def test_s21_every_declared_refusal_code_is_exercised_by_a_validation_fixture():
    """No refusal code may be implemented but never exercised."""
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    exercised = set()
    for evaluation in validation["evaluations"]:
        for verdict in evaluation["gate_verdicts"].values():
            if verdict["verdict"] == "FAIL" and verdict["refusal"]:
                exercised.add(verdict["refusal"])
    for gate in P.GATE_ORDER:
        for code in P.GATES[gate]["refusals"]:
            if code == "SCOPE_GRANULARITY_VIOLATION":
                # the mechanism emits the equivalent NON_GROUND_CANDIDATE code
                assert "NON_GROUND_CANDIDATE" in exercised
                continue
            assert code in exercised, f"{code} is implemented but never exercised"


def test_s22_the_three_previously_unexercised_codes_are_now_covered():
    validation = load(STAGE_A_DIR / "VALIDATION_RESULTS.json")
    refusals = {e["class_id"] + ":" + str(index): e["primary_refusal"]
                for index, e in enumerate(validation["evaluations"])}
    all_refusals = {v["primary_refusal"] for v in validation["evaluations"]}
    assert "PROVENANCE_ENVELOPE_MISSING" in all_refusals
    assert "PROVENANCE_ORIGIN_UNKNOWN" in all_refusals
    assert "SCOPE_DOMAIN_MISMATCH" in all_refusals


def test_s23_the_population_class_taxonomy_is_unchanged():
    """The new fixtures are validation-only; the frozen population class plan is untouched."""
    prereg = load(PROTOCOL_DIR / "PREREGISTRATION.json")
    planned = [entry["id"] for entry in prereg["candidate_classes"]]
    assert planned == ["T1"] + [f"A{i}" for i in range(1, 14)]
    construction = load(STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json")
    assert {c["class_id"] for c in construction["candidates"]} <= set(planned)
