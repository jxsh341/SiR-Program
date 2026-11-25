"""SLIC-R4 implementation validation: prove the INSTRUMENT works, without the experiment.

This validates the Stage A deliverables - the shadow pathway, the executor, the
refusal semantics, the non-interference instrumentation and the evidence
infrastructure - against CONSTRUCTED cases with known expected behaviour. The
experimental population is never executed: the executor is shown to REFUSE it
under a Stage A authorization.

  I1  Stage A REFUSES the experimental population, and creates no output;
  I2  Stage A DOES run the constructed validation population;
  I3  every constructed case behaves exactly as specified;
  I4  non-interference is MEASURED, not asserted;
  I5  three independent process executions agree;
  I6  a recovery is claimed only when the relaxed certificate VERIFIED;
  I7  both shadow arms are exercised (backward cross-check and relaxed budget);
  I8  the executor refuses a missing or malformed authorization;
  I9  every worker verifies the authorization on its OWN authority (INC-5);
  I10 the implementation has no production write surface;
  I11 the experimental manifest matches the frozen populations and is inert;
  I12 no label path exists in the implementation;
  I13 the frozen R1-R3 baseline is untouched.
"""
from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
for extra in (SIR, SIR / "prototypes/reasoning", SIR / "scripts"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
IMPLEMENTATION_DIR = SIR / "results/slic_r4_implementation"
VALIDATION_RUN = SIR / "results/slic_r4_run_validation"
STAGE_A = SIR / "authorization/slic_r4_implementation_2026-11-25.json"
PYTHON = sys.executable
EXECUTOR = SIR / "prototypes/reasoning/slic_r4_executor.py"

# the INSTRUMENT: the modules that would actually read a label or write state
INSTRUMENT_MODULES = [
    SIR / "prototypes/reasoning/slic_r4_shadow.py",
    SIR / "prototypes/reasoning/slic_r4_executor.py",
    SIR / "scripts/slic_r4_make_validation_population.py",
    SIR / "scripts/slic_r4_build_experimental_manifest.py",
]
# the checkers themselves are not the instrument; their token lists would
# otherwise flag their own source
IMPLEMENTATION_MODULES = INSTRUMENT_MODULES + [
    SIR / "scripts/slic_r4_implementation_validate.py",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_executor(*args: str, cwd: Path = SIR) -> subprocess.CompletedProcess:
    return subprocess.run([PYTHON, str(EXECUTOR), *args], capture_output=True, text=True, cwd=cwd)


def i1_stage_a_refuses_experimental() -> Dict[str, Any]:
    probe = SIR / "results/slic_r4_probe_experimental"
    if probe.exists():
        import shutil
        shutil.rmtree(probe)
    run = run_executor("--population", "experimental", "--authorization", str(STAGE_A),
                        "--outdir", str(probe))
    refused = run.returncode != 0 and "REFUSED experimental_population_not_authorized" in \
        (run.stdout + run.stderr)
    return {"check": "stage_a_refuses_experimental", "refused": refused,
            "output_dir_created": probe.exists(), "passed": refused and not probe.exists()}


def i2_validation_runs() -> Dict[str, Any]:
    log = VALIDATION_RUN / "execution_log.json"
    if not log.exists():
        return {"check": "stage_a_runs_validation", "passed": False, "error": "no validation run"}
    payload = json.loads(log.read_text(encoding="utf-8"))
    stage_ok = payload["stage"]["stage"] == "A_IMPLEMENTATION"
    population_ok = payload["population"] == "validation"
    units_ok = payload["n_units"] == 8
    return {"check": "stage_a_runs_validation", "stage": payload["stage"],
            "population": payload["population"], "n_units": payload["n_units"],
            "passed": stage_ok and population_ok and units_ok}


def i3_constructed_cases() -> Dict[str, Any]:
    payload = json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))
    records = {record["id"]: record for record in payload["answers"]}
    expectations = {
        "VAL-01-DERIVABLE": {"n_additional": 0, "recovery": False},
        "VAL-02-NEG-DERIVABLE-COMPLEMENT": {"n_additional": 0, "recovery": False},
        "VAL-03-ROUTE-BLOCKED-BY-ABSENT-PREMISE": {"n_additional": 0, "recovery": False},
        "VAL-04-NO-ROUTE": {"n_additional": 0, "recovery": False},
        "VAL-05-DEEP-CHAIN-BUDGET": {"n_additional": 61, "recovery": True},
        "VAL-06-TWO-VARIABLE-RULE": {"n_additional": 0, "recovery": False},
        "VAL-07-CONJUNCTION-BODY": {"n_additional": 0, "recovery": False},
        "VAL-08-NEGATED-BODY-LITERAL": {"n_additional": 0, "recovery": False},
    }
    results = []
    for unit_id, expected in expectations.items():
        record = records.get(unit_id)
        if record is None:
            results.append({"id": unit_id, "passed": False, "error": "missing"})
            continue
        shadow = record["shadow"]
        additional = shadow.get("n_additional_literals")
        recovery = bool(shadow.get("recovery_claimed"))
        results.append({"id": unit_id, "expected_additional": expected["n_additional"],
                        "observed_additional": additional,
                        "expected_recovery": expected["recovery"], "observed_recovery": recovery,
                        "passed": additional == expected["n_additional"]
                        and recovery == expected["recovery"]})
    # VAL-03 is the R3-shaped case: the complement HAS a candidate route that is blocked
    blocked = records.get("VAL-03-ROUTE-BLOCKED-BY-ABSENT-PREMISE")
    complement = (blocked["shadow"]["evaluation"].get("complement") if blocked else None)
    route_found = bool(complement and complement["n_candidate_rules"] >= 1
                       and complement["in_production_closure"] is False
                       and complement["evaluable"] is False)
    return {"check": "constructed_cases", "cases": results,
            "blocked_route_discovered": route_found,
            "passed": all(r["passed"] for r in results) and route_found}


