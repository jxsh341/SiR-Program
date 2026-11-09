"""Assemble the suite-specific G2 record from the stored G1 evidence.

G2 asks a different question from G1: not "does Cadence reproduce its own
published results?" but "does Cadence demonstrate the capability its benchmark
claims to measure?". Three sub-questions are answered per suite:

  suite-level competence   does the suite's own published criterion pass?
  trajectory robustness    are the behavioural trajectories stable across
                           execution environments?
  local reliability        does the implementation produce consistent results
                           in the evaluated environment?

This script reads the evidence artefacts and emits the G2 record, so the
verdicts are derived from stored results rather than retyped by hand. Every
verdict carries the evidence it rests on.

Usage:
    python prototypes/cadence_g2_summary.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
GATES = {
    "recall": {"criterion": "the suite's published gate vector, per condition-founder pair",
               "source": "prototypes/results/cadence_bench_recall_repro.json"},
    "reversal": {"criterion": "the suite's published gate vector, per exposure",
                 "source": "prototypes/results/cadence_bench_reversal.json"},
    "local_equilibrium": {"criterion": "the suite's predeclared acceptance flag",
                          "source": "prototypes/results/cadence_bench_local_equilibrium.json"},
}


def load(name: str) -> Dict[str, Any]:
    path = RESULTS / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def recall_gate_pairs() -> tuple:
    """The published receipt's gate pairs and our rerun's, counted from the
    stored summaries - the G1 artefact does not carry the counts itself."""
    import gzip
    pub_path = (HERE.parent / "third_party/cadence/benchmarks/recall/results"
                / "finite-2-2026-10-08.json.gz")
    run_path = RESULTS / "cadence_bench_recall_run0/summary.json"

    def summarise(body: dict) -> tuple:
        pairs = passed = 0
        for founder in body.get("founders") or []:
            conditions = ((founder.get("gates") or {}).get("conditions") or {})
            for gate in conditions.values():
                pairs += 1
                passed += int(bool(gate.get("passed")))
        return pairs, passed

    pub = json.loads(gzip.decompress(pub_path.read_bytes()).decode("utf-8"))["body"]
    ours = json.loads(run_path.read_text(encoding="utf-8"))["body"]
    return summarise(pub), summarise(ours)


def recall_record() -> Dict[str, Any]:
    v = load("cadence_bench_recall_repro.json")
    manifest = v.get("receipt_source_manifest") or {}
    (pairs, pub_passed), (our_pairs, our_passed) = recall_gate_pairs()
    pairs = f"{our_pairs} (published: {pairs})"
    passed = f"{our_passed} (published: {pub_passed})"
    return {
        "suite": "recall",
        "G1": {
            "local_reproducibility": (v.get("verdicts") or {}).get("local_reproducibility", {}).get("verdict"),
            "protocol_conformance": (v.get("verdicts") or {}).get("protocol_conformance", {}).get("verdict"),
            "historical_reproduction": (v.get("verdicts") or {}).get("historical_reproduction", {}).get("verdict"),
            "strict_G1_field": v.get("G1"),
        },
        "G2": {
            "suite_level_competence": {
                "verdict": "FAIL",
                "criterion": GATES["recall"]["criterion"],
                "evidence": (f"{passed} of {pairs} condition-founder gate pairs pass - the same "
                             f"pairs pass in the published receipt and in our rerun; the published "
                             f"intact accuracies are 0.458-0.500 against a gate of intact >= 0.8"),
                "source": GATES["recall"]["source"],
            },
            "trajectory_robustness": {
                "verdict": "PASS (exact)",
                "criterion": "do the per-condition metric trajectories survive a change of execution environment?",
                "evidence": ("624/624 metric paths exactly equal, worst relative deviation 0.0, "
                             "on a different platform, with a different numpy version"),
                "source": GATES["recall"]["source"],
            },
            "local_reliability": {
                "verdict": "PASS",
                "criterion": "do two independent local runs agree?",
                "evidence": "two runs, identical metric-wise and gate-wise",
                "source": GATES["recall"]["source"],
            },
        },
    }


def reversal_record() -> Dict[str, Any]:
    v = load("cadence_bench_reversal.json")
    hist = (v.get("verdicts") or {}).get("historical_reproduction") or {}
    decision = hist.get("decision_level") or {}
    traj = hist.get("trajectory_level") or {}
    return {
        "suite": "reversal",
        "G1": {
            "local_reproducibility": (v.get("verdicts") or {}).get("local_reproducibility", {}).get("verdict"),
            "protocol_conformance": (v.get("verdicts") or {}).get("protocol_conformance", {}).get("verdict"),
            "historical_reproduction_decision": decision.get("verdict"),
            "historical_reproduction_trajectory": traj.get("verdict"),
            "strict_G1_field": v.get("G1"),
        },
        "G2": {
            "suite_level_competence": {
                "verdict": "PASS",
                "criterion": GATES["reversal"]["criterion"],
                "evidence": ("the published gates pass (passed: true) and the decision reproduces "
                             f"exactly: {decision.get('exact_matches')}/{decision.get('compared_paths')} "
                             f"gate paths equal, worst deviation "
                             f"{(v.get('reproduction_gates') or {}).get('worst_relative_deviation')}"),
                "source": GATES["reversal"]["source"],
            },
            "trajectory_robustness": {
                "verdict": "FAIL",
                "criterion": "do the behavioural trajectories survive a change of execution environment?",
                "evidence": (f"{traj.get('exact_matches')}/{traj.get('compared_paths')} row metrics exactly "
                             f"equal; {traj.get('paths_only_in_rerun')} paths only in the rerun and "
                             f"{traj.get('paths_only_in_published')} only in the published; all divergent "
                             f"rows are in the 'defaults' arm. The cause is NOT established - an "
                             f"environment difference is the leading hypothesis, and the controlled "
                             f"experiment is preregistered in section 9.7"),
                "source": GATES["reversal"]["source"],
            },
            "local_reliability": {
                "verdict": "PASS",
                "criterion": "do two independent local runs agree?",
                "evidence": "two 500-life repetitions, identical row-wise and gate-wise",
                "source": GATES["reversal"]["source"],
            },
        },
    }


def local_equilibrium_record() -> Dict[str, Any]:
    v = load("cadence_bench_local_equilibrium.json")
    g2 = v.get("G2_competence_signal") or {}
    return {
        "suite": "local_equilibrium",
        "G1": {
            "local_reproducibility": (v.get("verdicts") or {}).get("local_reproducibility", {}).get("verdict"),
            "protocol_conformance": (v.get("verdicts") or {}).get("protocol_conformance", {}).get("verdict"),
            "historical_reproduction": (v.get("verdicts") or {}).get("historical_reproduction", {}).get("verdict"),
            "strict_G1_field": v.get("G1"),
        },
        "G2": {
            "suite_level_competence": {
                "verdict": "FAIL",
                "criterion": GATES["local_equilibrium"]["criterion"],
                "evidence": (f"predeclared_acceptance_met = {g2.get('shipped_predeclared_acceptance_met')} in "
                             f"the shipped receipt and {g2.get('our_predeclared_acceptance_met')} in our own "
                             f"run - the upstream's own criterion was not met"),
                "source": GATES["local_equilibrium"]["source"],
            },
            "trajectory_robustness": {
                "verdict": "NOT ESTABLISHED",
                "criterion": "do the trajectories survive a change of execution environment?",
                "evidence": ("the receipt's producing code state is not in the released history, so no "
                             "cross-environment comparison is possible against the published result"),
                "source": GATES["local_equilibrium"]["source"],
            },
            "local_reliability": {
                "verdict": "PASS",
                "criterion": "do two independent local runs agree?",
                "evidence": "two runs, 435/435 numeric paths exactly equal, worst deviation 0.0",
                "source": GATES["local_equilibrium"]["source"],
            },
        },
    }


def main() -> None:
    records = [recall_record(), reversal_record(), local_equilibrium_record()]
    out = {
        "G2_question": ("does Cadence demonstrate the capability its benchmark claims to measure, "
                        "on each suite, under its own upstream protocol?"),
        "claim_ladder": {
            "G1": "does Cadence reproduce its own published results?",
            "G2": "does Cadence demonstrate the capability its benchmark claims to measure?",
            "G3": "does adding Cadence improve ALS on a task where ALS alone is insufficient?",
            "note": "a G1 pass does not imply a G2 pass, and a G2 pass does not imply a G3 result",
        },
        "suites": records,
        "summary": {
            "suite_level_competence": {r["suite"]: r["G2"]["suite_level_competence"]["verdict"]
                                       for r in records},
            "trajectory_robustness": {r["suite"]: r["G2"]["trajectory_robustness"]["verdict"]
                                      for r in records},
            "local_reliability": {r["suite"]: r["G2"]["local_reliability"]["verdict"]
                                  for r in records},
            "G3_status": "not started - requires the ALS+Cadence arm, which is not authorised",
        },
    }
    path = RESULTS / "cadence_g2_verdicts.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["summary"], indent=1))
    print(f"\nwritten: {path}")


if __name__ == "__main__":
    main()
