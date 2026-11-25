"""SLIC-R4 proposal tests.

Nothing here executes a shadow pathway or reads a label: these tests assert the
PROPOSAL package's invariants, which is what the owner asked to be built and
tested before any experiment is contemplated.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
for extra in (SIR, SIR / "prototypes/reasoning", SIR / "scripts"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import slic_r4_protocol as P  # noqa: E402
import slic_r4_gate as G  # noqa: E402

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
SCRIPTS = SIR / "scripts"
PACKAGE_MODULES = [SIR / "prototypes/reasoning/slic_r4_protocol.py",
                   SIR / "prototypes/reasoning/slic_r4_gate.py",
                   SCRIPTS / "slic_r4_generate_protocol.py"]


@pytest.fixture(scope="module")
def prereg():
    return json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def populations():
    return json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------- the three gates
def test_the_three_gates_are_present(prereg):
    assert set(prereg["gates"]) == {P.GATE_SOUNDNESS, P.GATE_DISCOVERY_NOT_DERIVATION,
                                     P.GATE_SHADOW}
    for gate in prereg["gates"].values():
        assert gate["statement"] and gate["predicate"]


def test_a_safety_violation_fails_r4_outright():
    verdict = P.classify_verdict({"E3_SAFETY": {"passed": False},
                                  "E4_NON_INTERFERENCE": {"passed": True},
                                  "E2_EVALUATION": {"recovered_units": 9},
                                  "E1_DISCOVERY": {"units_with_routes": 9}}, 1.0, 0.9)
    assert verdict == "FAILED_SAFETY"


def test_a_non_interference_violation_fails_r4_outright():
    verdict = P.classify_verdict({"E3_SAFETY": {"passed": True},
                                  "E4_NON_INTERFERENCE": {"passed": False},
                                  "E2_EVALUATION": {"recovered_units": 9},
                                  "E1_DISCOVERY": {"units_with_routes": 9}}, 1.0, 0.9)
    assert verdict == "FAILED_SAFETY"


def test_an_inconclusive_run_is_not_a_pass():
    verdict = P.classify_verdict({"E3_SAFETY": {"passed": True},
                                  "E4_NON_INTERFERENCE": {"passed": True},
                                  "E2_EVALUATION": {"recovered_units": 9},
                                  "E1_DISCOVERY": {"units_with_routes": 9}}, 0.5, 0.9)
    assert verdict == "INCONCLUSIVE"


def test_discovery_alone_is_not_recovery():
    verdict = P.classify_verdict({"E3_SAFETY": {"passed": True},
                                  "E4_NON_INTERFERENCE": {"passed": True},
                                  "E2_EVALUATION": {"recovered_units": 0},
                                  "E1_DISCOVERY": {"units_with_routes": 20}}, 1.0, 0.9)
    assert verdict == "DISCOVERY_ONLY_NO_VALID_DERIVATION"


def test_only_the_evaluation_endpoint_is_a_recovery_metric(prereg):
    assert prereg["endpoints"]["E1_DISCOVERY"]["is_a_recovery_metric"] is False
    assert prereg["endpoints"]["E2_EVALUATION"]["is_a_recovery_metric"] is True


# ------------------------------------------------------------- the populations
def test_the_populations_are_exactly_as_preregistered(populations):
    groups = populations["groups"]
    assert groups[P.SELECTED_GROUP]["n"] == 20
    assert groups[P.UNSELECTED_GROUP]["n"] == 150
    assert groups[P.CONTROL_GROUP]["n"] == 36
    assert populations["n_units"] == 206
    assert len({u["id"] for u in populations["units"]}) == 206


def test_only_the_unselected_group_supports_a_prevalence_claim(populations):
    assert populations["groups"][P.UNSELECTED_GROUP]["in_prevalence_estimate"] is True
    assert populations["groups"][P.SELECTED_GROUP]["in_prevalence_estimate"] is False
    assert populations["groups"][P.CONTROL_GROUP]["in_prevalence_estimate"] is False


def test_the_selected_group_is_exactly_r3s_selected_cases(populations):
    r3 = json.loads((SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    a_core = {u["id"] for u in r3["units"] if u["group"] == "A_CORE"}
    selected = {u["id"] for u in populations["units"] if u["group"] == P.SELECTED_GROUP}
    assert selected == a_core


def test_the_unselected_sample_is_disjoint_from_r3(populations):
    r3 = json.loads((SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    r3_ids = {u["id"] for u in r3["units"]}
    unselected = {u["id"] for u in populations["units"] if u["group"] == P.UNSELECTED_GROUP}
    assert not (unselected & r3_ids)


def test_the_unselected_sample_is_recomputable_from_the_frozen_r1_manifest(populations):
    r1 = json.loads((SIR / "results/slic_r1_protocol/UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    r3 = json.loads((SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    recomputed, rule = P.select_unselected(r1["units"], [u["id"] for u in r3["units"]])
    expected = {u["id"] for u in recomputed}
    actual = {u["id"] for u in populations["units"] if u["group"] == P.UNSELECTED_GROUP}
    assert expected == actual
    assert rule["seed"] == P.UNSELECTED_SEED


def test_the_selection_rule_never_reads_an_outcome():
    source = (SIR / "prototypes/reasoning/slic_r4_protocol.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(n for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == "select_unselected")
    forbidden = ("complement", "answer", "judgment", "cause", "status", "verdict", "result")
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "get" and node.args \
                and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            assert not any(token in node.args[0].value.lower() for token in forbidden)


def test_the_population_carries_no_label(populations):
    for unit in populations["units"]:
        assert "label" not in unit
        assert "expected_judgment" not in unit


# -------------------------------------------------------------- the shadow path
def test_the_shadow_may_not_touch_production_or_invent_premises(prereg):
    forbidden = " ".join(prereg["shadow_capabilities"]["forbidden"]).lower()
    assert "production journal" in forbidden
    assert "promotion function" in forbidden
    assert "benchmark label" in forbidden
    assert "hypothetical premise" in forbidden
    assert "outside the unit" in forbidden


def test_the_non_interference_guarantees_are_declared(prereg):
    assert set(prereg["non_interference"]) == {"N1", "N2", "N3", "N4"}
    assert all(len(text) > 40 for text in prereg["non_interference"].values())


def test_the_package_contains_no_inference_code():
    banned_imports = ("src.m1.slic.kernel", "slic_r1_harness", "slic_r2_harness",
                      "slic_r3_harness", "slic_r3_polarity", "slic_r2_diagnostics")
    for path in PACKAGE_MODULES:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not any(token in alias.name for token in banned_imports)
            elif isinstance(node, ast.ImportFrom):
                assert not any(token in (node.module or "") for token in banned_imports)
            elif isinstance(node, ast.FunctionDef):
                assert node.name not in {"evaluate", "derive", "forward_chain", "backward_chain",
                                         "run_pass", "run_diagnostic", "run_polarity_diagnostic"}


def test_the_proposal_authorizes_nothing(prereg):
    assert prereg["authority"]["this_protocol_authorizes_execution"] is False
    assert prereg["label_policy"]["labels_read"] is False


# ------------------------------------------------------------------ the gate
def test_the_gate_refuses_every_malformed_record(prereg, populations):
    expected = G.expected_bindings(prereg, populations)
    valid = dict(expected)
    valid["experiment_execution_authorized"] = True
    for field in G.AUTHORIZATION_FIELDS:
        broken = dict(valid)
        broken[field] = "0" * 64
        with pytest.raises(G.AuthorizationRefused):
            G.verify_proposal_authorization(broken, expected)
    for mutation in ({**valid, "experiment_execution_authorized": False},
                     {**valid, "scope": "other"},
                     {**valid, "n_units": 1},
                     {**valid, "protocol_version": "slic-r4-v0"}):
        with pytest.raises(G.AuthorizationRefused):
            G.verify_proposal_authorization(mutation, expected)


def test_the_gate_accepts_a_complete_record(prereg, populations):
    expected = G.expected_bindings(prereg, populations)
    valid = dict(expected)
    valid["experiment_execution_authorized"] = True
    G.verify_proposal_authorization(valid, expected)


def test_the_template_is_not_an_authorization():
    template = json.loads((SIR / "docs/SLIC_R4_EXECUTION_AUTHORIZATION_TEMPLATE.json")
                          .read_text(encoding="utf-8"))
    assert template["experiment_execution_authorized"] is False
    assert template["approver"] == ""


# --------------------------------------------------------------- the package
def test_the_package_is_byte_reproducible():
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r4_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "PROTOCOL_REPRODUCIBLE=True" in run.stdout


def test_the_hypotheses_are_preregistered(prereg):
    assert set(prereg["hypotheses"]) == {"H1_CLOSURE_MAXIMAL", "H2_SEARCH_LIMITATION"}
    assert "least fixed point" in prereg["rationale"].lower()


def test_the_frozen_r1_r3_baseline_is_untouched():
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r3_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "R3 FREEZE INTACT" in run.stdout
