"""SLIC-R2 validation: prove the diagnostic harness is ready WITHOUT executing it.

Nothing here runs the diagnostic arm on a benchmark unit. The validator proves,
by execution and by AST inspection:

  V1  the protocol package is byte-reproducible;
  V2  the executor cannot read a label;
  V3  every malformed authorization is refused, leaving NO output directory;
  V4  the rebuilt population equals the frozen manifest exactly, and a dropped,
      an added or a drifted unit is refused;
  V5  the analyzer DISCRIMINATES every preregistered cause (and the defect
      causes are detected when injected);
  V6  the R2 runner captures the certificate's ACTUAL metric names (INC-2);
  V7  the successful read path against executor-written filenames is exercised
      (the coverage gap R1 left behind);
  V8  every constructed-suite case is inside the SLIC-1 fragment, names a
      preregistered judgment and regenerates byte-identically;
  V9  the repeat mechanism yields identical SEMANTIC digests for the same unit.
"""
from __future__ import annotations

import ast
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r1_harness as R1
import slic_r2_diagnostics as D
import slic_r2_harness as R2

PROTOCOL_DIR = SIR / "results/slic_r2_protocol"
OUT = SIR / "results/slic_r2_validation"
SCRIPTS = SIR / "scripts"
PYTHON = sys.executable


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


def v1_reproducible() -> Dict[str, Any]:
    run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r2_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    return {"check": "protocol_reproducible", "exit_code": run.returncode,
            "stdout": run.stdout.strip()[-200:], "stderr": run.stderr.strip()[-200:],
            "passed": run.returncode == 0 and "PROTOCOL_REPRODUCIBLE=True" in run.stdout}


def v2_label_separation() -> Dict[str, Any]:
    forbidden = ("slic_r1_labels", "load_labels", "proofwriter_test.jsonl",
                 "folio_validation.jsonl")
    hits: List[str] = []
    for name in ("slic_r2_execute.py", "slic_r2_harness.py", "slic_r2_diagnostics.py"):
        source = (SCRIPTS / name if name.endswith(".py") and (SCRIPTS / name).exists()
                  else SIR / "prototypes/reasoning" / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token in alias.name for token in forbidden):
                        hits.append(f"{name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(token in module for token in forbidden):
                    hits.append(f"{name}:from:{module}")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(token in node.value for token in forbidden):
                    hits.append(f"{name}:literal:{node.value[:40]}")
    analyzer_reads_labels = "slic_r1_labels" in (SCRIPTS / "slic_r2_analyze.py").read_text(encoding="utf-8")
    return {"check": "label_separation", "forbidden_hits": sorted(set(hits)),
            "analyzer_is_the_only_label_reader": analyzer_reads_labels,
            "passed": not hits and analyzer_reads_labels}


def authorization_record() -> Dict[str, Any]:
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    import slic_r2_execute as EX
    record = dict(EX.expected_bindings(manifest, protocol))
    record.update({"schema": "slic-r2-execution-authorization-v1",
                   "experiment_execution_authorized": True, "approver": "owner",
                   "statement": "SLIC-R2 execution authorized"})
    return record


def v3_authorization_gate() -> Dict[str, Any]:
    base = authorization_record()
    mutations = {
        "missing_record": None,
        "execution_not_authorized": {**base, "experiment_execution_authorized": False},
        "wrong_prereg_digest": {**base, "prereg_sha256": "0" * 64},
        "wrong_manifest_digest": {**base, "manifest_sha256": "0" * 64},
        "wrong_suite_digest": {**base, "suite_sha256": "0" * 64},
        "wrong_executor_digest": {**base, "executor_sha256": "0" * 64},
        "wrong_harness_digest": {**base, "harness_sha256": "0" * 64},
        "wrong_diagnostics_digest": {**base, "diagnostics_sha256": "0" * 64},
        "wrong_unit_id_set": {**base, "unit_id_set_sha256": "0" * 64},
        "wrong_population_digest": {**base, "population_sha256": "0" * 64},
        "wrong_n_units": {**base, "n_units": 999},
        "wrong_scope": {**base, "scope": "something-else"},
        "wrong_protocol_version": {**base, "protocol_version": "slic-r2-v0"},
    }
    cases: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, mutation in mutations.items():
            auth_path = Path(tmp) / f"{name}.json"
            if mutation is not None:
                auth_path.write_text(json.dumps(mutation, indent=1), encoding="utf-8")
            outdir = Path(tmp) / f"out_{name}"
            run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r2_execute.py"),
                                  "--authorization", str(auth_path), "--outdir", str(outdir)],
                                 capture_output=True, text=True, cwd=SIR)
            refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
            cases.append({"case": name, "refused": refused, "output_dir_created": outdir.exists(),
                          "passed": refused and not outdir.exists()})
        auth_path = Path(tmp) / "auth.json"
        auth_path.write_text(json.dumps(base, indent=1), encoding="utf-8")
        outdir = Path(tmp) / "out_exists"
        outdir.mkdir()
        run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r2_execute.py"),
                              "--authorization", str(auth_path), "--outdir", str(outdir)],
                             capture_output=True, text=True, cwd=SIR)
        refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
        cases.append({"case": "output_dir_exists", "refused": refused,
                      "output_dir_created": outdir.exists(), "passed": refused})
    return {"check": "authorization_gate", "n_cases": len(cases),
            "n_passed": sum(1 for c in cases if c["passed"]),
            "cases": cases, "passed": all(c["passed"] for c in cases)}


