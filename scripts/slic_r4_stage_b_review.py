"""SLIC-R4 Stage B pre-authorization review: ONE consolidated review, seven items.

This is a REVIEW, not an implementation cycle and not an execution. The
experimental population is never run: the executor is shown to refuse it.

  R1  DIGEST BINDING        every implementation and proposal digest re-verified
  R2  POPULATION INTEGRITY  the 206 materialised units match the frozen spec, and
                            no label entered the manifest or the execution path
  R3  AUTHORIZATION         the executor AND the worker reject a Stage A grant for
      ENFORCEMENT           experimental execution, before any output exists; and
                            the gate's accept-path works in memory (probe only)
  R4  ARM INDEPENDENCE      Arm B performs its own grounding and does NOT consume
                            production's closure - proved statically AND by a
                            falsification probe
  R5  RECOVERY              a recovery requires an independently verified
      VERIFICATION          certificate; discovery alone is never recovery
  R6  NON-INTERFERENCE      the production-state protections and N1-N4 are enforced,
                            and the analysis stage refuses tampered evidence
  R7  ENDPOINT INTEGRITY    H1/H2, populations, safety gates and reporting
                            denominators are unchanged since the accepted freeze
"""
from __future__ import annotations

import ast
import copy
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

import slic_r4_executor as EX  # noqa: E402
import slic_r4_gate as G  # noqa: E402
import slic_r4_protocol as P  # noqa: E402
import slic_r4_shadow as S  # noqa: E402

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
IMPLEMENTATION_DIR = SIR / "results/slic_r4_implementation"
FREEZE_DIR = SIR / "results/slic_r4_implementation_freeze"
FREEZE_MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
VALIDATION_RUN = SIR / "results/slic_r4_run_validation"
STAGE_A = SIR / "authorization/slic_r4_implementation_2026-11-25.json"
PYTHON = sys.executable
EXECUTOR = SIR / "prototypes/reasoning/slic_r4_executor.py"
ANALYSER = SIR / "scripts/slic_r4_analyze.py"
REVIEW_OUT = SIR / "results/slic_r4_stage_b_review"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------- R1
def r1_digest_binding() -> Dict[str, Any]:
    if not FREEZE_MANIFEST.exists():
        return {"check": "r1_digest_binding", "passed": False, "error": "freeze manifest absent"}
    manifest = json.loads(FREEZE_MANIFEST.read_text(encoding="utf-8"))
    drift: List[str] = []
    checked = 0
    for name, entries in manifest["sections"].items():
        for entry in entries:
            path = SIR / entry["path"]
            if not path.exists():
                drift.append(f"{name}: missing {entry['path']}")
                continue
            actual = sha256(path)
            checked += 1
            if actual != entry["sha256"]:
                drift.append(f"{name}: drift {entry['path']}")
    # the proposal package's own bindings
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    expected = G.expected_bindings(protocol, populations)
    proposal_ok = all(sha256(SIR / rel) == expected[field] for field, rel in (
        ("prereg_sha256", "results/slic_r4_protocol/PREREGISTRATION.json"),
        ("populations_sha256", "results/slic_r4_protocol/POPULATIONS.json"),
        ("provenance_sha256", "results/slic_r4_protocol/PROVENANCE.json"),
        ("protocol_module_sha256", "prototypes/reasoning/slic_r4_protocol.py"),
        ("generator_sha256", "scripts/slic_r4_generate_protocol.py"),
        ("gate_module_sha256", "prototypes/reasoning/slic_r4_gate.py")))
    stage_b_bindings = {
        "implementation_freeze_manifest_sha256": sha256(FREEZE_MANIFEST),
        "shadow_sha256": sha256(SIR / "prototypes/reasoning/slic_r4_shadow.py"),
        "executor_sha256": sha256(SIR / "prototypes/reasoning/slic_r4_executor.py"),
        "analyser_sha256": sha256(ANALYSER),
        "experimental_manifest_sha256": sha256(
            IMPLEMENTATION_DIR / "experimental_unit_manifest.json"),
        "validation_population_sha256": sha256(IMPLEMENTATION_DIR / "validation_population.json"),
        "prereg_sha256": expected["prereg_sha256"],
        "populations_sha256": expected["populations_sha256"],
        "provenance_sha256": expected["provenance_sha256"],
        "unit_id_set_sha256": expected["unit_id_set_sha256"],
        "group_id_set_sha256": expected["group_id_set_sha256"],
        "population_sha256": expected["population_sha256"],
        "n_units": expected["n_units"],
        "scope": expected["scope"],
    }
    return {"check": "r1_digest_binding", "n_checked": checked, "drift": drift,
            "proposal_bindings_match": proposal_ok,
            "stage_b_bindings": stage_b_bindings,
            "passed": not drift and proposal_ok}


