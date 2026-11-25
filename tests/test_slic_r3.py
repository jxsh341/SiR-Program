"""SLIC-R3 tests: the polarity analyser, the population, the gates.

Nothing here executes the diagnostic arm on a benchmark unit, and no label is read.
"""
from __future__ import annotations

import ast
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r1_harness as R1
import slic_r2_diagnostics as D2
import slic_r3_harness as R3
import slic_r3_polarity as P

PROTOCOL_DIR = SIR / "results/slic_r3_protocol"
SCRIPTS = SIR / "scripts"


def atom(pred, *args):
    return {"node": "atom", "pred": pred,
            "args": [{"node": "const", "name": a} for a in args]}


def var_atom(pred, *args):
    return {"node": "atom", "pred": pred,
            "args": [{"node": "var", "name": a} for a in args]}


def rule(variables, body, head):
    node = {"node": "implies", "left": body, "right": head}
    for name in reversed(list(variables)):
        node = {"node": "forall", "var": name, "body": node}
    return node


@pytest.fixture(scope="module")
def protocol():
    return json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def manifest():
    return json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------ the analyser
def test_the_analyser_examines_both_polarities():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    certificate = kernel.evaluate([rule(["x"], var_atom("s", "x"), var_atom("q", "x"))],
                                   {"node": "not", "f": atom("q", "a")})
    analysis = P.analyse_certificate(certificate)
    assert analysis["query"]["n_candidate_rules"] == 0
    assert analysis["complement"]["n_candidate_rules"] == 1
    assert analysis["mechanism"] == "POLARITY_ASYMMETRY"
    assert analysis["counterfactual_judgment"] == "False"
    assert analysis["counterfactual_changes_answer"] is True


def test_the_analyser_does_not_confuse_the_polarities():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    # the complement IS derivable -> DERIVED, not an asymmetry
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                         var_atom("q", "x"))],
                                   {"node": "not", "f": atom("q", "a")})
    analysis = P.analyse_certificate(certificate)
    assert analysis["mechanism"] == "DERIVED"
    assert analysis["complement"]["status"] == "DERIVED"
    assert analysis["query"]["status"] != "DERIVED"


def test_a_defect_is_detected_when_injected():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    certificate["closure"]["literals"] = [l for l in certificate["closure"]["literals"]
                                          if l["pred"] != "q"]
    analysis = P.analyse_certificate(certificate)
    assert analysis["mechanism"] == P.CHAIN_CONSTRUCTION
    assert P.CHAIN_CONSTRUCTION in P.DEFECT_CAUSES


def test_the_counterfactual_changes_nothing():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("s", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    before = json.dumps(certificate, sort_keys=True)
    analysis = P.analyse_certificate(certificate)
    assert json.dumps(certificate, sort_keys=True) == before
    assert analysis["current_judgment"] == "Uncertain"
    assert analysis["counterfactual_judgment"] in {None, "True", "False"}


def test_the_two_modules_agree_on_candidates():
    manifest_units = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))["units"]
    checked = 0
    for entry in manifest_units:
        certificate = R3.archived_certificate(entry["id"])
        if certificate is None:
            continue
        checked += 1
        query = certificate.get("problem", {}).get("query", {})
        complement = D2.complement_key(D2.literal_key(query))
        r2_count = len(D2._head_candidates(certificate.get("rules", []),
                                           D2.literal_json(*complement)))
        r3_count = P.analyse_certificate(certificate)["complement"]["n_candidate_rules"]
        assert r2_count == r3_count, entry["id"]
    assert checked > 0


# ------------------------------------------------------------- the population
def test_the_population_is_the_preregistered_three_groups(protocol, manifest):
    groups = protocol["population"]["groups"]
    assert groups["A_CORE"]["n"] == 20
    assert groups["B_CONTRAST"]["n"] == 15
    assert groups["C_CONTROL"]["n"] == 36
    assert manifest["n_units"] == 71
    assert set(groups) == {"A_CORE", "B_CONTRAST", "C_CONTROL"}
    assert {u["group"] for u in manifest["units"]} == {"A_CORE", "B_CONTRAST", "C_CONTROL"}


def test_the_core_group_is_exactly_the_negated_failures_with_complement_candidates():
    negated = R3.r2_negated_failures()
    groups = R3.group_units()
    assert len(negated) == 35
    assert sorted(groups["A_CORE"] + groups["B_CONTRAST"]) == negated
    assert not (set(groups["A_CORE"]) & set(groups["B_CONTRAST"]))
    assert all(R3.complement_has_candidates(u) for u in groups["A_CORE"])
    assert not any(R3.complement_has_candidates(u) for u in groups["B_CONTRAST"])


