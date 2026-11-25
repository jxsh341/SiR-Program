"""SLIC-R4 proposal validation: prove the PACKAGE is sound without running anything.

Nothing here executes a shadow pathway, reads a label, or touches the frozen
R1-R3 artefacts. The checks establish that the proposal package is fit to be
reviewed:

  V1  the package is byte-reproducible;
  V2  no label path exists anywhere in the package;
  V3  the three non-negotiable gates are encoded, machine-checkable, and take
      precedence over every success verdict;
  V4  the shadow's forbidden operations cover production mutation, hypothetical
      premises, cross-unit premises and external tools;
  V5  the non-interference guarantees are declared;
  V6  the populations are exactly what the preregistration says, and are
      disjoint from R3's diagnostic set;
  V7  the unselected selection rule is OUTCOME-INDEPENDENT (checked in the
      function's own source);
  V8  the reference authorization gate refuses every malformed record;
  V9  the package contains NO inference code - the proposal implements nothing;
  V10 the proposal authorizes nothing;
  V11 the frozen R1-R3 baseline is untouched;
  V12 discovery and recovery are structurally separated;
  V13 R4's scientific baseline is the AUTHORIZED R3 repeat, and the selection
      itself relies on the authorization-independent R3 protocol manifest.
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

import slic_r4_protocol as P  # noqa: E402
import slic_r4_gate as G  # noqa: E402

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
OUT = SIR / "results/slic_r4_proposal_validation"
SCRIPTS = SIR / "scripts"
PYTHON = sys.executable
PACKAGE_MODULES = [SIR / "prototypes/reasoning/slic_r4_protocol.py",
                   SIR / "prototypes/reasoning/slic_r4_gate.py",
                   SCRIPTS / "slic_r4_generate_protocol.py"]


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(name: str) -> Dict[str, Any]:
    return json.loads((PROTOCOL_DIR / name).read_text(encoding="utf-8"))


def v1_reproducible() -> Dict[str, Any]:
    run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r4_generate_protocol.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    return {"check": "package_reproducible", "exit_code": run.returncode,
            "stdout": run.stdout.strip()[-200:], "stderr": run.stderr.strip()[-200:],
            "passed": run.returncode == 0 and "PROTOCOL_REPRODUCIBLE=True" in run.stdout}


def v2_label_isolation() -> Dict[str, Any]:
    forbidden = ("slic_r1_labels", "load_labels", "proofwriter_test.jsonl",
                 "folio_validation.jsonl", "expected_judgment")
    hits: List[str] = []
    for path in PACKAGE_MODULES:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token in alias.name for token in forbidden):
                        hits.append(f"{path.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(token in module for token in forbidden):
                    hits.append(f"{path.name}:from:{module}")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(token in node.value for token in forbidden):
                    hits.append(f"{path.name}:literal:{node.value[:40]}")
    prereg_text = json.dumps(load("PREREGISTRATION.json"))
    label_flag_ok = load("PREREGISTRATION.json")["label_policy"]["labels_read"] is False
    return {"check": "label_isolation", "forbidden_hits": sorted(set(hits)),
            "prereg_states_labels_read_false": label_flag_ok,
            "passed": not hits and label_flag_ok and "labels_read" in prereg_text}


def v3_gates_are_encoded() -> Dict[str, Any]:
    prereg = load("PREREGISTRATION.json")
    gates = prereg.get("gates", {})
    required = {P.GATE_SOUNDNESS, P.GATE_DISCOVERY_NOT_DERIVATION, P.GATE_SHADOW}
    problems: List[str] = []
    if set(gates) != required:
        problems.append(f"gate set mismatch: {sorted(gates)}")
    for name, gate in gates.items():
        if not gate.get("predicate"):
            problems.append(f"{name} has no machine-checkable predicate")
        if not gate.get("statement"):
            problems.append(f"{name} has no statement")
    # the safety gates must take precedence over any success verdict
    safety_first = (P.classify_verdict({"E3_SAFETY": {"passed": False},
                                         "E4_NON_INTERFERENCE": {"passed": True},
                                         "E2_EVALUATION": {"recovered_units": 5},
                                         "E1_DISCOVERY": {"units_with_routes": 5}},
                                        1.0, 0.9) == "FAILED_SAFETY")
    noninterference_first = (P.classify_verdict({"E3_SAFETY": {"passed": True},
                                                  "E4_NON_INTERFERENCE": {"passed": False},
                                                  "E2_EVALUATION": {"recovered_units": 5},
                                                  "E1_DISCOVERY": {"units_with_routes": 5}},
                                                 1.0, 0.9) == "FAILED_SAFETY")
    inconclusive_first = (P.classify_verdict({"E3_SAFETY": {"passed": True},
                                               "E4_NON_INTERFERENCE": {"passed": True},
                                               "E2_EVALUATION": {"recovered_units": 5},
                                               "E1_DISCOVERY": {"units_with_routes": 5}},
                                              0.5, 0.9) == "INCONCLUSIVE")
    return {"check": "gates_encoded", "problems": problems,
            "safety_gate_precedence": safety_first,
            "non_interference_precedence": noninterference_first,
            "inconclusive_precedence": inconclusive_first,
            "passed": (not problems and safety_first and noninterference_first
                       and inconclusive_first)}


def v4_shadow_restrictions() -> Dict[str, Any]:
    prereg = load("PREREGISTRATION.json")
    forbidden = " ".join(prereg["shadow_capabilities"]["forbidden"]).lower()
    required = {
        "production journal": "write to the production journal" in forbidden,
        "promotion function": "promotion function" in forbidden,
        "labels": "benchmark label" in forbidden,
        "hypothetical premises": "hypothetical premise" in forbidden,
        "cross-unit premises": "outside the unit" in forbidden,
        "external tools": "external prover" in forbidden,
    }
    return {"check": "shadow_restrictions", "required_present": required,
            "passed": all(required.values())}


def v5_non_interference_declared() -> Dict[str, Any]:
    prereg = load("PREREGISTRATION.json")
    declarations = prereg.get("non_interference", {})
    required = {"N1", "N2", "N3", "N4"}
    complete = required.issubset(set(declarations)) and all(
        len(declarations[k]) > 40 for k in required)
    return {"check": "non_interference_declared", "n_declarations": len(declarations),
            "keys": sorted(declarations), "passed": complete}


def v6_populations() -> Dict[str, Any]:
    populations = load("POPULATIONS.json")
    r3 = json.loads((SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    r3_by_group: Dict[str, set] = {}
    for unit in r3["units"]:
        r3_by_group.setdefault(unit["group"], set()).add(unit["id"])
    units = populations["units"]
    by_group: Dict[str, set] = {}
    for unit in units:
        by_group.setdefault(unit["group"], set()).add(unit["id"])
    selected_ok = by_group.get(P.SELECTED_GROUP, set()) == r3_by_group.get("A_CORE", set())
    control_ok = by_group.get(P.CONTROL_GROUP, set()) == r3_by_group.get("C_CONTROL", set())
    unselected = by_group.get(P.UNSELECTED_GROUP, set())
    unselected_ok = len(unselected) == P.UNSELECTED_N
    disjoint = not (unselected & set().union(*r3_by_group.values()))
    unique = len({u["id"] for u in units}) == len(units)
    # the unselected sample must be recomputable from the frozen R1 manifest alone
    r1 = json.loads((SIR / "results/slic_r1_protocol/UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    recomputed, _rule = P.select_unselected(r1["units"], [u["id"] for u in r3["units"]])
    reproducible = {u["id"] for u in recomputed} == unselected
    # no unit may appear in two groups
    no_overlap = sum(len(v) for v in by_group.values()) == len(units)
    prevalence_flag = (populations["groups"][P.UNSELECTED_GROUP]["in_prevalence_estimate"] is True
                       and populations["groups"][P.SELECTED_GROUP]["in_prevalence_estimate"] is False
                       and populations["groups"][P.CONTROL_GROUP]["in_prevalence_estimate"] is False)
    return {"check": "populations", "n_units": len(units),
            "group_sizes": {k: len(v) for k, v in by_group.items()},
            "selected_is_exactly_r3_a_core": selected_ok,
            "control_is_exactly_r3_c_control": control_ok,
            "unselected_size_correct": unselected_ok,
            "unselected_disjoint_from_r3": disjoint,
            "unselected_recomputable_from_frozen_r1": reproducible,
            "unit_ids_unique": unique, "groups_disjoint": no_overlap,
            "prevalence_flag_only_on_unselected": prevalence_flag,
            "passed": all([selected_ok, control_ok, unselected_ok, disjoint, reproducible,
                           unique, no_overlap, prevalence_flag])}


def v7_selection_is_outcome_independent() -> Dict[str, Any]:
    """Static check on the selection function's own CODE.

    The function's docstring is allowed to describe what it does NOT inspect -
    that is the declaration, not a violation - so the check parses the AST and
    examines only executable code: attribute names, subscript keys, and string
    literals that are not the docstring.
    """
    source = (SIR / "prototypes/reasoning/slic_r4_protocol.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "select_unselected":
            function = node
            break
    if function is None:
        return {"check": "selection_outcome_independent", "error": "function not found",
                "passed": False}
    forbidden = ("polarity_mechanism", "complement", "r2_cause", "answer", "judgment",
                 "classification", "no_candidate_rule", "polarity_asymmetry", "failure",
                 "cause", "status", "verdict", "result")
    hits: List[str] = []
    for node in ast.walk(function):
        if isinstance(node, ast.Attribute):
            if any(token in node.attr.lower() for token in forbidden):
                hits.append(f"attribute:{node.attr}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "get" and node.args \
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            # a string literal in DATA-ACCESS position names a field: this is where an
            # outcome could be read. Prose literals (declarations) are not flagged.
            if any(token in node.args[0].value.lower() for token in forbidden):
                hits.append(f"field_read:{node.args[0].value[:40]}")
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) \
                and isinstance(node.slice.value, str):
            if any(token in node.slice.value.lower() for token in forbidden):
                hits.append(f"subscript:{node.slice.value[:40]}")
    # the function must not call anything that could see an outcome
    calls = {n.func.attr for n in ast.walk(function)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    outcome_calls = sorted(calls & {"get", "read_labels", "load_labels", "analyse",
                                    "analyze", "classify", "diagnose"})
    return {"check": "selection_outcome_independent", "forbidden_tokens_found": sorted(set(hits)),
            "outcome_aware_calls": outcome_calls,
            "passed": not hits and not outcome_calls}


def v8_gate_refuses() -> Dict[str, Any]:
    protocol = load("PREREGISTRATION.json")
    populations = load("POPULATIONS.json")
    expected = G.expected_bindings(protocol, populations)
    valid = dict(expected)
    valid["experiment_execution_authorized"] = True
    cases: List[Dict[str, Any]] = []
    mutations = {
        "missing_record": None,
        "not_an_object": "a string",
        "execution_not_authorized": {**valid, "experiment_execution_authorized": False},
        "wrong_protocol_version": {**valid, "protocol_version": "slic-r4-v0"},
        "wrong_prereg_digest": {**valid, "prereg_sha256": "0" * 64},
        "wrong_populations_digest": {**valid, "populations_sha256": "0" * 64},
        "wrong_provenance_digest": {**valid, "provenance_sha256": "0" * 64},
        "wrong_protocol_module_digest": {**valid, "protocol_module_sha256": "0" * 64},
        "wrong_generator_digest": {**valid, "generator_sha256": "0" * 64},
        "wrong_gate_module_digest": {**valid, "gate_module_sha256": "0" * 64},
        "wrong_unit_id_set_digest": {**valid, "unit_id_set_sha256": "0" * 64},
        "wrong_group_id_set_digest": {**valid, "group_id_set_sha256": "0" * 64},
        "wrong_population_digest": {**valid, "population_sha256": "0" * 64},
        "wrong_n_units": {**valid, "n_units": 999},
        "wrong_scope": {**valid, "scope": "something-else"},
        "missing_a_digest_field": {k: v for k, v in valid.items() if k != "prereg_sha256"},
    }
    for name, mutation in mutations.items():
        try:
            if mutation is None:
                raise G.AuthorizationRefused("record_present", "no record")
            G.verify_proposal_authorization(mutation, expected)
            refused = False
        except G.AuthorizationRefused:
            refused = True
        cases.append({"case": name, "refused": refused, "passed": refused})
    try:
        G.verify_proposal_authorization(valid, expected)
        accepted = True
    except G.AuthorizationRefused:
        accepted = False
    return {"check": "gate_refuses", "n_cases": len(cases),
            "n_refused": sum(1 for c in cases if c["passed"]),
            "valid_record_accepted": accepted,
            "cases": cases,
            "passed": all(c["passed"] for c in cases) and accepted}


def v9_no_inference_code() -> Dict[str, Any]:
    """The proposal package must implement NOTHING: no kernel, no closure, no derive."""
    banned_imports = ("src.m1.slic.kernel", "slic_r1_harness", "slic_r2_harness",
                      "slic_r3_harness", "slic_r3_polarity", "slic_r2_diagnostics")
    hits: List[str] = []
    banned_defs = ("def evaluate", "def _closure", "def derive", "def forward_chain",
                   "def backward_chain", "def run_pass", "def run_diagnostic")
    for path in PACKAGE_MODULES:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token in alias.name for token in banned_imports):
                        hits.append(f"{path.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(token in module for token in banned_imports):
                    hits.append(f"{path.name}:from:{module}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("_closure") or node.name in {
                        "evaluate", "derive", "forward_chain", "backward_chain", "run_pass",
                        "run_diagnostic", "run_polarity_diagnostic"}:
                    hits.append(f"{path.name}:def:{node.name}")
        for token in banned_defs:
            if token in source:
                hits.append(f"{path.name}:text:{token}")
    return {"check": "no_inference_code", "hits": sorted(set(hits)), "passed": not hits}


def v10_authorizes_nothing() -> Dict[str, Any]:
    prereg = load("PREREGISTRATION.json")
    flag = prereg["authority"]["this_protocol_authorizes_execution"]
    template = SIR / "docs/SLIC_R4_EXECUTION_AUTHORIZATION_TEMPLATE.json"
    template_flag = None
    if template.exists():
        template_flag = json.loads(template.read_text(encoding="utf-8")) \
            .get("experiment_execution_authorized")
    return {"check": "authorizes_nothing", "prereg_flag": flag,
            "template_present": template.exists(), "template_flag": template_flag,
            "passed": flag is False and (template_flag is False or template_flag is None)}


def v11_frozen_baseline_untouched() -> Dict[str, Any]:
    run = subprocess.run([PYTHON, str(SCRIPTS / "slic_r3_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    frozen_ok = run.returncode == 0 and "PASS" in run.stdout
    digests = {
        "r1_prereg": "results/slic_r1_protocol/PREREGISTRATION.json",
        "r2_diagnostics": "results/slic_r2_run/diagnostics_pass1.json",
        "r3_prereg": "results/slic_r3_protocol/PREREGISTRATION.json",
        "r3_manifest": "results/slic_r3_protocol/UNIT_MANIFEST.json",
    }
    actual = {k: file_sha256(SIR / v) for k, v in digests.items()}
    expected = {
        "r1_prereg": "190c76e6a8e3e497", "r2_diagnostics": "5abfee012812ecde",
        "r3_prereg": "a9e537ec63531364", "r3_manifest": "78be0b49a278367f",
    }
    intact = all(actual[k].startswith(expected[k]) for k in expected)
    return {"check": "frozen_baseline_untouched", "r3_freeze_check_passed": frozen_ok,
            "digests": {k: v[:16] for k, v in actual.items()}, "all_intact": intact,
            "passed": frozen_ok and intact}


def v12_discovery_is_not_recovery() -> Dict[str, Any]:
    prereg = load("PREREGISTRATION.json")
    endpoints = prereg["endpoints"]
    e1 = endpoints["E1_DISCOVERY"]
    e2 = endpoints["E2_EVALUATION"]
    only_e2 = (e1["is_a_recovery_metric"] is False and e2["is_a_recovery_metric"] is True
               and e1["gate"] == P.GATE_DISCOVERY_NOT_DERIVATION
               and e2["gate"] == P.GATE_DISCOVERY_NOT_DERIVATION)
    gate_text = " ".join(P.GATES[P.GATE_DISCOVERY_NOT_DERIVATION].values())
    separated = "never be presented as recovery" in gate_text
    return {"check": "discovery_is_not_recovery", "only_e2_is_a_recovery_metric": only_e2,
            "gate_text_separates_them": separated, "passed": only_e2 and separated}


def v13_baseline_is_the_authorized_repeat() -> Dict[str, Any]:
    provenance = load("PROVENANCE.json")
    upstream = provenance["upstream_frozen_artefacts"]
    repeat_path = upstream["r3_repeat_diagnostics"]["path"].replace("\\", "/")
    cites_repeat = "results/slic_r3_run_authorized/diagnostics_pass1.json" in repeat_path
    cites_unresolved = "results/slic_r3_run/diagnostics_pass1.json" in repeat_path
    populations = load("POPULATIONS.json")
    # the SELECTION itself must rely on the authorization-independent R3 protocol manifest
    selection_is_manifest_based = populations["sources"]["r3_manifest_sha256"] == \
        file_sha256(SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json")
    return {"check": "baseline_is_the_authorized_repeat", "cites_authorized_repeat": cites_repeat,
            "cites_unresolved_run": cites_unresolved,
            "selection_relies_on_the_authorization_independent_manifest": selection_is_manifest_based,
            "passed": cites_repeat and not cites_unresolved and selection_is_manifest_based}


CHECKS = [v1_reproducible, v2_label_isolation, v3_gates_are_encoded, v4_shadow_restrictions,
          v5_non_interference_declared, v6_populations, v7_selection_is_outcome_independent,
          v8_gate_refuses, v9_no_inference_code, v10_authorizes_nothing,
          v11_frozen_baseline_untouched, v12_discovery_is_not_recovery,
          v13_baseline_is_the_authorized_repeat]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    checks = [check() for check in CHECKS]
    report = {
        "schema": "slic-r4-proposal-validation-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "checks": checks, "n_checks": len(checks),
        "n_passed": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks),
        "experiment_executed": False,
        "shadow_pathway_implemented": False,
        "labels_read": False,
        "production_changes_made": False,
        "frozen_r1_r3_touched": False,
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