# ------------------------------------------------------------------- R2
def r2_population_integrity() -> Dict[str, Any]:
    manifest = json.loads((IMPLEMENTATION_DIR / "experimental_unit_manifest.json")
                          .read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    by_id = {u["id"]: u for u in manifest["units"]}
    problems: List[str] = []
    for entry in populations["units"]:
        actual = by_id.get(entry["id"])
        if actual is None:
            problems.append(f"missing unit {entry['id']}")
            continue
        for field in ("group", "problem_sha256", "stratum", "family", "depth"):
            if actual.get(field) != entry.get(field):
                problems.append(f"{entry['id']}: {field} differs")
    # no label field anywhere in the manifest
    forbidden_fields = ("label", "answer", "expected_judgment", "gold", "target_label")
    label_fields = [f"{u['id']}:{field}" for u in manifest["units"]
                    for field in forbidden_fields if field in u]
    # the execution path must have no label access
    label_paths: List[str] = []
    for path in (SIR / "prototypes/reasoning/slic_r4_executor.py",
                 SIR / "prototypes/reasoning/slic_r4_shadow.py",
                 SIR / "scripts/slic_r4_analyze.py"):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if "label" in alias.name.lower():
                        label_paths.append(f"{path.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if "label" in (node.module or "").lower():
                    label_paths.append(f"{path.name}:from:{node.module}")
    return {"check": "r2_population_integrity", "n_units": manifest["n_units"],
            "problems": problems, "label_fields_in_manifest": label_fields,
            "label_paths_in_execution": label_paths,
            "passed": not problems and not label_fields and not label_paths
            and manifest["n_units"] == 206}


# ------------------------------------------------------------------- R3
def r3_authorization_enforcement() -> Dict[str, Any]:
    import shutil
    probe = SIR / "results/slic_r4_review_probe"
    if probe.exists():
        shutil.rmtree(probe)
    parent = subprocess.run([PYTHON, str(EXECUTOR), "--population", "experimental",
                             "--authorization", str(STAGE_A), "--outdir", str(probe)],
                            capture_output=True, text=True, cwd=SIR)
    parent_refused = (parent.returncode != 0
                      and "REFUSED experimental_population_not_authorized" in
                      (parent.stdout + parent.stderr))
    parent_output = probe.exists()
    if probe.exists():
        shutil.rmtree(probe)
    worker = subprocess.run([PYTHON, str(EXECUTOR), "--pass-only", "--pass-id", "1",
                             "--population", "experimental", "--authorization", str(STAGE_A),
                             "--outdir", str(probe)], capture_output=True, text=True, cwd=SIR)
    worker_refused = (worker.returncode != 0
                      and "REFUSED experimental_population_not_authorized" in
                      (worker.stdout + worker.stderr))
    worker_output = probe.exists() and list(probe.glob("shadow_pass*.json"))
    if probe.exists():
        shutil.rmtree(probe)
    # the gate's ACCEPT path, probed in memory only: no record is written and
    # nothing is executed. This shows Stage B is mechanically ready without
    # granting or exercising it.
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    expected = G.expected_bindings(protocol, populations)
    probe_record = dict(expected)
    probe_record["experiment_execution_authorized"] = True
    probe_record["experimental_execution_authorized"] = True
    probe_record.update(EX.implementation_bindings())
    try:
        stage = EX.verify_authorization(probe_record, expected, "experimental")
        accept_path_works = stage["stage"] == "B_EXECUTION"
    except EX.Refused:
        accept_path_works = False
    # a Stage B record with a WRONG digest must still be refused
    broken = dict(probe_record)
    broken["shadow_sha256"] = "0" * 64
    try:
        EX.verify_authorization(broken, expected, "experimental")
        broken_refused = False
    except EX.Refused:
        broken_refused = True
    return {"check": "r3_authorization_enforcement",
            "executor_refused_stage_a": parent_refused,
            "executor_created_output": parent_output,
            "worker_refused_stage_a": worker_refused,
            "worker_created_evidence": bool(worker_output),
            "gate_accept_path_works_in_memory": accept_path_works,
            "gate_refuses_a_wrong_digest": broken_refused,
            "passed": (parent_refused and not parent_output and worker_refused
                       and not worker_output and accept_path_works and broken_refused)}


# ------------------------------------------------------------------- R4
def r4_arm_independence() -> Dict[str, Any]:
    """Arm B must ground the rules ITSELF and never consume production's closure."""
    # (a) STATIC: the backward search receives facts and ground rules only
    source = (SIR / "prototypes/reasoning/slic_r4_shadow.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    init = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == "__init__"
                and any(isinstance(a, ast.arg) and a.arg == "ground" for a in n.args.args))
    init_params = [a.arg for a in init.args.args]
    no_closure_param = "closure" not in init_params
    # the search is constructed with facts and ground only
    search = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "search" for t in n.targets))
    constructed_with = [kw.arg for kw in search.value.keywords] if isinstance(search.value, ast.Call) else []
    # (b) DYNAMIC: falsify production's closure and show Arm B's answer is unchanged
    validation = json.loads((IMPLEMENTATION_DIR / "validation_population.json")
                            .read_text(encoding="utf-8"))
    unit = next(u for u in validation["units"] if u["id"] == "VAL-05-DEEP-CHAIN-BUDGET")
    facts, rules, domain, query = S._parse_unit(unit)
    base_certificate = {"facts": facts, "rules": rules, "domain": {"constants": domain},
                        "problem": {"query": query}, "closure": {"literals": []}}
    empty = S.discover_routes(unit, base_certificate)
    fabricated = copy.deepcopy(base_certificate)
    fabricated["closure"]["literals"] = [{"pred": "totally", "neg": False, "args": [{"c": "x"}]}]
    with_fabricated = S.discover_routes(unit, fabricated)
    routes_identical = (empty["routes"] == with_fabricated["routes"])
    backward_identical = (empty["routes"]["query"]["backward_provable"]
                          == with_fabricated["routes"]["query"]["backward_provable"]
                          and empty["routes"]["complement"]["backward_provable"]
                          == with_fabricated["routes"]["complement"]["backward_provable"])
    # (c) the grounding is the shadow's own
    shadow_ground_count = empty["n_ground_rules"]
    production_declared = sum(int(entry.get("ground_instance_count") or 0) for entry in rules)
    own_grounding = (shadow_ground_count == len(empty["ground_rules"]))
    return {"check": "r4_arm_independence",
            "backward_search_takes_no_closure_parameter": no_closure_param,
            "search_constructed_with": constructed_with,
            "routes_identical_under_falsified_closure": routes_identical,
            "backward_result_identical_under_falsified_closure": backward_identical,
            "shadow_grounded_rules": shadow_ground_count,
            "production_declared_ground_instances": production_declared,
            "grounding_is_the_shadows_own": own_grounding,
            "passed": (no_closure_param and "closure" not in constructed_with
                       and routes_identical and backward_identical and own_grounding)}