def test_the_manifest_carries_no_label(manifest):
    for unit in manifest["units"]:
        assert "label" not in unit
        assert "answer" not in unit


def test_the_harness_has_no_path_to_a_label():
    source = (SIR / "prototypes/reasoning/slic_r3_harness.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not any("slic_r1_labels" in name for name in imported)
    assert "load_labels" not in source


# ------------------------------------------------------------------ the gates
@pytest.mark.parametrize("field", ["prereg_sha256", "manifest_sha256", "executor_sha256",
                                   "harness_sha256", "polarity_sha256", "r2_diagnostics_sha256",
                                   "unit_id_set_sha256", "group_id_set_sha256",
                                   "population_sha256"])
def test_the_r3_authorization_refuses_every_wrong_digest(field):
    import slic_r3_execute as EX
    manifest_payload = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol_payload = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    expected = EX.expected_bindings(manifest_payload, protocol_payload)
    record = dict(expected)
    record["experiment_execution_authorized"] = True
    record[field] = "0" * 64
    with pytest.raises(R1.AuthorizationRefused):
        R3.verify_r3_authorization(record, expected)


def test_the_r3_authorization_refuses_a_false_grant_and_a_wrong_scope():
    import slic_r3_execute as EX
    manifest_payload = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol_payload = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    expected = EX.expected_bindings(manifest_payload, protocol_payload)
    record = dict(expected)
    record["experiment_execution_authorized"] = False
    with pytest.raises(R1.AuthorizationRefused):
        R3.verify_r3_authorization(record, expected)
    record = dict(expected)
    record["experiment_execution_authorized"] = True
    record["scope"] = "something-else"
    with pytest.raises(R1.AuthorizationRefused):
        R3.verify_r3_authorization(record, expected)


def test_the_worker_refuses_without_an_authorization(tmp_path):
    """INC-5 DISCHARGE: the worker enforces the authorization on its own."""
    outdir = tmp_path / "worker"
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r3_execute.py"), "--pass-only",
                          "--pass-id", "1", "--authorization", str(tmp_path / "absent.json"),
                          "--outdir", str(outdir)], capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED" in (run.stdout + run.stderr)
    assert not outdir.exists() or not list(outdir.glob("diagnostics_pass*.json"))


def test_the_worker_refuses_a_wrong_scope(tmp_path):
    import slic_r3_execute as EX
    manifest_payload = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol_payload = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    record = dict(EX.expected_bindings(manifest_payload, protocol_payload))
    record["experiment_execution_authorized"] = True
    record["scope"] = "something-else"
    auth = tmp_path / "auth.json"
    auth.write_text(json.dumps(record, indent=1), encoding="utf-8")
    outdir = tmp_path / "worker"
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r3_execute.py"), "--pass-only",
                          "--pass-id", "1", "--authorization", str(auth),
                          "--outdir", str(outdir)], capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED" in (run.stdout + run.stderr)


def test_the_executor_refuses_without_an_authorization(tmp_path):
    outdir = tmp_path / "run"
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r3_execute.py"),
                          "--authorization", str(tmp_path / "absent.json"),
                          "--outdir", str(outdir)], capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED" in (run.stdout + run.stderr)
    assert not outdir.exists()


def test_the_protocol_package_is_byte_reproducible():
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r3_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "PROTOCOL_REPRODUCIBLE=True" in run.stdout


# ------------------------------------------------------------------ the protocol
def test_the_protocol_declares_no_execution_authority(protocol):
    assert protocol["authority"]["this_protocol_authorizes_execution"] is False
    assert protocol["repeatability"]["n_independent_executions"] == 3
    assert set(protocol["mechanisms"]["defect_mechanisms"]) == {"CHAIN_CONSTRUCTION"}


def test_the_protocol_is_diagnostic_only(protocol):
    joined = " ".join(protocol["prohibitions"])
    assert "DIAGNOSTIC ONLY" in joined
    assert "no change to the production reasoning mechanism" in joined
    assert "no retroactive repair of R2" in joined
    assert protocol["counterfactual"]["status"].startswith("DIAGNOSTIC UPPER BOUND ONLY")


def test_the_protocol_carries_every_incident_forward(protocol):
    carry = protocol["carry_forward"]
    assert "INC-3" in carry and "fail-closed" in carry["INC-3"]
    assert "INC-4" in carry and "PRESERVED" in carry["INC-4"]
    assert "INC-5" in carry and "DISCHARGED" in carry["INC-5"]


def test_the_non_interference_endpoint_is_preregistered(protocol):
    assert protocol["non_interference"]["success_rule"].startswith("agreement rate == 1.0")
    assert "DIAGNOSTIC" in protocol["non_interference"]["why"]
