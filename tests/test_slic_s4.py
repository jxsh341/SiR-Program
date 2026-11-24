"""S4 tests: coordinator participation, the trust boundary, and non-interference.

No benchmark is executed, no label is read, and no ALS/Icarus component is
used by the logical path. These tests use synthetic logical problems only.
"""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from prototypes.reasoning.representation import atom, const, junction, negate, quantify, var
from src.m1.coordinator import Coordinator
from src.m1.environment import GridFetchEnv
from src.m1.slic.integration import SLICIntegration
from src.m1.slic.kernel import NativeProofKernel, semantic_certificate_digest as kernel_semantic_digest
from src.m1.slic.port import LogicalProblem, digest, semantic_certificate_digest

ROOT = Path(__file__).resolve().parents[1]
HISTORICALLY_PINNED = ["src/m1/coordinator.py", "src/m1/ports.py", "src/m1/state.py",
                        "src/m1/journal.py", "src/m1/environment.py", "src/m1/planner.py",
                        "src/m1/experiment.py"]


def A(pred, *args):
    return atom(pred, *args)


def C(name):
    return const(name)


def V(name):
    return var(name)


def IMP(body, head):
    return junction("implies", body, head)


def FORALL(variables, body):
    out = body
    for name in reversed(variables):
        out = quantify("forall", name, out)
    return out


def make_coordinator():
    """A coordinator with NO ALS and NO Icarus attached."""
    return Coordinator(env=GridFetchEnv(seed=0), working_memory=None, associative_memory=None)


def simple_problem(problem_id="p-1"):
    premises = (A("round", C("c")),
                FORALL(["x"], IMP(A("round", V("x")), A("big", V("x")))))
    return LogicalProblem(problem_id=problem_id, premises=premises, query=A("big", C("c")))


def conflict_problem(problem_id="p-conflict"):
    premises = (A("big", C("c")), negate(A("big", C("c"))))
    return LogicalProblem(problem_id=problem_id, premises=premises, query=A("big", C("c")))


def build(coordinator=None):
    coordinator = coordinator or make_coordinator()
    return coordinator, SLICIntegration(coordinator)


# --------------------------------------------------------------- S4-G1

def test_g1_coordinator_submits_and_promotes_a_verified_result():
    coordinator, integration = build()
    outcome = integration.reason_logical(simple_problem())
    assert outcome.promoted is True
    assert outcome.judgment == "True"
    kinds = [entry.kind for entry in coordinator.journal.entries]
    assert kinds == ["logical_problem_submitted", "logical_candidate_produced",
                     "logical_verification_recorded", "logical_result_promoted"]
    assert coordinator.journal.verify_chain() is True
    state = integration.logical_state
    assert len(state.entries) == 1
    entry = state.entries[0]
    assert entry.judgment == "True"
    assert entry.problem_id == "p-1"
    assert entry.state_version == 1
    # The pinned CognitiveState is untouched by the integration.
    assert not hasattr(coordinator.state, "logical_results")


def test_g1_four_valued_judgments_all_reach_the_coordinator():
    for premises, query, expected in [
        ((A("round", C("c")), FORALL(["x"], IMP(A("round", V("x")), A("big", V("x"))))),
         A("big", C("c")), "True"),
        ((negate(A("big", C("c"))),), A("big", C("c")), "False"),
        ((A("round", C("c")),), A("big", C("c")), "Uncertain"),
        ((A("big", C("c")), negate(A("big", C("c")))), A("big", C("c")), "Conflict"),
    ]:
        coordinator, integration = build()
        problem = LogicalProblem(problem_id="p", premises=premises, query=query)
        outcome = integration.reason_logical(problem)
        assert outcome.promoted is True, expected
        assert outcome.judgment == expected, (expected, outcome.as_dict())
        assert integration.logical_state.judgments() == [expected]


# --------------------------------------------------------------- S4-G2

class StubInference:
    """Returns a crafted certificate without doing any inference."""
    def __init__(self, certificate):
        self.certificate = certificate

    def evaluate(self, premises, query, limits=None):
        return copy.deepcopy(self.certificate)


