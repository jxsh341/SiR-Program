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


#: The content a read-back's identity is computed OVER. This is ONE
#: projection, used by the gate, the executor and the analysis, because the
#: F-AM-2 defect was two components hashing different projections of the
#: same thing and calling both of them "the identity".
CANONICAL_READBACK_FIELDS = (
    "candidate", "config", "delay", "threshold", "decoder",
    "cue_prototypes", "cue_cells",
)


def canonical_readback_identity(readback: Any) -> Optional[str]:
    """THE canonical identity of a read-back, computed on what is USED.

    Two identities already existed and they do not agree:
    `load_g3_readback` hashed the decoder WEIGHTS, while
    `g2g3_gate.resolve_readback` hashed the raw SELECTION -- in which
    `cue_cells` is absent, because the record keeps the cells inside the
    decoder. Comparing those two values would refuse a CORRECT execution,
    and making one side copy the other would be self-certification.

    This function is the third thing, and the only one either side should
    now compare: the identity of the read-back as it is actually applied.
    `cue_cells` falls back to the decoder's own cells, because that is a
    difference in the RECORD's shape, not in the read-back. Every `*_sha256`
    field is excluded by construction -- a hash may not contain itself, so
    recording this value inside the read-back cannot change it.

    Returns None when there is no decoder to identify: an absent identity
    is NOT "any identity", and callers must refuse rather than compare
    None with None and call it a match.
    """
    if not isinstance(readback, dict) or not readback.get("decoder"):
        return None
    payload = {k: readback.get(k) for k in CANONICAL_READBACK_FIELDS}
    if not payload["cue_cells"]:
        payload["cue_cells"] = (readback["decoder"] or {}).get("cells") or []
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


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
    out = {
        "candidate": selected.get("candidate"),
        "config": selected.get("config"),
        "delay": int(selected.get("delay", 6)),
        # The threshold is part of the read-back's identity. Dropping it
        # here was why the loader and the gate could never compute the same
        # identity for the same read-back.
        "threshold": selected.get("threshold"),
        "cue_prototypes": [list(map(float, r)) for r in prototypes],
        "cue_cells": [list(map(int, c)) for c in cells],
        "decoder": decoder,
        "decoder_sha256": hashlib.sha256(
            json.dumps(decoder, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "checkpoint_sha256": FROZEN_CHECKPOINT["sha256"],
    }
    # The identity is computed over the CONTENT, with every *_sha256 field
    # excluded, so recording it inside the read-back cannot change it.
    out["readback_identity_sha256"] = canonical_readback_identity(out)
    return out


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
        # The identity of the read-back this decode was ACTUALLY
        # performed with -- measured, not declared by a caller.
        "readback_identity_sha256": readback.get("readback_identity_sha256"),
    }