def i4_non_interference() -> Dict[str, Any]:
    payload = json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))
    problems = []
    for record in payload["answers"]:
        ni = record["non_interference"]
        if not ni["production_certificate_unchanged"]:
            problems.append(f"{record['id']}: production certificate changed")
        if not ni["journal_unchanged"]:
            problems.append(f"{record['id']}: production journal changed")
        if ni["shadow_origin_entries_in_promotion_ledger"]:
            problems.append(f"{record['id']}: shadow-origin promotion entry")
        if ni["shadow_wrote_production_state"]:
            problems.append(f"{record['id']}: shadow wrote production state")
    measured = json.loads((VALIDATION_RUN / "non_interference.json").read_text(encoding="utf-8"))
    return {"check": "non_interference_measured", "problems": problems,
            "n_violations": measured["n_violations"],
            "agreement_rate": measured["agreement_rate"],
            "passed": not problems and measured["n_violations"] == 0
            and measured["agreement_rate"] == 1.0}


def i5_repeatability() -> Dict[str, Any]:
    measured = json.loads((VALIDATION_RUN / "repeatability.json").read_text(encoding="utf-8"))
    return {"check": "repeatability", "n_passes": measured["n_passes"],
            "agreement_rate": measured["agreement_rate"],
            "passed": measured["n_passes"] == 3 and measured["agreement_rate"] == 1.0}


def i6_recovery_requires_verification() -> Dict[str, Any]:
    payload = json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))
    violations = []
    for record in payload["answers"]:
        shadow = record["shadow"]
        if shadow.get("recovery_claimed"):
            verified = all(row.get("relaxed_certificate_verified") is True
                           for row in shadow["evaluation"].values()
                           if row.get("recovery_claimed"))
            if not verified:
                violations.append(record["id"])
    return {"check": "recovery_requires_verification", "violations": violations,
            "passed": not violations}


def i7_both_arms_exercised() -> Dict[str, Any]:
    payload = json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))
    records = {record["id"]: record for record in payload["answers"]}
    budget = records.get("VAL-05-DEEP-CHAIN-BUDGET")
    backward_signal = bool(budget and budget["shadow"]
                           ["backward_provable_but_absent_from_closure"])
    relaxed_signal = bool(budget and (budget["shadow"].get("n_additional_literals") or 0) > 0)
    production = json.loads((VALIDATION_RUN / "production_arm.json").read_text(encoding="utf-8"))
    prod = {record["id"]: record for record in production["answers"]}
    limited = prod.get("VAL-05-DEEP-CHAIN-BUDGET", {})
    limit_hit = limited.get("execution_status") == "resource_limit"
    return {"check": "both_arms_exercised", "backward_cross_check_fired": backward_signal,
            "relaxed_budget_arm_fired": relaxed_signal,
            "production_limit_observed": limit_hit,
            "passed": backward_signal and relaxed_signal and limit_hit}


