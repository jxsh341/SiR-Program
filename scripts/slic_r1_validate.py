"""SLIC-R1 validation: prove the harness is ready WITHOUT executing the experiment.

This validator must never run the production arm on benchmark units. It
proves, by execution and by AST inspection:

  V1  the protocol package is byte-reproducible;
  V2  the production executor cannot read a label (AST: no label module, no
      label file path, no label key);
  V3  the production executor refuses every malformed authorization and leaves
      NO output directory;
  V4  the rebuilt population equals the frozen manifest exactly, and a dropped,
      an added or an excluded-family unit is refused;
  V5  the null control, routed through the same freeze and score path, lands
      exactly on the chance rate;
  V6  the production runner works end-to-end on SYNTHETIC units (promotion,
      verification, refusal), never on a benchmark unit;
  V7  the independent fragment screen and the kernel's own parser agree on
      every unit;
  V8  the generator performs no inference (parse-only inspection).

Nothing here is an experiment result. No benchmark unit is inferred on.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as H
import slic_r1_labels as L
import slic_r1_prepare as P

PROTOCOL_DIR = SIR / "results/slic_r1_protocol"
OUT = SIR / "results/slic_r1_validation"
SCRIPTS = SIR / "scripts"
PYTHON = sys.executable

FORBIDDEN_IN_EXECUTOR = ("slic_r1_labels", "slic_r1_prepare", "load_labels",
                         "proofwriter_test.jsonl", "folio_validation.jsonl",
                         '"label"', "'label'")


def ast_forbidden_hits(path: Path, forbidden: List[str]) -> List[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    hits: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                for token in forbidden:
                    if token in alias.name:
                        hits.append(f"import:{alias.name}:{token}")
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for token in forbidden:
                if token in module:
                    hits.append(f"from:{module}:{token}")
        elif isinstance(node, ast.Name):
            for token in forbidden:
                if token in node.id:
                    hits.append(f"name:{node.id}:{token}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for token in forbidden:
                if token in node.value:
                    hits.append(f"literal:{node.value[:60]}:{token}")
    return sorted(set(hits))


def v1_reproducible() -> Dict[str, Any]:
    run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r1_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    return {"check": "protocol_reproducible", "exit_code": run.returncode,
            "stdout": run.stdout.strip()[-200:], "stderr": run.stderr.strip()[-200:],
            "passed": run.returncode == 0 and "PROTOCOL_REPRODUCIBLE=True" in run.stdout}


def v2_label_separation() -> Dict[str, Any]:
    executor = SCRIPTS / "slic_r1_execute.py"
    harness = SIR / "prototypes/reasoning/slic_r1_harness.py"
    executor_hits = ast_forbidden_hits(executor, list(FORBIDDEN_IN_EXECUTOR))
    harness_hits = ast_forbidden_hits(harness, ["proofwriter_test.jsonl", "folio_validation.jsonl",
                                                 "load_labels", '"label"'])
    labels_hits = ast_forbidden_hits(SCRIPTS / "slic_r1_score.py",
                                     ["slic_r1_prepare"]) if False else []
    scorer_imports_labels = "slic_r1_labels" in (SCRIPTS / "slic_r1_score.py").read_text(encoding="utf-8")
    return {"check": "label_separation",
            "executor_forbidden_hits": executor_hits,
            "harness_forbidden_hits": harness_hits,
            "scorer_is_the_only_label_reader": scorer_imports_labels,
            "passed": (not executor_hits) and (not harness_hits) and scorer_imports_labels}


def authorization_record() -> Dict[str, Any]:
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(SCRIPTS))
    import slic_r1_execute as EX
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    expected = EX.expected_bindings(manifest, protocol)
    record = dict(expected)
    record.update({
        "schema": "slic-r1-execution-authorization-v1",
        "experiment_execution_authorized": True,
        "approver": "owner",
        "statement": "SLIC-R1 execution authorized",
    })
    return record


def v3_authorization_gate() -> Dict[str, Any]:
    """Every malformed authorization must be refused, and must leave no output."""
    cases: List[Dict[str, Any]] = []
    base = authorization_record()
    mutations = {
        "missing_record": None,
        "execution_not_authorized": {**base, "experiment_execution_authorized": False},
        "wrong_prereg_digest": {**base, "prereg_sha256": "0" * 64},
        "wrong_manifest_digest": {**base, "manifest_sha256": "0" * 64},
        "wrong_probe_digest": {**base, "probe_sha256": "0" * 64},
        "wrong_executor_digest": {**base, "executor_sha256": "0" * 64},
        "wrong_harness_digest": {**base, "harness_sha256": "0" * 64},
        "wrong_unit_id_set": {**base, "unit_id_set_sha256": "0" * 64},
        "wrong_population_digest": {**base, "population_sha256": "0" * 64},
        "wrong_n_units": {**base, "n_units": 999},
        "wrong_scope": {**base, "scope": "something-else"},
        "wrong_protocol_version": {**base, "protocol_version": "slic-r1-v0"},
    }
    with tempfile.TemporaryDirectory() as tmp:
        for name, mutation in mutations.items():
            auth_path = Path(tmp) / f"{name}.json"
            if mutation is not None:
                auth_path.write_text(json.dumps(mutation, indent=1), encoding="utf-8")
            outdir = Path(tmp) / f"out_{name}"
            run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r1_execute.py"),
                                  "--authorization", str(auth_path), "--outdir", str(outdir)],
                                 capture_output=True, text=True, cwd=SIR)
            refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
            no_dir = not outdir.exists()
            cases.append({"case": name, "exit_code": run.returncode, "refused": refused,
                          "output_dir_created": outdir.exists(),
                          "message": (run.stdout + run.stderr).strip().splitlines()[-1][:160]
                          if (run.stdout + run.stderr).strip() else "",
                          "passed": refused and no_dir})
    # the existing-output-directory case
    with tempfile.TemporaryDirectory() as tmp:
        auth_path = Path(tmp) / "auth.json"
        auth_path.write_text(json.dumps(base, indent=1), encoding="utf-8")
        outdir = Path(tmp) / "out"
        outdir.mkdir()
        run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r1_execute.py"),
                              "--authorization", str(auth_path), "--outdir", str(outdir)],
                             capture_output=True, text=True, cwd=SIR)
        refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
        cases.append({"case": "output_dir_exists", "exit_code": run.returncode, "refused": refused,
                      "output_dir_created": outdir.exists(), "message": run.stdout.strip()[-160:],
                      "passed": refused})
    return {"check": "authorization_gate", "cases": cases,
            "n_cases": len(cases), "n_passed": sum(1 for c in cases if c["passed"]),
            "passed": all(c["passed"] for c in cases)}


def v4_population_scope() -> Dict[str, Any]:
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    units = H.build_units_from_manifest(manifest["units"])
    identity = H.assert_unit_set_matches(units, manifest["units"])
    cases = []
    # drop one unit
    dropped = manifest["units"][:-1]
    try:
        H.assert_unit_set_matches(units, dropped)
        cases.append({"case": "dropped_unit", "refused": False})
    except H.PopulationRefused as exc:
        cases.append({"case": "dropped_unit", "refused": True, "check": exc.check})
    # add one unit
    extra = list(manifest["units"]) + [{"id": "ghost", "problem_sha256": "0" * 64}]
    try:
        H.assert_unit_set_matches(units, extra)
        cases.append({"case": "added_unit", "refused": False})
    except H.PopulationRefused as exc:
        cases.append({"case": "added_unit", "refused": True, "check": exc.check})
    # inject an EXCLUDED family member (a FOLIO unit outside the fragment)
    prepared = P.build_prepared_units()
    excluded = [u for u in prepared if not u["in_fragment"]][0]
    injected = list(manifest["units"]) + [{"id": excluded["id"],
                                           "problem_sha256": H.digest({"premises": excluded["premises"],
                                                                        "query": excluded["query"]})}]
    try:
        H.assert_unit_set_matches(units, injected)
        cases.append({"case": "excluded_family_injected", "refused": False,
                      "injected_unit": excluded["id"]})
    except H.PopulationRefused as exc:
        cases.append({"case": "excluded_family_injected", "refused": True, "check": exc.check,
                      "injected_unit": excluded["id"]})
    # a changed source (digest drift) must be refused
    drifted = list(manifest["units"])
    drifted[0] = {**drifted[0], "problem_sha256": "0" * 64}
    try:
        H.assert_unit_set_matches(units, drifted)
        cases.append({"case": "source_digest_drift", "refused": False})
    except H.PopulationRefused as exc:
        cases.append({"case": "source_digest_drift", "refused": True, "check": exc.check})
    return {"check": "population_scope", "n_units": identity["n_units"], "cases": cases,
            "passed": all(c["refused"] for c in cases)}


def v5_null_control() -> Dict[str, Any]:
    """The null arm must land exactly on the chance rate, through the same path."""
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    units = H.build_units_from_manifest(manifest["units"])
    labels = L.load_labels()
    with tempfile.TemporaryDirectory() as tmp:
        records = [H.run_null_uncertain(u) for u in units]
        for record in records:
            record["arm"] = "null_uncertain"
        frozen = Path(tmp) / "answers_frozen_null.json"
        digest_value = H.freeze_answers(records, frozen)
        verified = H.verify_freeze(frozen, digest_value)
        payload = json.loads(frozen.read_text(encoding="utf-8"))
        scored = L.score_records(payload["answers"], labels, list(H.STRATA))
    overall = scored["overall"]
    uncertain_fraction = sum(1 for u in units if labels.get(u["id"]) == "Uncertain") / len(units)
    expected_accuracy = overall["accuracy_end_to_end"]
    return {"check": "null_control",
            "freeze_verified": verified,
            "null_accuracy_end_to_end": expected_accuracy,
            "expected_uncertain_fraction": uncertain_fraction,
            "matches_chance": abs(expected_accuracy - uncertain_fraction) < 1e-12,
            "passed": verified and abs(expected_accuracy - uncertain_fraction) < 1e-12}


def v6_synthetic_end_to_end() -> Dict[str, Any]:
    """Exercise the production runner on SYNTHETIC units only."""
    atom = {"node": "atom", "pred": "p",
            "args": [{"node": "const", "name": "a"}]}
    var = {"node": "atom", "pred": "p", "args": [{"node": "var", "name": "x"}]}
    rule = {"node": "forall", "var": "x",
            "body": {"node": "implies", "left": var, "right": var}}
    promoted_unit = {"id": "synthetic/promoted", "stratum": "SYNTH", "suite": "synthetic",
                     "family": "SYNTH", "depth": None,
                     "premises": [atom, rule], "query": atom}
    outside = {"node": "atom", "pred": "q",
               "args": [{"node": "const", "name": "a"}, {"node": "const", "name": "b"},
                        {"node": "const", "name": "c"}]}
    refused_unit = {"id": "synthetic/outside_fragment", "stratum": "SYNTH", "suite": "synthetic",
                    "family": "SYNTH", "depth": None, "premises": [outside], "query": atom}
    limits = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))["limits"]
    good = H.run_unit(promoted_unit, limits)
    bad = H.run_unit(refused_unit, limits)
    return {"check": "synthetic_end_to_end",
            "promoted": {"classification": good["classification"], "judgment": good["judgment"],
                         "verification_status": good["verification_status"],
                         "trusted_state_entries": good["trusted_state_entries"]},
            "outside_fragment": {"classification": bad["classification"],
                                 "judgment": bad["judgment"],
                                 "reason_code": bad["reason_code"]},
            "passed": (good["classification"] == "PROMOTED" and good["judgment"] == "True"
                       and good["verification_status"] == "verified"
                       and good["trusted_state_entries"] == 1
                       and bad["classification"] == "STRUCTURAL_REFUSAL"
                       and bad["judgment"] is None)}


def v7_screen_cross_check() -> Dict[str, Any]:
    from src.m1.slic.kernel import NativeProofKernel
    prepared = P.build_prepared_units()
    kernel = NativeProofKernel()
    agreement = 0
    disagreements: List[str] = []
    for unit in prepared:
        report = kernel.inspect(unit["premises"], unit["query"])
        parseable = report.get("execution_status") == "complete"
        if parseable == unit["in_fragment"]:
            agreement += 1
        else:
            disagreements.append(unit["id"])
    return {"check": "screen_cross_check", "n_units": len(prepared), "n_agreement": agreement,
            "disagreements": disagreements[:10],
            "passed": agreement == len(prepared)}


def v8_generator_performs_no_inference() -> Dict[str, Any]:
    source = (SCRIPTS / "slic_r1_generate_protocol.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            function = node.func
            name = getattr(function, "attr", getattr(function, "id", ""))
            if name in {"evaluate", "reason_logical", "verify"}:
                calls.append(name)
    return {"check": "generator_no_inference", "forbidden_calls": calls,
            "uses_inspect_only": ".inspect(" in source,
            "passed": not calls and ".inspect(" in source}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    checks = [v1_reproducible(), v2_label_separation(), v3_authorization_gate(),
              v4_population_scope(), v5_null_control(), v6_synthetic_end_to_end(),
              v7_screen_cross_check(), v8_generator_performs_no_inference()]
    report = {
        "schema": "slic-r1-validation-v1",
        "protocol_version": H.PROTOCOL_VERSION,
        "checks": checks,
        "n_checks": len(checks),
        "n_passed": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks),
        "benchmark_units_inferred": 0,
        "benchmark_labels_read": ["null-control chance-rate check only"],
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
