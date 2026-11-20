"""The ALS's NATIVE cue addressing, wrapped for the M1 loop.

The trained ALS was trained in its own cue regime: one cue prototype per
location, with the marker channels clean. The existing codebase states the
consequence plainly -- "A flat one-node feature vector measures 0/8 at
EVERY horizon -- it is the ADDRESSING, not the substrate."

This wrapper adds the two operations the loop needs on top of the V5.1
port (`V51ALSWorkingMemory`), without changing that port:

  codebook_row(cell) -- the FROZEN G3 codebook row for a cell
  decode_state(state)-- the FROZEN G3 ridge decode of a state to a cell

Both read from the G3 selection recorded in
`results/m1_stage3_v51/gates.json`. Nothing is refitted. The wrapper also
carries the read-back's boundary: the codebook is bound to ONE trained
checkpoint and ONE cue protocol, and the result does not generalise to
another checkpoint.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .m1_als_readback import (FROZEN_CHECKPOINT, ReadbackUnavailable,
                              codebook_row, load_g3_readback, ridge_decode)


class NativeALSWorkingMemory:
    """The V5.1 ALS port plus the native addressing the loop drives."""

    def __init__(self, port: Any, readback: Optional[Dict[str, Any]] = None):
        self.port = port
        self.readback = readback if readback is not None else load_g3_readback()
        self.name = getattr(port, "name", "real-als-gnn-ssm")

    # -- native addressing ------------------------------------------------
    def codebook_row(self, cell: Sequence[int]) -> Optional[List[float]]:
        return codebook_row(self.readback, cell)

    def decode_state(self, state: Sequence[float]) -> Dict[str, Any]:
        return ridge_decode(self.readback, state)

    # -- port delegation --------------------------------------------------
    def __getattr__(self, name: str) -> Any:
        return getattr(self.port, name)

    def als_step(self, features: List[float]) -> Dict[str, Any]:
        return self.port.als_step(features)

    def inspect_state(self) -> Dict[str, Any]:
        return self.port.inspect_state()

    def capture(self) -> Dict[str, Any]:
        return self.port.capture()

    def restore(self, handle: Dict[str, Any]) -> None:
        self.port.restore(handle)

    def probe(self, features: List[float]) -> Dict[str, Any]:
        return self.port.probe(features)

    def present_cue(self, cell, row=None) -> None:
        return self.port.present_cue(cell, row)

    def read_back_state(self) -> Optional[List[float]]:
        return self.port.read_back_state()

    def blank_step(self) -> None:
        return self.port.blank_step()


def build_native_als(configuration: str = "CFG-TRAINED",
                     gates_path: Optional[Path] = None,
                     seed: int = 42) -> NativeALSWorkingMemory:
    """The ALS port with the frozen G3 read-back attached.

    The checkpoint is bound BY HASH: a different checkpoint is refused, so
    the run cannot silently use an untrained model -- the failure mode that
    made the V5 run meaningless.

    `seed` selects the substrate's base graph. The default (42) is the
    value every committed run used, so the default is BEHAVIOUR-PRESERVING;
    V6's donor construction passes an explicit source seed so that a donor
    is a genuinely different state rather than a copy of the unit's own.
    """
    from .m1_als_readback import load_g3_readback
    from .v51_als import V51ALSWorkingMemory

    readback = load_g3_readback(gates_path) if gates_path else load_g3_readback()
    port = V51ALSWorkingMemory(
        configuration=configuration,
        checkpoint=FROZEN_CHECKPOINT["checkpoint"],
        require_checkpoint_sha256=FROZEN_CHECKPOINT["sha256"],
        cue_codebook=readback["cue_prototypes"],
        cue_cells=readback["cue_cells"],
        seed=int(seed),
    )
    return NativeALSWorkingMemory(port, readback)
