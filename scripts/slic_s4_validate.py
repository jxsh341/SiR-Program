"""S4 validation: suite, trust-boundary mutation battery, pins and regression.

A mutation is applied to a COPY of the SLIC integration package, imported as an
isolated package, and run against a detector. Every mutation must be DETECTED.
This is implementation validation: no benchmark, no labels, no ALS/Icarus.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SLIC = ROOT / "src/m1/slic"
OUT = ROOT / "results/slic_s4_validation"

from prototypes.reasoning.representation import atom, const, junction, negate, quantify, var
from src.m1.coordinator import Coordinator
from src.m1.environment import GridFetchEnv

MUTATIONS = [
    ("M1_verification_status_check_removed", "promoter.py",
     'if report.verification_status != "verified":', "if False:",
     "rejected_verification_must_not_promote"),
    ("M2_certificate_digest_check_removed", "promoter.py",
     "if report.certificate_digest != actual_certificate_digest:", "if False:",
     "certificate_digest_mismatch_must_not_promote"),
    ("M3_problem_digest_check_removed", "promoter.py",
     "if report.problem_digest != semantic:", "if False:",
     "problem_digest_mismatch_must_not_promote"),
    ("M4_judgment_enum_check_removed", "promoter.py",
     "if candidate.judgment not in self.allowed_judgments:", "if False:",
     "out_of_enum_judgment_must_not_promote"),
    ("M5_judgment_agreement_check_removed", "promoter.py",
     'if certificate.get("judgment") != candidate.judgment:', "if False:",
     "disagreeing_judgment_must_not_promote"),
    ("M6_self_certified_candidate_check_removed", "promoter.py",
     'if candidate.verification_status != "unverified":', "if False:",
     "self_certified_candidate_must_not_promote"),
    ("M7_refusal_coerces_a_judgment", "promoter.py",
     "promoted=False, reason_code=code, judgment=None,", "promoted=False, reason_code=code, judgment=candidate.judgment,",
     "refusal_must_carry_no_judgment"),
    ("M8_state_accepts_any_journal_kind", "logical_state.py",
     'if getattr(entry, "kind", None) != PROMOTED_KIND:', "if False:",
     "only_promoted_journal_entries_may_enter_state"),
    ("M9_bridge_writes_promotion_on_refusal", "bridge.py",
     "if decision.promoted:", "if True:", "refusal_must_not_write_a_promotion_entry"),
]


def A(pred, *args):
    return atom(pred, *args)


def C(name):
    return const(name)


def V(name):
    return var(name)


def make_problem():
    premises = (A("round", C("c")),
                quantify("forall", "x", junction("implies", A("round", V("x")), A("big", V("x")))))
    return premises, A("big", C("c"))


def load_mutant(mutations: Dict[str, tuple[str, str]], index: int):
    """Copy the whole package, apply the mutation, import it in isolation."""
    tmp = Path(tempfile.mkdtemp(prefix="slic_s4_mutant_"))
    pkg = tmp / f"slic_mutant_{index}"
    shutil.copytree(SLIC, pkg)
    for filename, (old, new) in mutations.items():
        path = pkg / filename
        text = path.read_text(encoding="utf-8")
        if old not in text:
            shutil.rmtree(tmp, ignore_errors=True)
            raise RuntimeError(f"mutation anchor not found in {filename}: {old!r}")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
    name = f"slic_mutant_{index}"
    spec = importlib.util.spec_from_file_location(name, pkg / "__init__.py",
                                                  submodule_search_locations=[str(pkg)])
    if spec is None or spec.loader is None:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(f"could not load mutant package {name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module, tmp


def detect(pkg, detector: str) -> Dict[str, Any]:
    import importlib
    port = importlib.import_module(f"{pkg.__name__}.port")
    promoter = importlib.import_module(f"{pkg.__name__}.promoter")
    logical_state = importlib.import_module(f"{pkg.__name__}.logical_state")
    bridge_mod = importlib.import_module(f"{pkg.__name__}.bridge")
    from src.m1.slic.kernel import NativeProofKernel

    premises, query = make_problem()
    cert = NativeProofKernel().evaluate(list(premises), query)
    cert_digest = port.digest(cert)

    def candidate(judgment=None, verification_status="unverified", certificate=None):
        certificate = certificate if certificate is not None else cert
        return port.KernelCandidate(
            judgment=judgment if judgment is not None else certificate.get("judgment"),
            execution_status=certificate.get("execution_status", "complete"),
            verification_status=verification_status, certificate=certificate, metrics={})

    def report(status="verified", certificate_digest=None, problem_digest=None,
               semantic=None, checker_version="stub-v1"):
        return port.VerificationReport(
            verification_status=status, reason="ok" if status == "verified" else "rejected",
            certificate_digest=certificate_digest if certificate_digest is not None else cert_digest,
            problem_digest=problem_digest if problem_digest is not None else cert["problem"]["problem_digest"],
            checker_version=checker_version, counters={},
            semantic_certificate_digest=semantic if semantic is not None else port.semantic_certificate_digest(cert))

    problem = port.LogicalProblem(problem_id="p", premises=premises, query=query)

    if detector == "rejected_verification_must_not_promote":
        decision = promoter.TrustGate().promote(candidate(), report(status="rejected"), problem)
        return {"detected": decision.promoted is True, "observed": decision.promoted}
    if detector == "certificate_digest_mismatch_must_not_promote":
        decision = promoter.TrustGate().promote(candidate(), report(certificate_digest="0" * 64), problem)
        return {"detected": decision.promoted is True, "observed": decision.promoted}
    if detector == "problem_digest_mismatch_must_not_promote":
        decision = promoter.TrustGate().promote(candidate(), report(problem_digest="0" * 64), problem)
        return {"detected": decision.promoted is True, "observed": decision.promoted}
    if detector == "out_of_enum_judgment_must_not_promote":
        # Mirror the REAL path: the kernel's judgment comes FROM the
        # certificate, so an out-of-enum judgment appears in BOTH. The enum
        # clause is then the only thing standing between it and promotion.
        tampered = dict(cert)
        tampered["judgment"] = "Probably"
        decision = promoter.TrustGate().promote(
            candidate(judgment="Probably", certificate=tampered),
            report(certificate_digest=port.digest(tampered),
                   semantic=port.semantic_certificate_digest(tampered)), problem)
        return {"detected": decision.promoted is True, "observed": decision.promoted}
    if detector == "disagreeing_judgment_must_not_promote":
        tampered = dict(cert)
        tampered["judgment"] = "Uncertain"
        decision = promoter.TrustGate().promote(candidate(judgment="True", certificate=tampered),
                                                 report(certificate_digest=port.digest(tampered),
                                                        semantic=port.semantic_certificate_digest(tampered)), problem)
        return {"detected": decision.promoted is True, "observed": decision.promoted}
    if detector == "self_certified_candidate_must_not_promote":
        decision = promoter.TrustGate().promote(candidate(verification_status="verified"), report(), problem)
        return {"detected": decision.promoted is True, "observed": decision.promoted}
    if detector == "refusal_must_carry_no_judgment":
        decision = promoter.TrustGate().promote(candidate(), report(status="rejected"), problem)
        return {"detected": decision.judgment is not None, "observed": decision.judgment}
    if detector == "only_promoted_journal_entries_may_enter_state":
        coordinator = Coordinator(env=GridFetchEnv(seed=0), working_memory=None, associative_memory=None)
        coordinator.journal.append("coordinator", "logical_verification_recorded",
                                   problem_id="p", judgment="True",
                                   submitted_problem_digest="0" * 64, semantic_problem_digest="0" * 64,
                                   certificate_digest="0" * 64, semantic_certificate_digest="0" * 64,
                                   verification_digest="0" * 64, promotion_digest="0" * 64,
                                   state_version=1)
        state = logical_state.LogicalCognitiveState.from_journal(coordinator.journal)
        return {"detected": len(state.entries) > 0, "observed": len(state.entries)}
    if detector == "refusal_must_not_write_a_promotion_entry":
        coordinator = Coordinator(env=GridFetchEnv(seed=0), working_memory=None, associative_memory=None)

        class StubInference:
            def evaluate(self, premises, query, limits=None):
                return cert

        class StubVerifier:
            def verify(self, premises, query, certificate, limits=None):
                return {"verification_status": "rejected", "reason": "nope",
                        "certificate_digest": port.digest(certificate),
                        "problem_digest": certificate["problem"]["problem_digest"],
                        "checker_version": "stub-v1"}

        integration = bridge_mod.LogicalCoordinatorBridge(
            coordinator=coordinator, inference=StubInference(), verifier=StubVerifier(),
            promoter=promoter.TrustGate())
        integration.reason_logical(problem)
        kinds = [e.kind for e in coordinator.journal.entries]
        return {"detected": "logical_result_promoted" in kinds, "observed": kinds}
    raise ValueError(detector)


def mutation_battery() -> List[Dict[str, Any]]:
    results = []
    for index, (name, filename, old, new, detector) in enumerate(MUTATIONS):
        try:
            pkg, tmp = load_mutant({filename: (old, new)}, index)
        except RuntimeError as exc:
            results.append({"mutation": name, "applied": False, "detected": False, "detail": str(exc)})
            continue
        try:
            outcome = detect(pkg, detector)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            for key in [k for k in list(sys.modules) if k.startswith(f"slic_mutant_{index}")]:
                del sys.modules[key]
        results.append({"mutation": name, "applied": True, "detector": detector,
                        "detected": bool(outcome["detected"]), "observed": outcome["observed"]})
    return results


def pin_verification() -> Dict[str, Any]:
    targets = ["src/m1/coordinator.py", "src/m1/ports.py", "src/m1/state.py", "src/m1/journal.py",
               "src/m1/environment.py", "src/m1/planner.py", "src/m1/experiment.py"]
    checked = mismatched = 0
    for manifest in sorted((ROOT / "results").glob("m1_stage3_*/FROZEN_PROTOCOL_MANIFEST.json")):
        pins = json.loads(manifest.read_text(encoding="utf-8")).get("pinned_file_sha256", {})
        for relative in targets:
            if relative in pins:
                checked += 1
                digest = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
                if digest != pins[relative]:
                    mismatched += 1
    return {"historically_pinned_files_checked": checked, "mismatched": mismatched,
            "all_match": mismatched == 0 and checked == 28}


def regression() -> Dict[str, Any]:
    files = ["tests/test_m1_loop.py", "tests/test_m1_scaffold.py",
             "tests/test_m1_coordination_arrangement.py", "tests/test_m1_verifier_contract.py",
             "tests/test_m1_v6_contract.py", "tests/test_slic_s1.py"]
    run = subprocess.run([sys.executable, "-m", "pytest", *files, "-q"],
                         cwd=ROOT, capture_output=True, text=True)
    return {"files": files, "exit_code": run.returncode, "tail": (run.stdout + run.stderr).strip().splitlines()[-3:]}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pytest_run = subprocess.run([sys.executable, "-m", "pytest", "tests/test_slic_s4.py", "-q"],
                                cwd=ROOT, capture_output=True, text=True)
    (OUT / "pytest_output.txt").write_text(pytest_run.stdout + pytest_run.stderr, encoding="utf-8")
    mutations = mutation_battery()
    pins = pin_verification()
    reg = regression()
    validation = {
        "schema": "slic-s4-validation-v1",
        "python": sys.version, "python_executable": sys.executable,
        "pytest_exit_code": pytest_run.returncode,
        "pytest_tail": (pytest_run.stdout + pytest_run.stderr).strip().splitlines()[-3:],
        "mutation_battery": mutations,
        "n_mutations": len(mutations),
        "n_mutations_applied": sum(m["applied"] for m in mutations),
        "n_mutations_detected": sum(m["detected"] for m in mutations),
        "historically_pinned_files": pins,
        "regression": reg,
        "benchmark_labels_read": False, "benchmark_scores_computed": False,
        "r2_or_r3_executed": False, "als_icarus_participation": False,
        "external_prover_or_llm_used": False,
    }
    validation["all_mutations_detected"] = (validation["n_mutations_applied"] == validation["n_mutations"]
                                            and validation["n_mutations_detected"] == validation["n_mutations"])
    (OUT / "validation.json").write_text(json.dumps(validation, indent=1) + "\n", encoding="utf-8")
    (OUT / "mutation_checks.json").write_text(json.dumps(mutations, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in validation.items() if k != "mutation_battery"}, indent=1))
    for mutation in mutations:
        print(f"  {'DETECTED' if mutation['detected'] else 'MISSED  '} {mutation['mutation']} "
              f"observed={mutation.get('observed')}")
    ok = (pytest_run.returncode == 0 and validation["all_mutations_detected"]
          and pins["all_match"] and reg["exit_code"] == 0)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
