"""The gradient qualification gate: seven checks, declared before execution.

A nonzero gradient proves that differentiation works, not that the learning
algorithm works, so the gate has seven separate checks and a learning
demonstration is one of them.

Each BPTT arm writes a record in this schema; gradient_gate.py evaluates it.

Schema (all values plain JSON types):
    initial_loss              float | None
    gradient_norms            list[float]        per trial
    gradient_groups           dict[str, float]   e.g. {"input": .., "recurrent": .., "readout": ..}
    gradient_groups_by_stage  list[dict[str, float]]   per-stage per-group norms, so that
                                                      vanishing, explosion and a disconnected
                                                      graph can be told apart
    nonfinite_gradients       int                count of NaN/Inf gradient entries
    losses_over_updates       list[float | None] loss at each update
    baseline_metric           float              untrained-baseline score
    trained_metric            float              score after the updates
    metric_direction          "higher_is_better" | "lower_is_better"
    reproducibility           dict[str, Any]     {"seed": .., "run_a": .., "run_b": .., "identical": bool}
"""
from __future__ import annotations

from typing import Any, Dict, List

CHECKS = [
    "initial_loss_finite",
    "gradient_norm_nonzero",
    "gradient_reachability",
    "gradient_stability",
    "repeated_updates_finite",
    "learning_demonstration",
    "reproducibility",
]


def _finite(x) -> bool:
    try:
        return x is not None and x == x and abs(x) != float("inf")
    except TypeError:
        return False


def evaluate(record: Dict[str, Any]) -> Dict[str, Any]:
    results: Dict[str, Any] = {}

    results["initial_loss_finite"] = bool(_finite(record.get("initial_loss")))

    norms = [g for g in record.get("gradient_norms", []) if _finite(g)]
    results["gradient_norm_nonzero"] = bool(norms) and max(norms) > 0

    groups = record.get("gradient_groups", {}) or {}
    required = record.get("required_gradient_groups", ["input", "recurrent", "readout"])
    results["gradient_reachability"] = bool(groups) and all(
        _finite(groups.get(g)) and groups.get(g, 0) > 0 for g in required)

    # the stage-wise record distinguishes a vanishing gradient (zero at every
    # stage), an explosion (non-finite at some stage) and a disconnected graph
    # (zero everywhere but present in the forward pass)
    stages = record.get("gradient_groups_by_stage", []) or []
    if stages:
        worst = min(float(g.get(k, 0.0)) for g in stages for k in required)
        results["gradient_stage_profile"] = {
            "n_stages": len(stages),
            "min_group_norm_over_stages": worst,
            "all_finite": all(_finite(g.get(k)) for g in stages for k in required),
        }

    results["gradient_stability"] = int(record.get("nonfinite_gradients", 0)) == 0

    losses = record.get("losses_over_updates", [])
    results["repeated_updates_finite"] = bool(losses) and all(_finite(x) for x in losses)

    base, trained = record.get("baseline_metric"), record.get("trained_metric")
    direction = record.get("metric_direction", "lower_is_better")
    if _finite(base) and _finite(trained):
        improved = trained < base if direction == "lower_is_better" else trained > base
    else:
        improved = False
    results["learning_demonstration"] = bool(improved)

    repro = record.get("reproducibility", {}) or {}
    results["reproducibility"] = bool(repro.get("identical"))

    passed = all(results[c] for c in CHECKS)
    return {"checks": results, "n_passed": sum(1 for c in CHECKS if results[c]),
            "n_checks": len(CHECKS), "passed": passed,
            "failed": [c for c in CHECKS if not results[c]]}
