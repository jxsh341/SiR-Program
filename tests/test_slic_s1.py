"""S1 tests: normative semantics, independent checking, costs and determinism.

No benchmark labels are read and no benchmark score is computed. The only corpus
check is label-free STRUCTURAL parse coverage of the R1-encoded input formulas.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from prototypes.reasoning.representation import atom, const, junction, negate, quantify, var
from src.m1.slic import IndependentCertificateChecker, NativeProofKernel
from src.m1.slic.kernel import canonical, semantic_certificate_digest, semantic_certificate_view

ROOT = Path(__file__).resolve().parents[1]
KERNEL = NativeProofKernel()
CHECKER = IndependentCertificateChecker()


def A(pred, *args):
    return atom(pred, *args)


def C(name):
    return const(name)


def V(name):
    return var(name)


def N(f):
    return negate(f)


def AND(*items):
    out = items[0]
    for item in items[1:]:
        out = junction("and", out, item)
    return out


def IMP(body, head):
    return junction("implies", body, head)


def FORALL(variables, body):
    out = body
    for name in reversed(variables):
        out = quantify("forall", name, out)
    return out


def direct_case():
    premises = [A("round", C("c")), FORALL(["x"], IMP(A("round", V("x")), A("big", V("x"))))]
    return premises, A("big", C("c"))


def recursive_case():
    premises = [
        A("edge", C("a"), C("b")), A("edge", C("b"), C("c")), A("edge", C("c"), C("a")),
        FORALL(["x", "y"], IMP(A("edge", V("x"), V("y")), A("path", V("x"), V("y")))),
        FORALL(["x", "y", "z"], IMP(AND(A("path", V("x"), V("y")), A("edge", V("y"), V("z"))),
                                      A("path", V("x"), V("z")))),
    ]
    return premises, A("path", C("a"), C("c"))


def certified(premises, query, expected):
    cert = KERNEL.evaluate(premises, query)
    assert cert["execution_status"] == "complete", cert
    assert cert["judgment"] == expected, cert
    report = CHECKER.verify(premises, query, cert)
    assert report["verification_status"] == "verified", report
    return cert, report


def test_s0_direct_rule_and_exact_costs():
    premises, query = direct_case()
    cert, report = certified(premises, query, "True")
    m = cert["metrics"]
    assert m["domain_size"] == 1
    assert m["ground_rule_instances"] == 1
    assert m["body_binding_candidates"] == 2  # one derivation pass + terminal no-change pass
    assert m["body_matches"] == 1
    assert m["derived_literals"] == m["proof_steps"] == 1
    assert m["closure_iterations"] == 2
    assert m["closure_size"] == 2
    assert m["certificate_bytes"] == len(canonical(cert).encode("utf-8"))
    assert report["checker_ground_rules_examined"] == 2


def test_s0_negative_body_literal_is_not_negation_as_failure():
    premises = [N(A("red", C("c"))), FORALL(["x"], IMP(N(A("red", V("x"))), A("pale", V("x"))))]
    certified(premises, A("pale", C("c")), "True")


def test_s0_complement_derivation_is_false():
    certified([N(A("big", C("c")))], A("big", C("c")), "False")
    # Complementation is involutive for a negated query too.
    certified([A("big", C("c"))], N(A("big", C("c"))), "False")
    certified([N(A("big", C("c")))], N(A("big", C("c"))), "True")


def test_s0_open_world_uncertain_is_not_false():
    premises = [A("round", C("c"))]
    certified(premises, A("big", C("c")), "Uncertain")
    certified(premises, N(A("big", C("c"))), "Uncertain")


def test_s0_conflict_and_local_non_explosion():
    premises = [A("big", C("c")), N(A("big", C("c"))), A("round", C("c"))]
    certified(premises, A("big", C("c")), "Conflict")
    certified(premises, A("round", C("d")), "Uncertain")


def test_s0_recursive_cycle_terminates_with_acyclic_ranked_proof():
    premises, query = recursive_case()
    cert, _ = certified(premises, query, "True")
    ranks = {json.dumps(step["head"], sort_keys=True): step["rank"] for step in cert["proof_steps"]}
    assert max(ranks.values()) >= 2
    for step in cert["proof_steps"]:
        assert all(body["rank"] < step["rank"] for body in step["body"])


def test_s0_independent_variable_scopes_and_conjunction():
    premises = [
        A("red", C("c")), A("green", C("c")),
        FORALL(["x"], IMP(A("red", V("x")), A("big", V("x")))),
        FORALL(["x"], IMP(A("green", V("x")), A("round", V("x")))),
        FORALL(["x"], IMP(AND(A("big", V("x")), A("round", V("x"))), A("ready", V("x")))),
    ]
    cert, _ = certified(premises, A("ready", C("c")), "True")
    final = [s for s in cert["proof_steps"] if s["head"]["pred"] == "ready"]
    assert len(final) == 1 and final[0]["rank"] == 2


def test_query_only_constant_is_part_of_domain():
    premises = [A("round", C("c")), FORALL(["x"], IMP(A("round", V("x")), A("big", V("x"))))]
    # round(d) is absent, so big(d) is uncertain even though d only occurs in the query.
    certified(premises, A("big", C("d")), "Uncertain")


@pytest.mark.parametrize("limits", [
    {"max_ground_instances": 0},
    {"max_body_binding_candidates": 0},
    {"max_derivations": 0},
    {"max_closure_iterations": 0},
    {"max_certificate_bytes": 10},
    {"max_cpu_seconds": 0},
    {"max_peak_memory_bytes": 1},
])
def test_every_resource_limit_is_explicit_never_uncertain(limits):
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query, limits)
    assert cert["execution_status"] == "resource_limit", cert
    assert cert["judgment"] is None
    assert cert["verification_status"] == "unverified"


def test_checker_resource_limit_is_not_verified():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    report = CHECKER.verify(premises, query, cert, {"max_ground_instances": 0})
    assert report["verification_status"] == "resource_limit"


@pytest.mark.parametrize("raw,query,status,reason", [
    # x occurs nowhere in the rule: a vacuous prenex binder.
    ([FORALL(["x"], IMP(A("big", C("c")), A("big", C("c"))))], A("big", C("c")), "malformed", "vacuous_binder"),
    ([FORALL(["x"], IMP(A("red", C("c")), A("big", V("x"))))], A("big", C("c")), "malformed", "unsafe_rule"),
    ([A("red", V("x"))], A("red", C("c")), "malformed", "free_variable"),
    ([N(N(A("red", C("c"))))], A("red", C("c")), "unsupported", "negation_depth"),
    ([quantify("exists", "x", A("red", V("x")))], A("red", C("c")), "unsupported", "non_rule_formula"),
    ([A("red", C("a"), C("b"), C("c"))], A("red", C("a")), "unsupported", "predicate_arity"),
    ([A("red", C("a")), A("red", C("a"), C("b"))], A("red", C("a")), "malformed", "predicate_arity_mismatch"),
])
def test_input_contract_failures_are_reason_coded(raw, query, status, reason):
    result = KERNEL.evaluate(raw, query)
    assert result["execution_status"] == status, result
    assert result["reason"] == reason, result
    assert result["judgment"] is None


def test_premise_and_body_order_have_identical_semantic_certificates():
    p = [
        A("red", C("c")), A("green", C("c")),
        FORALL(["x"], IMP(AND(A("red", V("x")), A("green", V("x"))), A("big", V("x")))),
    ]
    q = A("big", C("c"))
    one = KERNEL.evaluate(p, q)
    p_reversed = [p[2], p[1], p[0]]
    two = KERNEL.evaluate(p_reversed, q)
    assert semantic_certificate_digest(one) == semantic_certificate_digest(two)
    # Re-associating and reversing the conjunction also preserves semantic identity.
    reordered = [p[0], p[1], FORALL(["x"], IMP(AND(A("green", V("x")), A("red", V("x"))), A("big", V("x"))))]
    three = KERNEL.evaluate(reordered, q)
    assert semantic_certificate_digest(one) == semantic_certificate_digest(three)


def test_cross_process_determinism_is_byte_identical_after_telemetry_normalization():
    code = r'''
import json, sys
sys.path.insert(0, r"C:/Users/user/SIR program")
from prototypes.reasoning.representation import atom, const, junction, quantify, var
from src.m1.slic import NativeProofKernel
from src.m1.slic.kernel import canonical, semantic_certificate_view
A=lambda p,*a: atom(p,*a); C=const; V=var
premises=[A("edge",C("a"),C("b")),A("edge",C("b"),C("c")),A("edge",C("c"),C("a")),
 quantify("forall","x",quantify("forall","y",junction("implies",A("edge",V("x"),V("y")),A("path",V("x"),V("y"))))),
 quantify("forall","x",quantify("forall","y",quantify("forall","z",junction("implies",junction("and",A("path",V("x"),V("y")),A("edge",V("y"),V("z"))),A("path",V("x"),V("z"))))))]
cert=NativeProofKernel().evaluate(premises,A("path",C("a"),C("c")))
sys.stdout.write(canonical(semantic_certificate_view(cert)))
'''
    outputs = []
    for _ in range(2):
        run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                             cwd=ROOT, check=True)
        outputs.append(run.stdout)
    assert outputs[0] == outputs[1]


def test_checker_rejects_forged_proof_head():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    forged = copy.deepcopy(cert)
    forged["proof_steps"][0]["head"] = A("ready", C("c"))
    report = CHECKER.verify(premises, query, forged)
    assert report["verification_status"] == "rejected"


def test_checker_rejects_wrong_substitution():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    forged = copy.deepcopy(cert)
    forged["proof_steps"][0]["substitution"]["x"] = "d"
    report = CHECKER.verify(premises, query, forged)
    assert report["verification_status"] == "rejected"


def test_checker_rejects_missing_and_cyclic_evidence():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    for evidence in ["fact_missing", cert["proof_steps"][0]["step_id"]]:
        forged = copy.deepcopy(cert)
        forged["proof_steps"][0]["body"][0]["evidence"] = evidence
        report = CHECKER.verify(premises, query, forged)
        assert report["verification_status"] == "rejected"


def test_checker_rejects_wrong_rank_and_order():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    forged = copy.deepcopy(cert)
    forged["proof_steps"][0]["rank"] = 0
    report = CHECKER.verify(premises, query, forged)
    assert report["verification_status"] == "rejected"


def test_checker_rejects_removed_or_extra_closure_facts():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    removed = copy.deepcopy(cert)
    removed["closure"]["literals"].pop()
    assert CHECKER.verify(premises, query, removed)["verification_status"] == "rejected"
    extra = copy.deepcopy(cert)
    extra["closure"]["literals"].append(A("ready", C("c")))
    assert CHECKER.verify(premises, query, extra)["verification_status"] == "rejected"


def test_checker_rejects_forged_saturation_and_grounding_digests():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    for field in ["complete_grounding_digest", "closure_digest"]:
        forged = copy.deepcopy(cert)
        forged["saturation"][field] = "0" * 64
        assert CHECKER.verify(premises, query, forged)["verification_status"] == "rejected"


def test_checker_rejects_judgment_tampering_and_missing_conflict_proof():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    for value in ["False", "Uncertain", "Conflict"]:
        forged = copy.deepcopy(cert)
        forged["judgment"] = value
        assert CHECKER.verify(premises, query, forged)["verification_status"] == "rejected"


def test_checker_rejects_label_in_semantic_payload():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    forged = copy.deepcopy(cert)
    forged["problem"]["label"] = "True"
    report = CHECKER.verify(premises, query, forged)
    assert report["verification_status"] == "rejected"
    assert "forbidden_semantic_key" in report["reason"]


def test_checker_rejects_metric_tampering():
    premises, query = direct_case()
    cert = KERNEL.evaluate(premises, query)
    for key in ["domain_size", "ground_rule_instances", "closure_size", "certificate_bytes"]:
        forged = copy.deepcopy(cert)
        forged["metrics"][key] += 1
        report = CHECKER.verify(premises, query, forged)
        assert report["verification_status"] == "rejected", key


def test_kernel_and_checker_are_genuinely_independent_components():
    kernel_source = (ROOT / "src/m1/slic/kernel.py").read_text(encoding="utf-8")
    checker_source = (ROOT / "src/m1/slic/checker.py").read_text(encoding="utf-8")
    # The checker must not import or call the inference engine.
    assert "from .kernel" not in checker_source
    assert "import kernel" not in checker_source
    assert "NativeProofKernel" not in checker_source
    # The kernel must never call the checker to produce or select its answer.
    assert "from .checker" not in kernel_source
    assert "IndependentCertificateChecker" not in kernel_source
    assert "checker.verify" not in kernel_source


def test_proofwriter_structural_coverage_without_labels_or_inference():
    """All 360 label-free R1 forms fit S0; no query is evaluated here."""
    path = Path("C:/Users/user/recon/encoded/proofwriter_encoded.jsonl")
    if not path.exists():
        pytest.skip("label-free R1 corpus artefact is unavailable")
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 360
    total_ground = 0
    for record in records:
        premises = [p["formula"] for p in record["premises"]]
        query = record["conclusion"]["formula"]
        inspected = KERNEL.inspect(premises, query)
        assert inspected["execution_status"] == "complete", (record["id"], inspected)
        total_ground += inspected["ground_rule_instances"]
    assert total_ground > 0