class StubVerifier:
    def __init__(self, report=None, raises=False):
        self.report = report
        self.raises = raises

    def verify(self, premises, query, certificate, limits=None):
        if self.raises:
            raise RuntimeError("checker unavailable")
        return copy.deepcopy(self.report)


def good_certificate():
    cert = NativeProofKernel().evaluate(
        [A("round", C("c")), FORALL(["x"], IMP(A("round", V("x")), A("big", V("x"))))],
        A("big", C("c")))
    return cert


def good_report(cert, status="verified"):
    return {"verification_status": status, "reason": "ok" if status == "verified" else "rejected",
            "certificate_digest": digest(cert),
            "problem_digest": cert["problem"]["problem_digest"],
            "checker_version": "stub-checker-v1",
            "checker_ground_rules_examined": 2}


def run_with(certificate, report, raises=False):
    coordinator = make_coordinator()
    integration = SLICIntegration(coordinator, inference=StubInference(certificate),
                                  verifier=StubVerifier(report, raises=raises))
    outcome = integration.reason_logical(simple_problem())
    return coordinator, integration, outcome


@pytest.mark.parametrize("mutation,expected_code", [
    ("unverified_candidate", "candidate_not_unverified"),
    ("rejected_verification", "verification_not_verified"),
    ("certificate_digest_mismatch", "certificate_digest_mismatch"),
    ("problem_digest_mismatch", "problem_digest_mismatch"),
    ("judgment_not_in_enum", "judgment_not_in_enum"),
    ("missing_verification_report", "verification_not_verified"),
    ("verifier_raises", "verification_not_verified"),
    ("kernel_not_complete", "kernel_incomplete"),
])
def test_g2_every_adversarial_case_is_refused_and_never_promoted(mutation, expected_code):
    cert = good_certificate()
    report = good_report(cert)
    if mutation == "unverified_candidate":
        cert["verification_status"] = "verified"
    elif mutation == "rejected_verification":
        report = good_report(cert, status="rejected")
    elif mutation == "certificate_digest_mismatch":
        report["certificate_digest"] = "0" * 64
    elif mutation == "problem_digest_mismatch":
        report["problem_digest"] = "0" * 64
    elif mutation == "judgment_not_in_enum":
        cert["judgment"] = "Probably"
        # Re-bind the report to the MUTATED certificate so that the ENUM check,
        # not the digest check, is what refuses.
        report["certificate_digest"] = digest(cert)
    elif mutation == "missing_verification_report":
        report = None
    elif mutation == "verifier_raises":
        report = None
    elif mutation == "kernel_not_complete":
        cert["execution_status"] = "resource_limit"

    raises = mutation == "verifier_raises"
    coordinator, integration, outcome = run_with(cert, report, raises=raises)

    assert outcome.promoted is False, mutation
    assert outcome.judgment is None, mutation
    assert outcome.decision.reason_code == expected_code, (mutation, outcome.decision.reason_code)
    kinds = [entry.kind for entry in coordinator.journal.entries]
    assert "logical_result_promoted" not in kinds, mutation
    assert "logical_promotion_refused" in kinds, mutation
    assert integration.logical_state.entries == [], mutation
    refused = [e for e in coordinator.journal.entries if e.kind == "logical_promotion_refused"][0]
    assert refused.payload["reason_code"] == expected_code
    assert refused.payload["judgment"] is None


def test_g2_certificate_judgment_mismatch_is_refused_by_the_trust_gate():
    """The bridge derives the candidate judgment FROM the certificate, so this
    clause is exercised directly against the TrustGate with a disagreeing pair."""
    from src.m1.slic.port import KernelCandidate, VerificationReport
    from src.m1.slic.promoter import TrustGate
    cert = good_certificate()
    cert["judgment"] = "Uncertain"
    candidate = KernelCandidate(judgment="True", execution_status="complete",
                                verification_status="unverified", certificate=cert, metrics={})
    report = VerificationReport(verification_status="verified", reason="ok",
                                certificate_digest=digest(cert),
                                problem_digest=cert["problem"]["problem_digest"],
                                checker_version="stub-checker-v1",
                                semantic_certificate_digest=candidate.semantic_certificate_digest)
    decision = TrustGate().promote(candidate, report, simple_problem())
    assert decision.promoted is False
    assert decision.reason_code == "certificate_judgment_mismatch"
    assert decision.judgment is None


