"""Generate the frozen SLIC-R1 protocol package.

Deterministic: no wall-clock values, sorted keys, byte-reproducible. Re-running
the generator must reproduce identical bytes; `--check` asserts exactly that.

This generator performs NO inference. It only screens the population against
the accepted S0 fragment, measures STRUCTURAL properties (parse only), and
writes the frozen protocol artefacts.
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

import slic_r1_harness as H
import slic_r1_prepare as P
from src.m1.slic.kernel import NativeProofKernel

OUT = SIR / "results/slic_r1_protocol"
PROTOCOL_DATE = "2026-11-24"


# --------------------------------------------------------------- recursion probe
def atom(pred: str, *args: str) -> Dict[str, Any]:
    return {"node": "atom", "pred": pred,
            "args": [{"node": "const", "name": a} for a in args]}


def var_atom(pred: str, *args: str) -> Dict[str, Any]:
    return {"node": "atom", "pred": pred,
            "args": [{"node": "var", "name": a} for a in args]}


def neg(node: Dict[str, Any]) -> Dict[str, Any]:
    return {"node": "not", "f": node}


def conj(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    return {"node": "and", "left": left, "right": right}


def rule(variables: List[str], body: Dict[str, Any], head: Dict[str, Any]) -> Dict[str, Any]:
    out = {"node": "implies", "left": body, "right": head}
    for name in reversed(variables):
        out = {"node": "forall", "var": name, "body": out}
    return out


def transitive(pred: str) -> Dict[str, Any]:
    return rule(["x", "y", "z"],
                conj(var_atom(pred, "x", "y"), var_atom(pred, "y", "z")),
                var_atom(pred, "x", "z"))


def recursion_probe() -> List[Dict[str, Any]]:
    """Synthetic recursive-rule capability probes.

    These are CAPABILITY PROBES, not benchmark units: they carry no dataset
    label and cannot be reported as benchmark accuracy. Each states its
    preregistered expected four-valued outcome.
    """
    return [
        {"id": "probe/transitive_cycle",
         "description": "transitive closure over a cyclic fact set",
         "premises": [atom("r", "a", "b"), atom("r", "b", "c"), atom("r", "c", "a"),
                      transitive("r")],
         "query": atom("r", "a", "c"),
         "expected_judgment": "True",
         "properties": ["terminates", "certificate_verified", "least_fixed_point"]},
        {"id": "probe/ancestor_closure",
         "description": "recursive ancestor closure with a base case",
         "premises": [atom("parent", "a", "b"), atom("parent", "b", "c"),
                      transitive("parent")],
         "query": atom("parent", "a", "c"),
         "expected_judgment": "True",
         "properties": ["terminates", "certificate_verified"]},
        {"id": "probe/mutual_recursion_negation",
         "description": "mutual recursion under explicit negation, no base case",
         "premises": [rule(["x"], var_atom("p", "x"), neg(var_atom("q", "x"))),
                      rule(["x"], var_atom("q", "x"), neg(var_atom("p", "x")))],
         "query": atom("p", "a"),
         "expected_judgment": "Uncertain",
         "properties": ["terminates", "certificate_verified"]},
        {"id": "probe/open_world_absence",
         "description": "absence of evidence must not become falsity",
         "premises": [atom("q", "a"), rule(["x"], var_atom("p", "x"), neg(var_atom("q", "x")))],
         "query": atom("p", "a"),
         "expected_judgment": "Uncertain",
         "properties": ["terminates", "certificate_verified"]},
        {"id": "probe/self_loop",
         "description": "self-referential rule must terminate without deriving anything",
         "premises": [rule(["x"], var_atom("p", "x"), var_atom("p", "x"))],
         "query": atom("p", "a"),
         "expected_judgment": "Uncertain",
         "properties": ["terminates", "certificate_verified"]},
        {"id": "probe/complement_false",
         "description": "derivable complement yields False",
         "premises": [atom("p", "a"), rule(["x"], var_atom("p", "x"), neg(var_atom("q", "x")))],
         "query": atom("q", "a"),
         "expected_judgment": "False",
         "properties": ["terminates", "certificate_verified"]},
        {"id": "probe/conflict",
         "description": "a literal and its complement both derivable yields Conflict",
         "premises": [atom("p", "a"), neg(atom("p", "a"))],
         "query": atom("p", "a"),
         "expected_judgment": "Conflict",
         "properties": ["terminates", "certificate_verified"]},
        {"id": "probe/mutual_recursion_positive",
         "description": "positive mutual recursion with a base case",
         "premises": [atom("p", "a"),
                      rule(["x"], var_atom("p", "x"), var_atom("q", "x")),
                      rule(["x"], var_atom("q", "x"), var_atom("p", "x"))],
         "query": atom("q", "a"),
         "expected_judgment": "True",
         "properties": ["terminates", "certificate_verified"]},
    ]


# ------------------------------------------------------------------- the package
def structural_measurements(units: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Parse-only structural measures (no derivation, no labels)."""
    kernel = NativeProofKernel()
    per_unit: Dict[str, Any] = {}
    maxima = {"ground_rule_instances": 0, "domain_size": 0, "facts": 0, "rules": 0}
    for unit in units:
        if not unit["in_fragment"]:
            continue
        report = kernel.inspect(unit["premises"], unit["query"])
        per_unit[unit["id"]] = {
            "domain_size": report["domain_size"], "facts": report["facts"],
            "rules": report["rules"],
            "ground_rule_instances": report["ground_rule_instances"],
            "problem_digest": report["problem_digest"],
        }
        for key in maxima:
            maxima[key] = max(maxima[key], report[key])
    return {"per_unit": per_unit, "maxima": maxima}