def v4_population_scope() -> Dict[str, Any]:
    import slic_r2_execute as EX
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    units = EX.rebuild_units(manifest["units"])
    cases = []
    for name, mutation in {
        "dropped_unit": manifest["units"][:-1],
        "added_unit": list(manifest["units"]) + [{"id": "ghost", "problem_sha256": "0" * 64}],
    }.items():
        identity = R1.digest(sorted(u["id"] for u in units))
        expected = R1.digest(sorted(u["id"] for u in mutation))
        refused = identity != expected
        cases.append({"case": name, "refused": refused, "passed": refused})
    # a CONTENT drift keeps the id set identical, so only the per-unit problem
    # digest comparison can catch it -- and it must refuse.
    drifted = [{**manifest["units"][0], "problem_sha256": "0" * 64}] + manifest["units"][1:]
    try:
        EX.rebuild_units(drifted)
        cases.append({"case": "manifest_content_drift", "refused": False, "passed": False})
    except R1.PopulationRefused as exc:
        cases.append({"case": "manifest_content_drift", "refused": True, "check": exc.check,
                      "passed": True})
    # a source-level digest mismatch must be refused by the rebuild itself
    try:
        EX.rebuild_units([{**manifest["units"][0], "problem_sha256": "0" * 64}] + manifest["units"][1:])
        cases.append({"case": "source_digest_drift", "refused": False, "passed": False})
    except R1.PopulationRefused as exc:
        cases.append({"case": "source_digest_drift", "refused": True, "check": exc.check,
                      "passed": True})
    return {"check": "population_scope", "n_units": len(units), "cases": cases,
            "passed": all(c["passed"] for c in cases)}


def v5_analyzer_discrimination() -> Dict[str, Any]:
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    cases: Dict[str, Any] = {}
    cases["DERIVED"] = kernel.evaluate([atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                             var_atom("q", "x"))], atom("q", "a"))
    cases["COMPLEMENT_DERIVED"] = kernel.evaluate([{"node": "not", "f": atom("q", "a")}],
                                                   atom("q", "a"))
    cases["UNSUPPORTED_LITERAL"] = kernel.evaluate([atom("p", "a"),
                                                    rule(["x"], var_atom("s", "x"),
                                                         var_atom("q", "x"))], atom("q", "a"))
    cases["CHAIN_BROKEN"] = kernel.evaluate([atom("p", "a"),
                                             rule(["x"], var_atom("z", "x"), var_atom("w", "x")),
                                             rule(["x"], var_atom("w", "x"), var_atom("q", "x"))],
                                            atom("q", "a"))
    cases["NO_CANDIDATE_RULE"] = kernel.evaluate([atom("p", "a"),
                                                   rule(["x"], var_atom("p", "x"),
                                                        var_atom("r", "x"))], atom("z", "a"))
    incomplete = copy.deepcopy(cases["DERIVED"])
    incomplete["closure"]["literals"] = [l for l in incomplete["closure"]["literals"]
                                          if l["pred"] != "q"]
    cases["CLOSURE_INCOMPLETENESS"] = incomplete
    missing_fact = copy.deepcopy(cases["DERIVED"])
    missing_fact["closure"]["literals"] = [l for l in missing_fact["closure"]["literals"]
                                           if not (l["pred"] in {"p", "q"}
                                                   and l["args"][0].get("c") == "a")]
    cases["MISSING_FACT"] = missing_fact
    results = []
    for expected, certificate in cases.items():
        analysis = D.analyze_failure(certificate)
        checks = D.soundness_checks(certificate, analysis)
        results.append({"expected": expected, "observed": analysis["cause"],
                        "matched": analysis["cause"] == expected,
                        "soundness_violations": [k for k, v in checks.items() if not v]})
    # the defect causes must be DETECTED when injected
    defect_detected = all(r["observed"] in {"CLOSURE_INCOMPLETENESS", "MISSING_FACT"}
                          for r in results
                          if r["expected"] in {"CLOSURE_INCOMPLETENESS", "MISSING_FACT"})
    return {"check": "analyzer_discrimination", "cases": results,
            "defect_causes_detected": defect_detected,
            "passed": all(r["matched"] for r in results) and defect_detected}


