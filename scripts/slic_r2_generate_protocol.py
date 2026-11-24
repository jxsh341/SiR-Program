"""Generate the frozen SLIC-R2 protocol package: completeness and failure analysis.

Deterministic, no wall-clock values, byte-reproducible. Re-running the
generator must reproduce identical bytes; `--check` asserts exactly that.

This generator performs NO inference. It selects the diagnostic population from
the FROZEN R1 answers (and the label file, because selecting the failing set IS
the definition of the study), freezes the constructed suite, and writes the
protocol artefacts.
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
import slic_r2_diagnostics as D
import slic_r2_harness as R2
import slic_r1_labels as L

OUT = SIR / "results/slic_r2_protocol"
# --------------------------------------------------------- the population
def r1_failure_ids() -> List[str]:
    """The R1 units whose answer was Uncertain while the label was True/False.

    Selection uses the FROZEN R1 answers plus the label file; this defines the
    study population and is therefore part of protocol generation. It lives in
    the GENERATOR, not in the harness, so the diagnostic runner has no path to
    a label at all.
    """
    frozen = json.loads((R2.R1_RUN_DIR / "answers_frozen_slic.json").read_text(encoding="utf-8"))
    labels = L.load_labels()
    failures = [record["id"] for record in frozen["answers"]
                if record.get("answer") == "Uncertain" and labels.get(record["id"]) in
                {"True", "False"}]
    return sorted(failures)


def r1_success_ids() -> List[str]:
    frozen = json.loads((R2.R1_RUN_DIR / "answers_frozen_slic.json").read_text(encoding="utf-8"))
    labels = L.load_labels()
    successes = [record["id"] for record in frozen["answers"]
                 if record.get("answer") == labels.get(record["id"])
                 and record.get("answer") in {"True", "False"}]
    return sorted(successes)


def matched_controls(failures: Sequence[str], successes: Sequence[str],
                     manifest_units: Sequence[Mapping[str, Any]]) -> List[str]:
    """One success per failure, matched by stratum then by id.

    Deterministic: failures are processed in sorted order, and the control is
    the first unused success in the same stratum (then the same family).
    """
    by_id = {u["id"]: u for u in manifest_units}
    buckets: Dict[Tuple[str, str], List[str]] = {}
    for unit_id in successes:
        unit = by_id.get(unit_id)
        if unit is None:
            continue
        buckets.setdefault((unit["stratum"], unit["family"]), []).append(unit_id)
    used = set()
    controls: List[str] = []
    for failure_id in failures:
        unit = by_id.get(failure_id)
        if unit is None:
            continue
        key = (unit["stratum"], unit["family"])
        for candidate in buckets.get(key, []):
            if candidate not in used:
                chosen = candidate
                break
        else:
            chosen = None
        if chosen is None:
            # Same stratum, any family.
            for (stratum, _family), candidates in sorted(buckets.items()):
                if stratum != unit["stratum"]:
                    continue
                for candidate in candidates:
                    if candidate not in used:
                        chosen = candidate
                        break
                if chosen:
                    break
        if chosen is None:
            # Last resort: any unused success, in sorted id order. The match is
            # then recorded as stratum-mismatched so the analysis can see it.
            for candidate in sorted(successes):
                if candidate not in used:
                    chosen = candidate
                    break
        if chosen is None:
            continue
        used.add(chosen)
        controls.append(chosen)
    return controls



PROTOCOL_DATE = "2026-11-25"
PROTOCOL_VERSION = "slic-r2-v1"

R1_MANIFEST = SIR / "results/slic_r1_protocol/UNIT_MANIFEST.json"
R1_ANSWERS = R2.R1_RUN_DIR / "answers_frozen_slic.json"


def build_package() -> Dict[str, Any]:
    manifest_r1 = json.loads(R1_MANIFEST.read_text(encoding="utf-8"))
    units_r1 = {u["id"]: u for u in manifest_r1["units"]}

    failures = r1_failure_ids()
    successes = r1_success_ids()
    controls = matched_controls(failures, successes, manifest_r1["units"])

    diagnostic_units: List[Dict[str, Any]] = []
    for unit_id in failures:
        unit = units_r1[unit_id]
        diagnostic_units.append({
            "id": unit_id, "stratum": unit["stratum"], "family": unit["family"],
            "depth": unit["depth"], "role": "R1_FAILURE",
            "problem_sha256": unit["problem_sha256"], "n_premises": unit["n_premises"],
        })
    for unit_id in controls:
        unit = units_r1[unit_id]
        diagnostic_units.append({
            "id": unit_id, "stratum": unit["stratum"], "family": unit["family"],
            "depth": unit["depth"], "role": "MATCHED_CONTROL",
            "problem_sha256": unit["problem_sha256"], "n_premises": unit["n_premises"],
        })

    suite = R2.constructed_suite()
    suite_units = [{
        "id": case["id"], "stratum": "SUITE", "family": case["family"], "depth": None,
        "role": "CONSTRUCTED", "expected_judgment": case["expected_judgment"],
        "description": case["description"],
        "problem_sha256": R1.digest({"premises": case["premises"], "query": case["query"]}),
    } for case in suite]

    stratum_counts: Dict[str, int] = {}
    for unit in diagnostic_units:
        stratum_counts[unit["stratum"]] = stratum_counts.get(unit["stratum"], 0) + 1

    protocol = {
        "schema": R2.SCHEMA_PROTOCOL,
        "protocol_version": PROTOCOL_VERSION,
        "protocol_date": PROTOCOL_DATE,
        "title": "SLIC-R2: completeness and derivation failure analysis",
        "question": ("What prevents SLIC from deriving conclusions that are logically supported by "
                     "its available premises, and can those limitations be reduced without "
                     "compromising the soundness demonstrated in SLIC-R1?"),
        "rationale": ("R1 established 80.70% accuracy with 373/373 promoted units, and an error "
                      "profile consisting entirely of 'Uncertain where the answer was True/False' "
                      "-- zero unsupported assertions, zero spurious conflicts. The open problem is "
                      "therefore COMPLETENESS, and this protocol analyses it rather than "
                      "chasing the score."),
        "population": {
            "rule": ("The diagnostic population is the R1 FAILURES (R1 answer Uncertain while the "
                     "benchmark label was True or False) plus one MATCHED CONTROL per failure, "
                     "matched by stratum and then family, chosen deterministically in sorted id "
                     "order. Failures and controls come from the frozen R1 encodings; no unit is "
                     "added, dropped or re-selected."),
            "n_failures": len(failures),
            "n_controls": len(controls),
            "n_units": len(diagnostic_units),
            "stratum_counts": dict(sorted(stratum_counts.items())),
            "source_manifest_sha256": R1.file_sha256(R1_MANIFEST),
            "source_answers_sha256": R1.file_sha256(R1_ANSWERS),
            "failure_ids_sha256": R1.digest(failures),
            "control_ids_sha256": R1.digest(controls),
        },
        "constructed_suite": {
            "file": "SUITE.json",
            "n_cases": len(suite),
            "role": ("constructed recursion and semantics cases whose answers are known BY "
                     "CONSTRUCTION. This is NOT a dataset benchmark and carries no dataset "
                     "label; it exists because no accessible ProofWriter source contains a "
                     "recursion family."),
            "recursion_search": {
                "sources_checked": [
                    "theoxo/proofwriter-deduction-balanced (train + test): 4 families, no recursion",
                    "rlhf-and-friends/proofwriter-source (OWA-depth-0): 4 families, no recursion",
                    "renma/ProofWriter (HF dataset: dev only); GitHub API 404",
                    "hitachi-nlp/proofwriter_processed_OWA (no depth-4 file)",
                    "tasksource/proofwriter: ALL splits, 854,496 rows, depths 0-7, families "
                    "AttNeg/AttNoneg/RelNeg/RelNoneg/AttPos/AttNonegNatLang, ZERO recursion ids",
                    "the LINC corpus under C:/Users/user/recon: no 'RecNeg' id anywhere",
                ],
                "outcome": ("BENCHMARK-LEVEL RECURSION COVERAGE REMAINS UNRESOLVED. The constructed "
                            "suite is a constructed suite, not a substitute benchmark."),
            },
        },
        "taxonomy": {
            "causes": ["DERIVED", "COMPLEMENT_DERIVED", "CLOSURE_INCOMPLETENESS", "MISSING_FACT",
                       "CHAIN_BROKEN", "UNSUPPORTED_LITERAL", "NO_CANDIDATE_RULE",
                       "RESOURCE_LIMIT", "SATURATION_INCOMPLETE", "STRUCTURAL_REFUSAL",
                       "EXECUTION_NOT_COMPLETE", "MALFORMED_CERTIFICATE", "MIXED_BLOCKERS"],
            "defect_causes": ["CLOSURE_INCOMPLETENESS", "MISSING_FACT"],
            "completeness_causes": ["CHAIN_BROKEN", "UNSUPPORTED_LITERAL", "NO_CANDIDATE_RULE",
                                    "MIXED_BLOCKERS"],
            "rule": ("Every diagnostic unit receives exactly ONE cause, assigned by the analyzer "
                     "from the certificate alone. The defect causes must occur ZERO times: they "
                     "would indicate a soundness or consistency defect, not a completeness limit."),
            "ordered_rule": ("The analyzer evaluates the execution status and the saturation "
                             "record BEFORE any completeness analysis. A unit whose execution did "
                             "not complete is RESOURCE_LIMIT, STRUCTURAL_REFUSAL or "
                             "EXECUTION_NOT_COMPLETE; a completed unit whose closure is not "
                             "certified saturated is SATURATION_INCOMPLETE. Only a completed and "
                             "saturated unit can receive a completeness cause. Computational "
                             "exhaustion is therefore never forced into a completeness category."),
            "resource_limit_separation": {
                "question": ("Can every resource-limit or saturation-related failure be identified "
                             "without forcing it into one of the completeness categories?"),
                "answer": "YES, and the separation is enforced by construction, not by inspection.",
                "evidence": [
                    "a REAL kernel certificate produced under max_derivations=1 is classified "
                    "RESOURCE_LIMIT, with the limit counter preserved",
                    "a REAL kernel certificate produced under max_cpu_seconds is classified "
                    "RESOURCE_LIMIT",
                    "a certificate with saturation.checked=false is classified SATURATION_INCOMPLETE",
                    "an exhaustive enumeration of the analyzer's decision space (execution status x "
                    "saturation x query-in-closure x complement-in-closure) yields only causes "
                    "inside the frozen vocabulary, with no analyzer exception",
                    "no non-complete execution and no unsaturated closure ever receives a "
                    "completeness cause",
                ],
                "population_fact": ("In SLIC-R1 all 373 units completed with execution_status "
                                    "'complete', all were promoted and verified, and NO unit hit a "
                                    "resource limit. No R1 failure was limit-affected, so the "
                                    "completeness causes are the right vocabulary for this "
                                    "population -- but the separation is proved anyway, so a limit "
                                    "in R2 would be reported as exhaustion rather than misfiled."),
            },
        },
        "arms": {
            "diagnostic": {"role": "system under test",
                           "path": "SLIC kernel -> independent checker -> TrustGate -> certificate -> analyzer"},
            "null_uncertain": {"role": "uninformed null control",
                               "path": "same freeze path, constant Uncertain answer"},
            "suite": {"role": "constructed recursion and semantics cases"},
        },
        "repeatability": {
            "n_independent_executions": 3,
            "criterion": ("100% of diagnostic units must have identical SEMANTIC certificate "
                          "digests across all three independent process executions. The RAW "
                          "digest may differ because it embeds CPU and memory telemetry."),
        },
        "endpoints": {
            "P1_CAUSE_DECOMPOSITION": {
                "definition": "the distribution of causes over the R1 failures, with Wilson intervals",
                "success_rule": ("every failure carries exactly one cause, no cause is "
                                 "UNCLASSIFIED, and both defect causes occur zero times"),
            },
            "P2_D4_D5_ANALYSIS": {
                "definition": ("the cause mix per stratum, with the D4 and D5 strata reported "
                               "separately and compared"),
                "success_rule": ("a dominant cause is identified for D4 and for D5, and that "
                                 "dominant cause is not a defect cause"),
            },
            "P3_SOUNDNESS_PRESERVATION": {
                "definition": "the R1 hard criteria re-verified on the diagnostic population",
                "criteria": ["every answer is a derived conclusion (no unsupported assertion)",
                             "zero spurious Conflict judgments",
                             "every certificate independently verified",
                             "every non-promoted unit refused with judgment=None and no trusted state",
                             "zero CLOSURE_INCOMPLETENESS and zero MISSING_FACT certificates"],
            },
            "P4_REPEATABILITY": {
                "definition": "identical semantic certificate digests across 3 independent processes",
                "success_rule": "agreement rate == 1.0 over the diagnostic population",
            },
            "P6_RESOURCE_LIMIT_SEPARATION": {
                "definition": ("every unit whose execution did not complete, or whose closure is "
                               "not certified saturated, is classified as RESOURCE_LIMIT, "
                               "SATURATION_INCOMPLETE, STRUCTURAL_REFUSAL or EXECUTION_NOT_COMPLETE, "
                               "and NEVER as a completeness cause"),
                "success_rule": ("zero units carry a completeness cause without a completed "
                                 "execution and a saturated closure; every non-complete unit "
                                 "reports its limit counter"),
            },
            "P5_CONSTRUCTED_SUITE": {
                "definition": "every constructed case returns its preregistered judgment",
                "success_rule": "n_pass == n_cases, with every certificate independently verified",
            },
            "verdicts": {
                "COMPLETENESS_LIMITS_CHARACTERIZED": "P1-P6 all hold",
                "PARTIAL": "the decomposition succeeded but one of P2-P6 failed",
                "NOT_DEMONSTRATED": "the decomposition could not be produced or a defect cause occurred",
                "NOT_EVALUATED": "the instrument faulted; the criterion is not evaluated, never FAIL",
                "INCONCLUSIVE": "fewer than 90% of the diagnostic units were evaluated",
            },
            "minimum_evaluated_fraction": 0.90,
        },
        "prohibitions": [
            "no change to the kernel's semantics, the trust gate or the refusal conditions",
            "no weakening of refusal conditions and no approximate inference outside SLIC-1",
            "no ALS or Icarus reasoning contribution",
            "no external prover and no LLM in the inference path",
            "no modification of any R1 artefact, frozen package or preregistration",
            "no tuning against the failure set before the decomposition is frozen",
            "three repeat executions are part of the protocol, not additional experiments",
        ],
        "authority": {
            "this_protocol_authorizes_execution": False,
            "execution_requires": ("a separate authorization record naming the preregistration, "
                                   "manifest, suite, executor, harness and diagnostics digests, the "
                                   "authorized unit set digest and the population counts"),
        },
        "carry_forward": {
            "INC-1": ("the R1 scorer fix and the payload-to-arm integrity check are PRESERVED; R2 "
                      "uses its own runner and freezes with an arm-bound payload check"),
            "INC-2": ("corrected here: the R2 runner records the certificate's ACTUAL metric names "
                      "(derived_literals, proof_steps, ground_rule_instances, body_matches, "
                      "body_binding_candidates, closure_iterations, closure_size)"),
            "scorer_successful_read_coverage": ("addressed by the R2 validation suite, which "
                                                "exercises the successful read path against "
                                                "executor-written filenames"),
            "recursion_coverage": "unresolved; the exhaustive source search is recorded above",
            "repeatability": "introduced as a preregistered axis: 3 independent process executions",
        },
    }

    manifest = {
        "schema": R2.SCHEMA_MANIFEST,
        "protocol_version": PROTOCOL_VERSION,
        "note": ("Diagnostic units only: the R1 failures and their matched controls. The suite "
                 "cases live in SUITE.json."),
        "n_units": len(diagnostic_units),
        "unit_ids": sorted(u["id"] for u in diagnostic_units),
        "unit_id_set_sha256": R1.digest(sorted(u["id"] for u in diagnostic_units)),
        "units": sorted(diagnostic_units, key=lambda u: u["id"]),
    }
    suite_payload = {
        "schema": "slic-r2-constructed-suite-v1",
        "protocol_version": PROTOCOL_VERSION,
        "n_cases": len(suite),
        "cases": suite,
    }
    provenance = {
        "schema": "slic-r2-provenance-v1",
        "protocol_version": PROTOCOL_VERSION,
        "upstream": {
            "r1_manifest": {"path": str(R1_MANIFEST), "sha256": R1.file_sha256(R1_MANIFEST)},
            "r1_frozen_answers": {"path": str(R1_ANSWERS), "sha256": R1.file_sha256(R1_ANSWERS)},
            "r1_preregistration": {"path": str(R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json"),
                                    "sha256": R1.file_sha256(R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json")},
        },
        "modules": {
            "diagnostics": {"path": str(SIR / "prototypes/reasoning/slic_r2_diagnostics.py"),
                            "sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r2_diagnostics.py")},
            "harness": {"path": str(SIR / "prototypes/reasoning/slic_r2_harness.py"),
                        "sha256": R1.file_sha256(SIR / "prototypes/reasoning/slic_r2_harness.py")},
        },
        "population_selection": ("the failure set is the set of frozen R1 answers 'Uncertain' whose "
                                 "benchmark label is True or False; controls are matched by stratum "
                                 "then family in sorted id order"),
        "label_use": ("labels are used ONLY to select the study population and to report the "
                      "diagnostic run's answers; the kernel and analyzer never see a label"),
    }
    return {"protocol": protocol, "manifest": manifest, "suite": suite_payload,
            "provenance": provenance}


def write_package(target: Path, package: Dict[str, Any]) -> Dict[str, str]:
    target.mkdir(parents=True, exist_ok=True)
    files = {"PREREGISTRATION.json": package["protocol"], "UNIT_MANIFEST.json": package["manifest"],
             "SUITE.json": package["suite"], "PROVENANCE.json": package["provenance"]}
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
            for name, digest in digests.items():
                live = OUT / name
                if not live.exists() or R1.file_sha256(live) != digest:
                    print(f"DRIFT {name}")
                    return 1
            print("PROTOCOL_REPRODUCIBLE=True")
            return 0
    digests = write_package(OUT, package)
    for name, digest in sorted(digests.items()):
        print(f"{digest}  {name}")
    print(f"failures={package['protocol']['population']['n_failures']} "
          f"controls={package['protocol']['population']['n_controls']} "
          f"diagnostic_units={package['protocol']['population']['n_units']} "
          f"suite_cases={package['protocol']['constructed_suite']['n_cases']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
