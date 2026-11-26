"""Produce the final Stage B2 authorization manifest with LIVE digests.

    python scripts/slic_r5_b2_authorization_manifest.py

It authorizes nothing and executes nothing. It recomputes every digest from the
live files, verifies that all seven superseded freezes are retained and intact,
separates the ORIGINAL EXECUTED instrument from the CORRECTED LIVE instrument,
embeds the exact authorization payload the executor will consume, and REFUSES to
emit the manifest if any execution flag in the live authorization record is true.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
OUT_DIR = SIR / "results/slic_r5_b2_authorization_manifest"
OUT_JSON = OUT_DIR / "B2_AUTHORIZATION_MANIFEST.json"
OUT_MD = SIR / "docs/SLIC_R5_STAGE_B2_AUTHORIZATION_MANIFEST.md"
AUTH = SIR / "authorization/slic_r5_stage_b2_execution_2026-11-25.json"
HISTORIC = SIR / "results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json"

EXECUTION_FLAGS = ("b2_execution_authorized", "execution_authorized",
                   "experiment_execution_authorized", "experimental_execution_authorized")
NEVER_TRUE = ("implementation_authorized", "label_access_authorized",
              "production_change_authorized", "inference_semantics_change_authorized",
              "successor_experiment_authorized", "validation_execution_authorized")

SUPERSEDED_FREEZES = [
    ("stage_a_freeze_1", "results/slic_r5_stage_a_freeze_first_issue/FREEZE_MANIFEST.json"),
    ("stage_a_freeze_2", "results/slic_r5_stage_a_freeze_second_issue/FREEZE_MANIFEST.json"),
    ("stage_a_freeze_3", "results/slic_r5_stage_a_freeze_third_issue/FREEZE_MANIFEST.json"),
    ("stage_a_freeze_4", "results/slic_r5_stage_a_freeze_fourth_issue/FREEZE_MANIFEST.json"),
    ("stage_a_freeze_5", "results/slic_r5_stage_a_freeze_fifth_issue/FREEZE_MANIFEST.json"),
    ("stage_a_freeze_6", "results/slic_r5_stage_a_freeze_sixth_issue/FREEZE_MANIFEST.json"),
    ("stage_a_freeze_7", "results/slic_r5_stage_a_freeze_seventh_issue/FREEZE_MANIFEST.json"),
    ("proposal_protocol_freeze_1", "results/slic_r5_freeze_first_issue/FREEZE_MANIFEST.json"),
    ("b1_freeze_1", "results/slic_r5_stage_b1_freeze_first_issue/FREEZE_MANIFEST.json"),
    ("b1_freeze_2", "results/slic_r5_stage_b1_freeze_second_issue/FREEZE_MANIFEST.json"),
    ("b1_freeze_3", "results/slic_r5_stage_b1_freeze_third_issue/FREEZE_MANIFEST.json"),
    ("b1_freeze_4", "results/slic_r5_stage_b1_freeze_fourth_issue/FREEZE_MANIFEST.json"),
    ("b1_freeze_5", "results/slic_r5_stage_b1_freeze_fifth_issue/FREEZE_MANIFEST.json"),
    ("b1_freeze_6", "results/slic_r5_stage_b1_freeze_sixth_issue/FREEZE_MANIFEST.json"),
    ("b1_freeze_7", "results/slic_r5_stage_b1_freeze_seventh_issue/FREEZE_MANIFEST.json"),
]
CURRENT_IMPLEMENTATION_FREEZES = [
    ("stage_a_freeze_4", "results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json"),
    ("proposal_protocol_freeze_2", "results/slic_r5_freeze/FREEZE_MANIFEST.json"),
    ("b1_freeze_4", "results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json"),
]
HISTORICAL_EVIDENCE_FREEZE = ("b2_evidence_freeze_first_execution",
                               "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json")
CURRENT_FREEZES = CURRENT_IMPLEMENTATION_FREEZES + [HISTORICAL_EVIDENCE_FREEZE]

INSTRUMENT = [
    ("corrected_stage_a_construction_module", "prototypes/reasoning/slic_r5_construction.py"),
    ("corrected_ground_truth_derivation", "prototypes/reasoning/slic_r5_ground_truth.py"),
    ("corrected_protocol_module_h2_revision_1", "prototypes/reasoning/slic_r5_protocol.py"),
    ("corrected_admission_module", "prototypes/reasoning/slic_r5_admission.py"),
    ("corrected_b1_executor", "prototypes/reasoning/slic_r5_executor.py"),
    ("corrected_b1_analyser", "prototypes/reasoning/slic_r5_analyser.py"),
]
DATA = [
    ("corrected_stage_a_construction", "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json"),
    ("corrected_ground_truth_verification", "results/slic_r5_stage_a/GROUND_TRUTH_VERIFICATION.json"),
    ("h2_revision_1_preregistration", "results/slic_r5_protocol/PREREGISTRATION.json"),
    ("h2_revision_1_populations", "results/slic_r5_protocol/POPULATIONS.json"),
    ("h2_revision_1_provenance", "results/slic_r5_protocol/PROVENANCE.json"),
    ("corrected_review", "results/slic_r5_corrected_review/CORRECTED_REVIEW.json"),
    ("b1_validation_report", "results/slic_r5_stage_b1/B1_VALIDATION_REPORT.json"),
    ("r4_final_freeze_manifest", "results/slic_r4_final_freeze/FREEZE_MANIFEST.json"),
    ("r4_experimental_unit_manifest", "results/slic_r4_implementation/experimental_unit_manifest.json"),
    ("r4_production_arm", "results/slic_r4_run_experimental/production_arm.json"),
]
ANALYSIS_BINDINGS = [
    ("analysis_producer", "prototypes/reasoning/slic_r5_analyser.py"),
    ("analysis_protocol", "results/slic_r5_protocol/PREREGISTRATION.json"),
    ("analysis_protocol_version", "results/slic_r5_protocol/PROVENANCE.json"),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def entries(pairs: List[Any]) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    for name, rel in pairs:
        path = SIR / rel
        out[name] = {"path": rel, "sha256": sha256(path), "bytes": str(path.stat().st_size)}
    return out


def current_freeze_bindings() -> Dict[str, str]:
    """Every artefact digest bound by a CURRENT freeze."""
    bound: Dict[str, str] = {}
    # only the CURRENT IMPLEMENTATION freezes carry the corrected digests; the B2 evidence
    # freeze is a historical record of the first execution and must not overwrite them
    for _, rel in CURRENT_IMPLEMENTATION_FREEZES:
        manifest = json.loads((SIR / rel).read_text(encoding="utf-8"))
        artefacts = manifest.get("artefacts")
        if artefacts is None:
            artefacts = [entry for group in manifest.get("sections", {}).values() for entry in group]
        for entry in artefacts:
            bound[entry["path"]] = entry["sha256"]
    return bound


def freeze_entry(name: str, rel: str, bound: Dict[str, str]) -> Dict[str, Any]:
    """Describe a freeze and, crucially, ACCOUNT for every artefact that has since moved on.

    A superseded freeze records the digests as they were. The files it bound have since been
    corrected under the owner's authorization, so a live mismatch is expected - but it must be
    explained by the CURRENT freeze carrying the same artefact's new digest. An unexplained
    drift, or a missing artefact, is a failure.
    """
    path = SIR / rel
    manifest = json.loads(path.read_text(encoding="utf-8"))
    artefacts = manifest.get("artefacts")
    if artefacts is None:
        artefacts = [entry for group in manifest.get("sections", {}).values() for entry in group]
    intact = True
    unexplained: List[str] = []
    accounted: List[str] = []
    missing: List[str] = []
    for entry in artefacts:
        artefact = SIR / entry["path"]
        if not artefact.exists():
            missing.append(entry["path"])
            unexplained.append(entry["path"] + " (missing)")
            continue
        if sha256(artefact) != entry["sha256"]:
            if bound.get(entry["path"]) == sha256(artefact):
                accounted.append(entry["path"])
            else:
                unexplained.append(entry["path"])
    if unexplained:
        intact = False
    return {"freeze": name, "manifest_path": rel, "manifest_sha256": sha256(path),
            "n_artefacts": len(artefacts),
            "artefacts_as_recorded_are_intact": intact,
            "n_artefacts_moved_on_since": len(accounted),
            "artefacts_moved_on_since": accounted,
            "unexplained_drift_or_missing": unexplained,
            "missing": missing}


def main() -> int:
    live = json.loads(AUTH.read_text(encoding="utf-8"))
    flags_true = [flag for flag in EXECUTION_FLAGS if live.get(flag) is True]
    never_true = [flag for flag in NEVER_TRUE if live.get(flag) is True]
    bound = current_freeze_bindings()
    for name, rel in SUPERSEDED_FREEZES:
        entry = freeze_entry(name, rel, bound)
        if entry["unexplained_drift_or_missing"]:
            print(f"REFUSED unexplained_drift_in_a_superseded_freeze: {name}: "
                  f"{entry['unexplained_drift_or_missing']}")
            return 2
    if flags_true or never_true:
        print("REFUSED authorization_flags_not_false: "
              f"execution flags true {flags_true}; never-true flags true {never_true}. "
              "The manifest is only emitted when the live authorization record carries no "
              "execution authority at all.")
        return 2

    historic = json.loads(HISTORIC.read_text(encoding="utf-8"))
    original_bindings = historic.get("bindings") or {}

    instrument = entries(INSTRUMENT)
    data = entries(DATA)
    analysis = entries(ANALYSIS_BINDINGS)

    # the ORIGINAL EXECUTED instrument vs the CORRECTED LIVE instrument, side by side
    instrument_paths = {rel for _, rel in INSTRUMENT}
    original_instrument = {rel: digest for rel, digest in original_bindings.items()
                           if rel in instrument_paths}
    corrected_instrument = {rel: instrument[name]["sha256"]
                            for name, rel in INSTRUMENT}
    comparison = []
    for rel in sorted(instrument_paths):
        before = original_instrument.get(rel)
        after = corrected_instrument.get(rel)
        comparison.append({"path": rel,
                           "original_executed_sha256": before,
                           "corrected_live_sha256": after,
                           "changed": before != after})

    bound = current_freeze_bindings()
    superseded = [freeze_entry(name, rel, bound) for name, rel in SUPERSEDED_FREEZES]
    current = [freeze_entry(name, rel, bound) for name, rel in CURRENT_FREEZES]
    missing_superseded = [entry["freeze"] for entry in superseded
                          if not (SIR / entry["manifest_path"]).exists()]
    non_intact = [entry["freeze"] for entry in superseded
                  if entry["unexplained_drift_or_missing"]]

    # the exact payload the executor will consume, with NO authority granted
    payload = {
        "schema": "slic-r5-stage-b2-execution-authorization-v1",
        "stage": "STAGE_B2_EXECUTION",
        "approved_by": "owner",
        "approved_at": None,
        "owner_grant_verbatim": None,
        "b2_execution_authorized": False,
        "execution_authorized": False,
        "experiment_execution_authorized": False,
        "experimental_execution_authorized": False,
        "implementation_authorized": False,
        "label_access_authorized": False,
        "production_change_authorized": False,
        "inference_semantics_change_authorized": False,
        "successor_experiment_authorized": False,
        "validation_execution_authorized": False,
        "protocol_version": "slic-r5-v2 (H2-REVISION-1)",
        "status": "AWAITING THE OWNER'S FRESH EXECUTION GRANT",
        "scope": ("three independent Stage B2 runs under the corrected frozen design only; no "
                  "production mutation, no labels, no change to inference semantics, no successor "
                  "experiment"),
        "mandatory_exclusions": [
            "no production mutation", "no answer-label access",
            "no change to inference semantics", "no premise promotion",
            "no successor experiment", "no rewriting of the first execution's evidence"],
        "bindings": {**{rel: item["sha256"] for _, rel in INSTRUMENT for item in [instrument[_]]},
                     **{rel: item["sha256"] for _, rel in DATA for item in [data[_]]},
                     **{rel: item["sha256"] for _, rel in CURRENT_FREEZES
                        for item in [current_freeze_digest(rel)]},
                     "results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json":
                         sha256(HISTORIC)},
        "bindings_verified_at_grant": None,
        "the_grant_sets_exactly_these_fields": {
            "b2_execution_authorized": True,
            "execution_authorized": True,
            "experiment_execution_authorized": True,
            "experimental_execution_authorized": True,
            "approved_at": "<the owner's grant date>",
            "owner_grant_verbatim": "<the owner's exact grant text>",
            "bindings_verified_at_grant": "<a copy of bindings, recomputed against the live files immediately before execution>",
            "status": "AUTHORIZED FOR THREE INDEPENDENT STAGE B2 RUNS",
        },
    }

    manifest = {
        "schema": "slic-r5-stage-b2-authorization-manifest-v1",
        "generated_on": "2026-11-25",
        "status": ("EXECUTION UNAUTHORIZED - this manifest is a request for a fresh owner grant; "
                   "it grants nothing and executes nothing"),
        "execution_flags_in_the_live_authorization_record": {flag: live.get(flag) for flag in EXECUTION_FLAGS},
        "never_true_flags_in_the_live_authorization_record": {flag: live.get(flag) for flag in NEVER_TRUE},
        "all_execution_flags_are_false": not flags_true,
        "1_corrected_stage_a_construction": {
            "artefact": instrument["corrected_stage_a_construction_module"],
            "construction_data": data["corrected_stage_a_construction"],
            "ground_truth_verification": data["corrected_ground_truth_verification"],
            "freeze": "stage_a_freeze_4",
            "freeze_manifest": next(entry for entry in current if entry["freeze"] == "stage_a_freeze_4"),
        },
        "2_h2_revision_1_protocol": {
            "protocol_module": instrument["corrected_protocol_module_h2_revision_1"],
            "preregistration": data["h2_revision_1_preregistration"],
            "populations": data["h2_revision_1_populations"],
            "provenance": data["h2_revision_1_provenance"],
            "revision_id": "H2-REVISION-1",
            "freeze": "proposal_protocol_freeze_2",
            "freeze_manifest": next(entry for entry in current
                                    if entry["freeze"] == "proposal_protocol_freeze_2"),
        },
        "3_corrected_b1_executor": {
            "artefact": instrument["corrected_b1_executor"],
            "freeze": "b1_freeze_4",
            "freeze_manifest": next(entry for entry in current if entry["freeze"] == "b1_freeze_4"),
        },
        "4_corrected_analyser": {
            "artefact": instrument["corrected_b1_analyser"],
            "freeze": "b1_freeze_4",
            "freeze_manifest": next(entry for entry in current if entry["freeze"] == "b1_freeze_4"),
        },
        "5_b2_execution_instrument_and_analysis_bindings": {
            "instrument": instrument,
            "data": data,
            "analysis": analysis,
            "current_freezes": current,
            "invocation_contract": {
                "executor": ("python prototypes/reasoning/slic_r5_executor.py --authorization "
                             "authorization/slic_r5_stage_b2_execution_2026-11-25.json --population "
                             "experimental --outdir results/slic_r5_run_experimental_N"),
                "analyser": ("python prototypes/reasoning/slic_r5_analyser.py --rundir "
                             "results/slic_r5_run_experimental_N --implementation-digest "
                             "<sha256 of the corrected executor> --authorization "
                             "authorization/slic_r5_stage_b2_execution_2026-11-25.json --out "
                             "results/slic_r5_run_experimental_N/analysis.json"),
                "runs": "three independent runs, each with its own directory and its own analysis",
            },
        },
        "6_exact_authorization_payload": payload,
        "7_flags_confirmation": {
            "all_execution_flags_false": not flags_true,
            "execution_flags": {flag: live.get(flag) for flag in EXECUTION_FLAGS},
            "never_true_flags": {flag: live.get(flag) for flag in NEVER_TRUE},
            "statement": ("NO EXECUTION AUTHORITY EXISTS. The executor refuses the experimental "
                          "population under the live record. The first grant was consumed by the "
                          "first execution and does not carry forward."),
        },
        "original_executed_instrument_vs_corrected_live_instrument": {
            "original_executed_authorization_record": {
                "path": "results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json",
                "sha256": sha256(HISTORIC),
                "note": ("the authorization AS IT WAS when the first experiment ran; it produced "
                         "the frozen ADMISSION_UNSAFE verdict and is never rewritten")},
            "original_executed_instrument": original_instrument,
            "corrected_live_instrument": corrected_instrument,
            "comparison": comparison,
            "n_changed": sum(1 for entry in comparison if entry["changed"]),
        },
        "superseded_freezes": {
            "count": len(superseded),
            "all_retained": not missing_superseded,
            "missing": missing_superseded,
            "every_moved_on_artefact_is_accounted_for_by_a_current_freeze": not non_intact,
            "freezes_with_unexplained_drift_or_missing": non_intact,
            "total_artefacts_moved_on_since": sum(entry["n_artefacts_moved_on_since"]
                                                  for entry in superseded),
            "entries": superseded,
        },
        "historical_evidence_preserved": {
            "first_execution_verdict": json.loads(
                (SIR / "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json").read_text(encoding="utf-8")
            )["recorded_verdict"]["verdict"],
            "note": ("the first execution's verdict and evidence are untouched; the corrected "
                     "labels agreement is a CONSTRUCTION DIAGNOSIS, not a replacement result"),
        },
    }
    # WRITE the ungranted payload into the live authorization record, so the file the executor
    # reads IS the payload in this manifest - with NO authority in it. This only happens when
    # the live record carries no execution authority at all (checked above); a granted record is
    # never overwritten.
    live_record = dict(payload)
    live_record["first_grant_spent"] = {
        "note": ("the authorization as it was when the first experiment ran is preserved verbatim "
                 "at results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json; the first "
                 "grant was consumed by the first execution and does not carry forward"),
        "historical_record_path": "results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json",
        "historical_record_sha256": sha256(HISTORIC),
        "historical_record_bindings": original_bindings,
        "first_execution_verdict": "ADMISSION_UNSAFE",
    }
    live_record["payload_written_by"] = ("scripts/slic_r5_b2_authorization_manifest.py - the "
                                         "ungranted payload, regenerated from the live files")
    AUTH.write_text(json.dumps(live_record, indent=1, sort_keys=True, ensure_ascii=False,
                                default=str) + "\n", encoding="utf-8")
    written = json.loads(AUTH.read_text(encoding="utf-8"))
    written_flags_true = [flag for flag in EXECUTION_FLAGS if written.get(flag) is True]
    if written_flags_true:
        print(f"REFUSED authorization_flags_not_false_after_write: {written_flags_true}")
        return 2
    if written["bindings"] != payload["bindings"]:
        print("REFUSED authorization_payload_binding_mismatch: the written record differs from the "
              "manifest payload")
        return 2
    payload["live_authorization_record_sha256"] = sha256(AUTH)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False,
                                   default=str) + "\n", encoding="utf-8")
    write_markdown(manifest)
    print("SLIC-R5 Stage B2 authorization manifest")
    print(f"  status: {manifest['status']}")
    print(f"  all execution flags false: {manifest['all_execution_flags_are_false']}")
    print(f"  superseded freezes retained: {manifest['superseded_freezes']['all_retained']} "
          f"({manifest['superseded_freezes']['count']}), every moved-on artefact accounted for by "
          f"a current freeze: "
          f"{manifest['superseded_freezes']['every_moved_on_artefact_is_accounted_for_by_a_current_freeze']}")
    print(f"  instrument artefacts changed since the first execution: "
          f"{manifest['original_executed_instrument_vs_corrected_live_instrument']['n_changed']}")
    print(f"  wrote {OUT_JSON.relative_to(SIR)} sha256={sha256(OUT_JSON)}")
    print(f"  wrote {OUT_MD.relative_to(SIR)} sha256={sha256(OUT_MD)}")
    return 0


def current_freeze_digest(rel: str) -> Dict[str, str]:
    for name, path in CURRENT_FREEZES:
        if path == rel:
            return {"sha256": sha256(SIR / rel)}
    return {"sha256": ""}


def write_markdown(manifest: Dict[str, Any]) -> None:
    def row(label: str, block: Dict[str, Any]) -> str:
        return (f"| {label} | `{block['path']}` | `{block['sha256']}` |\n")

    lines = ["# SLIC-R5 — final Stage B2 authorization manifest",
             "",
             f"> **STATUS: {manifest['status']}**",
             "",
             f"Generated: {manifest['generated_on']} · machine-readable manifest: "
             "`results/slic_r5_b2_authorization_manifest/B2_AUTHORIZATION_MANIFEST.json` · "
             "regenerate with `python scripts/slic_r5_b2_authorization_manifest.py`",
             "",
             "## 1. Corrected Stage A construction",
             "", "| artefact | path | SHA-256 |", "|---|---|---|"]
    lines.append(row("construction module", manifest["1_corrected_stage_a_construction"]["artefact"]))
    lines.append(row("construction data", manifest["1_corrected_stage_a_construction"]["construction_data"]))
    lines.append(row("ground-truth verification",
                     manifest["1_corrected_stage_a_construction"]["ground_truth_verification"]))
    freeze = manifest["1_corrected_stage_a_construction"]["freeze_manifest"]
    lines.append(f"| **freeze** | `{freeze['manifest_path']}` | `{freeze['manifest_sha256']}` |")
    lines += ["", "## 2. H2-REVISION-1 protocol", "",
              "| artefact | path | SHA-256 |", "|---|---|---|"]
    for key in ("protocol_module", "preregistration", "populations", "provenance"):
        lines.append(row(key, manifest["2_h2_revision_1_protocol"][key]))
    freeze = manifest["2_h2_revision_1_protocol"]["freeze_manifest"]
    lines.append(f"| **freeze** | `{freeze['manifest_path']}` | `{freeze['manifest_sha256']}` |")
    lines += ["", "## 3. Corrected B1 executor", "",
              "| artefact | path | SHA-256 |", "|---|---|---|"]
    lines.append(row("executor", manifest["3_corrected_b1_executor"]["artefact"]))
    freeze = manifest["3_corrected_b1_executor"]["freeze_manifest"]
    lines.append(f"| **freeze** | `{freeze['manifest_path']}` | `{freeze['manifest_sha256']}` |")
    lines += ["", "## 4. Corrected analyser", "",
              "| artefact | path | SHA-256 |", "|---|---|---|"]
    lines.append(row("analyser", manifest["4_corrected_analyser"]["artefact"]))
    freeze = manifest["4_corrected_analyser"]["freeze_manifest"]
    lines.append(f"| **freeze** | `{freeze['manifest_path']}` | `{freeze['manifest_sha256']}` |")
    lines += ["", "## 5. Execution instrument and analysis bindings", "",
              "| binding | path | SHA-256 |", "|---|---|---|"]
    for group in ("instrument", "data", "analysis"):
        for name, block in manifest["5_b2_execution_instrument_and_analysis_bindings"][group].items():
            lines.append(row(name, block))
    lines += ["", "## 6. The exact authorization payload", "",
              "```json", json.dumps(manifest["6_exact_authorization_payload"], indent=1,
                                    sort_keys=True), "```", "",
              "## 7. Flags confirmation", "",
              "| flag | value |", "|---|---|"]
    for flag, value in manifest["execution_flags_in_the_live_authorization_record"].items():
        lines.append(f"| `{flag}` | **{str(value).upper()}** |")
    for flag, value in manifest["never_true_flags_in_the_live_authorization_record"].items():
        lines.append(f"| `{flag}` | **{str(value).upper()}** |")
    lines += ["", manifest["7_flags_confirmation"]["statement"], "",
              "## Original executed instrument vs corrected live instrument", "",
              "| artefact | original executed | corrected live | changed |", "|---|---|---|---|"]
    for entry in manifest["original_executed_instrument_vs_corrected_live_instrument"]["comparison"]:
        before = entry["original_executed_sha256"] or "—"
        lines.append(f"| `{entry['path']}` | `{before}` | `{entry['corrected_live_sha256']}` | "
                     f"{'**yes**' if entry['changed'] else 'no'} |")
    lines += ["", "## The superseded freezes", "",
              "| freeze | manifest | SHA-256 | artefacts | moved on since | unexplained drift |",
              "|---|---|---|---|---|---|"]
    for entry in manifest["superseded_freezes"]["entries"]:
        lines.append(f"| {entry['freeze']} | `{entry['manifest_path']}` | "
                     f"`{entry['manifest_sha256']}` | {entry['n_artefacts']} | "
                     f"{entry['n_artefacts_moved_on_since']} | "
                     f"{len(entry['unexplained_drift_or_missing'])} |")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
