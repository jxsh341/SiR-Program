"""SLIC-R1 harness tests.

Nothing here executes the experiment: no benchmark unit is inferred on, and no
benchmark label is read except in the explicit null-control chance-rate check.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r1_harness as H
import slic_r1_labels as L
import slic_r1_prepare as P

PROTOCOL_DIR = SIR / "results/slic_r1_protocol"
SCRIPTS = SIR / "scripts"


def atom(pred, *args):
    return {"node": "atom", "pred": pred,
            "args": [{"node": "const", "name": a} for a in args]}


def var_atom(pred, *args):
    return {"node": "atom", "pred": pred,
            "args": [{"node": "var", "name": a} for a in args]}


def neg(node):
    return {"node": "not", "f": node}


def conj(left, right):
    return {"node": "and", "left": left, "right": right}


def rule(variables, body, head):
    out = {"node": "implies", "left": body, "right": head}
    for name in reversed(variables):
        out = {"node": "forall", "var": name, "body": out}
    return out


@pytest.fixture(scope="module")
def manifest():
    return json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def protocol():
    return json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def probe():
    return json.loads((PROTOCOL_DIR / "RECURSION_PROBE.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------- the screen
@pytest.mark.parametrize("premises,query,expected_empty", [
    ([atom("p", "a")], atom("q", "a"), True),
    ([neg(atom("p", "a"))], atom("q", "a"), True),
    ([rule(["x"], var_atom("p", "x"), var_atom("q", "x"))], atom("q", "a"), True),
    ([rule(["x", "y"], conj(var_atom("p", "x"), var_atom("p", "y")), var_atom("q", "x"))],
     atom("q", "a"), True),
    ([rule(["x", "y", "z"], conj(var_atom("r", "x", "y"), var_atom("r", "y", "z")),
           var_atom("r", "x", "z"))], atom("r", "a", "b"), True),
    ([{"node": "or", "left": atom("p", "a"), "right": atom("q", "a")}], atom("q", "a"), False),
    ([{"node": "xor", "left": atom("p", "a"), "right": atom("q", "a")}], atom("q", "a"), False),
    ([{"node": "exists", "var": "x", "body": atom("p", "x")}], atom("q", "a"), False),
    ([{"node": "iff", "left": atom("p", "a"), "right": atom("q", "a")}], atom("q", "a"), False),
    ([neg(neg(atom("p", "a")))], atom("q", "a"), False),
    ([conj(atom("p", "a"), atom("q", "a"))], atom("q", "a"), False),
    ([atom("p", "a", "b", "c")], atom("q", "a"), False),
    ([atom("p", "a")], neg(neg(atom("q", "a"))), False),
    ([rule(["x"], var_atom("p", "x"), {"node": "or", "left": atom("q", "x"),
                                       "right": atom("r", "x")})], atom("q", "a"), False),
])
def test_screen_accepts_only_the_s0_fragment(premises, query, expected_empty):
    reasons = H.screen_unit(premises, query)
    assert (not reasons) is expected_empty, reasons


def test_screen_reports_the_offending_construct():
    reasons = H.screen_unit([{"node": "exists", "var": "x", "body": atom("p", "x")}],
                            atom("q", "a"))
    assert any("exists" in reason for reason in reasons)


# ------------------------------------------------------------- the population
def test_population_counts_are_frozen(manifest, protocol):
    assert manifest["n_units"] == 373
    assert protocol["population"]["n_units_total"] == 373
    assert protocol["population"]["n_units_excluded"] == 169
    per_stratum = {name: entry["n_units"] for name, entry in protocol["population"]["strata"].items()}
    assert per_stratum == {"PW-D0": 60, "PW-D1": 60, "PW-D2": 60, "PW-D3": 60,
                           "PW-D4": 60, "PW-D5": 60, "FOLIO": 13}


# The exclusion vocabulary is PINNED: every excluded unit must be excluded for
# one of these fragment violations and nothing else.
EXCLUSION_VOCABULARY = {
    "construct_not_in_fragment:or", "construct_not_in_fragment:xor",
    "construct_not_in_fragment:iff", "construct_not_in_fragment:exists",
    "not_a_literal:exists", "not_a_literal:implies", "not_a_literal:and",
    "not_a_literal:forall", "not_a_literal:or", "not_a_literal:xor",
    "non_rule_conjunction",
    "body:not_a_literal:or", "body:not_a_literal:and", "body:not_a_literal:exists",
    "head:not_a_literal:and", "head:not_a_literal:xor", "head:not_a_literal:or",
    "head:negated_non_atom:and", "head:negated_non_atom:or",
    "negated_non_atom:and", "negated_non_atom:or",
}


def test_every_excluded_unit_is_excluded_for_an_out_of_fragment_construct(protocol):
    observed = set(protocol["population"]["exclusion_reason_counts"])
    assert observed <= EXCLUSION_VOCABULARY, sorted(observed - EXCLUSION_VOCABULARY)
    for unit in protocol["population"]["excluded_units"]:
        assert unit["screen_reasons"], unit
        for reason in unit["screen_reasons"]:
            # strip the role prefix ("premise[3]:" / "conclusion:"), then the
            # family must be one of the PINNED violation classes.
            if reason.startswith("premise["):
                family = reason.split("]", 1)[1].lstrip(":")
            else:
                family = reason.split(":", 1)[1] if ":" in reason else reason
            assert family in EXCLUSION_VOCABULARY, (reason, family)


def test_manifest_carries_no_label(manifest):
    for unit in manifest["units"]:
        assert "label" not in unit
        assert "answer" not in unit
        assert set(unit) >= {"id", "stratum", "family", "depth", "problem_sha256",
                             "in_fragment", "screen_reasons"}


def test_manifest_unit_ids_match_the_rebuilt_population(manifest):
    units = H.build_units_from_manifest(manifest["units"])
    identity = H.assert_unit_set_matches(units, manifest["units"])
    assert identity["n_units"] == manifest["n_units"]
    assert identity["unit_id_set_sha256"] == manifest["unit_id_set_sha256"]


def test_a_changed_source_is_refused(manifest):
    drifted = list(manifest["units"])
    drifted[0] = {**drifted[0], "problem_sha256": "0" * 64}
    with pytest.raises(H.PopulationRefused):
        H.assert_unit_set_matches(H.build_units_from_manifest(manifest["units"]), drifted)


def test_a_dropped_added_or_excluded_unit_is_refused(manifest):
    units = H.build_units_from_manifest(manifest["units"])
    with pytest.raises(H.PopulationRefused):
        H.assert_unit_set_matches(units, manifest["units"][:-1])
    with pytest.raises(H.PopulationRefused):
        H.assert_unit_set_matches(units, list(manifest["units"]) + [{"id": "ghost",
                                                                    "problem_sha256": "0" * 64}])
    excluded = [u for u in P.build_prepared_units() if not u["in_fragment"]][0]
    injected = list(manifest["units"]) + [{"id": excluded["id"], "problem_sha256":
                                           H.digest({"premises": excluded["premises"],
                                                     "query": excluded["query"]})}]
    with pytest.raises(H.PopulationRefused):
        H.assert_unit_set_matches(units, injected)


# ------------------------------------------------------------------ freezing
def test_freeze_then_verify(tmp_path):
    records = [{"id": "u1", "stratum": "S", "classification": "PROMOTED", "answer": "True"}]
    path = tmp_path / "answers_frozen.json"
    digest_value = H.freeze_answers(records, path)
    assert H.verify_freeze(path, digest_value) is True
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["answers_sha256"] == H.digest(payload["answers"])
    path.write_text(path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert H.verify_freeze(path, digest_value) is False


# ------------------------------------------------------------------ the runner
def test_runner_promotes_and_verifies_a_synthetic_unit():
    limits = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))["limits"]
    unit = {"id": "synthetic/one", "stratum": "SYNTH", "suite": "synthetic", "family": "SYNTH",
            "depth": None, "premises": [atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                             var_atom("q", "x"))],
            "query": atom("q", "a")}
    record = H.run_unit(unit, limits)
    assert record["classification"] == "PROMOTED"
    assert record["judgment"] == "True"
    assert record["verification_status"] == "verified"
    assert record["trusted_state_entries"] == 1


def test_runner_refuses_an_out_of_fragment_unit_without_a_judgment():
    limits = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))["limits"]
    unit = {"id": "synthetic/arity", "stratum": "SYNTH", "suite": "synthetic", "family": "SYNTH",
            "depth": None, "premises": [atom("p", "a", "b", "c")], "query": atom("q", "a")}
    record = H.run_unit(unit, limits)
    assert record["classification"] == "STRUCTURAL_REFUSAL"
    assert record["judgment"] is None
    assert record["trusted_state_entries"] in (0, None)


def test_runner_never_reports_a_judgment_for_a_non_promoted_unit():
    limits = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))["limits"]
    prepared = P.build_prepared_units()
    outside = [u for u in prepared if not u["in_fragment"]][0]
    record = H.run_unit(outside, limits)
    assert record["classification"] != "PROMOTED"
    assert record["judgment"] is None


# ------------------------------------------------------------- label separation
def test_executor_cannot_reach_a_label():
    source = (SCRIPTS / "slic_r1_execute.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not any("slic_r1_labels" in name for name in imported)
    assert "load_labels" not in source
    assert "proofwriter_test.jsonl" not in source
    assert "folio_validation.jsonl" not in source


def test_harness_module_names_no_label_file():
    source = (SIR / "prototypes/reasoning/slic_r1_harness.py").read_text(encoding="utf-8")
    assert "proofwriter_test.jsonl" not in source
    assert "folio_validation.jsonl" not in source


def test_the_production_path_reads_labels_and_only_the_scorer_and_validator_do():
    readers = {p.name for p in SCRIPTS.glob("slic_r1_*.py")
               if "slic_r1_labels" in p.read_text(encoding="utf-8")}
    # The scorer joins labels; the validator runs the null control. The
    # PRODUCTION inference path must be in neither set.
    assert "slic_r1_execute.py" not in readers
    assert readers <= {"slic_r1_score.py", "slic_r1_validate.py"}


# ------------------------------------------------------------------- statistics
def test_wilson_interval_boundaries():
    assert L.wilson_interval(0, 0) == (0.0, 1.0)
    low, high = L.wilson_interval(0, 10)
    assert low == 0.0 and 0.0 < high < 0.5
    low, high = L.wilson_interval(10, 10)
    assert high == 1.0 and 0.5 < low < 1.0
    low, high = L.wilson_interval(5, 10)
    assert 0.2 < low < 0.5 and 0.5 < high < 0.8


def test_exact_binomial_known_values():
    assert abs(L.exact_binomial_p(5, 10, 0.5) - 1.0) < 1e-12
    assert abs(L.exact_binomial_p(0, 10, 0.5) - 2 * 0.5 ** 10) < 1e-12
    assert abs(L.exact_binomial_p(10, 10, 0.5) - 2 * 0.5 ** 10) < 1e-12
    assert L.exact_binomial_p(0, 0, 0.5) == 1.0


def test_scoring_reports_both_denominators():
    labels = {"a": "True", "b": "False", "c": "True"}
    records = [{"id": "a", "stratum": "S", "classification": "PROMOTED", "answer": "True"},
               {"id": "b", "stratum": "S", "classification": "PROMOTED", "answer": "True"},
               {"id": "c", "stratum": "S", "classification": "INTEGRATION_REFUSAL", "answer": None}]
    scored = L.score_records(records, labels, ["S"])
    stratum = scored["by_stratum"]["S"]
    assert stratum["n_units"] == 3
    assert stratum["n_evaluated"] == 2
    assert stratum["accuracy_capability"] == 0.5
    assert stratum["accuracy_end_to_end"] == pytest.approx(1 / 3)
    assert stratum["n_correct_end_to_end"] == 1


# ---------------------------------------------------------------- the protocol
def test_protocol_package_is_byte_reproducible():
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r1_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "PROTOCOL_REPRODUCIBLE=True" in run.stdout


def test_protocol_declares_no_execution_authority(protocol):
    assert protocol["authority"]["this_protocol_authorizes_execution"] is False
    assert protocol["endpoints"]["primary"]["alpha"] == 0.05
    assert protocol["endpoints"]["minimum_evaluated_fraction"] == 0.90


def test_protocol_prohibits_substrate_and_external_reasoning(protocol):
    joined = " ".join(protocol["prohibitions"])
    assert "ALS" in joined and "Icarus" in joined
    assert "external prover" in joined and "LLM" in joined
    assert "no R2 rerun" in joined


def test_protocol_states_its_declared_limitations(protocol):
    limitations = " ".join(protocol["declared_limitations"])
    assert "FOLIO" in limitations
    assert "recursion" in limitations.lower()


# -------------------------------------------------------------- recursion probe
def test_probe_units_are_inside_the_fragment_and_name_a_judgment(probe):
    assert len(probe["units"]) == 8
    for unit in probe["units"]:
        assert H.screen_unit(unit["premises"], unit["query"]) == [], unit["id"]
        assert unit["expected_judgment"] in H.JUDGMENTS


def test_probe_covers_the_four_valued_outcomes(probe):
    expected = {unit["expected_judgment"] for unit in probe["units"]}
    assert expected == {"True", "False", "Uncertain", "Conflict"}


def test_probe_includes_recursion_and_cycles(probe):
    ids = {unit["id"] for unit in probe["units"]}
    assert "probe/transitive_cycle" in ids
    assert "probe/self_loop" in ids
    assert "probe/mutual_recursion_negation" in ids


# ------------------------------------------------------------- the run gate
def test_executor_refuses_without_an_authorization(tmp_path):
    outdir = tmp_path / "run"
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r1_execute.py"),
                          "--authorization", str(tmp_path / "absent.json"),
                          "--outdir", str(outdir)], capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED" in (run.stdout + run.stderr)
    assert not outdir.exists()


def test_scorer_refuses_a_tampered_freeze(tmp_path):
    frozen = tmp_path / "answers_frozen_slic.json"
    frozen.write_text(json.dumps({"schema": H.SCHEMA_ANSWERS, "answers": [],
                                   "answers_sha256": H.digest([])}), encoding="utf-8")
    (tmp_path / "answers_frozen_slic.sha256").write_text("0" * 64 + "  answers_frozen_slic.json\n",
                                                         encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPTS / "slic_r1_score.py"),
                          "--outdir", str(tmp_path)], capture_output=True, text=True, cwd=SIR)
    assert run.returncode != 0
    assert "REFUSED" in (run.stdout + run.stderr)
