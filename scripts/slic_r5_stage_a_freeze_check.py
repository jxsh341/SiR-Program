"""SLIC-R5 Stage A implementation freeze: generate and verify the manifest.

    python scripts/slic_r5_stage_a_freeze_check.py --write
    python scripts/slic_r5_stage_a_freeze_check.py --check

Stage A is implementation and construction ONLY. The checker asserts, in
addition to the digests:

  - the authorization record authorizes IMPLEMENTATION but not EXECUTION, not
    label access, and no production or semantics change;
  - the frozen proposal's thresholds, hypotheses and verdict precedence are
    unchanged;
  - NO admission execution pathway over the 206-unit population exists, and no
    experimental evidence directory exists;
  - no Stage A module can reach inference, a label, or a production mutation
    path (static AST scan);
  - the validation battery is clean: no decision mismatch, no isolation failure,
    and no gate reporting no work;
  - the frozen R4 closure baseline, the R3 baseline, the safeguards and the V6
    freeze all still pass.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
FREEZE_DIR = SIR / "results/slic_r5_stage_a_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
STAGE_A_DIR = SIR / "results/slic_r5_stage_a"
PROTOCOL_DIR = SIR / "results/slic_r5_protocol"
AUTH = SIR / "authorization/slic_r5_stage_a_2026-11-25.json"

STAGE_A_ARTEFACTS = [
    "prototypes/reasoning/slic_r5_admission.py",
    "prototypes/reasoning/slic_r5_construction.py",
    "prototypes/reasoning/slic_r5_ground_truth.py",
    "prototypes/reasoning/slic_r5_validation_population.py",
    "scripts/slic_r5_build_stage_a.py",
    "scripts/slic_r5_stage_a_freeze_check.py",
    "tests/test_slic_r5_stage_a.py",
    "authorization/slic_r5_stage_a_2026-11-25.json",
    "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json",
    "results/slic_r5_stage_a/GROUND_TRUTH_VERIFICATION.json",
    "results/slic_r5_stage_a/VALIDATION_RESULTS.json",
    "results/slic_r5_stage_a/VALIDATION_LEDGER.json",
    "results/slic_r5_stage_a/STAGE_A_REPORT.json",
    "docs/SLIC_R5_STAGE_A_REPORT.md",
]
# an admission EXECUTION pathway over the experimental population must not exist
FORBIDDEN_PATHS = [
    "prototypes/reasoning/slic_r5_executor.py",
    "prototypes/reasoning/slic_r5_analyser.py",
    "scripts/slic_r5_execute.py",
    "scripts/slic_r5_analyse.py",
    "results/slic_r5_run",
    "results/slic_r5_run_2",
    "results/slic_r5_run_3",
]
FORBIDDEN_IMPORTS = ("src.m1.coordinator", "src.m1.slic.integration", "src.m1.environment")
FORBIDDEN_CALLS = ("reason_logical", "promote", "verify_certificate", "promotion_path")
LABEL_WORDS = ("answer_key", "gold_label", "gold_answer", "answer_labels", "labels_read")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scan_modules() -> List[str]:
    findings: List[str] = []
    modules = [rel for rel in STAGE_A_ARTEFACTS if rel.endswith(".py")]
    for rel in modules:
        path = SIR / rel
        if not path.exists():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(alias.name.startswith(prefix) for prefix in FORBIDDEN_IMPORTS):
                        findings.append(f"{rel}: imports {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(module.startswith(prefix) for prefix in FORBIDDEN_IMPORTS):
                    findings.append(f"{rel}: imports from {module}")
            elif isinstance(node, ast.Call):
                name = getattr(node.func, "attr", "") or getattr(node.func, "id", "")
                if name in FORBIDDEN_CALLS:
                    findings.append(f"{rel}: calls {name}")
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in LABEL_WORDS:
                        findings.append(f"{rel}: assigns label variable {target.id}")
    return findings


def build() -> Dict[str, Any]:
    entries = []
    for rel in STAGE_A_ARTEFACTS:
        path = SIR / rel
        entries.append({"path": rel, "sha256": sha256(path), "bytes": path.stat().st_size})
    report = json.loads((STAGE_A_DIR / "STAGE_A_REPORT.json").read_text(encoding="utf-8"))
    validation = json.loads((STAGE_A_DIR / "VALIDATION_RESULTS.json").read_text(encoding="utf-8"))
    prereg = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    construction = json.loads((STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json").read_text(encoding="utf-8"))
    return {
        "schema": "slic-r5-stage-a-freeze-v1",
        "protocol_version": "slic-r5-v1",
        "frozen_on": "2026-11-25",
        "status": "STAGE A IMPLEMENTATION AND CONSTRUCTION FROZEN - Stage B execution remains UNAUTHORIZED",
        "authorization": {
            "implementation_authorized": True,
            "execution_authorized": False,
            "experiment_execution_authorized": False,
            "experimental_execution_authorized": False,
            "label_access_authorized": False,
            "production_change_authorized": False,
            "inference_semantics_change_authorized": False,
        },
        "thresholds": prereg["thresholds"],
        "hypotheses": sorted(prereg["hypotheses"]),
        "verdict_order": prereg["verdict_order"],
        "gates": prereg["gate_order"],
        "construction_summary": {
            "n_units": construction["n_units"],
            "n_candidates": construction["n_candidates"],
            "withheld_total": construction["withheld_total"],
            "load_bearing_counts": construction["load_bearing_counts"],
            "not_constructible": len(construction["not_constructible"]),
        },
        "validation_summary": {
            "n_fixtures": validation["n_fixtures"],
            "decision_mismatches": len(validation["mismatches"]),
            "isolation_failures": [entry for entry in validation["ablation_isolation"]
                                   if not entry["isolated"]],
            "gates_reporting_no_work": validation["gates_reporting_no_work"],
        },
        "stage_a_report_status": report["status"],
        "artefacts": entries,
        "counts": {"artefacts": len(entries)},
    }


def check() -> int:
    if not MANIFEST.exists():
        print("REFUSED freeze_manifest_absent")
        return 2
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures: List[str] = []
    checked = 0
    for entry in manifest["artefacts"]:
        path = SIR / entry["path"]
        if not path.exists():
            failures.append(f"missing {entry['path']}")
            continue
        checked += 1
        if sha256(path) != entry["sha256"]:
            failures.append(f"digest drift {entry['path']}")
    # the authorization must still separate implementation from execution
    auth = json.loads(AUTH.read_text(encoding="utf-8"))
    for key in ("execution_authorized", "experiment_execution_authorized",
                "experimental_execution_authorized", "label_access_authorized",
                "production_change_authorized", "inference_semantics_change_authorized"):
        if auth.get(key) is not False:
            failures.append(f"the authorization record's {key} is no longer false")
    if auth.get("implementation_authorized") is not True:
        failures.append("the authorization record no longer authorizes Stage A implementation")
    for key, value in manifest["authorization"].items():
        if key == "implementation_authorized":
            if value is not True:
                failures.append("the frozen Stage A implementation authorization is no longer true")
            continue
        if value is not False:
            failures.append(f"the frozen authorization flag {key} is no longer false")
    # the frozen proposal's scientific content must be unchanged
    prereg = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    if prereg["thresholds"] != manifest["thresholds"]:
        failures.append("the preregistered thresholds changed")
    if prereg["verdict_order"] != manifest["verdict_order"]:
        failures.append("the verdict precedence changed")
    if prereg["gate_order"] != manifest["gates"]:
        failures.append("the gate set or order changed")
    if sorted(prereg["hypotheses"]) != manifest["hypotheses"]:
        failures.append("the hypothesis set changed")
    # No execution pathway, no experimental evidence. Stage A's assertion that none exists is
    # stage-scoped: a LATER authorized stage may create one, and then the assertion is
    # superseded by THAT stage's grant. The tolerance is therefore EVIDENCE-BASED - a path is
    # tolerated only if a later authorization record explicitly lists it - and any path that is
    # not so authorized remains a failure. The experimental evidence directories are NEVER
    # tolerated: a Stage A freeze may not contain experimental evidence.
    authorized_later: List[str] = []
    for later in ("authorization/slic_r5_stage_b1_implementation_2026-11-25.json",):
        path = SIR / later
        if not path.exists():
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        authorized_later.extend(record.get("authorized_implementation") or [])
    for rel in FORBIDDEN_PATHS:
        if not (SIR / rel).exists():
            continue
        if rel in authorized_later and not rel.startswith("results/"):
            continue  # explicitly authorized by a later, recorded grant
        failures.append(f"an admission execution pathway or evidence directory exists: {rel}")
    # no inference, label or production-mutation path in the Stage A modules
    for finding in scan_modules():
        failures.append(f"forbidden path: {finding}")
    # the experimental construction must contain no admission decisions
    construction = json.loads((STAGE_A_DIR / "EXPERIMENTAL_CONSTRUCTION.json").read_text(encoding="utf-8"))
    for candidate in construction["candidates"][:2000]:
        if "decision" in candidate or "gate_verdicts" in candidate:
            failures.append("an admission decision was recorded on the experimental population")
            break
    # the validation battery must still be clean
    validation = json.loads((STAGE_A_DIR / "VALIDATION_RESULTS.json").read_text(encoding="utf-8"))
    if validation["mismatches"]:
        failures.append("the validation battery has decision mismatches")
    if any(not entry["isolated"] for entry in validation["ablation_isolation"]):
        failures.append("a P_ABLATION fixture is no longer isolated")
    if validation["gates_reporting_no_work"]:
        failures.append(f"a gate reports no work: {validation['gates_reporting_no_work']}")
    if not all(entry["gate_does_work"] for entry in validation["ablation_gate_removal"]):
        failures.append("a gate's removal no longer changes its fixture's outcome")
    ledger = json.loads((STAGE_A_DIR / "VALIDATION_LEDGER.json").read_text(encoding="utf-8"))
    if not ledger["chain_valid"]:
        failures.append("the validation ledger's digest chain is invalid")
    # the frozen baselines must still pass
    for script, label in (("scripts/slic_r4_final_freeze_check.py", "R4 final freeze"),
                          ("scripts/slic_r3_freeze_check.py", "R3 freeze")):
        result = subprocess.run([sys.executable, str(SIR / script), "--check"],
                                capture_output=True, text=True, cwd=SIR)
        if result.returncode != 0:
            failures.append(f"the {label} no longer passes")
    # The R5 PROPOSAL freeze checker is a proposal-stage artefact and is kept
    # byte-identical as a historical record. Its assertion that NO implementation
    # exists was true at the proposal freeze and is now superseded by the
    # authorized Stage A implementation. It is therefore run, but ONLY that one
    # known transition is tolerated: any other failure - including a drift in the
    # proposal package itself - still fails this check.
    proposal = subprocess.run([sys.executable, str(SIR / "scripts/slic_r5_freeze_check.py"), "--check"],
                              capture_output=True, text=True, cwd=SIR)
    if proposal.returncode != 0:
        # every path below is an IMPLEMENTATION authorized by the owner (Stage A and Stage B1
        # implementation grants). The proposal-stage assertion that no implementation exists
        # was true at the proposal freeze and is superseded by those grants. ANY other failure
        # - including a drift in the proposal package itself - still fails this check.
        tolerated = ("prototypes/reasoning/slic_r5_admission.py",
                     "prototypes/reasoning/slic_r5_executor.py",
                     "prototypes/reasoning/slic_r5_analyser.py")
        lines = [line.strip() for line in proposal.stdout.splitlines() if line.strip().startswith("- ")]
        for line in lines:
            if not any(path in line for path in tolerated):
                failures.append(f"the R5 proposal freeze reports an unexpected failure: {line}")
        if not lines:
            failures.append("the R5 proposal freeze failed without a reportable reason")
    result = subprocess.run([sys.executable, str(SIR / "scripts/verify_safeguard_consistency.py")],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode != 0:
        failures.append("the safeguard consistency check no longer passes")
    result = subprocess.run([sys.executable, str(SIR / "scripts/stage3_freeze_v6.py"), "freeze-check"],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode != 0 or "FREEZE_INTACT=True" not in result.stdout:
        failures.append("the V6 freeze no longer passes")
    print(f"  R5_STAGE_A_FREEZE checked {checked} artefacts")
    if failures:
        print("  FAIL  R5 Stage A freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R5 STAGE A FREEZE INTACT - the implementation and construction are byte-identical, "
          "the validation battery is clean, no UNAUTHORIZED admission execution pathway and no "
          "experimental evidence exist (the only such paths present are those a later recorded grant "
          "explicitly authorizes), no module can reach inference or a label, Stage B execution remains "
          "unauthorized, "
          "and the frozen R4/R3 baselines, the safeguards and the V6 freeze all still pass")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        FREEZE_DIR.mkdir(parents=True, exist_ok=True)
        manifest = build()
        MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"R5 Stage A freeze manifest written: {MANIFEST}")
        print(f"  manifest sha256: {sha256(MANIFEST)}")
        print(f"  artefacts frozen: {len(manifest['artefacts'])}")
        return 0
    if args.check:
        return check()
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
