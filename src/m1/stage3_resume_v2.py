"""Cross-process resume worker for M1 Stage 3 Gate 2 **v2** (V2-F6).

``python -m src.m1.stage3_resume_v2 --checkpoint <path.json> [--max-steps N]``
restores a checkpoint in a FRESH PROCESS, rebuilding the REAL ALS and Icarus
adapters from the checkpoint (not the reference adapters of
``src/m1/resume_worker.py``), continues the episode under the same frozen
scenario rules, and prints one JSON result line.

The process that resumes shares no memory with the interrupted process — only
the checkpoint file. If safe real-substrate recovery cannot be established
(adapters not restorable, env hash mismatch, malformed checkpoint), the result
carries ``recovery_established: false`` and the runner must classify the unit
EXCLUDED/INCOMPLETE — never as a successful resume.

``resume_from_checkpoint_v2`` is the injectable core: tests pass fake
``factories`` (no real substrate load, no acquisition). ``main`` builds the real
factories and is used only by the authorized execution.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from src.m1.stage3_matrix_v2 import json_revive  # noqa: E402


def resume_from_checkpoint_v2(checkpoint: Dict[str, Any], factories: Dict[str, Any],
                              max_steps: int = 200) -> Dict[str, Any]:
    """Rebuild env + adapters from a checkpoint and resume. Injectable factories:
    ``env(seed, reveal, impossible, canonical)``, ``als(seed)``, ``icarus()``."""
    from src.m1.coordinator import Coordinator, LoopConfig
    from src.m1.evaluation import repeated_successful_actions
    from src.m1.experiment import _run_loop  # frozen driver (V2-F8 reuse)

    meta = checkpoint.get("runner_meta", {})
    env_gt = checkpoint["env"]["ground_truth"]
    env = factories["env"](seed=int(env_gt["seed"]),
                           reveal=bool(env_gt.get("reveal_resource_location", True)),
                           impossible=bool(env_gt.get("impossible", False)),
                           canonical=meta.get("canonical"))
    want_wm = checkpoint.get("working_memory") is not None
    want_am = checkpoint.get("associative_memory") is not None
    wm = factories["als"](seed=int(meta.get("als_seed") or 0)) if want_wm else None
    am = factories["icarus"]() if want_am else None
    coord = Coordinator(env=env, working_memory=wm, associative_memory=am,
                        config=LoopConfig(max_steps=int(max_steps)),
                        episode_id=meta.get("episode_id", checkpoint["cognitive_state"].get("episode_id", "resumed")),
                        reveal_resource_location=bool(env_gt.get("reveal_resource_location", True)))
    restore_error = None
    try:
        coord.restore_checkpoint(checkpoint)  # restores env + wm.restore + am.restore
    except Exception as exc:
        restore_error = f"{type(exc).__name__}: {exc}"
    # recovery is established only if the restore succeeded, both adapters were
    # present, and the rebuilt env reproduces the checkpointed world hash
    gt = checkpoint.get("env", {}).get("ground_truth", {})
    expected = hashlib.sha256(json.dumps(gt, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    env_matches = restore_error is None and env.state_hash() == expected
    wm_restored = bool(checkpoint.get("working_memory")) and wm is not None and restore_error is None
    am_restored = bool(checkpoint.get("associative_memory")) and restore_error is None
    recovery_established = bool(env_matches and wm_restored and am_restored)
    if not recovery_established:
        # fail closed: the runner classifies the unit EXCLUDED, never a resume
        return {"final_state_hash": env.state_hash(), "objective_complete": False,
                "reported_failure": False, "steps": env.step, "hashes": [],
                "journal_entries": len(coord.journal),
                "journal_chain_valid": coord.journal.verify_chain(),
                "repeated_completed_actions": [], "objective_retained": False,
                "recovery_established": False, "env_matches_checkpoint": env_matches,
                "restore_error": restore_error}
    hashes = _run_loop(coord, obstacle=True)  # frozen loop + scenario.maybe_inject_obstacle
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
        "recovery_established": recovery_established,
        "env_matches_checkpoint": env_matches,
    }


def _real_factories() -> Dict[str, Any]:
    from src.m1.real_als import RealALSWorkingMemory
    from src.m1.real_icarus import (RealIcarusAssociativeMemory, characterized_drive_bodies,
                                    load_cue_populations)
    from src.m1.environment import GridFetchEnv

    drive = tuple(characterized_drive_bodies())
    pops = load_cue_populations()

    def make_icarus():
        return RealIcarusAssociativeMemory(cue_populations=pops, drive_body_ids=drive)

    def make_als(seed):
        return RealALSWorkingMemory(seed=int(seed))

    def make_env(seed, reveal, impossible=False, canonical=None):
        return GridFetchEnv(seed=int(seed), reveal_resource_location=bool(reveal),
                            impossible=bool(impossible), canonical_resource_location=canonical)

    return {"icarus": make_icarus, "als": make_als, "env": make_env}


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description="Resume an M1 Stage 3 v2 episode from a checkpoint "
                                             "(real ALS + Icarus adapters) in a fresh process")
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--max-steps", type=int, default=200)
    args = ap.parse_args(argv)
    raw = json.loads(Path(args.checkpoint).read_text(encoding="utf-8"))
    checkpoint = json_revive(raw)
    result = resume_from_checkpoint_v2(checkpoint, _real_factories(), max_steps=args.max_steps)
    print(json.dumps(result, sort_keys=True))
    return 0 if result.get("recovery_established") else 2


if __name__ == "__main__":
    raise SystemExit(main())
