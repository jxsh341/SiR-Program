"""The ICA-M1-1 location-to-neural-cue mapping, integrated into Hybrid.

PROVENANCE (do not reconstruct from memory — these are read from the Icarus
deliverable):

- Icarus repo `fly-cognition`, commit `8a757c7` ("ICA-M1-1 complete"),
  working tree clean; zero changes under `fly/` (learning rule, stability
  guard, `RETRIEVAL_HZ = 41.5`, and the GNG521 protocol all untouched).
- Cue identities: `scripts/ica_m1_experiment.py` lines 34–37:
      "L_A": ("GNG521", (15957, 16327))
      "L_B": ("GNG491", (14094,))
      "L_C": ("GNG557", (12595,))
      "L_D": ("GNG610", (128102,))
- Evidence: `results/ica_m1/separability.json` (pairwise cosine/Jaccard = 0.0;
  within-cue cos >= 0.9991; all four location cues innately SILENT at MN9_L,
  0.0 Hz; unrelated-cue controls U1 innate 72–79 Hz, U2 silent) and
  `results/ica_m1/association.json` (n=1: acquire L_A -> 25-edge footprint
  sha 43313db60de5..., cue-only retrieval 84.0 Hz >= 41.5, wrong cue L_B
  0.0 Hz, 5 blank trials weight-hash unchanged).
- Drive: `sugar_R` = 17 bodies, 200 Hz, slot 2. Readout: MN9_L = 10331.
  Frozen retrieval threshold: 41.5 Hz.

MAPPING SEMANTICS (preserved from the Icarus audit, docs/
ICA_M1_LOCATION_ENCODING_AUDIT.md section 4):

- The mapping `location_id -> cue body_ids` is CALLER-SIDE metadata; the
  Icarus registry keys associations by the cue tuple, and `present_cue`
  returns the association ids whose cue matches, so a returned id maps back
  to a location. Hybrid keeps the forward mapping here.
- DETERMINISTIC: the same grid cell always resolves to the same location id
  and therefore the same cue. Explicit and inspectable: `mapping_table()`.
- SINGLE-READOUT LIMITATION (preserved): there is ONE MN9_L readout. The
  readout signals "retrieved / not retrieved"; it does NOT encode which
  location. Location identity is carried by the cue/association identity,
  never by the readout. `retrieve_location` therefore reports the location
  from the cue/association id and the readout separately.
- SCOPE: n=1 exploratory acquisition evidence pending the reviewed (not
  executed) n=8 protocol. This mapping is NOT evidence of replicated
  acquisition, general spatial cognition, episodic memory or reasoning.
"""

from __future__ import annotations

import hashlib
from typing import Dict, List, Tuple

MAPPING_ID = "ICA-M1-1"
MAPPING_VERSION = "8a757c7"  # Icarus deliverable commit
ICARUS_API = "fly/api.py v1.1.0"
RETRIEVAL_THRESHOLD_HZ = 41.5  # frozen MN9_L threshold (RETRIEVAL_HZ)
READOUT_BODY_ID = 10331  # MN9_L

# location_id -> (grn_name, body_ids) — verbatim from
# fly-cognition scripts/ica_m1_experiment.py:34-37 at commit 8a757c7.
LOCATION_CUES: Dict[str, Tuple[str, Tuple[int, ...]]] = {
    "L_A": ("GNG521", (15957, 16327)),
    "L_B": ("GNG491", (14094,)),
    "L_C": ("GNG557", (12595,)),
    "L_D": ("GNG610", (128102,)),
}

# Innate MN9_L activity of each location cue on the PRISTINE substrate,
# measured by Icarus Phase B (results/ica_m1/separability.json: mn9_hz = 0.0
# for all four, 3 seeds each). Used to discriminate innate activity from
# associative retrieval: a readout at or below the innate baseline is NOT
# evidence of retrieval, however high the unrelated-cue controls run (U1
# showed innate 72-79 Hz is possible for NON-location cues).
INNATE_MN9_HZ: Dict[str, float] = {k: 0.0 for k in LOCATION_CUES}

LOCATION_IDS: Tuple[str, ...] = tuple(sorted(LOCATION_CUES))

