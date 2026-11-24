"""S1 validation: run the suite, then prove its guards are live by mutation.

A mutation is applied to a COPY of kernel.py, imported in isolation, and run
against a battery designed to detect that specific defect. Every mutation must
be DETECTED. This is implementation validation, not a benchmark.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prototypes.reasoning.representation import atom, const, junction, negate, quantify, var
from src.m1.slic import IndependentCertificateChecker, NativeProofKernel
from src.m1.slic.kernel import canonical

OUT = ROOT / "results/slic_s1_validation"
CHECKER = IndependentCertificateChecker()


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


MUTATIONS = [
    {
        "name": "M1_complement_identity_removed",
        "old": 'def complement(self) -> "Literal":\n        return Literal(not self.negated, self.pred, self.args)',
        "new": 'def complement(self) -> "Literal":\n        return self',
        "detect": "complement_semantics",
    },
    {
        "name": "M2_substitution_propagation_removed",
        "old": 'args = tuple(Term("const", substitution[a.name]) if a.kind == "var" else a for a in literal.args)',
        "new": 'args = literal.args',
        "detect": "substitution_semantics",
    },
    {
        "name": "M3_unsafe_rule_check_removed",
        "old": ('        if not head.variables() <= set().union(*(b.variables() for b in body)):\n'
                '            raise SlicInputError("malformed", "unsafe_rule", "every head variable must occur in the body")'),
        "new": "        pass",
        "detect": "unsafe_rule_rejected",
    },
    {
        "name": "M4_derivation_rank_collapsed",
        "old": "rank = 1 + max(ranks[x] for x in body)",
        "new": "rank = 1",
        "detect": "checker_rejects_certificate",
    },
    {
        "name": "M5_negation_polarity_ignored",
        "old": "            negated = True\n            raw = raw.get(\"f\", {})",
        "new": "            negated = False\n            raw = raw.get(\"f\", {})",
        "detect": "negation_semantics",
    },
    {
        "name": "M6_grounding_limit_ignored",
        "old": ('                if (limits.get("max_ground_instances") is not None\n'
                '                        and len(grounded) > limits["max_ground_instances"]):\n'
                '                    raise SlicResourceLimit("max_ground_instances", limits["max_ground_instances"])'),
        "new": "                if False:\n                    pass",
        "detect": "resource_limit_enforced",
    },
]


def N(f):
    return negate(f)


def load_mutant(source: str, name: str):
    tmp = Path(tempfile.mkdtemp(prefix="slic_mutant_"))
    path = tmp / f"{name}.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load mutant {name}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves annotations through sys.modules, so register first.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module, tmp


def detect(mutant, detector: str) -> Dict[str, Any]:
    kernel = mutant.NativeProofKernel()
    if detector == "complement_semantics":
        cert = kernel.evaluate([N(A("big", C("c")))], A("big", C("c")))
        return {"detected": cert.get("judgment") != "False", "observed": cert.get("judgment")}
    if detector == "substitution_semantics":
        premises = [A("round", C("c")), FORALL(["x"], IMP(A("round", V("x")), A("big", V("x"))))]
        cert = kernel.evaluate(premises, A("big", C("c")))
        return {"detected": cert.get("judgment") != "True", "observed": cert.get("judgment")}
    if detector == "unsafe_rule_rejected":
        premises = [FORALL(["x"], IMP(A("red", C("c")), A("big", V("x"))))]
        cert = kernel.evaluate(premises, A("big", C("c")))
        return {"detected": cert.get("execution_status") != "malformed",
                "observed": cert.get("execution_status")}
    if detector == "checker_rejects_certificate":
        # A TWO-STEP derivation: the correct rank is 2, so a collapsed rank of
        # 1 is observable and the independent checker must reject it.
        premises = [
            A("red", C("c")), A("green", C("c")),
            FORALL(["x"], IMP(A("red", V("x")), A("big", V("x")))),
            FORALL(["x"], IMP(A("green", V("x")), A("round", V("x")))),
            FORALL(["x"], IMP(junction("and", A("big", V("x")), A("round", V("x"))),
                              A("ready", V("x")))),
        ]
        cert = kernel.evaluate(premises, A("ready", C("c")))
        report = CHECKER.verify(premises, A("ready", C("c")), cert)
        return {"detected": report.get("verification_status") != "verified",
                "observed": report.get("verification_status")}
    if detector == "negation_semantics":
        cert = kernel.evaluate([N(A("big", C("c")))], A("big", C("c")))
        return {"detected": cert.get("judgment") != "False", "observed": cert.get("judgment")}
    if detector == "resource_limit_enforced":
        premises = [A("round", C("c")), FORALL(["x"], IMP(A("round", V("x")), A("big", V("x"))))]
        cert = kernel.evaluate(premises, A("big", C("c")), {"max_ground_instances": 0})
        return {"detected": cert.get("execution_status") != "resource_limit",
                "observed": cert.get("execution_status")}
    raise ValueError(detector)


def mutation_battery() -> List[Dict[str, Any]]:
    source = (ROOT / "src/m1/slic/kernel.py").read_text(encoding="utf-8")
    results = []
    for mutation in MUTATIONS:
        if mutation["old"] not in source:
            results.append({"mutation": mutation["name"], "applied": False,
                            "detected": False, "detail": "mutation anchor not found"})
            continue
        mutated = source.replace(mutation["old"], mutation["new"], 1)
        module, tmp = load_mutant(mutated, mutation["name"])
        try:
            outcome = detect(module, mutation["detect"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        results.append({"mutation": mutation["name"], "applied": True, "detector": mutation["detect"],
                        "detected": bool(outcome["detected"]), "observed": outcome["observed"]})
    return results


def structural_coverage() -> Dict[str, Any]:
    path = Path("C:/Users/user/recon/encoded/proofwriter_encoded.jsonl")
    if not path.exists():
        return {"available": False}
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    kernel = NativeProofKernel()
    complete = 0
    reasons: Dict[str, int] = {}
    ground_total = 0
    for record in records:
        premises = [p["formula"] for p in record["premises"]]
        query = record["conclusion"]["formula"]
        inspected = kernel.inspect(premises, query)
        if inspected["execution_status"] == "complete":
            complete += 1
            ground_total += inspected["ground_rule_instances"]
        else:
            reasons[inspected.get("reason", "unknown")] = reasons.get(inspected.get("reason", "unknown"), 0) + 1
    return {"available": True, "records": len(records), "structurally_complete": complete,
            "rejections": reasons, "summed_ground_instances": ground_total,
            "labels_read": False, "queries_evaluated": False}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pytest_cmd = [sys.executable, "-m", "pytest", "tests/test_slic_s1.py", "-q"]
    run = subprocess.run(pytest_cmd, cwd=ROOT, capture_output=True, text=True)
    (OUT / "pytest_output.txt").write_text(run.stdout + run.stderr, encoding="utf-8")
    mutations = mutation_battery()
    coverage = structural_coverage()
    validation = {
        "schema": "slic-s1-validation-v1",
        "python": sys.version,
        "python_executable": sys.executable,
        "pytest_exit_code": run.returncode,
        "pytest_tail": (run.stdout + run.stderr).strip().splitlines()[-3:],
        "mutation_battery": mutations,
        "n_mutations": len(mutations),
        "n_mutations_applied": sum(m["applied"] for m in mutations),
        "n_mutations_detected": sum(m["detected"] for m in mutations),
        "structural_coverage": coverage,
        "benchmark_labels_read": False,
        "benchmark_scores_computed": False,
        "r2_or_r3_executed": False,
        "als_icarus_integrated": False,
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
    ok = run.returncode == 0 and validation["all_mutations_detected"]
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