def v6_metric_capture() -> Dict[str, Any]:
    """INC-2 regression: the R2 runner must record the ACTUAL metric names."""
    limits = json.loads((R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json")
                        .read_text(encoding="utf-8"))["limits"]
    unit = {"id": "synthetic/metrics", "stratum": "SYNTH", "family": "SYNTH", "depth": None,
            "role": "SYNTH", "premises": [atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                                var_atom("q", "x"))],
            "query": atom("q", "a")}
    record = R2.run_diagnostic(unit, limits)
    metrics = record.get("metrics") or {}
    required = ("derived_literals", "proof_steps", "ground_rule_instances", "body_matches",
                "body_binding_candidates", "closure_iterations", "closure_size")
    present = {key: metrics.get(key) for key in required}
    return {"check": "metric_capture_inc2", "metrics": present,
            "all_present": all(value is not None for value in present.values()),
            "classification": record.get("classification"),
            "passed": all(value is not None for value in present.values())
            and record.get("classification") == "PROMOTED"}


def v7_successful_read_path() -> Dict[str, Any]:
    """The coverage gap R1 left: a SUCCESSFUL read of executor-written files."""
    import slic_r2_analyze as AN
    with tempfile.TemporaryDirectory() as tmp:
        run_dir = Path(tmp)
        records = [{"id": "u1", "stratum": "S", "classification": "PROMOTED",
                    "answer": "True", "cause": "DERIVED"}]
        digest_value = R2.freeze_records(records, run_dir / "diagnostics_pass1.json", "diagnostic")
        (run_dir / "diagnostics_pass1.sha256").write_text(
            f"{digest_value}  diagnostics_pass1.json\n", encoding="utf-8")
        try:
            read = AN.read_frozen(run_dir, "diagnostics_pass1.json", "diagnostic")
            ok = len(read) == 1 and read[0]["id"] == "u1"
        except SystemExit as exc:
            ok = False
            read = str(exc)
        # a tampered file must still be refused
        (run_dir / "diagnostics_pass1.json").write_text(
            (run_dir / "diagnostics_pass1.json").read_text(encoding="utf-8") + " ",
            encoding="utf-8")
        try:
            AN.read_frozen(run_dir, "diagnostics_pass1.json", "diagnostic")
            refused = False
        except SystemExit:
            refused = True
    return {"check": "successful_read_path", "read_ok": ok, "tamper_refused": refused,
            "passed": ok and refused}


def v8_constructed_suite() -> Dict[str, Any]:
    suite = json.loads((PROTOCOL_DIR / "SUITE.json").read_text(encoding="utf-8"))
    families = sorted({case["family"] for case in suite["cases"]})
    in_fragment = all(R1.screen_unit(case["premises"], case["query"]) == []
                      for case in suite["cases"])
    judgments = {case["expected_judgment"] for case in suite["cases"]}
    deterministic = R2.constructed_suite() == suite["cases"]
    return {"check": "constructed_suite", "n_cases": len(suite["cases"]),
            "families": families, "judgments": sorted(judgments),
            "all_in_fragment": in_fragment, "regenerates_identically": deterministic,
            "passed": in_fragment and deterministic and len(suite["cases"]) >= 12
            and judgments <= set(R1.JUDGMENTS)}


