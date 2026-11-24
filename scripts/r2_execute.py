"""Execute the frozen R2 protocol in three separate processes.

  python scripts/r2_execute.py null --authorization <record>
  python scripts/r2_execute.py production --authorization <record>
  python scripts/r2_execute.py evaluate --authorization <record>

The production process never opens the evaluation labels. Evaluation is a
separate command, run only after answers_frozen.json and its digests exist.
There is no retry or improvement loop in this file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))

from prototypes.reasoning.r2_harness import (
    OFFICIAL_RESULTS_DIR, HarnessError, InferenceFreePresentationAdapter,
    NullLoop, atomic_write_text, evaluate_answers, labels_sequestered,
    null_control_verdict, protocol_sha256, run_inference, sha256_file)
from src.m1.experiment import make_coordinator
from src.m1.m1_als_native import build_native_als

STAGING = Path("C:/Users/user/recon/r2_execution_staging")
ENCODED = Path("C:/Users/user/recon/encoded/proofwriter_encoded.jsonl")
SOURCE = Path("C:/Users/user/recon/data/proofwriter_eval_360.jsonl")
DEPTH0 = Path("C:/Users/user/recon/data/proofwriter_depth0.jsonl")
DEPTH1 = Path("C:/Users/user/recon/data/proofwriter_depth1.jsonl")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_grant(path: Path) -> dict:
    record = json.loads(path.read_text(encoding="utf-8"))
    expected = {
        "protocol_sha256": protocol_sha256(),
        "harness_sha256": sha256_file(SIR / "prototypes/reasoning/r2_harness.py"),
        "execution_wrapper_sha256": sha256_file(Path(__file__)),
    }
    for field, digest in expected.items():
        if record.get(field) != digest:
            raise HarnessError(f"authorization field {field} does not match the execution artefacts")
    if not record.get("authorized") or not record.get("execution_authorized"):
        raise HarnessError("R2 execution is not authorized")
    return record


def population_path(record: dict) -> Path:
    path = Path(record["population_path"])
    if sha256_file(path) != record["population_sha256"]:
        raise HarnessError("the authorized population has changed")
    return path


def labels_path(record: dict) -> Path:
    path = Path(record["evaluation_labels_path"])
    if sha256_file(path) != record["evaluation_labels_sha256"]:
        raise HarnessError("the sequestered evaluation labels have changed")
    return path


def write_jsonl(path: Path, rows: list[dict]) -> None:
    atomic_write_text(path, "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n"
                                    for r in rows))


def stage_null(record: dict) -> None:
    pop = population_path(record)
    if STAGING.exists():
        raise HarnessError(f"refusing to overwrite the existing R2 staging directory {STAGING}")
    label_file = Path(record["evaluation_labels_path"])
    with labels_sequestered([label_file]):
        result = run_inference(pop, NullLoop(), STAGING / "null",
                               mode="validation", producer="null-control")
    # Labels are read in THIS control process only, after its answers are
    # frozen, and never in production.
    report = evaluate_answers(result["answers_path"], labels_path(record),
                              STAGING / "null/null_control_summary.json")
    verdict = null_control_verdict(report)
    atomic_write_text(STAGING / "null/null_control_verdict.json",
                      json.dumps(verdict, indent=1) + "\n")

    # Re-assert R1 label blindness at execution, in this separate process and
    # only after the control answers are frozen. Production reads just the
    # boolean result, never the source labels.
    from prototypes.reasoning.encoder import encode_proofwriter_record
    rows = [json.loads(line) for path in (DEPTH0, DEPTH1)
            for line in path.read_text(encoding="utf-8").splitlines()]
    original = [encode_proofwriter_record(r) for r in rows]
    permuted_rows = [{**r, "label": rows[(i + 37) % len(rows)]["label"],
                      "depth": rows[(i + 37) % len(rows)]["depth"]}
                     for i, r in enumerate(rows)]
    permuted = [encode_proofwriter_record(r) for r in permuted_rows]
    population = json.loads(pop.read_text(encoding="utf-8"))["units"]
    blindness = {
        "n_units": len(rows),
        "permuted_labels_and_depths_leave_encodings_identical":
            [e["sha256"] for e in original] == [e["sha256"] for e in permuted],
        "recomputed_encodings_match_frozen_population":
            [e["sha256"] for e in original] == [u["encoded_sha256"] for u in population],
    }
    blindness["passed"] = (blindness["n_units"] == 120
                           and blindness["permuted_labels_and_depths_leave_encodings_identical"]
                           and blindness["recomputed_encodings_match_frozen_population"])
    atomic_write_text(STAGING / "null/r1_blindness.json", json.dumps(blindness, indent=1) + "\n")
    atomic_write_text(STAGING / "null/execution_log.txt",
                      f"{now()} null control complete; verdict={json.dumps(verdict, sort_keys=True)}; "
                      f"R1_blindness={json.dumps(blindness, sort_keys=True)}\n")
    print(json.dumps({"stage": "null", "verdict": verdict, "r1_blindness": blindness,
                      "answers_digest": result["answers_digest"]}, indent=1))
    if not verdict["passed"]:
        raise HarnessError("NULL CONTROL FAILED: stop and diagnose; production must not run")
    if not blindness["passed"]:
        raise HarnessError("R1 BLINDNESS CHECK FAILED: production must not run")


def stage_production(record: dict) -> None:
    verdict_path = STAGING / "null/null_control_verdict.json"
    if not verdict_path.exists():
        raise HarnessError("the full null control must complete before production")
    verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
    if not verdict.get("passed"):
        raise HarnessError("the null control did not pass; production is refused")
    blindness = json.loads((STAGING / "null/r1_blindness.json").read_text(encoding="utf-8"))
    if not blindness.get("passed"):
        raise HarnessError("the execution-time R1 blindness check did not pass")
    pop = population_path(record)
    # Do NOT hash or otherwise open the label file in the production process.
    # Its path is supplied only to the guard; evaluation verifies it later.
    label_file = Path(record["evaluation_labels_path"])

    # Construct the real integrated production loop through the repository's
    # normal constructors. No method is added and no architecture is changed.
    working_memory = build_native_als()
    loop = make_coordinator("full", seed=0, working_memory=working_memory,
                            episode_id="r2-production")
    production_description = {
        "coordinator": f"{type(loop).__module__}.{type(loop).__name__}",
        "working_memory": f"{type(loop.working_memory).__module__}.{type(loop.working_memory).__name__}",
        "associative_memory": f"{type(loop.associative_memory).__module__}.{type(loop.associative_memory).__name__}",
        "coordinator_has_logical_problem_interface": hasattr(loop, "answer_logical_problem"),
        "working_memory_has_logical_problem_interface": hasattr(loop.working_memory, "answer_logical_problem"),
        "constructor": "make_coordinator(condition='full', seed=0, working_memory=build_native_als())",
        "environment_seed": 0,
        "als_base_seed": 42,
        "note": "The environment seed only constructs the native loop; no GridFetch episode is an R2 answer.",
    }

    # The guard covers every attempt to open the evaluation labels in this
    # process. The adapter receives only the label-free population.
    with labels_sequestered([label_file]):
        result = run_inference(pop, loop, OFFICIAL_RESULTS_DIR,
                               mode="experiment", producer="sir-loop",
                               authorization_path=Path(record["_authorization_path"]))

    answers = json.loads(result["answers_path"].read_text(encoding="utf-8"))
    write_jsonl(OFFICIAL_RESULTS_DIR / "units.jsonl", answers["answers"])
    shutil.copy2(pop, OFFICIAL_RESULTS_DIR / "population.json")
    units = json.loads(pop.read_text(encoding="utf-8"))["units"]
    adapter = InferenceFreePresentationAdapter(units)
    atomic_write_text(OFFICIAL_RESULTS_DIR / "symbol_table.json",
                      json.dumps(adapter.symbol_table, indent=1, ensure_ascii=False) + "\n")
    atomic_write_text(OFFICIAL_RESULTS_DIR / "preregistration.json", json.dumps({
        "document": (SIR / "docs/R2_PREREGISTRATION.md").read_text(encoding="utf-8"),
        "sha256": protocol_sha256()}, indent=1) + "\n")
    shutil.copy2(record["_authorization_path"], OFFICIAL_RESULTS_DIR / "authorization.json")
    shutil.copy2(STAGING / "null/answers_frozen.json", OFFICIAL_RESULTS_DIR / "null_answers_frozen.json")
    null_answers = json.loads((STAGING / "null/answers_frozen.json").read_text(encoding="utf-8"))
    write_jsonl(OFFICIAL_RESULTS_DIR / "null_control.jsonl", null_answers["answers"])
    shutil.copy2(STAGING / "null/null_control_summary.json", OFFICIAL_RESULTS_DIR / "null_control_summary.json")
    shutil.copy2(STAGING / "null/null_control_verdict.json", OFFICIAL_RESULTS_DIR / "null_control_verdict.json")
    shutil.copy2(STAGING / "null/r1_blindness.json", OFFICIAL_RESULTS_DIR / "r1_blindness.json")
    atomic_write_text(OFFICIAL_RESULTS_DIR / "production_loop.json",
                      json.dumps(production_description, indent=1) + "\n")
    atomic_write_text(OFFICIAL_RESULTS_DIR / "seed_consumption.json", json.dumps({
        "dataset_sampling_seeds_consumed": [],
        "constructor_environment_seed": 0,
        "constructor_als_base_seed": 42,
        "note": "R2's population and order are fixed. No unit-selection or answer seed exists."
    }, indent=1) + "\n")
    log = {
        "started_or_completed_at": now(),
        "production": production_description,
        "answers_digest": result["answers_digest"],
        "answers_file_sha256": result["file_sha256"],
        "categories": result["categories"],
        "labels_opened_in_production": False,
        "null_control_passed_before_production": True,
        "git_head": subprocess.run(["git", "-C", str(SIR), "rev-parse", "HEAD"],
                                   capture_output=True, text=True, check=True).stdout.strip(),
        "python": sys.version,
        "platform": platform.platform(),
    }
    atomic_write_text(OFFICIAL_RESULTS_DIR / "execution_log.txt",
                      json.dumps(log, indent=1) + "\n")
    print(json.dumps({"stage": "production", "result": result,
                      "production": production_description}, indent=1))


def feasibility_label(report: dict) -> tuple[str, str]:
    completion = report["aggregate"]["end_to_end_completion"]
    accuracy = report["aggregate"]["accuracy"]
    majority = report["aggregate"]["majority"]
    p = report["aggregate"]["p_one_sided_vs_majority"]
    lower = report["aggregate"]["wilson_95"][0]
    if completion < 0.5:
        return "not demonstrated", f"end-to-end completion {completion:.6f} < 0.50"
    if completion < 0.9:
        return "inconclusive", f"end-to-end completion {completion:.6f} is between 0.50 and 0.90"
    if accuracy <= majority:
        return "not demonstrated", f"accuracy {accuracy:.6f} <= majority {majority:.6f}"
    if p < 0.01 and lower > majority:
        return "demonstrated", "completion, exact test and Wilson lower bound all pass"
    return "inconclusive", "accuracy is above majority but the preregistered significance conditions fail"


def stage_evaluate(record: dict) -> None:
    answers = OFFICIAL_RESULTS_DIR / "answers_frozen.json"
    if not answers.exists():
        raise HarnessError("there are no frozen production answers to evaluate")
    report = evaluate_answers(answers, labels_path(record), OFFICIAL_RESULTS_DIR / "analysis.json")
    null_verdict = json.loads((OFFICIAL_RESULTS_DIR / "null_control_verdict.json").read_text())
    if not null_verdict.get("passed"):
        raise HarnessError("the null control failed; no feasibility label may be issued")
    label, reason = feasibility_label(report)
    # Add the decision to the preserved analysis without changing any measured field.
    analysis = json.loads((OFFICIAL_RESULTS_DIR / "analysis.json").read_text())
    analysis["feasibility"] = label
    analysis["feasibility_reason"] = reason
    analysis["null_control_passed"] = True
    analysis["unsupported_construction_inventory"] = []
    analysis["encoding_exclusions"] = 0
    atomic_write_text(OFFICIAL_RESULTS_DIR / "analysis.json", json.dumps(analysis, indent=1) + "\n")
    write_report(report, label, reason)
    print(json.dumps({"stage": "evaluate", "feasibility": label, "reason": reason,
                      "aggregate": report["aggregate"]}, indent=1))


def write_report(report: dict, label: str, reason: str) -> None:
    lines = [
        "# R2 execution report — ProofWriter depth 0–1", "",
        f"**Preregistered verdict: FEASIBILITY {label.upper()}.** {reason}.", "",
        "The frozen protocol, population and harness were not changed. The production loop was",
        "constructed through the repository's normal integrated-loop constructors; no reasoning",
        "component, external prover, LLM or architecture modification was introduced.", "",
        "| view | units | valid answers | correct | accuracy | completion | majority | adapter failures | invalid outputs | execution failures |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in ("depth_0", "depth_1", "aggregate"):
        m = report[name]
        lines.append(f"| {name} | {m['n']} | {m['n_valid_answers']} | {m['n_correct']} | "
                     f"{m['accuracy']:.6f} | {m['end_to_end_completion']:.6f} | {m['majority']:.6f} | "
                     f"{m['adapter_failures']} | {m['invalid_outputs']} | {m['execution_failures']} |")
    lines += ["", "## Failure attribution", "",
              "Encoding exclusions: 0. Encoding coverage was 60/60 at each depth.", "",
              "Adapter failures represent the absence of a native presentation within §4.3, not",
              "incorrect SiR answers. No well-formed ternary production answers were coerced or",
              "manufactured. SiR inference failures are well-formed but incorrect answers; they are",
              "distinct from expressiveness failures.", "",
              "## Controls and provenance", "",
              "The full 120-unit null control passed before production, scoring exactly majority at",
              "each depth and in aggregate. Production labels remained sequestered until all answers",
              "and their digests were frozen. Evaluation then joined labels by the original sample IDs.", "",
              "The unsupported-construction inventory for this population is empty, as fixed by R1.", "",
              "## Scientific interpretation", "",
              "This result concerns the existing loop on the preregistered 120-unit population. It",
              "does not establish general reasoning, compare SiR with GPT models, or establish Level 2.",
              "A new logical-inference mechanism would be new research, not a repair of this run.", ""]
    atomic_write_text(OFFICIAL_RESULTS_DIR / "R2_REPORT.md", "\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("null", "production", "evaluate"))
    parser.add_argument("--authorization", required=True, type=Path)
    args = parser.parse_args()
    record = load_grant(args.authorization)
    record["_authorization_path"] = str(args.authorization.resolve())
    {"null": stage_null, "production": stage_production,
     "evaluate": stage_evaluate}[args.stage](record)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
