"""Local validation of the R2 harness. THIS IS NOT AN R2 EXECUTION.

Runs only the null loop, a no-interface fixture and tiny synthetic toy loops.
The production SiR loop is inspected for its interface but never instantiated
or called. Nothing is written to results/r2_proofwriter; artefacts go to
C:/Users/user/recon/r2_harness_checks.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

SIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SIR))

from prototypes.reasoning.r2_harness import (
    OFFICIAL_RESULTS_DIR, AdapterFailure, HarnessError,
    InferenceFreePresentationAdapter, LabelAccessViolation, NullLoop,
    evaluate_answers, labels_sequestered, null_control_verdict,
    prepare_population, protocol_sha256, run_inference, sha256_file)

DATA = Path("C:/Users/user/recon/data")
OUT = Path("C:/Users/user/recon/r2_harness_checks")
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append({"check": name, "passed": bool(ok), "detail": detail})
    print(f"  {'PASS' if ok else 'FAIL'}  {name} {detail}")


class NoInterfaceLoop:
    pass


class LabelReadingLoop:
    def __init__(self, labels_path):
        self.labels_path = labels_path

    def answer_logical_problem(self, problem):
        with open(self.labels_path, encoding="utf-8") as fh:
            return json.load(fh)["labels"][0]["label"]


class AlwaysTrueLoop:
    def answer_logical_problem(self, problem):
        return "True"


class NonsenseLoop:
    def answer_logical_problem(self, problem):
        return "perhaps"


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    print("=" * 70)
    print("1. POPULATION AND LABEL SEQUESTRATION")
    print("=" * 70)
    prep = prepare_population(
        Path("C:/Users/user/recon/encoded/proofwriter_encoded.jsonl"),
        [DATA / "proofwriter_depth0.jsonl", DATA / "proofwriter_depth1.jsonl"], OUT)
    check("population is 120 units, 60 per depth", prep["n_units"] == 120
          and prep["by_depth"] == {0: 60, 1: 60}, str(prep["by_depth"]))
    pop = json.loads(prep["population_path"].read_text())
    forbidden_keys = []

    def scan(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in {"label", "labels", "answer", "QDep"}:
                    forbidden_keys.append(k)
                scan(v)
        elif isinstance(obj, list):
            for v in obj:
                scan(v)
    scan(pop)
    check("the inference population contains no answer or depth-label fields",
          not forbidden_keys, str(forbidden_keys))
    labels = json.loads(prep["labels_path"].read_text())["labels"]
    counts = Counter((l["depth"], l["label"]) for l in labels)
    check("labels are preserved separately for evaluation",
          len(labels) == 120 and all(counts[(d, lab)] == 20
                                    for d in (0, 1) for lab in ("True", "False", "Uncertain")))

    print("\n" + "=" * 70)
    print("2. ADAPTER: INFERENCE-FREE, AND FAILING HONESTLY WITHOUT AN INTERFACE")
    print("=" * 70)
    adapter = InferenceFreePresentationAdapter(pop["units"])
    check("adapter AST self-test", adapter.self_test()["passed"])
    u0, u1 = pop["units"][0], pop["units"][1]
    failures = []
    for u in (u0, u1):
        try:
            adapter.present(u, NoInterfaceLoop())
        except AdapterFailure as exc:
            failures.append((exc.reason, exc.detail))
    check("no native interface produces an expressiveness failure, not an answer",
          len(failures) == 2 and all(r[0] == "no_native_premise_interface" for r in failures))
    check("the failure does not depend on premise content",
          failures[0][0] == failures[1][0])
    a = adapter.present(u0, NullLoop())
    b = adapter.present(u1, NullLoop())
    check("the null loop's answer does not depend on premise content", a == b == "Uncertain")

    from src.m1.m1_als_native import NativeALSWorkingMemory
    from src.m1.coordinator import Coordinator
    check("the real native classes have no logical-problem entry point (read-only inspection)",
          not hasattr(NativeALSWorkingMemory, "answer_logical_problem")
          and not hasattr(Coordinator, "answer_logical_problem"))

    print("\n" + "=" * 70)
    print("3. FULL 120-UNIT NULL CONTROL, RUN TWICE, LABELS BLOCKED")
    print("=" * 70)
    runs = []
    for name in ("null_run_a", "null_run_b"):
        out = OUT / name
        with labels_sequestered([prep["labels_path"]]):
            result = run_inference(prep["population_path"], NullLoop(), out,
                                   mode="validation", producer="null-loop")
        report = evaluate_answers(result["answers_path"], prep["labels_path"],
                                  out / "null_control_summary.json")
        verdict = null_control_verdict(report)
        runs.append((result, report, verdict))
        check(f"{name}: null control does not beat majority anywhere", verdict["passed"],
              json.dumps(verdict))
    (ra, _, _), (rb, _, _) = runs
    check("null answers are deterministic across independent runs",
          ra["answers_digest"] == rb["answers_digest"]
          and ra["file_sha256"] == rb["file_sha256"], ra["answers_digest"])
    agg = runs[0][1]["aggregate"]
    check("null control answers all 120 through the real answer path",
          agg["n"] == 120 and agg["n_valid_answers"] == 120
          and agg["categories"] == {"answer": 120})
    check("null control is exactly chance/majority, with 40 Uncertain labels correct",
          agg["n_correct"] == 40 and agg["accuracy"] == 1/3
          and agg["majority"] == 1/3, f"accuracy={agg['accuracy']}, majority={agg['majority']}")
    check("each depth is also exactly majority",
          runs[0][1]["depth_0"]["n_correct"] == 20
          and runs[0][1]["depth_1"]["n_correct"] == 20)

    print("\n" + "=" * 70)
    print("4. ADVERSARIAL TESTS: CHEATING, TAMPERING, AND A CONTROL THAT MUST FAIL")
    print("=" * 70)
    cheater_out = OUT / "cheater"
    try:
        with labels_sequestered([prep["labels_path"]]):
            run_inference(prep["population_path"], LabelReadingLoop(prep["labels_path"]),
                          cheater_out, mode="validation", producer="label-reading-cheater")
        check("a loop that reads labels aborts the run", False)
    except LabelAccessViolation as exc:
        check("a loop that reads labels aborts the run", True, str(exc)[:100])
    check("a cheating run leaves no frozen-answer artefact",
          not (cheater_out / "answers_frozen.json").exists())

    tampered = OUT / "tampered"
    tampered.mkdir()
    original = (OUT / "null_run_a/answers_frozen.json").read_text()
    doc = json.loads(original)
    doc["answers"][0]["answer"] = "True" if doc["answers"][0]["answer"] != "True" else "False"
    (tampered / "answers_frozen.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    try:
        evaluate_answers(tampered / "answers_frozen.json", prep["labels_path"])
        check("tampered frozen answers are refused", False)
    except HarnessError as exc:
        check("tampered frozen answers are refused", "digest" in str(exc), str(exc)[:100])

    bad_report = {"depth_0": {"accuracy": 0.8, "majority": 1/3},
                  "depth_1": {"accuracy": 0.8, "majority": 1/3},
                  "aggregate": {"accuracy": 0.8, "majority": 1/3}}
    check("the null-control verdict can actually FAIL",
          not null_control_verdict(bad_report)["passed"])

    print("\n" + "=" * 70)
    print("4b. EXECUTION GATE: PREPARATION IS NOT AUTHORIZATION")
    print("=" * 70)
    try:
        run_inference(prep["population_path"], NullLoop(), OFFICIAL_RESULTS_DIR,
                      mode="validation", producer="null-loop")
        check("validation cannot write the official result directory", False)
    except HarnessError as exc:
        check("validation cannot write the official result directory", True, str(exc)[:100])
    check("no official R2 directory was created", not OFFICIAL_RESULTS_DIR.exists())
    try:
        run_inference(prep["population_path"], NullLoop(), OFFICIAL_RESULTS_DIR,
                      mode="experiment", producer="sir-loop",
                      authorization_path=OUT / "missing_authorization.json")
        check("experiment without an authorization record is refused", False)
    except HarnessError as exc:
        check("experiment without an authorization record is refused",
              "no R2 execution authorization" in str(exc), str(exc)[:100])
    unauthorized = OUT / "unauthorized.json"
    unauthorized.write_text(json.dumps({"authorized": False, "execution_authorized": False}),
                            encoding="utf-8")
    try:
        run_inference(prep["population_path"], NullLoop(), OFFICIAL_RESULTS_DIR,
                      mode="experiment", producer="sir-loop", authorization_path=unauthorized)
        check("authorized=false is refused", False)
    except HarnessError as exc:
        check("authorized=false is refused", "does not authorize" in str(exc))
    bad_protocol = OUT / "bad_protocol.json"
    bad_protocol.write_text(json.dumps({
        "authorized": True, "execution_authorized": True,
        "protocol_sha256": "0" * 64,
        "population_sha256": prep["population_sha256"],
        "harness_sha256": sha256_file(SIR / "prototypes/reasoning/r2_harness.py"),
        "n_units": 120}), encoding="utf-8")
    try:
        run_inference(prep["population_path"], NullLoop(), OFFICIAL_RESULTS_DIR,
                      mode="experiment", producer="sir-loop", authorization_path=bad_protocol)
        check("a wrong preregistration digest is refused", False)
    except HarnessError as exc:
        check("a wrong preregistration digest is refused", "protocol_sha256" in str(exc))
    check("every refused experiment left no official directory",
          not OFFICIAL_RESULTS_DIR.exists())

    print("\n" + "=" * 70)
    print("5. SYNTHETIC EVALUATION MATH, INCLUDING INVALID OUTPUT AND IMBALANCE")
    print("=" * 70)
    toy = OUT / "toy"
    toy.mkdir()
    toy_pop = {"schema": "toy", "units": [
        {"id": f"u{i}", "depth": 0, "encoded_sha256": "x",
         "premises": [], "conclusion": {"node": "atom", "pred": "red",
                                      "args": [{"node": "const", "name": "cat"}]}}
        for i in range(4)]}
    (toy / "population.json").write_text(json.dumps(toy_pop), encoding="utf-8")
    toy_labels = {"labels": [{"id": "u0", "depth": 0, "label": "True"},
                             {"id": "u1", "depth": 0, "label": "False"},
                             {"id": "u2", "depth": 0, "label": "Uncertain"},
                             {"id": "u3", "depth": 0, "label": "True"}]}
    (toy / "labels.json").write_text(json.dumps(toy_labels), encoding="utf-8")
    result = run_inference(toy / "population.json", AlwaysTrueLoop(), toy / "true",
                           mode="validation", producer="always-true-toy")
    report = evaluate_answers(result["answers_path"], toy / "labels.json")["aggregate"]
    check("synthetic accuracy and majority are computed, not assumed",
          report["n_correct"] == 2 and report["accuracy"] == 0.5
          and report["majority"] == 0.5 and report["chance"] == 1/3,
          f"accuracy={report['accuracy']}, majority={report['majority']}")
    result = run_inference(toy / "population.json", NonsenseLoop(), toy / "nonsense",
                           mode="validation", producer="nonsense-toy")
    report = evaluate_answers(result["answers_path"], toy / "labels.json")["aggregate"]
    check("non-ternary outputs are invalid, never coerced into answers",
          report["n_valid_answers"] == 0 and report["invalid_outputs"] == 4
          and report["categories"] == {"invalid-output": 4})

    print("\n" + "=" * 70)
    print("6. ARTEFACTS")
    print("=" * 70)
    summary = {
        "status": "NO R2 EXECUTION -- local harness validation only",
        "protocol_sha256": protocol_sha256(),
        "checks": RESULTS,
        "n_passed": sum(r["passed"] for r in RESULTS),
        "n_checks": len(RESULTS),
        "null_control": runs[0][1],
        "null_control_verdict": runs[0][2],
        "artefacts": {
            "population": str(prep["population_path"]),
            "labels": str(prep["labels_path"]),
            "null_answers": str(runs[0][0]["answers_path"]),
            "null_summary": str(OUT / "null_run_a/null_control_summary.json"),
        },
        "harness_sha256": sha256_file(SIR / "prototypes/reasoning/r2_harness.py"),
        "validator_sha256": sha256_file(Path(__file__)),
    }
    (OUT / "local_validation.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("   wrote", OUT / "local_validation.json")
    print(f"RESULT: {summary['n_passed']}/{summary['n_checks']} checks passed")
    print("NO R2 EXECUTION was performed and no execution authorization is implied.")
    return 0 if summary["n_passed"] == summary["n_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