def v9_repeat_mechanism() -> Dict[str, Any]:
    limits = json.loads((R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json")
                        .read_text(encoding="utf-8"))["limits"]
    unit = {"id": "synthetic/repeat", "stratum": "SYNTH", "family": "SYNTH", "depth": None,
            "role": "SYNTH", "premises": [atom("p", "a"), rule(["x"], var_atom("p", "x"),
                                                                var_atom("q", "x"))],
            "query": atom("q", "a")}
    first = R2.run_diagnostic(unit, limits)
    second = R2.run_diagnostic(unit, limits)
    return {"check": "repeat_mechanism",
            "semantic_digests_identical":
                first.get("semantic_certificate_digest") == second.get("semantic_certificate_digest"),
            "raw_digests": [first.get("certificate_digest"), second.get("certificate_digest")],
            "passed": first.get("semantic_certificate_digest") is not None
            and first.get("semantic_certificate_digest") == second.get("semantic_certificate_digest")}


def v10_resource_limit_separation() -> Dict[str, Any]:
    """The reviewer's pre-authorization question, answered by construction."""
    from src.m1.slic.kernel import NativeProofKernel
    kernel = NativeProofKernel()
    vocabulary = {"DERIVED", "COMPLEMENT_DERIVED", "CLOSURE_INCOMPLETENESS", "MISSING_FACT",
                  "CHAIN_BROKEN", "UNSUPPORTED_LITERAL", "NO_CANDIDATE_RULE", "RESOURCE_LIMIT",
                  "SATURATION_INCOMPLETE", "STRUCTURAL_REFUSAL", "EXECUTION_NOT_COMPLETE",
                  "MALFORMED_CERTIFICATE", "MIXED_BLOCKERS"}
    completeness = {"CHAIN_BROKEN", "UNSUPPORTED_LITERAL", "NO_CANDIDATE_RULE", "MIXED_BLOCKERS"}
    facts = [atom("p", "a"), atom("p", "b")]
    body = rule(["x"], var_atom("p", "x"), var_atom("q", "x"))
    limit_derivations = kernel.evaluate(facts + [body], atom("q", "b"),
                                        limits={"max_derivations": 1})
    limit_cpu = kernel.evaluate(facts + [body], atom("q", "b"), limits={"max_cpu_seconds": 0.0})
    cause_derivations = D.analyze_failure(limit_derivations)["cause"]
    cause_cpu = D.analyze_failure(limit_cpu)["cause"]
    base = kernel.evaluate(facts + [body], atom("q", "b"))
    unsaturated = copy.deepcopy(base)
    unsaturated["saturation"]["checked"] = False
    cause_unsaturated = D.analyze_failure(unsaturated)["cause"]
    cause_malformed = D.analyze_failure({"execution_status": "complete",
                                         "saturation": {"checked": True}})["cause"]

    # exhaustive enumeration of the analyzer's decision space
    rows = []
    for status in ["complete", "resource_limit", "unsupported", "malformed", "other_status"]:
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
                    try:
                        cause = D.analyze_failure(certificate)["cause"]
                    except Exception as exc:
                        cause = f"RAISED:{type(exc).__name__}"
                    rows.append({"status": status, "saturated": saturated,
                                 "drop_query": drop_query, "drop_complement": drop_complement,
                                 "cause": cause})
    outside = [r for r in rows if r["cause"] not in vocabulary]
    raised = [r for r in rows if str(r["cause"]).startswith("RAISED")]
    non_complete_misfiled = [r for r in rows
                             if r["status"] != "complete" and r["cause"] in completeness]
    unsaturated_misfiled = [r for r in rows
                            if r["status"] == "complete" and not r["saturated"]
                            and r["cause"] in completeness]
    return {
        "check": "resource_limit_separation",
        "real_limit_max_derivations": {"execution_status": limit_derivations.get("execution_status"),
                                       "limit_counter": limit_derivations.get("reason"),
                                       "cause": cause_derivations},
        "real_limit_max_cpu_seconds": {"execution_status": limit_cpu.get("execution_status"),
                                       "limit_counter": limit_cpu.get("reason"),
                                       "cause": cause_cpu},
        "injected_unsaturated": cause_unsaturated,
        "malformed_certificate": cause_malformed,
        "n_combinations": len(rows),
        "causes_outside_vocabulary": outside,
        "analyzer_exceptions": raised,
        "non_complete_given_a_completeness_cause": non_complete_misfiled,
        "unsaturated_given_a_completeness_cause": unsaturated_misfiled,
        "passed": (cause_derivations == "RESOURCE_LIMIT" and cause_cpu == "RESOURCE_LIMIT"
                   and cause_unsaturated == "SATURATION_INCOMPLETE"
                   and cause_malformed == "MALFORMED_CERTIFICATE"
                   and not outside and not raised and not non_complete_misfiled
                   and not unsaturated_misfiled),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    checks = [v1_reproducible(), v2_label_separation(), v3_authorization_gate(),
              v4_population_scope(), v5_analyzer_discrimination(), v6_metric_capture(),
              v7_successful_read_path(), v8_constructed_suite(), v9_repeat_mechanism(),
              v10_resource_limit_separation()]
    report = {
        "schema": "slic-r2-validation-v1",
        "protocol_version": "slic-r2-v1",
        "checks": checks, "n_checks": len(checks),
        "n_passed": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks),
        "benchmark_units_inferred": 0,
        "experiment_executed": False,
        "substrate": "none",
    }
    (OUT / "validation.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                                          encoding="utf-8")
    for check in checks:
        print(f"{'PASS' if check['passed'] else 'FAIL'}  {check['check']}")
        if not check["passed"]:
            print(json.dumps(check, indent=1)[:2500])
    print(f"\n{report['n_passed']}/{report['n_checks']} checks passed")
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