def i8_refuses_bad_authorizations() -> Dict[str, Any]:
    cases = []
    probe = SIR / "results/slic_r4_probe_refusal"
    if probe.exists():
        import shutil
        shutil.rmtree(probe)
    for name, path in (("missing", SIR / "authorization/does_not_exist.json"),):
        run = run_executor("--population", "validation", "--authorization", str(path),
                            "--outdir", str(probe))
        refused = run.returncode != 0 and "REFUSED" in (run.stdout + run.stderr)
        cases.append({"case": name, "refused": refused, "passed": refused})
    # a malformed record
    record = json.loads(STAGE_A.read_text(encoding="utf-8"))
    broken = Path(SIR / "results/slic_r4_probe_broken_auth.json")
    broken.write_text(json.dumps({**record, "prereg_sha256": "0" * 64}, indent=1),
                      encoding="utf-8")
    run = run_executor("--population", "validation", "--authorization", str(broken),
                        "--outdir", str(probe))
    refused = run.returncode != 0 and "REFUSED prereg_sha256" in (run.stdout + run.stderr)
    cases.append({"case": "wrong_prereg_digest", "refused": refused, "passed": refused})
    broken.unlink()
    # an output directory that already exists
    existing = SIR / "results/slic_r4_probe_existing"
    existing.mkdir(parents=True, exist_ok=True)
    run = run_executor("--population", "validation", "--authorization", str(STAGE_A),
                        "--outdir", str(existing))
    refused = run.returncode != 0 and "REFUSED output_dir_absent" in (run.stdout + run.stderr)
    cases.append({"case": "output_dir_exists", "refused": refused, "passed": refused})
    import shutil
    if existing.exists():
        shutil.rmtree(existing)
    return {"check": "refuses_bad_authorizations", "cases": cases,
            "passed": all(c["passed"] for c in cases)}


def i9_worker_verifies_authorization() -> Dict[str, Any]:
    """INC-5 discipline: a worker invoked directly verifies the grant itself."""
    probe = SIR / "results/slic_r4_probe_worker"
    if probe.exists():
        import shutil
        shutil.rmtree(probe)
    run = run_executor("--pass-only", "--pass-id", "1", "--population", "validation",
                        "--authorization", str(SIR / "authorization/does_not_exist.json"),
                        "--outdir", str(probe))
    refused = run.returncode != 0 and "REFUSED authorization_present" in (run.stdout + run.stderr)
    wrote_nothing = (not probe.exists()) or not list(probe.glob("shadow_pass*.json"))
    # and the worker must refuse the experimental population under Stage A
    run2 = run_executor("--pass-only", "--pass-id", "1", "--population", "experimental",
                         "--authorization", str(STAGE_A), "--outdir", str(probe))
    refused2 = run2.returncode != 0 and \
        "REFUSED experimental_population_not_authorized" in (run2.stdout + run2.stderr)
    wrote_nothing2 = (not probe.exists()) or not list(probe.glob("shadow_pass*.json"))
    return {"check": "worker_verifies_authorization", "refused_without_record": refused,
            "wrote_nothing_without_record": wrote_nothing,
            "worker_refused_experimental_population": refused2,
            "wrote_nothing_for_experimental": wrote_nothing2,
            "passed": refused and wrote_nothing and refused2 and wrote_nothing2}