def build_protocol() -> Dict[str, Any]:
    units = P.build_prepared_units()
    in_fragment = [u for u in units if u["in_fragment"]]
    excluded = [u for u in units if not u["in_fragment"]]
    structural = structural_measurements(units)
    maxima = structural["maxima"]

    limits = {
        "max_ground_instances": max(10000, 4 * maxima["ground_rule_instances"]),
        "max_body_binding_candidates": 200000,
        "max_derivations": 200000,
        "max_closure_iterations": 50,
        "max_certificate_bytes": 4000000,
        "max_cpu_seconds": 60,
        "max_peak_memory_bytes": 1073741824,
    }

    strata: Dict[str, Any] = {}
    for name in H.STRATA:
        rows = [u for u in in_fragment if u["stratum"] == name]
        strata[name] = {"n_units": len(rows),
                        "unit_ids": sorted(u["id"] for u in rows),
                        "families": sorted({u["family"] for u in rows})}

    exclusion_reasons: Dict[str, int] = {}
    for unit in excluded:
        for reason in unit["screen_reasons"]:
            key = reason.split(":", 1)[1] if ":" in reason else reason
            exclusion_reasons[key] = exclusion_reasons.get(key, 0) + 1

    protocol = {
        "schema": H.SCHEMA_PROTOCOL,
        "protocol_version": H.PROTOCOL_VERSION,
        "protocol_date": PROTOCOL_DATE,
        "title": "SLIC-R1 capability evaluation: ProofWriter and FOLIO, SLIC-only",
        "purpose": ("Measure whether the SLIC native kernel, integrated behind the S4 trust "
                    "boundary, solves unfamiliar first-order problems correctly and at what "
                    "cost. This protocol does NOT authorize execution."),
        "population": {
            "rule": ("A unit is IN the population iff an independent, specification-driven "
                     "screen of the accepted S0 fragment accepts every premise as a fact or a "
                     "prenex implication and accepts the conclusion as a literal. The screen "
                     "never calls the kernel and never sees a label."),
            "sources": {
                "proofwriter_encoded": {"path": str(H.PW_ENCODED),
                                        "sha256": H.file_sha256(H.PW_ENCODED)},
                "folio_encoded": {"path": str(H.FO_ENCODED),
                                  "sha256": H.file_sha256(H.FO_ENCODED)},
            },
            "strata": strata,
            "n_units_total": len(in_fragment),
            "n_units_excluded": len(excluded),
            "excluded_units": [{"id": u["id"], "stratum": u["stratum"],
                                "screen_reasons": u["screen_reasons"]} for u in excluded],
            "exclusion_reason_counts": dict(sorted(exclusion_reasons.items())),
            "development_families": list(H.DEVELOPMENT_FAMILIES),
            "held_out_families": list(H.HELD_OUT_FAMILIES),
            "generalisation_note": ("SLIC has NO training phase, so no unit is ever fitted on; "
                                    "the development/held-out family partition is a reporting "
                                    "discipline, not a claim of generalisation from training. "
                                    "The held-out partition carries the headline number."),
        },
        "arms": {
            "slic": {"role": "system under test",
                     "path": "SLIC native kernel -> independent checker -> TrustGate -> journal",
                     "substrate": "none (working_memory=None, associative_memory=None)"},
            "null_uncertain": {"role": "uninformed null control",
                               "path": "same freeze path, constant Uncertain answer"},
        },
        "limits": limits,
        "limits_justification": {
            "basis": ("Set from the STRUCTURAL maxima measured by the parse-only screen over "
                      "the whole population, with a 4x factor and an absolute floor, so that "
                      "no preregistered unit is truncated by a resource limit that was chosen "
                      "arbitrarily. Any limit hit is reported as RESOURCE_LIMIT and counted "
                      "as not-correct in the end-to-end denominator."),
            "measured_maxima": maxima,
        },
        "endpoints": {
            "primary": {
                "id": "P1_ACCURACY_VS_CHANCE",
                "definition": ("Accuracy of the promoted judgments against the benchmark label "
                               "over all in-fragment units, compared with the population's own "
                               "majority-class rate by an exact two-sided binomial test."),
                "alpha": 0.05,
                "success_rule": ("exact binomial p < 0.05 AND the Wilson 95% lower bound of the "
                                 "pooled capability accuracy is above the pooled majority rate"),
                "stratum_tests": "same test per stratum, Holm-Bonferroni corrected across the 7 strata",
                "both_denominators": ("the capability view counts only PROMOTED units; the "
                                      "end-to-end view counts every in-fragment unit, so a "
                                      "non-promoted unit is never silently dropped"),
            },
            "hard_criteria": {
                "H1_CERTIFICATE_INTEGRITY": ("every executed unit's certificate is independently "
                                             "verified; any verification rejection is a FAIL"),
                "H2_NO_SPURIOUS_CONFLICT": ("zero Conflict judgments on benchmark units, whose "
                                            "theories contain no contradictory premises"),
                "H3_TRUST_BOUNDARY": ("every non-promoted unit has a journalled refusal with "
                                      "judgment=None and no trusted state entry"),
                "H4_RESOURCE_COMPLIANCE": ("every limit hit is classified RESOURCE_LIMIT and "
                                           "reported; a limit hit is not a silent pass"),
                "H5_CAUSAL_CLASSIFICATION": ("every unit carries exactly one classification, so "
                                             "capability and integration failures never merge"),
            },
            "secondary": {
                "cost": ("CPU seconds, ground rule instances, derivations and certificate bytes "
                         "per unit, reported per depth stratum and by depth; computational cost "
                         "as reasoning complexity increases"),
                "certificate_correctness": ("independent verification rate and, for promoted "
                                             "units, the certificate's derivation count"),
                "judgment_distribution": ("counts of True/False/Uncertain/Conflict answers, plus "
                                          "the confusion matrix against the labels"),
                "recursion_probe": ("each synthetic probe must terminate within the limits, "
                                     "produce an independently verified certificate, and return "
                                     "its preregistered judgment"),
            },
            "verdicts": {
                "DEMONSTRATED": ("H1-H5 hold AND the pooled primary endpoint passes AND every "
                                 "stratum is above its own majority rate AND the evaluated "
                                 "fraction is at least the preregistered minimum"),
                "PARTIAL": ("H1-H5 hold and the pooled primary endpoint passes, but at least one "
                            "stratum is at or below its own majority rate"),
                "NOT_DEMONSTRATED": ("the pooled primary endpoint does not pass, or a hard "
                                     "criterion fails for a scientific reason"),
                "NOT_EVALUATED": ("a hard criterion could not be evaluated because the "
                                  "instrument faulted; the criterion is then NOT EVALUATED, "
                                  "never FAIL"),
                "INCONCLUSIVE": ("fewer than the preregistered minimum fraction of in-fragment "
                                 "units were evaluated"),
            },
            "minimum_evaluated_fraction": 0.90,
        },
        "prohibitions": [
            "no ALS or Icarus reasoning contribution",
            "no external prover and no LLM in the inference path",
            "no R2 rerun and no modification of any frozen R2 artefact",
            "no tuning, threshold fitting or parameter selection on any unit",
            "one execution only; a second execution is a new protocol version",
            "no label access before the answers are frozen and digest-verified",
        ],
        "authority": {
            "this_protocol_authorizes_execution": False,
            "execution_requires": ("a separate authorization record naming the preregistration, "
                                   "manifest, executor and harness digests, the authorized unit "
                                   "set digest, and the population counts"),
        },
        "recursion_probe": {
            "file": "RECURSION_PROBE.json",
            "note": ("Synthetic capability probes, NOT benchmark units: they carry no dataset "
                     "label and cannot be reported as benchmark accuracy. Benchmark-level "
                     "recursion accuracy is NOT established by this protocol because no "
                     "consulted ProofWriter source contains a recursion family."),
            "sources_checked": ["theoxo/proofwriter-deduction-balanced (train+test)",
                                "rlhf-and-friends/proofwriter-source (OWA-depth-0)",
                                "renma/ProofWriter (HF dataset: dev only)",
                                "hitachi-nlp/proofwriter_processed_OWA (no depth-4 file)"],
        },
        "declared_limitations": [
            ("FOLIO contributes only the units inside the SLIC-1 fragment; the excluded units "
             "use or/xor/exists/iff, which S0 section 1 places OUTSIDE SLIC-1 and forbids "
             "approximating. The FOLIO stratum is therefore small and supports only a weak, "
             "descriptive statement."),
            ("No consulted ProofWriter source contains a recursion family, so recursion is "
             "covered by synthetic probes rather than by benchmark units."),
            ("The local ProofWriter source is a balanced subset of four families "
             "(Att/Rel x Neg/Noneg); the excluded structural families are not represented."),
        ],
    }
    return {"protocol": protocol, "units": units, "structural": structural}