#: Canonical cell per location id — introduced by the Stage 3 Gate 2 v2
#: protocol (M1-STAGE3-GATE2 v2.0.0).
#:
#: The cue -> cell step must be EXACT: a T2 session that retrieves a location
#: association has to turn the retrieved location id into the cell the
#: resource occupies. The forward mapping (cell -> id) is a hash onto four
#: gate-passing populations and is therefore many-to-one, so the reverse step
#: cannot be a hash inversion. Each canonical cell below is a reachable
#: lower-half cell whose hash already resolves to its own location id, so the
#: forward and reverse mappings agree by construction (asserted by
#: ``canonical_cell_for_location``).
#:
#: Scope: the canonical cell is protocol furniture for the GridFetch task
#: family, not a claim about spatial cognition or about Icarus.
CANONICAL_CELLS: Dict[str, Tuple[int, int]] = {
    "L_A": (3, 4),
    "L_B": (4, 4),
    "L_C": (3, 5),
    "L_D": (1, 5),
}


def canonical_cell_for_location(location_id: str) -> Tuple[int, int]:
    """The canonical grid cell of a location id (the reverse of the hash map).

    Raises for unknown ids and asserts that the forward hash mapping agrees,
    so a change to either mapping can never silently desynchronise them.
    """
    if location_id not in CANONICAL_CELLS:
        raise KeyError(
            f"unknown location id {location_id!r}; known: {list(CANONICAL_CELLS)}"
        )
    cell = CANONICAL_CELLS[location_id]
    if location_id_for_cell(*cell) != location_id:
        raise AssertionError(
            f"canonical cell {cell} of {location_id} does not hash back to it "
            f"(hash maps it to {location_id_for_cell(*cell)})"
        )
    return cell


def cue_for_location(location_id: str) -> Tuple[int, ...]:
    """The neural cue body ids for a location id. Raises on unknown ids so a
    collision or typo can never silently resolve to a different cue."""
    if location_id not in LOCATION_CUES:
        raise KeyError(
            f"unknown location id {location_id!r}; known: {list(LOCATION_CUES)}"
        )
    return LOCATION_CUES[location_id][1]


def grn_for_location(location_id: str) -> str:
    return LOCATION_CUES[location_id][0]


def location_id_for_cell(x: int, y: int) -> str:
    """Deterministic environmental location identity for a grid cell.

    Stable sha256 over the cell coordinates, folded onto the four
    gate-passing cue populations — the mapping Icarus's Phase A audit
    proposed ("grid cell (x,y) -> hash to one of the gate-passing cue
    populations"). Same cell -> same location id -> same cue, always.
    """
    h = hashlib.sha256(f"{int(x)},{int(y)}".encode("utf-8")).hexdigest()
    return LOCATION_IDS[int(h, 16) % len(LOCATION_IDS)]


def mapping_table() -> List[Dict[str, object]]:
    """The explicit, inspectable mapping (with provenance)."""
    return [
        {
            "location_id": loc,
            "grn": LOCATION_CUES[loc][0],
            "cue_body_ids": list(LOCATION_CUES[loc][1]),
            "innate_mn9_hz": INNATE_MN9_HZ[loc],
            "mapping_id": MAPPING_ID,
            "mapping_version": MAPPING_VERSION,
            "source": "fly-cognition@8a757c7 scripts/ica_m1_experiment.py:34-37",
        }
        for loc in LOCATION_IDS
    ]


def is_retrieval(readout_hz: float, location_id: str, association_registered: bool) -> bool:
    """The frozen criterion, applied only in the conditions for which it was
    established: readout >= 41.5 Hz AND an association registered for THIS
    cue AND the readout above the cue's innate MN9_L baseline.

    An elevated MN9_L response alone is never treated as proof of a retrieved
    location association (the U1 unrelated-cue control showed innate
    72-79 Hz is possible for non-location cues).
    """
    return bool(
        readout_hz >= RETRIEVAL_THRESHOLD_HZ
        and association_registered
        and readout_hz > INNATE_MN9_HZ.get(location_id, 0.0)
    )