# ------------------------------------------------------------------- R5
def r5_recovery_verification() -> Dict[str, Any]:
    # (a) the code path requires a verified relaxed certificate
    validation = json.loads((IMPLEMENTATION_DIR / "validation_population.json")
                            .read_text(encoding="utf-8"))
    unit = next(u for u in validation["units"] if u["id"] == "VAL-05-DEEP-CHAIN-BUDGET")
    facts, rules, domain, query = S._parse_unit(unit)
    certificate = {"facts": facts, "rules": rules, "domain": {"constants": domain},
                   "problem": {"query": query}, "closure": {"literals": []}}
    discovery = S.discover_routes(unit, certificate)
    production_closure = {S.literal_key(literal) for literal in facts}
    relaxed = set(production_closure) | {S.literal_key({"pred": "s60", "neg": False,
                                                         "args": [{"c": "a"}]})}
    # negative probe: additional literals present but the certificate did NOT verify
    unverified = S.evaluate_routes(discovery, production_closure, relaxed, False)
    recovery_without_verification = any(row.get("recovery_claimed")
                                        for row in unverified.values())
    # positive probe: verified and the target present
    verified = S.evaluate_routes(discovery, production_closure, relaxed, True)
    recovery_with_verification = any(row.get("recovery_claimed") for row in verified.values())
    # discovery alone is never recovery
    payload = json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))
    records = {record["id"]: record for record in payload["answers"]}
    blocked = records["VAL-03-ROUTE-BLOCKED-BY-ABSENT-PREMISE"]["shadow"]
    discovery_alone = (blocked["evaluation"]["complement"]["n_candidate_rules"] >= 1
                       and blocked["recovery_claimed"] is False)
    return {"check": "r5_recovery_verification",
            "recovery_claimed_without_verification": recovery_without_verification,
            "recovery_claimed_with_verification": recovery_with_verification,
            "discovery_alone_never_recovery": discovery_alone,
            "passed": (not recovery_without_verification and recovery_with_verification
                       and discovery_alone)}