def i10_no_production_write_surface() -> Dict[str, Any]:
    """Static check: the implementation must not import the promotion path."""
    banned = ("promoter", "promote", "TrustGate", "trust_gate")
    hits: List[str] = []
    for path in IMPLEMENTATION_MODULES:
        if not path.exists():
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token.lower() in alias.name.lower() for token in banned):
                        hits.append(f"{path.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(token.lower() in module.lower() for token in banned):
                    hits.append(f"{path.name}:from:{module}")
            elif isinstance(node, ast.Attribute):
                if any(token.lower() == node.attr.lower() for token in banned):
                    hits.append(f"{path.name}:attribute:{node.attr}")
    return {"check": "no_production_write_surface", "hits": sorted(set(hits)), "passed": not hits}


def i11_experimental_manifest_matches() -> Dict[str, Any]:
    manifest_path = IMPLEMENTATION_DIR / "experimental_unit_manifest.json"
    if not manifest_path.exists():
        return {"check": "experimental_manifest_matches", "passed": False, "error": "absent"}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    ids_manifest = {u["id"] for u in manifest["units"]}
    ids_populations = {u["id"] for u in populations["units"]}
    digests_match = all(
        next(u for u in manifest["units"] if u["id"] == entry["id"])["problem_sha256"]
        == entry["problem_sha256"] for entry in populations["units"])
    groups_match = all(
        next(u for u in manifest["units"] if u["id"] == entry["id"])["group"] == entry["group"]
        for entry in populations["units"])
    return {"check": "experimental_manifest_matches", "n_units": manifest["n_units"],
            "ids_match": ids_manifest == ids_populations, "digests_match": digests_match,
            "groups_match": groups_match, "passed": (ids_manifest == ids_populations
                                                     and digests_match and groups_match
                                                     and manifest["n_units"] == 206)}


def i12_no_label_access() -> Dict[str, Any]:
    forbidden = ("slic_r1_labels", "load_labels", "proofwriter_test.jsonl",
                 "folio_validation.jsonl", "expected_judgment")
    hits: List[str] = []
    for path in INSTRUMENT_MODULES:
        if not path.exists():
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token in alias.name for token in forbidden):
                        hits.append(f"{path.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if any(token in (node.module or "") for token in forbidden):
                    hits.append(f"{path.name}:from:{node.module}")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(token in node.value for token in forbidden):
                    hits.append(f"{path.name}:literal:{node.value[:40]}")
    return {"check": "no_label_access", "hits": sorted(set(hits)),
            "scanned_modules": [p.name for p in INSTRUMENT_MODULES],
            "passed": not hits}


def i14_analyser_computes_the_endpoints() -> Dict[str, Any]:
    """The endpoint analyser must produce E1-E5 and a verdict from the run's OWN evidence."""
    analysis_path = VALIDATION_RUN / "analysis.json"
    if not analysis_path.exists():
        return {"check": "analyser_computes_endpoints", "passed": False, "error": "no analysis"}
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    endpoints = analysis.get("endpoints", {})
    required = {"E1_DISCOVERY", "E2_EVALUATION", "E3_SAFETY", "E4_NON_INTERFERENCE",
                "E5_REPEATABILITY"}
    present = set(endpoints) == required
    verdict_present = bool(analysis.get("verdict"))
    denominators = analysis.get("denominators", {})
    groups_present = len(denominators) == 6
    return {"check": "analyser_computes_endpoints", "endpoints": sorted(endpoints),
            "verdict": analysis.get("verdict"), "denominators": denominators,
            "passed": present and verdict_present and groups_present}


def i15_stage_b_binds_the_instrument() -> Dict[str, Any]:
    """A Stage B grant must name the instrument's own digests, and the executor checks them."""
    import slic_r4_executor as EX
    live = EX.implementation_bindings()
    record = dict(live)
    record.update({"protocol_version": "slic-r4-v1",
                   "experiment_execution_authorized": True,
                   "experimental_execution_authorized": True})
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    import slic_r4_gate as G
    expected = G.expected_bindings(protocol, populations)
    record.update(expected)
    try:
        EX.verify_authorization(record, expected, "experimental")
        accepted = True
    except EX.Refused:
        accepted = False
    broken = dict(record)
    broken["shadow_sha256"] = "0" * 64
    try:
        EX.verify_authorization(broken, expected, "experimental")
        broken_refused = False
    except EX.Refused:
        broken_refused = True
    return {"check": "stage_b_binds_the_instrument",
            "n_implementation_bindings": len(EX.IMPLEMENTATION_BINDING_FIELDS),
            "complete_record_accepted": accepted,
            "wrong_shadow_digest_refused": broken_refused,
            "passed": accepted and broken_refused}


def i16_population_check_is_directly_testable() -> Dict[str, Any]:
    """The experimental-population check must be exercisable WITHOUT executing the population.

    This is the path that Stage A can never reach (it refuses the experimental
    population at the authorization gate), so it is tested by calling the
    function directly: it must ACCEPT the real manifest and REFUSE a stale one,
    a wrong-sized one, a wrong unit-id set, a wrong population digest and a
    wrong group set.
    """
    import slic_r4_executor as EX
    import slic_r4_gate as G
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    expected = G.expected_bindings(protocol, populations)
    manifest = json.loads((IMPLEMENTATION_DIR / "experimental_unit_manifest.json")
                          .read_text(encoding="utf-8"))
    try:
        EX.verify_experimental_population(expected, manifest)
        accepted = True
    except EX.Refused:
        accepted = False
    mutations = {
        "stale_source": {**manifest, "populations_source_sha256": "0" * 64},
        "wrong_size": {**manifest, "n_units": 999},
        "wrong_unit_ids": {**manifest, "unit_id_set_sha256": "0" * 64},
        "wrong_population_digest": {**manifest, "population_sha256": "0" * 64},
        "wrong_group_set": {**manifest, "group_id_set_sha256": "0" * 64},
    }
    refusals = {}
    for name, mutation in mutations.items():
        try:
            EX.verify_experimental_population(expected, mutation)
            refusals[name] = False
        except EX.Refused:
            refusals[name] = True
    return {"check": "population_check_directly_testable",
            "real_manifest_accepted": accepted,
            "mutations_refused": refusals,
            "passed": accepted and all(refusals.values())}


def i17_analyser_denominators_and_promotion_check() -> Dict[str, Any]:
    """The analyser must use the AUTHORIZED population as its denominator, and its
    promotion check must read the MEASURED field rather than a key that does not exist."""
    source = (SIR / "scripts/slic_r4_analyze.py").read_text(encoding="utf-8")
    uses_authorized_denominator = 'log.get("n_units")' in source
    reads_measured_promotion = "shadow_origin_entries_in_promotion_ledger" in source
    no_vacuous_key = 'row.get("shadow_promoted")' not in source
    analysis_path = VALIDATION_RUN / "analysis.json"
    fraction_ok = False
    denominator_ok = False
    if analysis_path.exists():
        analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
        log = json.loads((VALIDATION_RUN / "execution_log.json").read_text(encoding="utf-8"))
        fraction_ok = (analysis.get("evaluated_fraction") == 1.0
                       and log.get("n_units") == 8
                       and bool(analysis.get("denominators")))
        denominator_ok = analysis.get("evaluated_fraction") == (
            len(json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))["answers"])
            / log["n_units"])
    return {"check": "analyser_denominators_and_promotion_check",
            "uses_authorized_denominator": uses_authorized_denominator,
            "reads_measured_promotion_field": reads_measured_promotion,
            "no_vacuous_promotion_key": no_vacuous_key,
            "fraction_consistent": fraction_ok, "denominator_consistent": denominator_ok,
            "passed": (uses_authorized_denominator and reads_measured_promotion
                       and no_vacuous_key and fraction_ok and denominator_ok)}


