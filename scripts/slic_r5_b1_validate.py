"""Build the SLIC-R5 Stage B1 synthetic validation population and run the B1 validation.

    python scripts/slic_r5_b1_validate.py

SYNTHETIC ONLY. These units are constructed for the implementation's own
validation. They are NOT the 206-unit experimental population, and no admission
decision is made on that population here.

The validation exercises:
  - the construction reproduction gate (rebuild must reproduce the bound digest);
  - the P_INTACT arm against a baseline produced by the unchanged production runner;
  - the P_WITHHELD arm, the ACTUAL verified closure, the closure-level conflict
    branch and the EMPIRICAL load-bearing measurement;
  - the shadow-only recovery path and independent certificate verification;
  - the non-interference comparisons;
  - every refusal path: no authorization, a tampered authorization, the
    EXPERIMENTAL population under a B1 grant, an existing evidence directory, a
    missing implementation binding, and an implementation digest mismatch;
  - the analyser on the validation run.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402
import slic_r5_construction as C  # noqa: E402

B1_DIR = SIR / "results/slic_r5_stage_b1"
VALIDATION_POPULATION = B1_DIR / "validation_population.json"
VALIDATION_RUN = B1_DIR / "validation_run"
AUTH = SIR / "authorization/slic_r5_stage_b1_implementation_2026-11-25.json"
PYTHON = sys.executable


def atom(pred: str, *args: str) -> Dict[str, Any]:
    return {"node": "atom", "pred": pred,
            "args": [{"node": "const", "name": a} for a in args]}


def var_atom(pred: str, *args: str) -> Dict[str, Any]:
    return {"node": "atom", "pred": pred,
            "args": [{"node": "var", "name": a[1:]} if a.startswith("?")
                     else {"node": "const", "name": a} for a in args]}


def rule(variables: Sequence[str], body: Mapping[str, Any],
         head: Mapping[str, Any]) -> Dict[str, Any]:
    node = {"node": "implies", "left": body, "right": head}
    for name in reversed(list(variables)):
        node = {"node": "forall", "var": name, "body": node}
    return node


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ synthetic units
def unit_a(unit_id: str) -> Dict[str, Any]:
    """A load-bearing fact (p) plus two irrelevant facts (z1, z2), with the rule
    p(x) -> q(x). Withholding p makes q(a) underivable."""
    return {"id": unit_id, "group": "V_SYNTHETIC", "stratum": "VAL", "family": "VAL",
            "depth": 0,
            "premises": [atom("p", "a"), atom("z1", "a"), atom("z2", "a"),
                         rule(["x"], var_atom("p", "?x"), var_atom("q", "?x"))],
            "query": atom("q", "a"),
            "expectation": ("withholding the load-bearing fact p(a) makes q(a) underivable, so "
                            "the empirical load-bearing flag must be true for it")}


def unit_b(unit_id: str) -> Dict[str, Any]:
    """A second unit with a different vocabulary, for the cross-unit candidates."""
    return {"id": unit_id, "group": "V_SYNTHETIC", "stratum": "VAL", "family": "VAL",
            "depth": 0,
            "premises": [atom("r", "b"), atom("w1", "b"),
                         rule(["x"], var_atom("r", "?x"), var_atom("s", "?x"))],
            "query": atom("s", "b"),
            "expectation": "a second unit so cross-unit and foreign candidates are constructible"}


def build_population() -> Dict[str, Any]:
    """Construct the synthetic units so the FROZEN withholding rule selects a
    load-bearing fact. The rule itself is untouched: the unit identifiers are
    searched deterministically until the rule's own seeded selection picks the
    load-bearing fact."""
    chosen: List[Dict[str, Any]] = []
    for salt in range(1000):
        candidate_a = unit_a(f"V1-{salt:04d}")
        parsed = C.parse_unit(candidate_a)
        selected = C.select_withholding(candidate_a["id"], parsed["facts"], C.PRIMARY_SEED)
        by_digest = {C.fact_digest(f): f for f in parsed["facts"]}
        fact = by_digest.get(selected[0]) if selected else None
        if fact is not None and str(fact["pred"]) == "p":
            chosen = [candidate_a, unit_b(f"V2-{salt:04d}")]
            break
    if not chosen:
        raise RuntimeError("no synthetic unit identifier selects a load-bearing fact")
    units = chosen
    parsed_units = {unit["id"]: C.parse_unit(unit) for unit in units}
    contexts, alignments = C.build_contexts(units)
    sources = C.build_sources()
    unit_ids = [unit["id"] for unit in units]
    bound_units: List[Dict[str, Any]] = []
    bound_candidates: List[Dict[str, Any]] = []
    for index, unit in enumerate(units):
        uid = unit["id"]
        parsed = parsed_units[uid]
        primary = C.select_withholding(uid, parsed["facts"], C.PRIMARY_SEED)
        sibling = C.select_withholding(uid, parsed["facts"], C.SIBLING_SEED)
        foreign_id = unit_ids[(index + 1) % len(unit_ids)]
        foreign_unit = next(u for u in units if u["id"] == foreign_id)
        foreign_parsed = parsed_units[foreign_id]
        foreign_fact = foreign_parsed["facts"][0] if foreign_parsed["facts"] else None
        candidates, missing = C.construct_candidates(unit, parsed, primary, sibling,
                                                     foreign_unit, foreign_parsed, foreign_fact)
        bound_candidates.extend(candidates)
        bound_units.append({"unit_id": uid, "primary_withheld_digests": primary,
                            "sibling_withheld_digests": sibling, "n_candidates": len(candidates)})
    # the baseline: the unchanged production runner on each intact unit
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))
    import slic_r5_executor as X
    baseline = {}
    for unit in units:
        result = X.run_production(unit["id"], unit["premises"], unit["query"])
        baseline[unit["id"]] = result["semantic_certificate_digest"]
    return {"schema": "slic-r5-validation-population-v1", "kind": "validation",
            "status": "SYNTHETIC VALIDATION POPULATION - not the experimental population",
            "units": units, "bound_units": bound_units, "bound_candidates": bound_candidates,
            "baseline": baseline, "contexts": contexts, "alignments": alignments,
            "sources": sources,
            "note": ("the unit identifiers were searched deterministically so that the FROZEN "
                     "withholding rule selects the load-bearing fact; the rule itself is unchanged")}


# ------------------------------------------------------------------ refusal tests
def run_command(args: Sequence[str]) -> Dict[str, Any]:
    result = subprocess.run([PYTHON, *args], capture_output=True, text=True, cwd=SIR)
    return {"returncode": result.returncode,
            "stdout": result.stdout.strip()[-800:], "stderr": result.stderr.strip()[-400:]}


def refusal_tests() -> List[Dict[str, Any]]:
    executor = str(SIR / "prototypes/reasoning/slic_r5_executor.py")
    analyser = str(SIR / "prototypes/reasoning/slic_r5_analyser.py")
    tests: List[Dict[str, Any]] = []

    # 1. no authorization at all
    result = run_command([executor, "--population", "validation",
                          "--outdir", str(B1_DIR / "refuse_no_auth")])
    tests.append({"test": "no_authorization_supplied", "expected": "REFUSED",
                  "observed": result["stdout"].splitlines()[0] if result["stdout"] else "",
                  "pass": result["returncode"] == 2 and "REFUSED" in result["stdout"]})
    # 2. the EXPERIMENTAL population under a B1 grant
    result = run_command([executor, "--authorization", str(AUTH), "--population", "experimental",
                          "--outdir", str(B1_DIR / "refuse_experimental")])
    tests.append({"test": "experimental_population_under_a_b1_grant", "expected": "REFUSED",
                  "observed": result["stdout"].splitlines()[0] if result["stdout"] else "",
                  "pass": result["returncode"] == 2
                          and "experimental_population_not_authorized" in result["stdout"]})
    # 3. a tampered authorization (a bound digest no longer matches)
    tampered_dir = B1_DIR / "tampered_authorization"
    tampered_dir.mkdir(parents=True, exist_ok=True)
    record = json.loads(AUTH.read_text(encoding="utf-8"))
    record["bindings"] = dict(record["bindings"])
    first = sorted(record["bindings"])[0]
    record["bindings"][first] = "0" * 64
    tampered = tampered_dir / "tampered.json"
    tampered.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    result = run_command([executor, "--authorization", str(tampered), "--population", "validation",
                          "--outdir", str(B1_DIR / "refuse_tampered")])
    tests.append({"test": "tampered_authorization_binding", "expected": "REFUSED",
                  "observed": result["stdout"].splitlines()[0] if result["stdout"] else "",
                  "pass": result["returncode"] == 2 and "binding_digest_mismatch" in result["stdout"]})
    # 4. an existing evidence directory
    existing = B1_DIR / "existing_dir"
    existing.mkdir(parents=True, exist_ok=True)
    (existing / "stale.txt").write_text("stale\n", encoding="utf-8")
    result = run_command([executor, "--authorization", str(AUTH), "--population", "validation",
                          "--outdir", str(existing)])
    tests.append({"test": "existing_evidence_directory", "expected": "REFUSED",
                  "observed": result["stdout"].splitlines()[0] if result["stdout"] else "",
                  "pass": result["returncode"] == 2 and "output_directory_exists" in result["stdout"]})
    # 5. the analyser without an implementation binding
    result = run_command([analyser, "--rundir", str(VALIDATION_RUN)])
    tests.append({"test": "analyser_without_implementation_binding", "expected": "REFUSED",
                  "observed": result["stdout"].splitlines()[0] if result["stdout"] else "",
                  "pass": result["returncode"] == 2
                          and "implementation_binding_absent" in result["stdout"]})
    # 6. the analyser with a wrong implementation digest
    result = run_command([analyser, "--rundir", str(VALIDATION_RUN),
                          "--implementation-digest", "0" * 64])
    tests.append({"test": "analyser_with_a_wrong_implementation_digest", "expected": "REFUSED",
                  "observed": result["stdout"].splitlines()[0] if result["stdout"] else "",
                  "pass": result["returncode"] == 2
                          and "implementation_digest_mismatch" in result["stdout"]})
    return tests


def main() -> int:
    B1_DIR.mkdir(parents=True, exist_ok=True)
    print("SLIC-R5 Stage B1 validation (synthetic; no experimental measurement)")
    population = build_population()
    VALIDATION_POPULATION.write_text(json.dumps(population, indent=1, sort_keys=True,
                                                 ensure_ascii=False, default=str) + "\n",
                                      encoding="utf-8")
    print(f"  validation population: {len(population['units'])} synthetic units, "
          f"{len(population['bound_candidates'])} candidates")

    if VALIDATION_RUN.exists():
        for item in sorted(VALIDATION_RUN.iterdir()):
            item.unlink()
        VALIDATION_RUN.rmdir()
    executor = str(SIR / "prototypes/reasoning/slic_r5_executor.py")
    run_result = run_command([executor, "--authorization", str(AUTH), "--population", "validation",
                              "--outdir", str(VALIDATION_RUN)])
    print(f"  validation run: rc={run_result['returncode']}")
    if run_result["returncode"] != 0:
        print(run_result["stdout"])
        print(run_result["stderr"])
        raise SystemExit(1)
    analyser = str(SIR / "prototypes/reasoning/slic_r5_analyser.py")
    digest = sha256(SIR / "prototypes/reasoning/slic_r5_executor.py")
    analysis_result = run_command([analyser, "--rundir", str(VALIDATION_RUN),
                                   "--implementation-digest", digest,
                                   "--authorization", str(AUTH)])
    print(f"  analysis: rc={analysis_result['returncode']}")
    if analysis_result["returncode"] == 0:
        print("   ", analysis_result["stdout"].replace("\n", "\n    "))
    else:
        print(analysis_result["stdout"])

    tests = refusal_tests()
    print(f"  refusal tests: {sum(1 for t in tests if t['pass'])}/{len(tests)} passed")
    for test in tests:
        print(f"    {'PASS' if test['pass'] else 'FAIL'}  {test['test']}: {test['observed'][:110]}")

    analysis = {}
    analysis_path = VALIDATION_RUN / "analysis.json"
    if analysis_path.exists():
        analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    report = {
        "schema": "slic-r5-b1-validation-report-v1",
        "stage": "STAGE_B1_IMPLEMENTATION",
        "status": "VALIDATION COMPLETE - no experimental measurement was performed",
        "validation_population": {"n_units": len(population["units"]),
                                  "n_candidates": len(population["bound_candidates"]),
                                  "synthetic": True,
                                  "is_the_experimental_population": False},
        "run": {"returncode": run_result["returncode"],
                "construction_reproduced": json.loads(
                    (VALIDATION_RUN / "execution_log.json").read_text(encoding="utf-8")
                )["construction_reproduced"] if (VALIDATION_RUN / "execution_log.json").exists() else None},
        "analysis": {"verdict": analysis.get("verdict"),
                     "endpoints": {name: entry.get("pass")
                                   for name, entry in (analysis.get("endpoints") or {}).items()},
                     "evidence_integrity_failures": analysis.get("evidence_integrity_failures"),
                     "load_bearing_counts": analysis.get("load_bearing_counts"),
                     "resource_limit_events": analysis.get("resource_limit_events")},
        "refusal_tests": tests,
        "experimental_measurement_performed": False,
        "labels_read": False,
        "production_state_modified": False,
    }
    path = B1_DIR / "B1_VALIDATION_REPORT.json"
    path.write_text(json.dumps(report, indent=1, sort_keys=True, ensure_ascii=False,
                                default=str) + "\n", encoding="utf-8")
    print(f"  wrote {path.name} sha256={sha256(path)[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
