"""The independent scorer and the learning-verification probe (CTR-EVAL-1).

The scorer reads **environment ground truth and the journal only**. It never
reads the coordinator's beliefs, its summaries, or any subsystem internals — so
a system cannot pass by producing plausible explanations.

The learning probe implements the rule the B3 review imposed on us: an update
is only "learning" if a behavioural probe shows a change. `verify_learning`
compares a pre-update probe with a post-update probe and returns an explicit
verdict, including the `learning_not_verified` case.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence

from .environment import GridFetchEnv
from .journal import ExecutionJournal


def score_episode(env: GridFetchEnv, journal: ExecutionJournal) -> Dict[str, Any]:
    """Ground-truth score of one episode."""
    gt = env.ground_truth()
    events = env.event_log()
    picks = [e for e in events if e.get("kind") == "pick"]
    moves = [e for e in events if e.get("kind") == "move"]
    errors = [e for e in events if e.get("kind") == "error"]
    obstacle_injections = [e for e in events if e.get("kind") == "obstacle_injected"]
    perturbations = [e for e in events if e.get("kind") == "perturbation"]

    picked_items = [e.get("item") for e in picks]
    return {
        "objective_complete": bool(gt["objective_complete"]),
        "reported_failure": bool(gt["reported_failure"]),
        "steps": int(gt["step"]),
        "final_inventory": list(gt["inventory"]),
        "picked_items": picked_items,
        "n_moves": len(moves),
        "n_errors": len(errors),
        "error_codes": [e.get("code") for e in errors],
        "n_obstacle_injections": len(obstacle_injections),
        "n_perturbations": len(perturbations),
        "delivered": bool(gt["objective_complete"]),
        "state_hash": env.state_hash(),
        "journal_entries": len(journal),
        "journal_chain_valid": journal.verify_chain(),
        "replans": len([e for e in journal if e.kind == "plan"]) - 1,
    }


def verify_learning(pre_probe: Dict[str, Any], post_probe: Dict[str, Any]) -> Dict[str, Any]:
    """CTR-EVAL-1: did the update actually change the behaviour?

    An update that leaves the probe unchanged is reported as
    `learning_not_verified` — never as successful adaptation.
    """
    changed = pre_probe != post_probe
    return {
        "behaviour_changed": bool(changed),
        "status": "learning_verified" if changed else "learning_not_verified",
        "pre_probe": pre_probe,
        "post_probe": post_probe,
    }


def resumed_equivalent(
    uninterrupted_hashes: Sequence[str],
    resumed_hashes: Sequence[str],
) -> Dict[str, Any]:
    """Criterion E: is the resumed trajectory identical to the uninterrupted one?"""
    a = list(uninterrupted_hashes)
    b = list(resumed_hashes)
    prefix_match = b[: len(a)] == a[: len(b)] if b else False
    return {
        "identical": a == b,
        "prefix_match": prefix_match,
        "uninterrupted": a,
        "resumed": b,
        "n_uninterrupted": len(a),
        "n_resumed": len(b),
    }


def repeated_successful_actions(journal: ExecutionJournal) -> List[Dict[str, Any]]:
    """State-changing actions that succeeded more than once — the 'no repeated
    completed action' check.

    Only the ops that *complete* something count: re-picking the key,
    re-opening the door, re-delivering the resource. Moving east twice in a
    row is a legitimate plan, not a repeated completed action.
    """
    completing = {"pick", "use_key", "deliver"}
    seen: Dict[str, int] = {}
    repeats: List[Dict[str, Any]] = []
    for entry in journal.of_kind("action_result"):
        if not entry.payload.get("ok"):
            continue
        action = entry.payload.get("action", {})
        if action.get("op") not in completing:
            continue
        # The position matters: picking the key and picking the resource are
        # different completed actions even though the op is the same.
        key = json.dumps(
            {"op": action.get("op"), "position": entry.payload.get("position")},
            sort_keys=True,
        )
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            repeats.append({"action": action, "count": seen[key], "step": entry.seq})
    return repeats
