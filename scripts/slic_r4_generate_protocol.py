"""Generate the frozen SLIC-R4 proposal package.

    python scripts/slic_r4_generate_protocol.py            # write the package
    python scripts/slic_r4_generate_protocol.py --check    # verify reproducibility

The package is written byte-reproducibly: the same inputs always yield the
same three JSON files. Nothing here executes an experiment, reads a label, or
touches the frozen R1-R3 artefacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
for extra in (SIR, SIR / "prototypes/reasoning"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import slic_r4_protocol as P  # noqa: E402

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
R1_MANIFEST = SIR / "results/slic_r1_protocol/UNIT_MANIFEST.json"
R3_MANIFEST = SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json"

FILES = {"PREREGISTRATION.json": None, "POPULATIONS.json": None, "PROVENANCE.json": None}


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_populations() -> Dict[str, Any]:
    r1 = json.loads(R1_MANIFEST.read_text(encoding="utf-8"))
    r3 = json.loads(R3_MANIFEST.read_text(encoding="utf-8"))
    r3_units = r3["units"]
    selected = [u for u in r3_units if u["group"] == "A_CORE"]
    control = [u for u in r3_units if u["group"] == "C_CONTROL"]
    contrast = [u for u in r3_units if u["group"] == "B_CONTRAST"]
    unselected, rule = P.select_unselected(r1["units"], [u["id"] for u in r3_units])
    units: List[Dict[str, Any]] = []
    for entry in sorted(selected, key=lambda u: u["id"]):
        units.append({"id": entry["id"], "group": P.SELECTED_GROUP, "stratum": entry["stratum"],
                      "family": entry["family"], "depth": entry["depth"],
                      "problem_sha256": entry["problem_sha256"],
                      "source": "R3 A_CORE (the selected asymmetry cases)"})
    for entry in unselected:
        units.append({"id": entry["id"], "group": P.UNSELECTED_GROUP, "stratum": entry["stratum"],
                      "family": entry["family"], "depth": entry["depth"],
                      "problem_sha256": entry["problem_sha256"],
                      "source": "the newly specified unselected sample"})
    for entry in sorted(control, key=lambda u: u["id"]):
        units.append({"id": entry["id"], "group": P.CONTROL_GROUP, "stratum": entry["stratum"],
                      "family": entry["family"], "depth": entry["depth"],
                      "problem_sha256": entry["problem_sha256"],
                      "source": "R3 C_CONTROL (auxiliary: already-derived controls)"})
    units.sort(key=lambda u: u["id"])
    groups = {
        P.SELECTED_GROUP: {
            "n": len(selected),
            "purpose": ("the cases where R3 found polarity asymmetry: can the shadow pathway "
                        "discover and EVALUATE the complementary route?"),
            "in_prevalence_estimate": False,
            "selection_bias": ("selected by the presence of complement candidates, so the outcome "
                               "in this group is NOT an estimate of prevalence"),
        },
        P.UNSELECTED_GROUP: {
            "n": len(unselected),
            "purpose": ("a newly specified unselected sample: what is the prevalence of the "
                        "opportunity, and does the shadow pathway create anything spurious?"),
            "in_prevalence_estimate": True,
            "selection_bias": "none: the rule is outcome-independent and preregistered",
        },
        P.CONTROL_GROUP: {
            "n": len(control),
            "purpose": ("auxiliary probe: units whose conclusion was ALREADY derivable - the shadow "
                        "pathway must add nothing and must not manufacture a conflict"),
            "in_prevalence_estimate": False,
            "selection_bias": "selected on being already-derivable; excluded from prevalence",
        },
    }
    return {
        "schema": "slic-r4-populations-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "n_units": len(units),
        "groups": groups,
        "units": units,
        "unselected_selection_rule": rule,
        "excluded_from_the_unselected_pool": {
            "n": len(r3_units),
            "reason": ("R3's 71 diagnostic units, so the selected and unselected populations are "
                       "disjoint and neither can contaminate the other"),
            "source_manifest_sha256": file_sha256(R3_MANIFEST),
        },
        "r3_contrast_group_not_carried": {
            "n": len(contrast),
            "reason": ("R3's B_CONTRAST units (negated failures with no candidate rules in either "
                       "polarity) are not part of R4: R4 studies complementary ROUTES, and these "
                       "units have none. They remain in R3's frozen record."),
        },
        "sources": {
            "r1_manifest_sha256": file_sha256(R1_MANIFEST),
            "r3_manifest_sha256": file_sha256(R3_MANIFEST),
        },
    }


def build_preregistration(populations: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema": "slic-r4-preregistration-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "protocol_date": "2026-11-25",
        "title": "SLIC-R4: shadow-pathway evaluation of complementary inference routes",
        "status": "PROPOSAL PACKAGE - FROZEN FOR REVIEW, NOT AUTHORIZED, NOT IMPLEMENTED, NOT EXECUTED",
        "question": ("can the shadow pathway discover and evaluate complementary inference routes "
                     "and produce additional logically supported conclusions, while preserving R1's "
                     "conservative soundness?"),
        "rationale": (
            "R1 established the capability baseline and its conservative failure mode. R2 "
            "characterised the failure mechanisms. R3 distinguished candidate discovery from "
            "polarity asymmetry and established that the 35 investigated failures divide into 15 "
            "with no inference route in either polarity and 20 where the complementary polarity had "
            "candidate rules. R4 asks whether those routes can actually yield additional valid "
            "derivations.\n\n"
            "ONE STRUCTURAL FACT SHAPES THE WHOLE DESIGN. The production kernel computes a LEAST "
            "FIXED POINT over a unit's premises and rules. Therefore, for the same premises and the "
            "same rules, no alternative search can derive more UNLESS a resource limit interrupted "
            "the fixed point. R4 is consequently framed as a test of whether the production closure "
            "is MAXIMAL IN PRACTICE - which separates an obstacle caused by absent premises "
            "(representational) from one caused by an interrupted search (engineering)."),
        "hypotheses": P.HYPOTHESES,
        "gates": P.GATES,
        "endpoints": P.ENDPOINTS,
        "verdicts": P.VERDICTS,
        "shadow_capabilities": P.SHADOW_CAPABILITIES,
        "non_interference": P.NON_INTERFERENCE,
        "refusal_conditions": P.REFUSAL_CONDITIONS,
        "population": {
            "groups": populations["groups"],
            "n_units": populations["n_units"],
            "prevalence_estimate_group": P.UNSELECTED_GROUP,
            "note": ("the selected and unselected populations are reported separately and are never "
                     "pooled; only the unselected group supports a prevalence statement"),
        },
        "limits": {
            "source": "R1's frozen limits, unchanged",
            "max_closure_iterations": 50,
            "max_body_binding_candidates": 200000,
            "max_derivations": 200000,
            "max_ground_instances": 10000,
            "max_cpu_seconds": 60,
            "max_peak_memory_bytes": 1073741824,
            "max_certificate_bytes": 4000000,
            "shadow_budget_note": ("the shadow may use a LARGER exploration budget than production, "
                                   "preregistered, so that 'production was interrupted' can be "
                                   "distinguished from 'the premises do not entail it'; any shadow "
                                   "certificate that passes verification is judged on its logic, not "
                                   "on the budget that found it"),
        },
        "label_policy": {
            "labels_read": False,
            "statement": ("NO benchmark label is read anywhere in R4. Every endpoint is evaluated "
                          "from certificates and logical structure alone: soundness is the R1 "
                          "property set, and a recovery is counted only when a shadow certificate "
                          "passes independent verification. Any claim about agreement with the "
                          "benchmark's intended answers would require a separate, separately "
                          "authorized label-reading arm, which is OUT OF SCOPE for R4 v1."),
        },
        "repeatability": {"n_independent_executions": 3,
                          "requirement": "semantic digest agreement rate == 1.0"},
        "minimum_evaluated_fraction": 0.9,
        "binding_requirements": [
            "R1, R2 and R3 remain frozen and untouched",
            "the three gates are non-negotiable: any R1 safety violation means R4 FAILS",
            "discovery is never reported as recovery",
            "no shadow conclusion enters production derivation, promotion or decision-making",
            "the selected and unselected populations are reported separately and never pooled",
            "the unselected sample's selection rule is outcome-independent and preregistered",
            "production answers and semantic certificate digests are unchanged for every unit",
            "three independent process executions with full semantic-digest agreement",
            "no label is read",
            "a separate explicit owner authorization is required before any execution",
        ],
        "prohibitions": [
            "DIAGNOSTIC ONLY in this proposal: no production reasoning change",
            "no modification of R1, R2 or R3 artefacts, evidence or implementation",
            "no external prover, no LLM, no ALS or Icarus contribution",
            "no hypothetical premises and no cross-unit premises",
            "no post-hoc population or endpoint changes",
            "no architectural change even if R4 succeeds: production changes require an "
            "independent decision",
        ],
        "authority": {
            "this_protocol_authorizes_execution": False,
            "note": ("a frozen proposal package authorizes nothing; a separate owner authorization "
                     "naming every binding would be required, exactly as for R1, R2 and R3"),
        },
    }


def build_provenance(populations: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema": "slic-r4-provenance-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "modules": {
            "protocol": {"path": str(SIR / "prototypes/reasoning/slic_r4_protocol.py"),
                         "sha256": file_sha256(SIR / "prototypes/reasoning/slic_r4_protocol.py")},
            "gate": {"path": str(SIR / "prototypes/reasoning/slic_r4_gate.py"),
                     "sha256": file_sha256(SIR / "prototypes/reasoning/slic_r4_gate.py")},
            "generator": {"path": str(SIR / "scripts/slic_r4_generate_protocol.py"),
                          "sha256": file_sha256(SIR / "scripts/slic_r4_generate_protocol.py")},
        },
        "upstream_frozen_artefacts": {
            "r1_unit_manifest": {"path": str(R1_MANIFEST), "sha256": file_sha256(R1_MANIFEST)},
            "r3_unit_manifest": {"path": str(R3_MANIFEST), "sha256": file_sha256(R3_MANIFEST)},
            "r3_repeat_diagnostics": {
                "path": str(SIR / "results/slic_r3_run_authorized/diagnostics_pass1.json"),
                "sha256": file_sha256(
                    SIR / "results/slic_r3_run_authorized/diagnostics_pass1.json"),
                "note": ("the authorised R3 repeat is the scientific baseline R4 is designed "
                         "against; the original R3 run's authorization remains UNRESOLVED and is "
                         "not relied upon for any R4 selection"),
            },
            "r3_freeze_manifest": {
                "path": str(SIR / "results/slic_r3_freeze/FREEZE_MANIFEST.json"),
                "sha256": file_sha256(SIR / "results/slic_r3_freeze/FREEZE_MANIFEST.json"),
            },
        },
        "population_selection": populations["unselected_selection_rule"],
        "label_use": ("no benchmark label is read by R4 at any point: the proposal package, the "
                      "populations and every endpoint are label-free"),
        "r1_r3_untouched": ("this package is additive: it creates new files under "
                            "prototypes/reasoning/, scripts/, tests/, docs/ and results/slic_r4_*; "
                            "no frozen R1-R3 artefact is read for anything but its manifest and its "
                            "digests, and none is modified"),
    }


def render() -> Dict[str, str]:
    populations = build_populations()
    prereg = build_preregistration(populations)
    provenance = build_provenance(populations)
    return {
        "PREREGISTRATION.json": json.dumps(prereg, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        "POPULATIONS.json": json.dumps(populations, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        "PROVENANCE.json": json.dumps(provenance, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = render()
    if args.check:
        ok = True
        for name, text in rendered.items():
            path = PROTOCOL_DIR / name
            if not path.exists():
                print(f"  FAIL  {name} missing")
                ok = False
                continue
            same = path.read_text(encoding="utf-8") == text
            print(f"  {'OK  ' if same else 'FAIL'}  {name} reproduces byte-for-byte")
            ok = ok and same
        print(f"PROTOCOL_REPRODUCIBLE={ok}")
        return 0 if ok else 1
    PROTOCOL_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in rendered.items():
        (PROTOCOL_DIR / name).write_text(text, encoding="utf-8")
        print(f"{file_sha256(PROTOCOL_DIR / name)}  {name}")
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    print(f"units: {populations['n_units']} | groups: "
          f"{ {k: v['n'] for k, v in populations['groups'].items()} }")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