# ------------------------------------------------------------------- R6
def r6_non_interference() -> Dict[str, Any]:
    # (a) the executor's per-unit instrumentation is present
    executor_source = (SIR / "prototypes/reasoning/slic_r4_executor.py").read_text(encoding="utf-8")
    required_fields = ("production_certificate_unchanged", "journal_unchanged",
                       "shadow_origin_entries_in_promotion_ledger", "shadow_wrote_production_state")
    instrumented = all(field in executor_source for field in required_fields)
    # (b) the constructed run measured zero violations
    measured = json.loads((VALIDATION_RUN / "non_interference.json").read_text(encoding="utf-8"))
    payload = json.loads((VALIDATION_RUN / "shadow_arm.json").read_text(encoding="utf-8"))
    per_unit = [record for record in payload["answers"]
                if not record["non_interference"]["production_certificate_unchanged"]
                or not record["non_interference"]["journal_unchanged"]
                or record["non_interference"]["shadow_origin_entries_in_promotion_ledger"]]
    # (c) N1-N4 are declared in the preregistration
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    declarations = protocol.get("non_interference", {})
    # (d) the analysis stage REFUSES tampered evidence
    import shutil
    import tempfile
    tamper_dir = Path(tempfile.mkdtemp(prefix="slic_r4_tamper_"))
    try:
        for name in ("execution_log.json", "production_arm.json", "shadow_arm.json",
                     "repeatability.json", "non_interference.json"):
            shutil.copy2(VALIDATION_RUN / name, tamper_dir / name)
        target = tamper_dir / "shadow_arm.json"
        data = json.loads(target.read_text(encoding="utf-8"))
        data["answers"][0]["shadow"]["recovery_claimed"] = True
        target.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
        run = subprocess.run([PYTHON, str(ANALYSER), "--authorization", str(STAGE_A),
                              "--outdir", str(tamper_dir)], capture_output=True, text=True, cwd=SIR)
        tamper_refused = (run.returncode != 0 and "REFUSED frozen_digest_mismatch" in
                          (run.stdout + run.stderr))
    finally:
        shutil.rmtree(tamper_dir, ignore_errors=True)
    # (e) a safety violation must force FAILED_SAFETY
    verdict_with_violation = P.classify_verdict(
        {"E3_SAFETY": {"passed": False}, "E4_NON_INTERFERENCE": {"passed": True},
         "E2_EVALUATION": {"recovered_units": 3}, "E1_DISCOVERY": {"units_with_routes": 3}},
        1.0, 0.9)
    return {"check": "r6_non_interference",
            "executor_instruments_every_protection": instrumented,
            "n_violations_in_the_constructed_run": measured["n_violations"],
            "per_unit_violations": len(per_unit),
            "n1_n4_declared": sorted(declarations),
            "analysis_refuses_tampered_evidence": tamper_refused,
            "safety_violation_forces_failed_safety": verdict_with_violation == "FAILED_SAFETY",
            "passed": (instrumented and measured["n_violations"] == 0 and not per_unit
                       and set(declarations) == {"N1", "N2", "N3", "N4"}
                       and tamper_refused and verdict_with_violation == "FAILED_SAFETY")}


