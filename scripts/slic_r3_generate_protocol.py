"""Generate the frozen SLIC-R3 protocol package: polarity-aware derivation analysis.

Deterministic, no wall-clock values, byte-reproducible. Re-running the generator
must reproduce identical bytes; `--check` asserts exactly that.

This generator performs NO inference. It selects the diagnostic population from
R2's FROZEN evidence (the INC-4 cases and their contrasts), measures nothing
new, and writes the protocol artefacts.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as R1
import slic_r3_harness as R3
import slic_r3_polarity as P

OUT = SIR / "results/slic_r3_protocol"
PROTOCOL_DATE = "2026-11-25"
PROTOCOL_VERSION = "slic-r3-v1"


def build_package() -> Dict[str, Any]:
    groups = R3.group_units()
    r2_manifest = json.loads((R3.R2_PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    r2_units = {u["id"]: u for u in r2_manifest["units"]}

    units: List[Dict[str, Any]] = []
    for group, members in sorted(groups.items()):
        for unit_id in members:
            unit = r2_units.get(unit_id)
            if unit is None:
                continue
            units.append({
                "id": unit_id, "group": group, "stratum": unit["stratum"],
                "family": unit["family"], "depth": unit["depth"],
                "problem_sha256": unit["problem_sha256"], "n_premises": unit["n_premises"],
            })

    protocol = {
        "schema": R3.SCHEMA_PROTOCOL,
        "protocol_version": PROTOCOL_VERSION,
        "protocol_date": PROTOCOL_DATE,
        "title": "SLIC-R3: polarity-aware derivation analysis",
        "question": ("When SLIC cannot derive a requested literal, does examining the "
                     "COMPLEMENTARY polarity reveal additional derivation opportunities, or "
                     "explain the failure more accurately?"),
        "rationale": ("R2 decomposed the 72 failures with a frozen analyser that reasoned only "
                      "about rules matching the QUERY literal's polarity. For the 35 negated-query "
                      "failures that produced NO_CANDIDATE_RULE without examining the complement's "
                      "rule set, so 79.2% describes the analyser's observable classification, NOT "
                      "the underlying distribution of logical obstacles. R3 investigates that "
                      "instrument limitation directly."),
        "population": {
            "rule": ("Three preregistered groups, selected from R2's frozen evidence and its "
                     "archived certificates. Group A is the INC-4 population (negated-query "
                     "failures whose complement HAS candidate rules); Group B is the contrast "
                     "(negated-query failures whose complement has NO candidate rules); Group C is "
                     "the positive control (R2's negated-query controls, whose complement WAS "
                     "derivable). No unit is added, dropped or re-selected."),
            "groups": {name: {"n": len(members), "unit_ids": members}
                       for name, members in sorted(groups.items())},
            "n_units": len(units),
            "source_r2_manifest_sha256": R1.file_sha256(R3.R2_PROTOCOL_DIR / "UNIT_MANIFEST.json"),
            "source_r2_diagnostics_sha256": R1.file_sha256(R3.R2_RUN_DIR / "diagnostics_pass1.json"),
            "source_r2_certificate_archive_sha256": R1.file_sha256(R3.R2_RUN_DIR /
                                                                   "certificate_archive.json"),
            "group_id_set_sha256": R1.digest({k: sorted(v) for k, v in sorted(groups.items())}),
        },
        "mechanisms": {
            "vocabulary": list(P.MECHANISMS),
            "defect_mechanisms": list(P.DEFECT_CAUSES),
            "naming_note": ("The vocabulary was revised during preparation, before any R3 result "
                            "existed, at the reviewer's request. `RULE_SATISFIED` was renamed "
                            "`RULE_BODIES_UNSATISFIED` because it describes UNSATISFIED bodies and "
                            "read as a successful inference; and `CANDIDATE_DISCOVERY` and "
                            "`NO_CANDIDATE_EITHER` were merged into `NO_INFERENCE_ROUTE` because "
                            "they named ONE situation. Each remaining name corresponds to exactly "
                            "one situation, and no name reads as a success."),
            "situations": {
                "A": {"name": P.NO_INFERENCE_ROUTE,
                      "definition": ("no available inference route: neither polarity has candidate "
                                     "rules"),
                      "predicate": "query_has_candidates = False AND complement_has_candidates = False"},
                "B": {"name": P.RULE_BODIES_UNSATISFIED,
                      "definition": ("an inference route exists, but its conditions are not "
                                     "satisfied: candidate rules exist for the requested polarity "
                                     "(or for both), and their bodies are not derivable"),
                      "predicate": ("query_has_candidates = True AND complement_has_candidates = "
                                    "False, OR both True")},
                "C": {"name": P.POLARITY_ASYMMETRY,
                      "definition": ("polarity asymmetry: the requested polarity has no candidates, "
                                     "but its complement does"),
                      "predicate": "query_has_candidates = False AND complement_has_candidates = True"},
            },
            "situation_table": {f"{key[0]}_{key[1]}": value
                                for key, value in P.SITUATION_TABLE.items()},
            "definitions": {
                P.NO_INFERENCE_ROUTE: ("no rule of either polarity could produce the requested "
                                       "literal: no available inference route"),
                P.RULE_BODIES_UNSATISFIED: ("candidate rules exist for the requested polarity (or for "
                                            "both), but their bodies are NOT derivable: the "
                                            "obstacle is rule satisfaction"),
                P.CHAIN_CONSTRUCTION: ("a candidate's body literals ARE derivable, yet the head is "
                                       "absent from the closure: a consistency defect, which must "
                                       "occur ZERO times"),
                P.POLARITY_ASYMMETRY: ("only the OPPOSITE polarity has candidate rules: the "
                                       "failure is explained by the opposite polarity's rule set, "
                                       "which R2's analyser did not examine"),
                P.DERIVED_SIDE: "one of the two polarities is already in the closure",
            },
            "rule": ("Every unit receives exactly one mechanism. CHAIN_CONSTRUCTION is a DEFECT "
                     "class and must occur zero times."),
        },
        "counterfactual": {
            "definition": ("For a unit whose opposite polarity has candidate rules with "
                           "underivable bodies, the judgment that WOULD follow if those blocking "
                           "premises were available. It is computed by the analyser alone."),
            "status": ("DIAGNOSTIC UPPER BOUND ONLY. The production kernel is not modified, not "
                       "re-run with different inputs, and no answer is changed. The counterfactual "
                       "does not enter trusted state and is not a claim that the blocking premises "
                       "can be derived."),
        },
        "non_interference": {
            "definition": ("the semantic certificate digests obtained by R3's re-execution must be "
                           "IDENTICAL to R2's frozen digests for the same units"),
            "success_rule": "agreement rate == 1.0 over the R3 population",
            "why": ("R3 is a DIAGNOSTIC investigation. It must not modify the production reasoning "
                    "mechanism, and this check proves it did not."),
        },
        "arms": {
            "polarity": {"role": "system under test, unchanged production path",
                         "path": "SLIC kernel -> independent checker -> TrustGate -> certificate -> "
                                 "polarity-aware analysis"},
            "null_uncertain": {"role": "uninformed null control",
                               "path": "same freeze path, constant Uncertain answer"},
        },
        "repeatability": {
            "n_independent_executions": 3,
            "criterion": ("100% of diagnostic units must have identical SEMANTIC certificate "
                          "digests across all three independent process executions"),
            "inc5_discharge": ("EACH repeat-pass WORKER verifies the authorization independently. "
                               "A worker invoked without a valid authorization refuses and writes "
                               "nothing. This discharges INC-5 for R3."),
        },
        "endpoints": {
            "Q1_POLARITY_CHARACTERISATION": {
                "definition": "both polarities analysed for every unit, one mechanism each",
                "success_rule": ("every unit carries exactly one mechanism; no unit is "
                                 "unclassified; CHAIN_CONSTRUCTION occurs zero times"),
            },
            "Q2_MECHANISM_MIX": {
                "definition": ("the mechanism distribution per group, with Wilson intervals, and "
                               "the Group A versus Group B contrast"),
                "success_rule": ("Group A's dominant mechanism is identified and is NOT a defect "
                                 "mechanism; the contrast against Group B is reported with "
                                 "intervals"),
            },
            "Q3_COUNTERFACTUAL_GAIN": {
                "definition": ("the number of units whose judgment would change under the stated "
                               "hypothetical"),
                "success_rule": ("the count is reported with its interval and explicitly labelled a "
                                 "diagnostic upper bound; no mechanism is changed"),
            },
            "Q4_NON_INTERFERENCE": {
                "definition": "semantic certificate digests identical to R2's frozen digests",
                "success_rule": "agreement rate == 1.0",
            },
            "Q5_SOUNDNESS_PRESERVATION": {
                "definition": "R1's and R2's soundness properties re-verified on the R3 population",
                "criteria": ["every answer is a derived conclusion",
                             "zero spurious Conflict judgments",
                             "every certificate independently verified",
                             "every refusal carries judgment=None with no trusted state",
                             "zero CHAIN_CONSTRUCTION certificates"],
            },
            "Q7_GROUP_C_EXACT_AGREEMENT": {
                "definition": ("Group C (the 36 negated-query controls whose complement WAS "
                               "derivable) must be classified DERIVED by the polarity analysis, and "
                               "their retained R2 cause must be DERIVED or COMPLEMENT_DERIVED"),
                "success_rule": ("EXACT agreement: 36 of 36 units, with no unit falling back to a "
                                 "non-derived mechanism. A percentage threshold is NOT acceptable "
                                 "here: the requirement is exact agreement"),
            },
            "Q6_REPEATABILITY": {
                "definition": "identical semantic certificate digests across 3 independent processes",
                "success_rule": "agreement rate == 1.0",
            },
            "verdicts": {
                "COMPLETENESS_OBSTACLES_CHARACTERIZED": "Q1-Q7 all hold",
                "PARTIAL": "the analysis succeeded but one of Q2-Q7 failed",
                "NOT_DEMONSTRATED": ("the analysis could not be produced, or a defect mechanism "
                                     "occurred"),
                "NOT_EVALUATED": "the instrument faulted; the criterion is not evaluated, never FAIL",
                "INCONCLUSIVE": "fewer than 90% of the diagnostic units were evaluated",
            },
            "minimum_evaluated_fraction": 0.90,
        },
        "prohibitions": [
            "DIAGNOSTIC ONLY: no modification of the kernel, the trust gate or the refusal conditions",
            "no change to the production reasoning mechanism and no re-run with altered inputs",
            "no retroactive repair of R2 and no rewrite of R2's taxonomy or results",
            "the counterfactual is an analysis artefact and never enters trusted state",
            "no ALS or Icarus reasoning contribution",
            "no external prover and no LLM in the inference path",
            "no modification of any R1 or R2 artefact, frozen package or preregistration",
            "no tuning against the failure set before the analysis is frozen",
            "three repeat executions are part of the protocol, not additional experiments",
        ],
        "binding_requirements": [
            "R1 integrity unchanged",
            "R2 integrity unchanged",
            "population exactly 71 units",
            "label isolation preserved",
            "the R2 production runner is imported unchanged",
            "the counterfactual is an analysis only",
            "certificate digests agree exactly with R2 (Q4)",
            "Group C agrees exactly with R2: 36 of 36 (Q7)",
            "chain-construction defects: zero",
            "every repeat-pass worker verifies the authorization independently",
            "the production mechanism is untouched",
            "the corrected R2 interpretation (20 of 35 negated-query failures) remains visible in "
            "the scientific record",
        ],
        "authority": {
            "this_protocol_authorizes_execution": False,
            "execution_requires": ("a separate authorization record naming the preregistration, "
                                   "manifest, executor, harness, polarity and diagnostics digests, "
                                   "the authorized unit-set digest and the population counts"),
        },
        "carry_forward": {
            "INC-3": ("the fail-closed reader correction is PRESERVED: R3's reader accepts the "
                      "digest from the sidecar OR the executor's authoritative record, and R3's "
                      "validation exercises a sidecar-less pass file so the gap cannot recur"),
            "INC-4": ("PRESERVED as a permanent record. R2's taxonomy and results are untouched; "
                      "R3 investigates the limitation with a NEW, separately frozen mechanism "
                      "vocabulary"),
            "INC-5": ("DISCHARGED for R3: every repeat-pass worker verifies the authorization "
                      "independently, and a worker invoked without one refuses and writes nothing"),
            "inc2_metric_capture": "preserved: the certificate's actual metric names are recorded",
            "recursion_coverage": ("still unresolved; no consulted ProofWriter source contains a "
                                   "recursion family"),
        },
    }

    manifest = {
        "schema": R3.SCHEMA_MANIFEST,
        "protocol_version": PROTOCOL_VERSION,
        "note": ("Diagnostic units only: the INC-4 core group, its contrast group and the "
                 "negated-query controls."),
        "n_units": len(units),
        "unit_ids": sorted(u["id"] for u in units),
        "unit_id_set_sha256": R1.digest(sorted(u["id"] for u in units)),
        "group_id_set_sha256": R1.digest({k: sorted(v) for k, v in sorted(groups.items())}),
        "units": sorted(units, key=lambda u: u["id"]),
    }
    provenance = {
        "schema": "slic-r3-provenance-v1",
        "protocol_version": PROTOCOL_VERSION,
        "upstream": {
            "r2_preregistration": {"path": str(R3.R2_PROTOCOL_DIR / "PREREGISTRATION.json"),
                                    "sha256": R1.file_sha256(R3.R2_PROTOCOL_DIR /
                                                             "PREREGISTRATION.json")},
            "r2_manifest": {"path": str(R3.R2_PROTOCOL_DIR / "UNIT_MANIFEST.json"),
                            "sha256": R1.file_sha256(R3.R2_PROTOCOL_DIR / "UNIT_MANIFEST.json")},
            "r2_diagnostics": {"path": str(R3.R2_RUN_DIR / "diagnostics_pass1.json"),
                               "sha256": R1.file_sha256(R3.R2_RUN_DIR / "diagnostics_pass1.json")},
            "r2_certificate_archive": {"path": str(R3.R2_RUN_DIR / "certificate_archive.json"),
                                       "sha256": R1.file_sha256(R3.R2_RUN_DIR /
                                                                "certificate_archive.json")},
            "r2_incidents": {"path": str(R3.R2_RUN_DIR / "INCIDENTS_and_DEVIATIONS.md"),
                             "sha256": R1.file_sha256(R3.R2_RUN_DIR / "INCIDENTS_and_DEVIATIONS.md")},
        },
        "modules": {
            "polarity": {"path": str(SIR / "prototypes/reasoning/slic_r3_polarity.py"),
                         "sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r3_polarity.py")},
            "harness": {"path": str(SIR / "prototypes/reasoning/slic_r3_harness.py"),
                        "sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r3_harness.py")},
            "reused_production_runner": {
                "path": str(SIR / "prototypes/reasoning/slic_r2_harness.py"),
                "sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r2_harness.py"),
                "note": ("R3 IMPORTS R2's runner unchanged, so the production path is identical; "
                         "the non-interference endpoint proves the resulting certificates match "
                         "R2's frozen digests")},
        },
        "rebuild_source": {
            "manifest": str(SIR / "results/slic_r1_protocol/UNIT_MANIFEST.json"),
            "sha256": R1.file_sha256(SIR / "results/slic_r1_protocol/UNIT_MANIFEST.json"),
            "note": ("the diagnostic units are rebuilt from R1's canonical manifest, which carries "
                     "the unit metadata, and checked against R3's manifest problem digests"),
        },
        "population_selection": ("the INC-4 core group is the set of R2 failures whose archived "
                                 "certificate carries a NEGATED query literal and whose complement "
                                 "has candidate rules; the contrast group is the remaining negated-"
                                 "query failures; the control group is R2's negated-query controls"),
        "label_use": ("no benchmark label is read by R3 at all: the population is selected from R2's "
                      "frozen records and archived certificates, which carry no label"),
    }
    return {"protocol": protocol, "manifest": manifest, "provenance": provenance}


def write_package(target: Path, package: Dict[str, Any]) -> Dict[str, str]:
    target.mkdir(parents=True, exist_ok=True)
    files = {"PREREGISTRATION.json": package["protocol"], "UNIT_MANIFEST.json": package["manifest"],
             "PROVENANCE.json": package["provenance"]}
    digests = {}
    for name, payload in files.items():
        path = target / name
        path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        digests[name] = R1.file_sha256(path)
    return digests


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    package = build_package()
    if args.check:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            digests = write_package(Path(tmp), package)
            for name, digest_value in digests.items():
                live = OUT / name
                if not live.exists() or R1.file_sha256(live) != digest_value:
                    print(f"DRIFT {name}")
                    return 1
            print("PROTOCOL_REPRODUCIBLE=True")
            return 0
    digests = write_package(OUT, package)
    for name, digest_value in sorted(digests.items()):
        print(f"{digest_value}  {name}")
    groups = package["protocol"]["population"]["groups"]
    print("groups:", {name: entry["n"] for name, entry in groups.items()},
          "| diagnostic_units:", package["protocol"]["population"]["n_units"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
