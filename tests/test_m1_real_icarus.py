"""Tests for the REAL Icarus port.

These are opt-in: the real substrate is slow (each trial is a 1000 ms
simulation over ~40k neurons), so they only run when `M1_REAL_TESTS=1` is set
and the snapshot is present. Without that flag they are skipped, not silently
passed.

The real Icarus API lives in the Icarus repository, which is outside this
project directory. The port reaches it read-only, exactly like
`src/integration/icarus_real.py` does.
"""

from __future__ import annotations

import os

import pytest

from src.m1.real_icarus import RealIcarusAssociativeMemory, load_cue_populations

REAL = os.environ.get("M1_REAL_TESTS") == "1"

pytestmark = pytest.mark.skipif(
    not REAL, reason="set M1_REAL_TESTS=1 to exercise the real Icarus substrate"
)


def _snapshot_present() -> bool:
    from src.m1.real_icarus import DEFAULT_RUN, ICARUS_REPO

    return (
        ICARUS_REPO
        / "data/processed/neuprint_snapshots"
        / DEFAULT_RUN
        / "connectivity_matrix_signed.npz"
    ).exists()


def test_real_port_acquires_and_retrieves():
    if not _snapshot_present():
        pytest.skip("the Icarus snapshot is not present")
    populations = load_cue_populations()
    cue = sorted(populations)[0]
    memory = RealIcarusAssociativeMemory(
        cue_populations={cue: populations[cue]},
        n_trials=2,
        seed_base=3_300_000,
    )
    pre = memory.probe(cue)
    acquired = memory.acquire(
        cue=cue, drive={"value": "test", "kind": "test"}, n_trials=2, seed_base=3_300_000
    )
    post = memory.probe(cue)
    assert acquired["id"].startswith("assoc_")
    assert acquired["footprint_sha256"]
    # the contract's own requirement: a probe before and after an update must
    # differ for the update to count as learning
    assert pre != post, "the real substrate probe did not change after acquisition"
    retrieval = memory.present_cue(cue)
    assert retrieval.source == "real-icarus-v1.1.0"


def test_real_port_rejects_an_unmapped_cue():
    memory = RealIcarusAssociativeMemory(cue_populations={})
    with pytest.raises(KeyError):
        memory.probe("no_such_cue")