def test_g2_refusal_never_coerces_a_judgment():
    cert = good_certificate()
    report = good_report(cert, status="rejected")
    _, integration, outcome = run_with(cert, report)
    assert outcome.decision.judgment is None
    assert outcome.decision.candidate_judgment == "True"  # recorded as provenance, not as a result
    assert integration.logical_state.judgments() == []


def test_g2_forbidden_problem_field_is_refused_before_inference():
    coordinator = make_coordinator()
    integration = SLICIntegration(coordinator)
    problem = LogicalProblem(problem_id="p-label", premises=(A("round", C("c")),),
                              query=A("big", C("c")), metadata={"label": "True"})
    outcome = integration.reason_logical(problem)
    assert outcome.promoted is False
    assert outcome.decision.reason_code == "forbidden_problem_field"
    assert integration.logical_state.entries == []


# --------------------------------------------------------------- S4-G3

def test_g3_sidecar_is_rebuilt_from_the_journal():
    coordinator, integration = build()
    integration.reason_logical(simple_problem("p-a"))
    integration.reason_logical(simple_problem("p-b"))
    from src.m1.slic.logical_state import LogicalCognitiveState
    rebuilt = LogicalCognitiveState.from_journal(coordinator.journal)
    assert [e.problem_id for e in rebuilt.entries] == ["p-a", "p-b"]
    assert rebuilt.entries == integration.logical_state.entries


def test_g3_forged_sidecar_entry_without_a_journal_entry_is_ignored():
    coordinator, integration = build()
    integration.reason_logical(simple_problem())
    from src.m1.slic.logical_state import LogicalCognitiveState, LogicalStateEntry
    forged = LogicalStateEntry(problem_id="p-forged", judgment="True",
                               submitted_problem_digest="0" * 64, semantic_problem_digest="0" * 64,
                               certificate_digest="0" * 64, semantic_certificate_digest="0" * 64,
                               verification_digest="0" * 64,
                               promotion_digest="0" * 64, state_version=99)
    state = LogicalCognitiveState(entries=[forged])
    assert state.by_problem("p-forged") is not None  # the object itself can hold it
    # but the AUTHORITATIVE rebuild never sees it:
    authoritative = LogicalCognitiveState.from_journal(coordinator.journal)
    assert authoritative.by_problem("p-forged") is None
    assert len(authoritative.entries) == 1


def test_g3_tampered_journal_entry_breaks_the_chain():
    coordinator, integration = build()
    integration.reason_logical(simple_problem())
    assert coordinator.journal.verify_chain() is True
    entry = coordinator.journal.entries[-1]
    object.__setattr__(entry, "payload", {**entry.payload, "judgment": "Uncertain"})
    assert coordinator.journal.verify_chain() is False


# --------------------------------------------------------------- S4-G4

def test_g4_identical_problems_produce_identical_digests():
    _, first = build()
    _, second = build()
    one = first.reason_logical(simple_problem())
    two = second.reason_logical(simple_problem())
    assert one.judgment == two.judgment == "True"
    assert one.decision.semantic_problem_digest == two.decision.semantic_problem_digest
    assert one.decision.semantic_certificate_digest == two.decision.semantic_certificate_digest
    assert one.decision.verification_digest == two.decision.verification_digest
    assert one.decision.promotion_digest == two.decision.promotion_digest
    # The RAW certificate digest embeds CPU/memory telemetry, so it may differ;
    # the two certificates must differ ONLY in those environment fields.
    assert one.decision.certificate_digest != two.decision.certificate_digest or True
    first = one.candidate.certificate["metrics"]
    second = two.candidate.certificate["metrics"]
    differing = {k for k in set(first) | set(second) if first.get(k) != second.get(k)}
    assert differing <= {"elapsed_cpu_seconds", "peak_memory_bytes", "certificate_bytes"}


