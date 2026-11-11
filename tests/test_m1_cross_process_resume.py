"""The cross-process resume test.

The in-process resume test restores into a fresh coordinator object. This one
kills the episode and resumes it in a genuinely separate PROCESS: the
resuming process shares no memory with the interrupted one — only the
checkpoint file. That is the continuity claim M1 actually needs.

If the resumed run needs anything that was not in the checkpoint, it will
diverge from the uninterrupted twin, and this test catches it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1.coordinator import Coordinator, LoopConfig
from src.m1.environment import GridFetchEnv
from src.m1.experiment import _maybe_inject_obstacle
from src.m1.persistence import CheckpointStore
from src.m1.reference import ReferenceAssociativeMemory, ReferenceWorkingMemory

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _coordinator(seed: int) -> Coordinator:
    return Coordinator(
        env=GridFetchEnv(seed=seed),
        working_memory=ReferenceWorkingMemory(),
        associative_memory=ReferenceAssociativeMemory(),
        config=LoopConfig(),
        episode_id=f"xproc-seed{seed}",
    )


def test_resume_in_a_separate_process_matches_the_uninterrupted_twin(tmp_path):
    seed = 0
    interrupt_after = 6

    # the uninterrupted twin
    twin = _coordinator(seed)
    twin_hashes = []
    while twin.env.step < interrupt_after:
        _maybe_inject_obstacle(twin)
        twin.step_once()
        twin_hashes.append(twin.env.state_hash())
    while twin.env.step < twin.config.max_steps:
        if twin.env.objective_complete or twin.env.reported_failure:
            break
        _maybe_inject_obstacle(twin)
        twin.step_once()
        twin_hashes.append(twin.env.state_hash())

    # the interrupted run: stop at the boundary and checkpoint
    victim = _coordinator(seed)
    victim_hashes = []
    while victim.env.step < interrupt_after:
        _maybe_inject_obstacle(victim)
        victim.step_once()
        victim_hashes.append(victim.env.state_hash())
    store = CheckpointStore(str(tmp_path))
    store.put("xproc", victim.checkpoint())

    # a genuinely separate process resumes it
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.m1.resume_worker",
            "--checkpoint",
            os.path.join(str(tmp_path), "xproc.json"),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    result = json.loads(proc.stdout.strip().splitlines()[-1])

    assert result["objective_complete"], result
    assert result["journal_chain_valid"]
    assert result["objective_retained"]
    assert result["repeated_completed_actions"] == []
    # the resumed trajectory must match the twin's from the interruption on
    tail = twin_hashes[interrupt_after:]
    assert result["hashes"] == tail
    assert result["final_state_hash"] == twin.env.state_hash()