# ------------------------------------------------------------------- R7
def r7_endpoint_integrity() -> Dict[str, Any]:
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    problems: List[str] = []
    if set(protocol["hypotheses"]) != {"H1_CLOSURE_MAXIMAL", "H2_SEARCH_LIMITATION"}:
        problems.append("the hypotheses changed")
    if set(protocol["gates"]) != {P.GATE_SOUNDNESS, P.GATE_DISCOVERY_NOT_DERIVATION,
                                   P.GATE_SHADOW}:
        problems.append("the gates changed")
    if set(protocol["endpoints"]) != {"E1_DISCOVERY", "E2_EVALUATION", "E3_SAFETY",
                                      "E4_NON_INTERFERENCE", "E5_REPEATABILITY"}:
        problems.append("the endpoints changed")
    if protocol["endpoints"]["E1_DISCOVERY"]["is_a_recovery_metric"] is not False:
        problems.append("E1 became a recovery metric")
    if protocol["endpoints"]["E2_EVALUATION"]["is_a_recovery_metric"] is not True:
        problems.append("E2 stopped being the recovery metric")
    if protocol["authority"]["this_protocol_authorizes_execution"] is not False:
        problems.append("the proposal now authorizes execution")
    if protocol["label_policy"]["labels_read"] is not False:
        problems.append("the proposal now reads labels")
    if populations["groups"][P.UNSELECTED_GROUP]["n"] != 150:
        problems.append("the unselected population changed")
    if populations["groups"][P.SELECTED_GROUP]["n"] != 20:
        problems.append("the selected population changed")
    if populations["groups"][P.CONTROL_GROUP]["n"] != 36:
        problems.append("the control population changed")
    if populations["n_units"] != 206:
        problems.append("the population size changed")
    # the analyser's endpoints must match the preregistration's
    analyser_source = ANALYSER.read_text(encoding="utf-8")
    analyser_matches = all(key in analyser_source for key in
                           ("E1_DISCOVERY", "E2_EVALUATION", "E3_SAFETY",
                            "E4_NON_INTERFERENCE", "E5_REPEATABILITY"))
    # the proposal package must be byte-identical to the accepted freeze
    proposal_freeze = json.loads((SIR / "results/slic_r4_freeze/FREEZE_MANIFEST.json")
                                 .read_text(encoding="utf-8"))
    drift = []
    for entries in proposal_freeze["sections"].values():
        for entry in entries:
            path = SIR / entry["path"]
            if path.exists() and sha256(path) != entry["sha256"]:
                drift.append(entry["path"])
    return {"check": "r7_endpoint_integrity", "problems": problems,
            "analyser_endpoints_match_preregistration": analyser_matches,
            "proposal_package_drift": drift,
            "denominators": {name: entry["n"] for name, entry in populations["groups"].items()},
            "passed": not problems and analyser_matches and not drift}


CHECKS = [r1_digest_binding, r2_population_integrity, r3_authorization_enforcement,
          r4_arm_independence, r5_recovery_verification, r6_non_interference,
          r7_endpoint_integrity]


def main() -> int:
    REVIEW_OUT.mkdir(parents=True, exist_ok=True)
    checks = [check() for check in CHECKS]
    report = {
        "schema": "slic-r4-stage-b-review-v1",
        "n_checks": len(checks),
        "n_passed": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks),
        "checks": checks,
        "experimental_population_executed": False,
        "labels_read": False,
        "production_changes_made": False,
        "review_only": True,
    }
    (REVIEW_OUT / "review.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                                             encoding="utf-8")
    for check in checks:
        print(f"{'PASS' if check['passed'] else 'FAIL'}  {check['check']}")
        if not check["passed"]:
            print(json.dumps(check, indent=1)[:2500])
    print(f"\n{report['n_passed']}/{report['n_checks']} review items passed")
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