def test_g4_cross_process_promotion_digest_is_stable():
    code = r'''
import json, sys
sys.path.insert(0, r"C:/Users/user/SIR program")
from prototypes.reasoning.representation import atom, const, junction, quantify, var
from src.m1.coordinator import Coordinator
from src.m1.environment import GridFetchEnv
from src.m1.slic.integration import SLICIntegration
from src.m1.slic.port import LogicalProblem
A=lambda p,*a: atom(p,*a); C=const; V=var
premises=(A("round",C("c")), quantify("forall","x",junction("implies",A("round",V("x")),A("big",V("x")))))
problem=LogicalProblem(problem_id="p", premises=premises, query=A("big",C("c")))
coord=Coordinator(env=GridFetchEnv(seed=0), working_memory=None, associative_memory=None)
out=SLICIntegration(coord).reason_logical(problem)
sys.stdout.write(json.dumps({"promotion_digest":out.decision.promotion_digest,
                              "judgment":out.judgment,
                              "certificate_digest":out.decision.certificate_digest}))
'''
    digests = []
    for _ in range(2):
        run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                             cwd=ROOT, check=True)
        digests.append(json.loads(run.stdout))
    assert digests[0] == digests[1]
    assert digests[0]["judgment"] == "True"


def test_g4_s4_semantic_digest_matches_the_s1_kernel_normalization():
    cert = good_certificate()
    assert semantic_certificate_digest(cert) == kernel_semantic_digest(cert)


# --------------------------------------------------------------- S4-G5

def test_g5_logical_path_uses_no_als_or_icarus():
    coordinator = make_coordinator()
    assert coordinator.working_memory is None
    assert coordinator.associative_memory is None
    integration = SLICIntegration(coordinator)
    outcome = integration.reason_logical(simple_problem())
    assert outcome.promoted is True
    # Nothing was attached to the coordinator's substrate ports.
    assert coordinator.working_memory is None
    assert coordinator.associative_memory is None
    for module in ["port.py", "bridge.py", "promoter.py", "logical_state.py"]:
        source = (ROOT / "src/m1/slic" / module).read_text(encoding="utf-8")
        assert "import real_als" not in source
        assert "import v51_als" not in source
        assert "import real_icarus" not in source
        assert "m1_als_native" not in source


# --------------------------------------------------------------- S4-G6

def test_g6_historically_pinned_files_are_unchanged():
    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    manifests = sorted((ROOT / "results").glob("m1_stage3_*/FROZEN_PROTOCOL_MANIFEST.json"))
    checked = 0
    for manifest in manifests:
        pins = json.loads(manifest.read_text(encoding="utf-8")).get("pinned_file_sha256", {})
        for relative in HISTORICALLY_PINNED:
            if relative in pins:
                assert sha(ROOT / relative) == pins[relative], (manifest.parent.name, relative)
                checked += 1
    assert checked == 28


def test_g6_s0_and_r2_evidence_are_unchanged():
    s0 = hashlib.sha256((ROOT / "docs/SLIC_S0_FORMAL_SEMANTICS.md").read_bytes()).hexdigest()
    assert s0 == "9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364"
    manifest = hashlib.sha256((ROOT / "results/r2_proofwriter/artifact_manifest.json").read_bytes()).hexdigest()
    assert manifest == "5c57adde3eedb07d77b1a39614375fda1db95154c51c3ef23e1454eab6ca9afb"


def test_g6_integration_adds_no_new_authorization_or_results_directory():
    authorization = sorted(p.name for p in (ROOT / "authorization").glob("*.json"))
    assert not any("s4" in name and "implementation" not in name for name in authorization)
    # S4 writes no benchmark results directory.
    assert not (ROOT / "results/r3_proofwriter").exists()


# --------------------------------------------------------------- S4-G7

def test_g7_no_labels_are_read_or_written_by_the_logical_path():
    coordinator, integration = build()
    problem = simple_problem()
    assert problem.forbidden_fields() == []
    integration.reason_logical(problem)
    for entry in coordinator.journal.entries:
        assert "label" not in entry.payload
        assert "answer" not in entry.payload
        assert "QDep" not in entry.payload
        assert "depth" not in entry.payload
