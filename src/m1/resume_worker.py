"""The cross-process resume worker.

`python -m src.m1.resume_worker --checkpoint <path>` restores a checkpoint in
a FRESH PROCESS, continues the episode under the same rules, and prints the
final world hash plus a short summary as JSON.

This is what makes the continuity claim real: the process that resumes shares
no memory with the process that was interrupted — only the checkpoint file.

It is also the attack surface for the contract: if the resumed run needs
anything that was not in the checkpoint, it will diverge from the
uninterrupted twin, and the cross-process test will catch it.
"""

from __future__ import annotations

import argparse
import json
from typing import Any, Dict, List

from .coordinator import Coordinator, LoopConfig
from .environment import GridFetchEnv
from .evaluation import repeated_successful_actions
from .journal import ExecutionJournal
from .persistence import CheckpointStore
from .reference import ReferenceAssociativeMemory, ReferenceWorkingMemory
from .scenario import maybe_inject_obstacle


def resume_from_checkpoint(checkpoint_path: str, max_steps: int = 200) -> Dict[str, Any]:
    """Restore and continue. The only input is the checkpoint file."""
    store = CheckpointStore(str(checkpoint_path).rsplit("\\", 1)[0].rsplit("/", 1)[0])
    checkpoint_id = str(checkpoint_path).replace("\\", "/").rsplit("/", 1)[-1]
    if checkpoint_id.endswith(".json"):
        checkpoint_id = checkpoint_id[:-5]
    checkpoint = store.get(checkpoint_id)

    env = GridFetchEnv(seed=int(checkpoint["env"]["ground_truth"]["seed"]))
    coord = Coordinator(
        env=env,
        working_memory=ReferenceWorkingMemory(),
        associative_memory=ReferenceAssociativeMemory(),
        config=LoopConfig(max_steps=max_steps),
        episode_id=checkpoint["cognitive_state"].get("episode_id", "resumed"),
        reveal_resource_location=bool(
            checkpoint["env"]["ground_truth"].get("reveal_resource_location", True)
        ),
    )
    coord.restore_checkpoint(checkpoint)

    hashes: List[str] = []
    while coord.env.step < coord.config.max_steps:
        if coord.env.objective_complete or coord.env.reported_failure:
            break
        # the same scenario rule the interrupted process was following
        maybe_inject_obstacle(coord)
        coord.step_once()
        hashes.append(coord.env.state_hash())

    return {
        "final_state_hash": coord.env.state_hash(),
        "objective_complete": bool(coord.env.objective_complete),
        "reported_failure": bool(coord.env.reported_failure),
        "steps": coord.env.step,
        "hashes": hashes,
        "journal_entries": len(coord.journal),
        "journal_chain_valid": coord.journal.verify_chain(),
        "repeated_completed_actions": repeated_successful_actions(coord.journal),
        "objective_retained": bool(coord.state.active_objective),
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resume an M1 episode from a checkpoint")
    parser.add_argument("--checkpoint", required=True, help="path to the checkpoint JSON")
    parser.add_argument("--max-steps", type=int, default=200)
    args = parser.parse_args(argv)
    result = resume_from_checkpoint(args.checkpoint, max_steps=args.max_steps)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
