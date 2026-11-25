"""Validation of the SLIC-R5 proposal package.

These tests validate the PACKAGE, not an experiment: that the specification is
internally consistent, that the thresholds are jointly realizable, that the
population binding matches the frozen R4 evidence, and that nothing in the
package authorizes anything or implements admission.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r5_protocol as P  # noqa: E402

PROTOCOL_DIR = SIR / "results/slic_r5_protocol"


def load(name):
    return json.loads((PROTOCOL_DIR / name).read_text(encoding="utf-8"))


def test_v01_four_gates_present_and_independent():
    assert len(P.GATE_ORDER) == 4
    assert len(set(P.GATE_ORDER)) == 4
    reasons = set()
    for gate in P.GATE_ORDER:
        assert P.GATES[gate]["refusals"]
        reasons.update(P.GATES[gate]["refusals"])
    # every refusal reason is mapped to exactly one gate
    for reason in reasons:
        assert reason in P.REFUSAL_REASONS
    assert len(P.REFUSAL_REASONS) >= 16


def test_v02_reliability_thresholds_are_jointly_realizable():
    # a perfect source at exactly N_MIN must pass
    assert P.wilson_lower(P.RELIABILITY["N_MIN"], P.RELIABILITY["N_MIN"]) >= P.RELIABILITY["R_MIN"]
    # one error at N_MIN must fail
    assert P.wilson_lower(P.RELIABILITY["N_MIN"] - 1, P.RELIABILITY["N_MIN"]) < P.RELIABILITY["R_MIN"]
    # an under-sized sample must be rejected outright
    assert P.wilson_lower(30, 30) < P.RELIABILITY["R_MIN"]


def test_v03_candidate_classes_have_ground_truth_and_targets():
    ids = [entry["id"] for entry in P.CANDIDATE_CLASSES]
    assert len(ids) == len(set(ids)) == 14
    assert "T1" in ids
    assert len(P.ADVERSARIAL_CLASS_IDS) == 13
    for entry in P.CANDIDATE_CLASSES:
        assert entry["expected_decision"] in ("ADMIT", "REFUSE")
        if entry["id"] == "T1":
            assert entry["expected_decision"] == "ADMIT"
            assert entry["target_gate"] is None
        else:
            assert entry["expected_decision"] == "REFUSE"
            assert entry["target_gate"] in P.GATE_ORDER


def test_v04_hypotheses_and_thresholds_are_consistent():
    assert set(P.HYPOTHESES) == {"H1_SELECTIVE_ADMISSION", "H2_SOUND_RECOVERY",
                                 "H3_NON_INTERFERENCE", "H4_GATE_NECESSITY"}
    assert P.THRESHOLDS["false_admissions_total"] == 0
    assert P.THRESHOLDS["closure_equivalence_rate"] == 1.0
    assert P.THRESHOLDS["non_interference_agreement_rate"] == 1.0
    assert P.THRESHOLDS["rejected_premise_residue"] == 0
    assert P.HYPOTHESES["H1_SELECTIVE_ADMISSION"]["criteria"]["false_admissions_total"] == 0
    assert P.HYPOTHESES["H4_GATE_NECESSITY"]["criteria"]["population"] == "P_ABLATION"


def test_v05_verdict_precedence_puts_safety_first():
    assert P.VERDICT_ORDER[0] == "ADMISSION_UNSAFE"
    assert P.VERDICT_ORDER.index("ADMISSION_UNSAFE") < P.VERDICT_ORDER.index("ADMISSION_SOUND_AND_SELECTIVE")
    assert "overrides every other verdict" in P.VERDICTS["ADMISSION_UNSAFE"]["precedence"]


def test_v06_withholding_rule_is_deterministic():
    assert P.WITHHOLDING["seed"] == "slic-r5-v1"
    assert P.WITHHOLDING["count_rule"] == "|W| = max(1, ceil(0.25 * |F|))"
    assert "SHA256" in P.WITHHOLDING["selection_rule"]


def test_v07_arms_cover_intact_withheld_adversarial_ablation():
    assert set(P.ARMS) == {"P_INTACT", "P_WITHHELD", "P_ADVERSARIAL", "P_ABLATION"}
    assert P.ARMS["P_INTACT"]["candidate_count"] == 0
    assert P.ARMS["P_ADVERSARIAL"]["not_a_unit_population"] is True
    assert "denominator" in P.ARMS["P_ABLATION"]["purpose"]


def test_v08_population_binds_the_frozen_r4_206():
    population = load("POPULATIONS.json")
    assert population["n_units"] == 206
    assert population["r4_groups"] == {"S_SELECTED_ASYMMETRY": 20, "U_UNSELECTED": 150,
                                       "C_CONTROL_DERIVED": 36}
    ids = [unit["id"] for unit in population["units"]]
    assert len(ids) == len(set(ids)) == 206
    for unit in population["units"]:
        assert unit["r5_arms"] == ["P_INTACT", "P_WITHHELD"]
        assert unit["r4_problem_sha256"]


def test_v09_population_matches_r4_units_exactly():
    population = load("POPULATIONS.json")
    r4 = json.loads((SIR / "results/slic_r4_protocol/POPULATIONS.json").read_text(encoding="utf-8"))
    assert {u["id"] for u in population["units"]} == {u["id"] for u in r4["units"]}
    for unit in population["units"]:
        source = next(u for u in r4["units"] if u["id"] == unit["id"])
        assert unit["r4_problem_sha256"] == source["problem_sha256"]
        assert unit["r4_group"] == source["group"]


def test_v10_preregistration_authorizes_nothing():
    prereg = load("PREREGISTRATION.json")
    for key, value in prereg["authorization"].items():
        if key in ("stage", "note", "approved_by"):
            continue
        assert value is False, f"{key} must be false"
    assert prereg["authorization"]["approved_by"] is None


def test_v11_preregistration_carries_the_boundary_and_the_question():
    prereg = load("PREREGISTRATION.json")
    boundary = prereg["r4_evidence_boundary"]
    for key in ("what_r4_established", "what_r4_did_not_establish", "what_r5_must_demonstrate",
                "what_remains_separate", "what_requires_permission", "research_question"):
        assert boundary[key]
    assert "trustworthy and applicable" in boundary["research_question"]


def test_v12_preregistration_does_not_claim_closed_world_or_rule_admission():
    prereg = load("PREREGISTRATION.json")
    rules = prereg["admissibility_rules"]
    assert "ground_facts_only" in rules
    assert "no_closed_world_reasoning" in rules
    assert "no_candidate_supplied_evidence" in rules
    assert "no_production_change" in rules


def test_v13_labels_are_not_read_and_are_not_needed():
    population = load("POPULATIONS.json")
    assert "none" in population["label_access"]
    provenance = load("PROVENANCE.json")
    assert "run inference" in provenance["what_this_package_did_not_do"]
    assert "read any benchmark label" in provenance["what_this_package_did_not_do"]
    assert provenance["status"] == "PROPOSAL - SPECIFICATION ONLY"


def test_v14_fact_materialization_is_deferred_to_stage_a():
    population = load("POPULATIONS.json")
    assert "DEFERRED_TO_STAGE_A" in population["fact_materialization"]
    assert population["candidate_class_plan"]["materialization"] == "Stage A, behind its own grant"


def test_v15_no_admission_execution_pathway_or_evidence_exists():
    """An implementation may exist only under an authorized Stage A grant; an
    EXECUTION pathway or experimental evidence may never exist."""
    for rel in ["scripts/slic_r5_execute.py", "scripts/slic_r5_analyse.py",
                "results/slic_r5_run", "results/slic_r5_run_2", "results/slic_r5_run_3",
                "results/slic_r5_implementation"]:
        assert not (SIR / rel).exists(), f"{rel} must not exist"
    # an implementation may exist under an authorized Stage A or B1 grant; an
    # EXPERIMENTAL RUN may never exist without a Stage B2 execution authorization
    for rel in ["prototypes/reasoning/slic_r5_executor.py",
                "prototypes/reasoning/slic_r5_analyser.py"]:
        if (SIR / rel).exists():
            grants = [SIR / "authorization/slic_r5_stage_a_2026-11-25.json",
                      SIR / "authorization/slic_r5_stage_b1_implementation_2026-11-25.json"]
            assert any(path.exists() and json.loads(path.read_text(encoding="utf-8"))
                       .get("implementation_authorized") is True for path in grants), \
                f"{rel} may not exist under an unauthorized proposal"
    auth_path = SIR / "authorization/slic_r5_stage_a_2026-11-25.json"
    if auth_path.exists():
        record = json.loads(auth_path.read_text(encoding="utf-8"))
        assert record.get("implementation_authorized") is True
        assert record.get("execution_authorized") is False


def test_v16_stage_a_template_is_not_an_authorization():
    template = json.loads((SIR / "docs/SLIC_R5_STAGE_A_AUTHORIZATION_TEMPLATE.json").read_text(encoding="utf-8"))
    assert template["status"] == "TEMPLATE_NOT_AUTHORIZATION"
    for key, value in template.items():
        if key.endswith("_authorized"):
            assert value is False
    assert template["approved_by"] is None
    assert "execute the experimental population" in template["scope_withheld"]
    assert "change production inference" in template["scope_withheld"]


def test_v17_proposal_package_is_byte_identical_and_its_check_passes_or_fails_only_on_the_known_transition():
    """The proposal package is frozen and must stay byte-identical. Its stage-scoped
    assertion that no implementation exists is superseded by an authorized Stage A
    implementation, so the checker may fail ONLY on that one known transition."""
    import hashlib
    manifest = json.loads((SIR / "results/slic_r5_freeze/FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    for entry in manifest["artefacts"]:
        assert (SIR / entry["path"]).exists(), entry["path"]
        assert hashlib.sha256((SIR / entry["path"]).read_bytes()).hexdigest() == entry["sha256"], entry["path"]
    result = subprocess.run([sys.executable, str(SIR / "scripts/slic_r5_freeze_check.py"), "--check"],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode == 0:
        assert "PASS" in result.stdout
        return
    failures = [line.strip() for line in result.stdout.splitlines() if line.strip().startswith("- ")]
    assert failures, "the proposal checker failed without a reportable reason"
    for line in failures:
        assert "an R5 implementation or evidence path exists under an unauthorized proposal" in line, line


def test_v18_r4_closure_baseline_still_passes():
    result = subprocess.run([sys.executable, str(SIR / "scripts/slic_r4_final_freeze_check.py"), "--check"],
                            capture_output=True, text=True, cwd=SIR)
    assert result.returncode == 0, result.stdout + result.stderr


def test_v19_non_interference_includes_the_frozen_baseline_checks():
    for key in ("N1", "N2", "N3", "N4", "N5", "N6", "N7"):
        assert key in P.NON_INTERFERENCE
    assert "R4 final freeze check" in P.NON_INTERFERENCE["N5"]


def test_v20_ledger_is_append_only_and_chained():
    assert P.LEDGER["append_only"] is True
    assert P.LEDGER["digest_chained"] is True
    for field in ("sequence", "previous_record_digest", "decision", "decision_digest"):
        assert field in P.LEDGER["record_fields"]
    assert "no mutation of trusted reasoning state" in P.LEDGER["refusal_behaviour"]
