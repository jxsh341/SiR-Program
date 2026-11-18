"""The FROZEN G3 ALS read-back: cue codebook, ridge decoder, cell list.

The ALS's trained checkpoint was trained in its OWN cue regime. A flat
one-node feature vector measures 0/8 at EVERY horizon -- the existing
codebase says so explicitly (`v51_als.py`, `_cue_env`). The only addressing
that works is the ALS's NATIVE one: one cue prototype per location, with
the marker channels clean, decoded by the ALS's own
`state_content.ridge_decode_cv_multiclass` over the delivered trained
checkpoint.

This module loads that read-back from the FROZEN G3 selection recorded in
`results/m1_stage3_v51/gates.json`, so the encode and the decode use the
SAME codebook and cannot drift apart. Nothing is refitted here.

THE BOUNDARY: the codebook is bound to ONE trained checkpoint and ONE cue
protocol. The result does not generalise to another checkpoint, and it does
not show that the ALS can carry an arbitrary code.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[2]
GATES_PATH = ROOT / "results" / "m1_stage3_v51" / "gates.json"

FROZEN_CHECKPOINT = {
    "checkpoint": (Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
                   / "results" / "base" / "seed_000" / "checkpoint.pt"),
    "sha256": "75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483",
}


class ReadbackUnavailable(RuntimeError):
    """Raised when the frozen G3 read-back cannot be loaded. Never faked."""


def load_g3_readback(gates_path: Path = GATES_PATH) -> Dict[str, Any]:
    """The G3-selected read-back: prototypes, decoder, cells, delay."""
    if not gates_path.is_file():
        raise ReadbackUnavailable(f"G3 gates not found: {gates_path}")
    gates = json.loads(gates_path.read_text(encoding="utf-8"))
    selected = None
    for r in gates.get("results", []):
        if r.get("id") == "G3":
            selected = (r.get("evidence") or {}).get("selected")
    if not selected:
        raise ReadbackUnavailable("G3 recorded no selected read-back")
    if selected.get("config") != "CFG-TRAINED":
        raise ReadbackUnavailable(
            f"the G3 selection is {selected.get('config')!r}, not the trained "
            "checkpoint configuration")
    decoder = selected.get("decoder")
    prototypes = selected.get("cue_prototypes")
    cells = (decoder or {}).get("cells")
    if not decoder or not prototypes or not cells:
        raise ReadbackUnavailable(
            "the G3 selection carries no decoder / cue prototypes / cells")
    return {
        "candidate": selected.get("candidate"),
        "config": selected.get("config"),
        "delay": int(selected.get("delay", 6)),
        "cue_prototypes": [list(map(float, r)) for r in prototypes],
        "cue_cells": [list(map(int, c)) for c in cells],
        "decoder": decoder,
        "decoder_sha256": hashlib.sha256(
            json.dumps(decoder, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "checkpoint_sha256": FROZEN_CHECKPOINT["sha256"],
    }


def codebook_row(readback: Dict[str, Any], cell: Sequence[int]) -> Optional[List[float]]:
    """The cue prototype for a cell, from the FROZEN codebook."""
    target = (int(cell[0]), int(cell[1]))
    protos = readback.get("cue_prototypes") or []
    cells = readback.get("cue_cells") or []
    for i, c in enumerate(cells):
        if (int(c[0]), int(c[1])) == target and i < len(protos):
            return list(protos[i])
    return None


def ridge_decode(readback: Dict[str, Any], state: Sequence[float]) -> Dict[str, Any]:
    """Decode a state to a cell with the FROZEN G3 decoder.

    This uses the ALS's OWN decode path -- `RidgeCellDecoder` in
    `v51_als.py`, which is the C4 read-back G3 fitted and validated: a ridge
    regression of the POOLED ALS state onto one-hot location targets, one
    column per calibration cell, decoded by argmax.

    The decoder is APPLIED here; it is NOT refitted. A hand-rolled decode
    would be a different decoder, and the G3 selection is bound to this
    one by its recorded hash.
    """
    from .v51_als import RidgeCellDecoder

    dec = readback.get("decoder") or {}
    if not dec.get("W"):
        raise ReadbackUnavailable("the frozen decoder is incomplete")
    decoder = RidgeCellDecoder.from_dict(dec)
    out = decoder.predict(list(state))
    return {
        "cell": out.get("value"),
        "margin": out.get("margin"),
        "class_index": out.get("class_index"),
        "score": out.get("score"),
        "decoder_sha256": readback.get("decoder_sha256"),
    }
