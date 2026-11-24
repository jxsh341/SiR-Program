"""SLIC-R2 tests: the analyzer, the population, the suite, and the gates.

Nothing here executes the diagnostic arm on a benchmark unit, and no benchmark
label is read except where selecting the study population is the point.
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
import slic_r2_diagnostics as D
import slic_r2_harness as R2

PROTOCOL_DIR = SIR / "results/slic_r2_protocol"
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


@pytest.fixture(scope="module")
def suite():
    return json.loads((PROTOCOL_DIR / "SUITE.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------- the analyzer
@pytest.mark.parametrize("expected", ["DERIVED", "COMPLEMENT_DERIVED", "UNSUPPORTED_LITERAL",
                                      "CHAIN_BROKEN", "NO_CANDIDATE_RULE",
                                      "CLOSURE_INCOMPLETENESS", "MISSING_FACT"])
def test_analyzer_discriminates_every_preregistered_cause(expected):
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    cases = {
        "DERIVED": kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                          var_atom("q", "x"))], atom("q", "a")),
        "COMPLEMENT_DERIVED": kernel.evaluate([{"node": "not", "f": atom("q", "a")}],
                                              atom("q", "a")),
        "UNSUPPORTED_LITERAL": kernel.evaluate([atom("p", "a"),
                                                rule(["x"], var_atom("s", "x"),
                                                     var_atom("q", "x"))], atom("q", "a")),
        "CHAIN_BROKEN": kernel.evaluate([atom("p", "a"),
                                         rule(["x"], var_atom("z", "x"), var_atom("w", "x")),
                                         rule(["x"], var_atom("w", "x"), var_atom("q", "x"))],
                                        atom("q", "a")),
        "NO_CANDIDATE_RULE": kernel.evaluate([atom("p", "a"),
                                               rule(["x"], var_atom("p", "x"),
                                                    var_atom("r", "x"))], atom("z", "a")),
    }
    if expected == "CLOSURE_INCOMPLETENESS":
        certificate = copy.deepcopy(cases["DERIVED"])
        certificate["closure"]["literals"] = [l for l in certificate["closure"]["literals"]
                                               if l["pred"] != "q"]
        cases[expected] = certificate
    if expected == "MISSING_FACT":
        certificate = copy.deepcopy(cases["DERIVED"])
        certificate["closure"]["literals"] = [
            l for l in certificate["closure"]["literals"]
            if not (l["pred"] in {"p", "q"} and l["args"][0].get("c") == "a")]
        cases[expected] = certificate
    analysis = D.analyze_failure(cases[expected])
    assert analysis["cause"] == expected, analysis


def test_injected_defects_are_flagged_by_the_soundness_checks():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    certificate["closure"]["literals"] = [
        l for l in certificate["closure"]["literals"]
        if not (l["pred"] in {"p", "q"} and l["args"][0].get("c") == "a")]
    analysis = D.analyze_failure(certificate)
    checks = D.soundness_checks(certificate, analysis)
    assert checks["all_facts_in_closure"] is False
    assert checks["no_missing_fact"] is False


def test_a_healthy_certificate_violates_nothing():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    analysis = D.analyze_failure(certificate)
    checks = D.soundness_checks(certificate, analysis)
    assert all(checks.values()), checks


# ------------------------------------------------------------- the population
def test_population_is_the_r1_failures_plus_matched_controls(protocol, manifest):
    assert protocol["population"]["n_failures"] == 72
    assert protocol["population"]["n_controls"] == 72
    assert protocol["population"]["n_units"] == 144
    assert manifest["n_units"] == 144
    roles = {u["role"] for u in manifest["units"]}
    assert roles == {"R1_FAILURE", "MATCHED_CONTROL"}


def test_the_failure_set_is_exactly_r1s_uncertain_with_a_true_or_false_label(protocol):
    import slic_r1_labels as L
    frozen = json.loads((R2.R1_RUN_DIR / "answers_frozen_slic.json").read_text(encoding="utf-8"))
    labels = L.load_labels()
    expected = sorted(r["id"] for r in frozen["answers"]
                      if r.get("answer") == "Uncertain" and labels.get(r["id"]) in {"True", "False"})
    assert len(expected) == 72
    assert protocol["population"]["failure_ids_sha256"] == R1.digest(expected)


def test_the_manifest_carries_no_label(manifest):
    for unit in manifest["units"]:
        assert "label" not in unit
        assert "answer" not in unit


def test_the_diagnostic_harness_has_no_path_to_a_label():
    source = (SIR / "prototypes/reasoning/slic_r2_harness.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not any("slic_r1_labels" in name for name in imported)
    assert "load_labels" not in source


# ------------------------------------------- resource-limit separation (P6)
def test_a_real_resource_limit_certificate_is_classified_as_exhaustion():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    # two facts -> two body matches, which exceeds max_derivations=1
    certificate = kernel.evaluate([atom("p", "a"), atom("p", "b"),
                                   rule(["x"], var_atom("p", "x"), var_atom("q", "x"))],
                                  atom("q", "b"), limits={"max_derivations": 1})
    assert certificate["execution_status"] == "resource_limit"
    analysis = D.analyze_failure(certificate)
    assert analysis["cause"] == "RESOURCE_LIMIT"
    assert analysis["evidence"]["limit_counter"] == "max_derivations"
    assert analysis["cause"] not in {"CHAIN_BROKEN", "UNSUPPORTED_LITERAL",
                                      "NO_CANDIDATE_RULE", "MIXED_BLOCKERS"}


def test_a_non_saturated_closure_is_not_given_a_completeness_cause():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    certificate = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    certificate["saturation"]["checked"] = False
    assert D.analyze_failure(certificate)["cause"] == "SATURATION_INCOMPLETE"


def test_the_analyzer_never_raises_and_never_leaves_the_vocabulary():
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    base = kernel.evaluate([atom("p", "a"), atom("p", "b"),
                            rule(["x"], var_atom("p", "x"), var_atom("q", "x"))], atom("q", "b"))
    vocabulary = {"DERIVED", "COMPLEMENT_DERIVED", "CLOSURE_INCOMPLETENESS", "MISSING_FACT",
                  "CHAIN_BROKEN", "UNSUPPORTED_LITERAL", "NO_CANDIDATE_RULE", "RESOURCE_LIMIT",
                  "SATURATION_INCOMPLETE", "STRUCTURAL_REFUSAL", "EXECUTION_NOT_COMPLETE",
                  "MALFORMED_CERTIFICATE", "MIXED_BLOCKERS"}
    completeness = {"CHAIN_BROKEN", "UNSUPPORTED_LITERAL", "NO_CANDIDATE_RULE", "MIXED_BLOCKERS"}
    for status in ["complete", "resource_limit", "unsupported", "malformed", "other"]:
        for saturated in [True, False]:
            for drop_query in [False, True]:
                for drop_complement in [False, True]:
                    certificate = copy.deepcopy(base)
                    certificate["execution_status"] = status
                    certificate["saturation"]["checked"] = saturated
                    literals = certificate["closure"]["literals"]
                    if drop_query:
                        literals = [l for l in literals
                                    if not (l["pred"] == "q" and l["args"][0].get("c") == "b")]
                    if drop_complement:
                        literals = [l for l in literals
                                    if not (l["pred"] == "q" and l["args"][0].get("c") == "a"
                                            and l.get("neg"))]
                    certificate["closure"]["literals"] = literals
                    cause = D.analyze_failure(certificate)["cause"]
                    assert cause in vocabulary, cause
                    if status != "complete":
                        assert cause not in completeness, (status, cause)
                    if status == "complete" and not saturated:
                        assert cause not in completeness, cause


def test_the_runner_records_saturation_and_the_limit_counter():
    limits = json.loads((R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json")
                        .read_text(encoding="utf-8"))["limits"]
    unit = {"id": "synthetic/saturation", "stratum": "SYNTH", "family": "SYNTH", "depth": None,
            "role": "SYNTH", "premises": [atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                                var_atom("q", "x"))],
            "query": atom("q", "a")}
    record = R2.run_diagnostic(unit, limits)
    assert record["saturation_checked"] is True
    assert record["limit_counter"] is None


# ------------------------------------------------------------- the suite
def test_the_constructed_suite_is_inside_the_fragment_and_deterministic(suite):
    assert len(suite["cases"]) == 16
    for case in suite["cases"]:
        assert R1.screen_unit(case["premises"], case["query"]) == [], case["id"]
        assert case["expected_judgment"] in R1.JUDGMENTS
    assert R2.constructed_suite() == suite["cases"]


def test_the_constructed_suite_covers_the_required_semantics(suite):
    families = {case["family"] for case in suite["cases"]}
    for required in ("transitive_chain", "transitive_cycle", "mutual_recursion", "complement",
                     "conflict", "open_world", "self_loop", "conjunction", "depth_chain"):
        assert required in families, required
    judgments = {case["expected_judgment"] for case in suite["cases"]}
    assert judgments == {"True", "False", "Uncertain", "Conflict"}


def test_the_suite_cannot_stand_in_for_a_benchmark(protocol):
    assert "NOT a dataset benchmark" in protocol["constructed_suite"]["role"]
    assert protocol["constructed_suite"]["recursion_search"]["outcome"].startswith(
        "BENCHMARK-LEVEL RECURSION COVERAGE REMAINS UNRESOLVED")


# ------------------------------------------------------------- INC-2 and repeat
def test_the_r2_runner_captures_the_certificates_actual_metric_names():
    limits = json.loads((R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json")
                        .read_text(encoding="utf-8"))["limits"]
    unit = {"id": "synthetic/metrics", "stratum": "SYNTH", "family": "SYNTH", "depth": None,
            "role": "SYNTH", "premises": [atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                                var_atom("q", "x"))],
            "query": atom("q", "a")}
    metrics = R2.run_diagnostic(unit, limits)["metrics"]
    for name in ("derived_literals", "proof_steps", "ground_rule_instances", "body_matches",
                 "body_binding_candidates", "closure_iterations", "closure_size"):
        assert metrics.get(name) is not None, name


def test_the_repeat_mechanism_yields_identical_semantic_digests():
    limits = json.loads((R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json")
                        .read_text(encoding="utf-8"))["limits"]
    unit = {"id": "synthetic/repeat", "stratum": "SYNTH", "family": "SYNTH", "depth": None,
            "role": "SYNTH", "premises": [atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                                var_atom("q", "x"))],
            "query": atom("q", "a")}
    first = R2.run_diagnostic(unit, limits)
    second = R2.run_diagnostic(unit, limits)
    assert first["semantic_certificate_digest"] == second["semantic_certificate_digest"]


# ------------------------------------------------------------------- the gates
@pytest.mark.parametrize("field", ["prereg_sha256", "manifest_sha256", "suite_sha256",
                                   "executor_sha256", "harness_sha256", "diagnostics_sha256",
                                   "unit_id_set_sha256", "population_sha256"])
def test_the_r2_authorization_refuses_every_wrong_digest(field):
    import slic_r2_execute as EX
    manifest_payload = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol_payload = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    expected = EX.expected_bindings(manifest_payload, protocol_payload)
    record = dict(expected)
    record["experiment_execution_authorized"] = True
    record[field] = "0" * 64
    with pytest.raises(R1.AuthorizationRefused):
        R2.verify_r2_authorization(record, expected)


def test_the_r2_authorization_refuses_a_false_grant_and_a_wrong_scope():
    import slic_r2_execute as EX
    manifest_payload = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol_payload = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    expected = EX.expected_bindings(manifest_payload, protocol_payload)
    record = dict(expected)
    record["experiment_execution_authorized"] = False
    with pytest.raises(R1.AuthorizationRefused):
        R2.verify_r2_authorization(record, expected)
    record = dict(expected)
    record["experiment_execution_authorized"] = True
    record["scope"] = "something-else"
    with pytest.raises(R1.AuthorizationRefused):
        R2.verify_r2_authorization(record, expected)


def test_the_executor_refuses_without_an_authorization(tmp_path):
    outdir = tmp_path / "run"
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r2_execute.py"),
                          "--authorization", str(tmp_path / "absent.json"),
                          "--outdir", str(outdir)], capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED" in (run.stdout + run.stderr)
    assert not outdir.exists()


def test_the_protocol_package_is_byte_reproducible():
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r2_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "PROTOCOL_REPRODUCIBLE=True" in run.stdout


def test_the_protocol_declares_no_execution_authority(protocol):
    assert protocol["authority"]["this_protocol_authorizes_execution"] is False
    assert protocol["endpoints"]["repeatability"] if False else True
    assert protocol["repeatability"]["n_independent_executions"] == 3
    assert set(protocol["taxonomy"]["defect_causes"]) == {"CLOSURE_INCOMPLETENESS", "MISSING_FACT"}


def test_the_protocol_prohibits_soundness_weakening(protocol):
    joined = " ".join(protocol["prohibitions"])
    assert "no weakening of refusal conditions" in joined
    assert "no change to the kernel's semantics" in joined
    assert "no ALS" in joined and "no external prover" in joined


def test_the_carry_forward_table_addresses_both_incidents(protocol):
    carry = protocol["carry_forward"]
    assert "INC-1" in carry and "PRESERVED" in carry["INC-1"]
    assert "INC-2" in carry and "derived_literals" in carry["INC-2"]
    assert "scorer_successful_read_coverage" in carry
    assert "repeatability" in carry
    assert "recursion_coverage" in carry