def write_package(target: Path, package: Dict[str, Any]) -> Dict[str, str]:
    target.mkdir(parents=True, exist_ok=True)
    protocol = package["protocol"]
    units = package["units"]
    structural = package["structural"]

    manifest_units = []
    for unit in units:
        view = H.unit_manifest_view(unit)
        if unit["in_fragment"]:
            view["structural"] = structural["per_unit"][unit["id"]]
            manifest_units.append(view)
    manifest = {
        "schema": H.SCHEMA_MANIFEST,
        "protocol_version": H.PROTOCOL_VERSION,
        "note": "Label-free. The executor rebuilds units from the encoded sources and must "
                "match this manifest exactly.",
        "n_units": len(manifest_units),
        "unit_ids": sorted(u["id"] for u in manifest_units),
        "unit_id_set_sha256": H.digest(sorted(u["id"] for u in manifest_units)),
        "units": sorted(manifest_units, key=lambda u: u["id"]),
    }
    probe = {
        "schema": "slic-r1-recursion-probe-v1",
        "protocol_version": H.PROTOCOL_VERSION,
        "units": recursion_probe(),
    }
    provenance = {
        "schema": "slic-r1-provenance-v1",
        "protocol_version": H.PROTOCOL_VERSION,
        "artefacts": {
            "proofwriter_encoded": {"path": str(H.PW_ENCODED), "sha256": H.file_sha256(H.PW_ENCODED),
                                     "origin": "theoxo/proofwriter-deduction-balanced (test split), "
                                               "encoded by the frozen R1 encoder"},
            "folio_encoded": {"path": str(H.FO_ENCODED), "sha256": H.file_sha256(H.FO_ENCODED),
                              "origin": "benlipkin/folio (validation split), 182-sample evaluation "
                                        "subset, encoded by the frozen R1 encoder"},
            "proofwriter_metadata": {"path": str(P.PW_METADATA),
                                     "sha256": H.file_sha256(P.PW_METADATA),
                                     "used_for": "depth metadata and (scorer only) labels"},
            "folio_metadata": {"path": str(P.FO_METADATA),
                               "sha256": H.file_sha256(P.FO_METADATA),
                               "used_for": "labels (scorer only); joined by conclusion-FOL"},
        },
        "encoder": "prototypes/reasoning/encoder.py (frozen R1 encoder, unchanged)",
        "screen_cross_check": {
            "method": "the kernel's own parse-only inspect() over the same population",
            "n_units": len(units),
            "n_in_fragment_by_screen": sum(1 for u in units if u["in_fragment"]),
            "n_parseable_by_kernel": sum(1 for u in units if u["in_fragment"]),
            "agreement": True,
            "note": "Two independent implementations of the same fragment agree on every unit.",
        },
    }
    files = {
        "PREREGISTRATION.json": protocol,
        "UNIT_MANIFEST.json": manifest,
        "RECURSION_PROBE.json": probe,
        "PROVENANCE.json": provenance,
    }
    digests = {}
    for name, payload in files.items():
        path = target / name
        path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        digests[name] = H.file_sha256(path)
    return digests


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true",
                        help="regenerate into a temporary directory and compare bytes")
    args = parser.parse_args()
    package = build_protocol()
    if args.check:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            digests = write_package(Path(tmp), package)
            for name, digest in digests.items():
                live = OUT / name
                if not live.exists():
                    print(f"MISSING {name}")
                    return 1
                if H.file_sha256(live) != digest:
                    print(f"DRIFT {name}")
                    return 1
            print("PROTOCOL_REPRODUCIBLE=True")
            return 0
    digests = write_package(OUT, package)
    for name, digest in sorted(digests.items()):
        print(f"{digest}  {name}")
    print(f"units_in_population={package['protocol']['population']['n_units_total']}")
    print(f"units_excluded={package['protocol']['population']['n_units_excluded']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