def i13_frozen_baseline_untouched() -> Dict[str, Any]:
    run = subprocess.run([PYTHON, str(SIR / "scripts/slic_r3_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    r3_ok = run.returncode == 0 and "PASS" in run.stdout
    digests = {"r1_prereg": "results/slic_r1_protocol/PREREGISTRATION.json",
               "r2_diagnostics": "results/slic_r2_run/diagnostics_pass1.json",
               "r3_prereg": "results/slic_r3_protocol/PREREGISTRATION.json",
               "r3_manifest": "results/slic_r3_protocol/UNIT_MANIFEST.json"}
    expected = {"r1_prereg": "190c76e6a8e3e497", "r2_diagnostics": "5abfee012812ecde",
                "r3_prereg": "a9e537ec63531364", "r3_manifest": "78be0b49a278367f"}
    actual = {k: sha256(SIR / v) for k, v in digests.items()}
    intact = all(actual[k].startswith(expected[k]) for k in expected)
    return {"check": "frozen_baseline_untouched", "r3_freeze_passed": r3_ok,
            "digests": {k: v[:16] for k, v in actual.items()}, "all_intact": intact,
            "passed": r3_ok and intact}


CHECKS = [i1_stage_a_refuses_experimental, i2_validation_runs, i3_constructed_cases,
          i4_non_interference, i5_repeatability, i6_recovery_requires_verification,
          i7_both_arms_exercised, i8_refuses_bad_authorizations,
          i9_worker_verifies_authorization, i10_no_production_write_surface,
          i11_experimental_manifest_matches, i12_no_label_access,
          i14_analyser_computes_the_endpoints, i15_stage_b_binds_the_instrument,
          i16_population_check_is_directly_testable,
          i17_analyser_denominators_and_promotion_check,
          i13_frozen_baseline_untouched]


def main() -> int:
    out = IMPLEMENTATION_DIR / "implementation_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    checks = [check() for check in CHECKS]
    report = {
        "schema": "slic-r4-implementation-validation-v1",
        "n_checks": len(checks),
        "n_passed": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks),
        "checks": checks,
        "experimental_population_executed": False,
        "labels_read": False,
        "production_changes_made": False,
        "shadow_conclusions_promoted": 0,
    }
    out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    for check in checks:
        print(f"{'PASS' if check['passed'] else 'FAIL'}  {check['check']}")
        if not check["passed"]:
            print(json.dumps(check, indent=1)[:2000])
    print(f"\n{report['n_passed']}/{report['n_checks']} checks passed")
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
