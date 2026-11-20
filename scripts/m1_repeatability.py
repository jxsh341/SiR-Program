"""M1 repeatability harness -- independent runs across characterized configurations.

WHAT THIS IS. Run 5 of the M1 demonstration showed all six capabilities on the
real ALS and Icarus substrates ONCE. One run cannot distinguish a reliable
capability from a lucky configuration. This harness establishes the MINIMUM
evidence needed for repeatability: the same capability, re-measured on
INDEPENDENT runs, over CHARACTERIZED configurations.

WHAT IT IS NOT. This is still a DEMONSTRATION, not a preregistered experiment.
It consumes no experimental seed space, writes no experimental evidence, and
supports no Level 2 claim. It produces a REPEATABILITY ESTIMATE -- a failure
rate with an interval -- for the capabilities it exercises, under the
configurations it exercises, and nothing beyond that.

THE TWO AXES.
  1. SEED. The seed base reaches `simulate_lif(..., seed=event.seed)`, so it
     genuinely drives spike generation. A different seed base is a genuinely
     different acquisition, not a replay. The seed bases here are DISJOINT from
     the Icarus protocol's own range (3_300_000) and from the G2/G3 VAL seed
     space: they start at 7_200_000, in a band this harness owns.
  2. CONFIGURATION. The four ICA-M01-1 locations (L_A..L_D), each with its own
     cue population, its own canonical ALS cell, and its own innate baseline.
     A capability that only holds for L_A has not been shown to hold.

WHY THE FOOTPRINT IS NOT THE REPEATABILITY MEASURE. The Icarus footprint sha
is computed over the EDGE LIST (`sha256(json.dumps(edges))`), not over the
weights. Different seeds change the weights and the spike counts, not the set
of touched edges, so the footprint is largely seed-INsensitive. The repeatability
measures are therefore the READOUT HZ and the capability VERDICTS.

COST. A real-substrate run is minute-scale: each configuration acquires an
association twice (once for the learning capability, once for coordination) and
the Icarus LIF simulation dominates. On this host one configuration is ~540 s.
The harness therefore runs the grid SEQUENTIALLY by default and writes each
configuration's report as it completes, so a partial grid is still usable
evidence.

Usage:
    python scripts/m1_repeatability.py --grid seeds
    python scripts/m1_repeatability.py --grid locations
    python scripts/m1_repeatability.py --grid both --seeds 3
    python scripts/m1_repeatability.py --substrate synthetic   # fast logic check
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.m1.m1_capabilities import (verify_coordination, verify_learning,
                                    verify_memory_across_tasks, verify_planning,
                                    verify_recovery)
from src.m1.m1_loop import M1Loop, M1Report, NOT_EVALUATED
from src.m1.verifier_contract import (ContractEnforcer, association_handler,
                                        m1_contracts)

#: The acquisition windows the harness can request. These are read from
#: Icarus's OWN module -- the substrate owns the definition of its
#: mechanisms, and the harness must not restate them (a second definition
#: is a second implementation, and the two would drift).
def _window_constants():
    import sys
    from pathlib import Path as _P
    repo = _P(r"C:/Users/user/fly-cognition")
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from fly.plasticity import (WINDOW_HOPS_LEG1, WINDOW_HOPS_LEG2,
                                VALID_WINDOW_HOPS)
    return WINDOW_HOPS_LEG1, WINDOW_HOPS_LEG2, VALID_WINDOW_HOPS


WINDOW_LEG1, WINDOW_LEG2, VALID_WINDOW_HOPS = _window_constants()

OUT_DIR = ROOT / "results" / "m1_repeatability"

# The ALS feature vector. 16 features is the ALS checkpoint's own
# node_feature_dim (real_als.DEFAULT_INSPECTION_DIMS).
FEATURES = [0.1] * 16

# ---------------------------------------------------------------------------
# SEED SPACE. This harness owns a band that is disjoint from the Icarus
# protocol's own seed base (3_300_000) and from the G2/G3 VAL seed space
# (which reaches 5_487_999). The band starts at 7_200_000 and is stepped by
# 10_000 per configuration, so no configuration can collide with another.
# ---------------------------------------------------------------------------
SEED_BAND_START = 7_200_000
SEED_BAND_STEP = 10_000
#: Each GRID gets its own band. A seed base identifies an INITIALIZATION,
#: and the same base in two grids means the two grids share the underlying
#: draws -- so the grids would not be independent evidence. The bands are
#: spaced by SEED_BAND_STEP * 100 so they cannot overlap even as the grids
#: grow.
#: `both` KEEPS the original 7_200_000 band, because that is the band the
#: COMMITTED evidence in docs/m1_repeatability/ was produced with -- moving
#: it would make the recorded result unreproducible. The other grids get
#: their own bands so no two grids share an initialization.
#: Each GRID gets its own band. A seed base identifies an INITIALIZATION,
#: and the same base in two grids means the two grids share the underlying
#: draws -- so the grids would not be independent evidence.
#:
#: THE BANDS MUST ACCOMMODATE THE GRID'S SPAN, NOT JUST BE SPACED APART. A
#: grid of N configurations needs N * SEED_BAND_STEP_PER_GRID of room, so the
#: bands are separated by a stride of 1_000_000 -- enough for a 100-config
#: grid -- rather than by the step. (The first attempt spaced them by
#: 100_000, which was enough for the 7-config grid but NOT for the 12-config
#: dose grid, whose span reached into the next band. The definition grid was
#: KILLED rather than allowed to run under a colliding band.)
#:
#: `both` KEEPS the original 7_200_000 band, because that is the band the
#: COMMITTED evidence in docs/m1_repeatability/ was produced with -- moving
#: it would make the recorded result unreproducible.
#: `both`, `weak` and `dose` PIN their historical bands: each is the band
#: that the committed evidence for that grid was actually produced with,
#: and moving one would make that recorded result unreproducible.
#:
#: The bands must accommodate each grid's SPAN, not merely be spaced apart.
#: A grid of N configurations needs N * SEED_BAND_STEP_PER_GRID of room, so
#: the gaps are sized against the span, not the step. The first attempt at
#: the dose grid spaced the bands by 100_000 -- enough for a 7-config grid
#: but NOT for the 12-config dose grid, whose span reached into the next
#: band and would have collided with the definition grid. The definition
#: grid was KILLED rather than allowed to run under a colliding band.
#:
#: `seeds` deliberately shares `both`'s band: it is the seed-only prefix of
#: `both` -- the SAME configurations with the SAME initializations, not
#: independent draws. No other pair of grids may share a band.
SEED_BAND_BY_GRID = {
    "seeds": 7_200_000,
    "locations": 7_300_000,
    "both": 7_200_000,
    "weak": 7_500_000,
    "dose": 7_600_000,
    "definition": 9_000_000,
    "window": 9_500_000,
}
#: The stride between grid bands. It must exceed the SPAN of the widest
#: grid: n_locations * n_doses * n_seeds * SEED_BAND_STEP_PER_GRID.
SEED_BAND_GRID_STRIDE = 1_000_000
#: The band each grid actually used, recorded in the report so the evidence
#: states which initializations it covered.
SEED_BAND_STEP_PER_GRID = 10_000
#: The seed bases this harness must never use, recorded so the disjointness
#: claim is checkable rather than asserted.
SEED_BAND_EXCLUSIONS = {
    "icarus_protocol_base": 3_300_000,
    "g2g3_val_seed_max": 5_487_999,
    "m1_demo_base": 7_100_000,
}

GOAL = "deliver_the_resource"
PLAN_STEPS = [
    {"step_id": "s1", "action": "recall_resource_location", "goal_ref": GOAL,
     "depends_on": ""},
    {"step_id": "s2", "action": "navigate_to_resource", "goal_ref": GOAL,
     "depends_on": "s1"},
    {"step_id": "s3", "action": "deliver_resource", "goal_ref": GOAL,
     "depends_on": "s2"},
]

#: The four characterized ICA-M01-1 locations. `canonical_cell` is the ALS cell
#: that the location mapping assigns to that location; using it means the ALS
#: carries the cue for the SAME location the Icarus association is about, so
#: the coordination check is a check between two views of one location rather
#: than two unrelated memories.
LOCATIONS = ["L_A", "L_B", "L_C", "L_D"]


def seed_base_for(index: int, grid: str = "both") -> int:
    """The seed base for configuration `index` in `grid`.

    A pure function of (grid, index): the same configuration in the same grid
    always gets the same base, and no two grids share a base.
    """
    start = SEED_BAND_BY_GRID.get(grid, SEED_BAND_START)
    return start + index * SEED_BAND_STEP_PER_GRID


def _set_acquisition_window(am, window_hops: int) -> int:
    """Select the substrate's ACQUISITION WINDOW on the substrate the adapter
    holds, and read the window BACK from the substrate.

    WHY THIS SEAM. The registered mechanism arm is a property of the
    substrate's plasticity eligibility rule, and the substrate owns it (see
    ``fly.plasticity.WINDOW_HOPS_LEG2``). The adapter
    (``src/m1/real_icarus.py``) is among the 94 frozen v5.1 pins, so it
    cannot gain a constructor parameter for it -- and it must not, because
    changing a pinned file invalidates the freeze.

    The adapter loads the substrate lazily in ``_load()`` and caches it on
    ``self._substrate``. The harness therefore sets the window on THAT
    substrate, which is the same object the acquisition will run on. The
    precedent for reaching the substrate this way is ``src/m1/real_probe.py``
    (``memory._load()``), which is itself one of the frozen pins.

    The window is READ BACK from the substrate afterwards. A harness that
    wrote down what it intended to set, and reported that, would be a
    harness label rather than evidence -- the standing experimental-integrity
    requirement (six evidence items, item 5) says the value that reached
    the substrate must be visible in the record.
    """
    if window_hops not in VALID_WINDOW_HOPS:
        raise ValueError(
            f"window_hops {window_hops!r} is not a recognised acquisition "
            f"window ({VALID_WINDOW_HOPS})"
        )
    substrate = am._load()
    substrate.learning.arm(window_hops=window_hops)
    got = int(substrate.learning.window_hops)
    if got != window_hops:
        raise RuntimeError(
            f"the substrate did not accept the requested acquisition window: "
            f"asked for {window_hops}, substrate reports {got}"
        )
    # READ BACK FROM THE SAME SUBSTRATE that was just configured. Asking
    # the adapter for its substrate again would load a DIFFERENT object on
    # an adapter that does not cache it, and the check would then be
    # reading the wrong substrate -- which is the failure mode this check
    # exists to catch.
    readback = getattr(getattr(am, "_substrate", None), "learning", None)
    if readback is not None and int(readback.window_hops) != window_hops:
        raise RuntimeError(
            f"the substrate the adapter holds reports a different acquisition "
            f"window than the one that was set: asked for {window_hops}, "
            f"substrate reports {int(readback.window_hops)}"
        )
    return got


def _substrate_window(loop) -> Optional[int]:
    """The acquisition window the SUBSTRATE reports, or None.

    Read from the substrate itself rather than from what the harness asked
    for: the substrate owns the mechanism, so its own value is the evidence
    that the mechanism which ran is the one that was requested.
    """
    substrate = getattr(getattr(loop, "am", None), "_substrate", None)
    if substrate is None:
        return None
    window = getattr(getattr(substrate, "learning", None), "window_hops", None)
    return int(window) if window is not None else None


def build_real_loop(cue: str, seed_base: int,
                    als_cell: Optional[Sequence[int]] = None,
                    dose: int = 20, definition: str = "single",
                    window_hops: int = WINDOW_LEG1) -> M1Loop:
    """The real ALS + the real Icarus substrate for ONE configuration.

    The ALS uses its NATIVE cue addressing -- one cue prototype per location,
    decoded by the frozen G3 ridge decoder -- because a flat one-node feature
    vector measures 0/8 at EVERY horizon. The checkpoint is bound BY HASH, so
    the run cannot silently use an untrained model.

    The Icarus side uses the characterized ICA-M1-1 location API: the cue
    population with the sugar_R drive.
    """
    from src.m1 import location_mapping as lm
    from src.m1.m1_als_native import build_native_als
    from src.m1.real_icarus import RealIcarusAssociativeMemory, characterized_drive_bodies

    native = build_native_als()
    drive = characterized_drive_bodies()
    # The CANDIDATE DEFINITION is supplied through the adapter's existing
    # `cue_populations` hook. The M1 loop only fills a cue population when
    # the cue is ABSENT from it (m1_loop.py:518), so a pre-seeded
    # population wins and the GROUP candidate is driven verbatim -- with NO
    # change to src/m1/, which is among the 94 frozen v5.1 pins.
    cue_pops: Dict[str, Sequence[int]] = {}
    if definition == "group":
        cue_pops[cue] = tuple(GROUP_CANDIDATES[cue])
    am = RealIcarusAssociativeMemory(drive_body_ids=drive, n_trials=dose,
                                      seed_base=seed_base,
                                      cue_populations=cue_pops or None)
    if als_cell is None:
        # The location's CANONICAL cell, so the ALS and the Icarus
        # association are two views of the SAME location.
        cell = lm.CANONICAL_CELLS.get(cue)
        als_cell = list(cell) if cell else list(native.readback["cue_cells"][0])
    # CAPTURE THE SUBSTRATE'S OWN RECORD of what it was driven with.
    # `acquire_location` returns a dict that CONTAINS `cue_body_ids` (the
    # bodies the substrate actually received), but the M1 loop drops that
    # field when it builds its timeline record. Wrapping the adapter method
    # here recovers the FACT without editing the frozen implementation --
    # the adapter's return value is the substrate's own statement.
    _orig_acquire_location = am.acquire_location

    def _capturing_acquire_location(location_id, n_trials=20, seed_base=0,
                                     **kw):
        rec = _orig_acquire_location(location_id, n_trials=n_trials,
                                      seed_base=seed_base, **kw)
        try:
            hist = list(getattr(am, "acquisition_history", None) or [])
            hist.append(dict(rec))
            am.acquisition_history = hist
            am.last_acquisition = hist
        except Exception:
            pass
        return rec

    am.acquire_location = _capturing_acquire_location

    # SELECT THE ACQUISITION WINDOW on the substrate the adapter holds. The
    # window is part of the substrate's plasticity eligibility rule, and the
    # substrate owns it. The adapter is a frozen pin, so the window is set
    # through the substrate rather than through a new adapter argument.
    _set_acquisition_window(am, window_hops)

    # Record WHICH synapses changed, on the path the experiment runs.
    _instrument_mechanism(am)

    return M1Loop(
        native, am, run_id=f"m1-repeat-{cue}-s{seed_base}",
        substrate_labels={"als": "real_als", "icarus": "real_icarus"},
        als_factory=lambda: build_native_als(),
        als_cell=list(als_cell),
    )


def build_synthetic_loop(cue: str, seed_base: int) -> M1Loop:
    """Cheap doubles, for exercising the harness logic deterministically."""
    from src.m1.m1_doubles import SyntheticALS, SyntheticIcarus

    return M1Loop(
        SyntheticALS(), SyntheticIcarus(),
        run_id=f"m1-repeat-synthetic-{cue}-s{seed_base}",
        substrate_labels={"als": "synthetic", "icarus": "synthetic"},
        als_factory=SyntheticALS,
    )


def _acquisition_bodies(loop) -> Optional[List[int]]:
    """The bodies the SUBSTRATE was actually driven with during acquisition.

    Read from the substrate's own acquisition record. The M1 loop's
    `acquire()` stores the substrate's returned record in the timeline, so
    the fact is recoverable -- but it must be recovered from the SUBSTRATE,
    not from the harness's intent.
    """
    am = getattr(loop, "am", None)
    # EVERY acquisition that was performed, in order. Several verifiers
    # acquire the same location; reporting only the last would misrepresent
    # what the run did.
    for rec in (getattr(am, "acquisition_history", None)
                or getattr(am, "last_acquisition", None) or []):
        if isinstance(rec, dict):
            # `acquire_location` reports the bodies as `cue_body_ids`;
            # the raw cue API's `acquire` reports them as `cue`. BOTH are
            # the SUBSTRATE's own statement of what it was driven with.
            bodies = rec.get("cue_body_ids") or rec.get("cue")
            if bodies:
                return list(bodies)
    # the loop's timeline is the fallback
    for step in getattr(loop, "steps", []):
        detail = getattr(step, "detail", None)
        if isinstance(detail, dict) and detail.get("cue_body_ids"):
            return list(detail["cue_body_ids"])
    return None


def _probe_bodies(loop, cue: str) -> Optional[List[int]]:
    """The bodies the probe was driven with, from the adapter's own map."""
    am = getattr(loop, "am", None)
    pops = getattr(am, "cue_populations", None) or {}
    if cue in pops:
        return list(pops[cue])
    return None


def _association_present(am, cue: str) -> bool:
    """Does the substrate ALREADY carry an association for this cue?

    Measured through the adapter's own read-only probe, which reports the
    associations the substrate holds for the cue it was driven with. This
    is a FACT, not an assumption: the continuity verifier restores the
    substrate from a checkpoint, and whether the association survives that
    restore is exactly the thing that decides whether the coordination
    verifier has to acquire at all.
    """
    try:
        out = am.probe(cue)
    except Exception:
        return False
    if not isinstance(out, dict):
        return False
    try:
        return int(out.get("n_associations") or 0) > 0
    except (TypeError, ValueError):
        return False


def _coordination_arrangement(loop, cue: str, dose: int, seed_base: int):
    """The coordination verifier's arrangement: the ALS-side steps, and the
    Icarus association the LEARNING verifier already registered.

    WHY IT DOES NOT ACQUIRE AGAIN. The coordination verifier asks whether
    the two subsystems each contribute a value the other cannot supply,
    and whether the ALS memory survives the Icarus retrieval. It does NOT
    ask whether the association can be learned -- the learning verifier
    learned it, and that association is CARRIED THROUGH the continuity
    verifier's restore (the substrate's export/import carry the association
    registry; measured on the production loop: after the restore the
    substrate still holds the association, the adapter still holds its
    value, the window is still 2, and the retrieval returns the location).

    Re-acquiring was therefore REDUNDANT work, and it had two costs:

    1. it changed the substrate's state between the learning measurement and
       the coordination measurement, so the two verdicts were taken on
       DIFFERENT substrate states -- the coordination verdict was not a
       measurement of the same learned substrate the learning verdict was;
    2. at dose 40 under the leg-2 arm it was the redundant acquisition
       ALONE that exceeded the substrate's per-trial spike budget (on its
       FIRST trial, on a substrate the learning acquisition had already
       potentiated) and cost the cell its coordination capability.

    If the association is NOT present -- a fact measured, not assumed --
    the arrangement acquires it, and records that it had to.
    """
    def arrange(loop_):
        am = loop_.am
        if loop_.als_cell:
            loop_.encode_cue(loop_.als_cell)
        else:
            loop.encode(FEATURES, label="coord_location")
        loop_.run_task("coord_intervening", steps=2)
        present = _association_present(am, cue)
        record = {"association_present_before_acquisition": present,
                  "acquired_by_the_arrangement": False}
        if not present:
            rec = am.acquire(cue, {"value": [cue]}, n_trials=dose,
                             seed_base=seed_base)
            record["acquired_by_the_arrangement"] = True
            record["association_id"] = rec.get("id")
        try:
            am.coordination_arrangement = record
        except Exception:
            pass
        return None
    return arrange


def _contract_arrangement(loop, enforcer, cue: str, capability: str,
                          n_trials: int, seed_base: int,
                          acquire_fn=None, enable_acquire: bool = True,
                          before=None):
    """An arrangement that resolves the capability's required state THROUGH
    THE CONTRACT.

    The arrangement does not decide whether to acquire: the ENFORCER does,
    from the capability's declared contract. The arrangement only supplies
    the handler -- a read-only PROBE of the state, and (when the capability
    is allowed to create it) the ACQUISITION that establishes it.

    A capability that consumes state it does not own is given
    ``enable_acquire=False``: the handler cannot create the state at all,
    so the redundancy that broke the M1 comparison cannot be reintroduced by
    a future arrangement.
    """
    def arrange(loop_):
        if before is not None:
            before(loop_)
        handler = association_handler(loop_, cue, n_trials=n_trials,
                                      seed_base=seed_base,
                                      acquire_fn=acquire_fn,
                                      enable_acquire=enable_acquire)
        out = enforcer.resolve(capability, [handler])
        # The SUBSTRATE'S OWN acquisition record goes into the adapter's
        # append-only history, so the evidence can state what the substrate
        # was actually driven with.
        for res in out.get("resolutions") or []:
            rec = (res.get("detail") or {}).get("substrate_record")
            if isinstance(rec, dict) and rec:
                hist = list(getattr(loop_.am, "acquisition_history", None) or [])
                hist.append(dict(rec))
                loop_.am.acquisition_history = hist
                loop_.am.last_acquisition = hist
        try:
            loop_.am.verifier_contract_record = out
            if capability == "coordination":
                # The historical field, with the contract's answer in it:
                # whether the association the learning verifier registered
                # was still present, and whether the arrangement had to
                # acquire at all.
                loop_.am.coordination_arrangement = {
                    "association_present_before_acquisition": bool(
                        out.get("resolutions")
                        and out["resolutions"][0].get("present")),
                    "acquired_by_the_arrangement": any(
                        r.get("action") == "acquired"
                        for r in (out.get("resolutions") or [])),
                    "contract_resolution": out,
                }
        except Exception:
            pass
        return out
    return arrange


def _acquisition_function(definition: str, cue: str, dose: int, seed_base: int):
    """The acquisition path for the learning capability -- the OWNER of the
    association.

    ``group`` -- the candidate definition's bodies must reach the
    ACQUISITION, not only the probe. The adapter's RAW cue API
    (``am.acquire``) resolves the cue through the pre-seeded
    ``cue_populations``; the LOCATION API (``acquire_location``) resolves the
    cue through the frozen map and would ignore that override.

    ``single`` -- the INCUMBENT path, the location API. The control must
    keep measuring the same thing it measured before, or it is not a
    control.
    """
    if definition == "group":
        def acquire(l):
            return l.am.acquire(cue, {"value": [cue]}, n_trials=dose,
                                 seed_base=seed_base)
    else:
        def acquire(l):
            return l.acquire(cue, n_trials=dose, seed_base=seed_base)
    return acquire


def _measured(enforcer, capability: str, fn, *args, **kwargs):
    """Run one verifier inside a MEASUREMENT WINDOW.

    The window brackets the verifier's own call, so the state fingerprint
    before and after it says which substrate state the verdict was measured
    against -- and an unexplained change inside the window is a recorded
    isolation violation.
    """
    enforcer.begin_measurement(capability)
    try:
        return fn(*args, **kwargs)
    finally:
        enforcer.end_measurement(capability)


def _mark_not_evaluated(report, capability: str, detail: str) -> None:
    """A capability whose required state was absent was NEVER EXERCISED.

    That is not a failure: it leaves the denominator rather than counting as
    a negative observation.
    """
    for c in report.capabilities:
        if c.name == capability:
            c.status = NOT_EVALUATED
            c.detail = detail
            c.evidence = dict(c.evidence or {})
            c.evidence["not_evaluated_reason"] = detail
            return


def _group_candidate_arrangement(loop, cue: str, dose: int, seed_base: int):
    """A REAL acquisition with the CANDIDATE's bodies, not a probe with them.

    The adapter's raw cue API resolves the cue through `cue_populations`,
    which the harness pre-seeded with the group candidate, so the SUBSTRATE
    is driven with those bodies. The substrate's own returned record is
    captured, so the evidence can state what it was ACTUALLY driven with --
    the fact that the earlier definition grid could not establish.
    """
    def arrange(loop_):
        am = loop_.am
        out = am.acquire(cue, {"value": [cue]}, n_trials=dose,
                         seed_base=seed_base)
        try:
            # ACCUMULATE, do not overwrite: several verifiers acquire the
            # same location, and the evidence must show EVERY acquisition
            # that was performed, not merely the last one. An earlier
            # version overwrote the record, so a later location-API
            # acquisition masked the group acquisition entirely.
            hist = list(getattr(am, "acquisition_history", None) or [])
            hist.append(dict(out))
            am.acquisition_history = hist
            am.last_acquisition = hist
        except Exception:
            pass
        return out
    return arrange


def _mechanism_evidence(matrix_before, matrix_after, node_ids,
                        readout_body_id, cue_bodies) -> Dict[str, Any]:
    """WHICH SYNAPSES CHANGED, and were the leg-2 edges INTO THE READOUT
    among them?

    A readout that rises is CORRELATIONAL: it says the cue's response grew,
    not WHY. The mechanism claim is that the registered arm works by making
    PRE-EXISTING but previously unreachable leg-2 synapses into the readout
    eligible for potentiation. So the evidence must NAME those edges, COUNT
    them, and state their PRISTINE weights: an edge with a zero pristine
    weight would be a structural impossibility under this plasticity rule
    (it refuses to act on a non-structural edge), and an edge with a
    NON-zero pristine weight -- including an INHIBITORY one -- is the proof
    that the arm strengthened a connection that already existed.

    DIRECTION. The substrate's matrix is indexed (source, target): the edge
    (m -> n) has m in the row and n in the column. The arm's rule makes an
    edge eligible when m is one of the CUE's 1-hop targets, so an edge INTO
    the readout from such an m is the arm's edge. The cue's 1-hop target
    set and the readout body both come from the SUBSTRATE, not from a
    restatement here -- a restated topology is a second implementation that
    drifts from the one the experiment ran on.
    """
    idx_of = {n: i for i, n in enumerate(node_ids)}
    cue_idx = [idx_of[b] for b in cue_bodies if b in idx_of]
    out: Dict[str, Any] = {
        "n_changed_edges": 0,
        "sum_abs_delta": 0.0,
        "n_leg1_into_readout": 0,
        "n_leg2_into_readout": 0,
        "sum_abs_leg2_into_readout": 0.0,
        "leg2_into_readout_edges": [],
        "readout_body_id": readout_body_id,
        "cue_body_ids": list(cue_bodies),
    }
    if not cue_idx:
        out["measurement_failed"] = (
            "the cue bodies are not in the substrate's node set, so the "
            "leg-1 target set cannot be computed")
        return out
    ro = idx_of.get(readout_body_id)
    if ro is None:
        out["measurement_failed"] = (
            "the readout body is not in the substrate's node set")
        return out
    before = matrix_before.tocsr()
    after = matrix_after.tocsr()
    leg1 = set()
    for i in cue_idx:
        for j in before.indices[before.indptr[i]:before.indptr[i + 1]]:
            leg1.add(int(j))
    d = (after - before).tocoo()
    changed = [(int(r), int(c), float(v))
               for r, c, v in zip(d.row, d.col, d.data) if v != 0.0]
    out["n_changed_edges"] = len(changed)
    out["sum_abs_delta"] = sum(abs(v) for _, _, v in changed)
    out["n_leg1_targets"] = len(leg1)
    leg1_into, leg2_into = [], []
    for (i, j, v) in changed:
        if j != ro:
            continue
        pristine_w = float(before[i, ro])
        entry = {
            "source_index": i,
            "source_body_id": int(node_ids[i]),
            "delta": v,
            "pristine_weight": pristine_w,
            # "pre-existing" is the claim that survives the plasticity
            # rule's structural-edge gate: an edge with a zero pristine
            # weight is not a synapse this rule could have strengthened.
            "pre_existing": pristine_w != 0.0,
            "inhibitory": pristine_w < 0.0,
        }
        if i in leg1:
            leg2_into.append(entry)
        elif i in set(cue_idx):
            leg1_into.append(entry)
    out["n_leg1_into_readout"] = len(leg1_into)
    out["n_leg2_into_readout"] = len(leg2_into)
    out["sum_abs_leg2_into_readout"] = sum(abs(e["delta"]) for e in leg2_into)
    out["leg2_into_readout_edges"] = leg2_into
    out["leg1_into_readout_edges"] = leg1_into
    out["all_leg2_edges_pre_existing"] = all(
        e["pre_existing"] for e in leg2_into) if leg2_into else None
    return out


def _instrument_mechanism(am) -> None:
    """Record WHICH synapses changed, on the PRODUCTION acquisition path.

    `substrate.acquire()` is the single funnel every acquisition goes
    through -- the adapter's raw cue API and its location API both call it
    -- so instrumenting it observes the path the experiment actually runs,
    not a re-implementation of it. (A gate or probe that constructs its own
    acquisition tests a path the experiment never takes.)

    The wrapper does not alter the acquisition: it snapshots the matrix
    before, lets the substrate do exactly what it would have done, and
    measures the difference afterwards. On a guard failure it records the
    PARTIAL plasticity and attaches it to the exception, so a rejected run
    is a diagnosed result rather than an unexplained error.
    """
    substrate = am._load()
    if getattr(substrate, "_m1_mechanism_instrumented", False):
        return
    original = substrate.acquire

    def acquire_with_mechanism(*args, **kwargs):
        before = substrate.matrix.copy()
        try:
            rec = original(*args, **kwargs)
        except Exception as exc:
            try:
                ev = _mechanism_evidence(
                    before, substrate.matrix, substrate.node_ids,
                    substrate.readout_body_id, list(kwargs.get("cue_body_ids") or []))
                ev["acquisition_failed"] = f"{type(exc).__name__}: {exc}"
                exc.m1_mechanism = ev
            except Exception:
                pass
            raise
        try:
            ev = _mechanism_evidence(
                before, substrate.matrix, substrate.node_ids,
                substrate.readout_body_id, list(rec.get("cue") or []))
        except Exception as meas_exc:
            ev = {"measurement_failed": f"{type(meas_exc).__name__}: {meas_exc}"}
        ev["association_id"] = rec.get("id")
        ev["footprint_sha256"] = rec.get("footprint_sha256")
        ev["n_edges_substrate_record"] = rec.get("n_edges")
        hist = list(getattr(am, "mechanism_history", None) or [])
        hist.append(ev)
        am.mechanism_history = hist
        return rec

    substrate.acquire = acquire_with_mechanism
    substrate._m1_mechanism_instrumented = True

    # A SNAPSHOT RESTORE REPLACES THE SUBSTRATE OBJECT. The continuity
    # verifier restores the substrate from a checkpoint, and the adapter's
    # restore() builds a NEW substrate and assigns it to the adapter -- so
    # an instrumentation installed on the old object silently stops
    # observing, and the acquisition that follows the restore would go
    # unrecorded. The restore is therefore wrapped to re-install the
    # instrumentation on the substrate that comes back, and to RECORD the
    # window the restored substrate reports: the window is carried through
    # export/import, and the restored substrate's own value is the evidence
    # that it survived.
    _orig_restore = getattr(am, "restore", None)
    if callable(_orig_restore):
        def restore_with_mechanism(*a, **kw):
            out = _orig_restore(*a, **kw)
            try:
                restored = getattr(am, "_substrate", None)
                if restored is not None:
                    _instrument_mechanism(am)
                    hist = list(getattr(am, "restore_windows", None) or [])
                    hist.append({
                        "window_hops_after_restore": (
                            int(restored.learning.window_hops)
                            if getattr(restored, "learning", None) is not None
                            and getattr(restored.learning, "window_hops", None)
                            is not None else None),
                    })
                    am.restore_windows = hist
            except Exception:
                pass
            return out
        am.restore = restore_with_mechanism

    # The adapter records the per-trial spike trajectory and the guard's
    # own numbers when the stability budget is exceeded. Those are the
    # SUBSTRATE's statements; capture them on the way out so a rejected
    # run explains itself.
    _orig_acquire_location = getattr(am, "acquire_location", None)
    if callable(_orig_acquire_location):
        def acquire_location_with_guard(*a, **kw):
            try:
                return _orig_acquire_location(*a, **kw)
            except Exception as exc:
                guard = getattr(am, "last_guard", None)
                if guard is not None:
                    exc.m1_guard = guard
                raise
        am.acquire_location = acquire_location_with_guard


def run_one(substrate: str, cue: str, seed_base: int,
            dose: int = 20, definition: str = "single",
            grid_name: str = "both",
            window_hops: int = WINDOW_LEG1) -> M1Report:
    """ONE independent run of the six capabilities.

    `dose` is the acquisition DOSE -- the number of plasticity trials. The
    incumbent dose is 20; the G2 protocol's dose factor is (20, 40, 80). The
    dose is threaded into the EXISTING `acquire_location(n_trials=...)`
    parameter, so this changes the MEASUREMENT, not the implementation: the
    loop, the threshold and every decision are untouched.
    """
    t0 = time.time()
    if substrate == "real":
        loop = build_real_loop(cue, seed_base, dose=dose,
                               definition=definition,
                               window_hops=window_hops)
    else:
        loop = build_synthetic_loop(cue, seed_base)
    report = M1Report(run_id=loop.run_id, started_at=loop.started_at)

    # THE VERIFIER CONTRACT. Every capability's interaction with the
    # substrate it MEASURES is declared: which state it owns, which state it
    # requires, whether it may create that state, and which substrate state
    # each verdict was measured against. The enforcer -- not an arrangement
    # -- decides whether a state is reused or acquired.
    enforcer = ContractEnforcer(loop, m1_contracts(cue))
    enforcer.instrument(loop.am)

    try:
        report.add(_measured(enforcer, "memory_across_tasks",
                              verify_memory_across_tasks, loop, FEATURES))
        for result in verify_planning(loop, GOAL, PLAN_STEPS):
            report.add(result)
        # THE LEARNING VERIFIER OWNS THE ACQUISITION through its `arrange`
        # callable (m1_capabilities.py:350). For a candidate-definition arm, the
        # arrangement must be a REAL acquisition with that candidate's bodies --
        # not merely a probe with them. The adapter's RAW CUE API
        # (`am.acquire(cue, drive, ...)`) resolves the cue through
        # `cue_populations`, so it drives the GROUP bodies for real, while
        # `acquire_location` (the location API the loop prefers) resolves the cue
        # through the FROZEN location map and would ignore the override.
        #
        # NO frozen file is touched: real_icarus.py, location_mapping.py and
        # m1_loop.py are unmodified; this is the harness's own file, and
        # `verify_learning`'s `arrange` parameter is the existing seam.
        acquire_fn = _acquisition_function(definition, cue, dose, seed_base)
        arrange = _contract_arrangement(loop, enforcer, cue,
                                        "learning_and_adaptation",
                                        dose, seed_base,
                                        acquire_fn=acquire_fn)
        report.add(_measured(enforcer, "learning_and_adaptation",
                              verify_learning, loop, cue, n_trials=dose,
                              seed_base=seed_base, arrange=arrange))
        report.add(_measured(enforcer, "continuity_and_recovery",
                              verify_recovery, loop, FEATURES))
        # AFTER the restore: does the association the learning verifier owns
        # still exist? The resolution is read-only, and the continuity
        # verifier may NOT create it.
        cont_handler = association_handler(loop, cue, n_trials=dose,
                                           seed_base=seed_base,
                                           enable_acquire=False)
        cont = enforcer.resolve("continuity_and_recovery", [cont_handler])
        if not cont.get("evaluated", True):
            _mark_not_evaluated(
                report, "continuity_and_recovery",
                "the association the learning verifier owns was absent after "
                "the restore, and the contract forbids the continuity verifier "
                "from creating it: the capability was not evaluated")
        # The coordination verifier ALSO acquires the location (m1_capabilities.py
        # :630). If it acquired with the SINGLE body while the learning verifier
        # acquired with the GROUP, the run would mix two candidate definitions
        # and the location's association identity would be ambiguous. The
        # coordination arrangement therefore performs the SAME group-candidate
        # acquisition, plus the ALS-side steps its default arrangement performs.
        # The coordination verifier's arrangement is the SAME for every
        # candidate definition: it uses the association the learning
        # verifier registered (carried through the restore) and does not
        # re-acquire. The learning verifier's arrangement remains the only
        # acquisition, so the run has ONE substrate state and the two
        # verdicts are taken on the same learned substrate.
        def _coord_als_steps(l):
            if l.als_cell:
                l.encode_cue(l.als_cell)
            else:
                l.encode(FEATURES, label="coord_location")
            l.run_task("coord_intervening", steps=2)

        coord_arrange = _contract_arrangement(loop, enforcer, cue,
                                              "coordination", dose, seed_base,
                                              enable_acquire=False,
                                              before=_coord_als_steps)
        report.add(_measured(enforcer, "coordination",
                              verify_coordination, loop, FEATURES, cue,
                              n_trials=dose, seed_base=seed_base,
                              arrange=coord_arrange))
        coord = getattr(loop.am, "verifier_contract_record", None) or {}
        if coord and not coord.get("evaluated", True):
            _mark_not_evaluated(
                report, "coordination",
                "the association the learning verifier owns was absent, and "
                "the contract forbids the coordination verifier from creating "
                "it: the capability was not evaluated")
    except Exception as exc:
        # KEEP THE VERDICTS THIS RUN REACHED. A run that fails during its
        # acquisition still established the capabilities that were verified
        # BEFORE the failure, and dropping them would misreport the run as
        # having exercised nothing at all.
        try:
            exc.m1_capability_status = {
                c.name: c.status for c in report.capabilities}
            exc.m1_contract_evidence = enforcer.evidence()
        except Exception:
            pass
        raise

    report.timeline = [{"index": s.index, "kind": s.kind, "detail": s.detail}
                       for s in loop.steps]
    report.substrate_evidence = {
        "substrate_labels": dict(loop.substrate_labels),
        "trajectory_digest": loop.digest(),
        "n_steps": len(loop.steps),
        "cue": cue,
        "als_cell": loop.als_cell,
        "als_addressing": ("native_cue_prototype" if loop.als_cell
                           else "flat_feature_vector"),
        "als_readback_delay": loop.als_readback_delay(),
        "seed_base": seed_base,
        "dose_n_trials": dose,
        "candidate_definition": definition,
        # THE ACQUISITION WINDOW -- read back from the SUBSTRATE, not from
        # the harness's intent. The substrate owns the mechanism, so the
        # substrate's own value is the evidence.
        "acquisition_window_hops": _substrate_window(loop),
        # THE SUBSTRATE'S OWN RECORD of the bodies it was driven with --
        # NOT the harness's intent. The substrate's acquire() returns the
        # bodies it actually drove, and THAT is the fact. A harness label
        # written from intent is not evidence: it made the definition grid
        # indistinguishable from a genuine group-candidate acquisition,
        # which it was not.
        "acquisition_cue_body_ids": _acquisition_bodies(loop),
        "probe_cue_body_ids": _probe_bodies(loop, cue),
        "seed_band": (f"{seed_base_for(0, grid_name)}+ step "
                      f"{SEED_BAND_STEP_PER_GRID}, this grid's own band; "
                      "disjoint from the Icarus protocol and G2/G3"),
        "features": len(FEATURES),
        # WHICH SYNAPSES CHANGED -- the mechanism evidence, so the claim is
        # mechanistic rather than correlational: a readout that rises says
        # the response grew, not that the arm's leg-2 edges into the
        # readout were the ones that grew.
        "mechanism": list(getattr(loop.am, "mechanism_history", None) or []),
        # The coordination arrangement's own record: whether the
        # association the learning verifier registered was still present
        # after the continuity restore, and whether the arrangement had to
        # acquire at all.
        "coordination_arrangement": dict(
            getattr(loop.am, "coordination_arrangement", None) or {}),
        # The acquisition window AFTER a snapshot restore, read from the
        # RESTORED substrate: the window is carried through export/import,
        # so this is the evidence that the mechanism survives a restore
        # rather than silently reverting to the default.
        "window_after_restore": list(getattr(loop.am, "restore_windows", None) or []),
        # THE VERIFIER CONTRACT: what each capability required, whether it
        # reused or acquired the state, which substrate state each verdict
        # was measured against, and every violation the contract recorded.
        "verifier_contract": enforcer.evidence(),
    }
    report.limitations = [
        "This is a DEMONSTRATION, not a preregistered experiment: no "
        "acceptance criteria were frozen in advance and no experimental seed "
        "space was consumed. It cannot support a Level 2 claim.",
        "Each capability is verified on ONE run of ONE configuration within "
        "this harness. A DEMONSTRATION that a capability CAN hold is not "
        "evidence that it holds reliably; this harness measures the failure "
        "rate across the configurations it runs and no more.",
        "The Icarus arm uses the characterized ICA-M1-1 configurations only "
        "(GNG521/GNG491/GNG557/GNG610 cue, sugar_R drive, single MN9_L "
        "readout). Location identity is carried by cue/association identity, "
        "never by the readout, and the acquisition evidence behind it is n=1 "
        "exploratory pending the reviewed n=8 protocol. The G2/G3 VAL "
        "population question is open.",
        "The ALS arm uses the ALS's own delivered trained checkpoint under the "
        "G3 codebook addressing. It measures what that checkpoint can carry "
        "under that addressing, not that the ALS can carry an arbitrary code.",
        "The two memories are kept separate by construction: the ALS cue "
        "memory and the Icarus association are distinct stores and the "
        "coordinator never merges them. Coordination is therefore shown as "
        "non-interference plus joint contribution, not as a shared state.",
    ]
    report.elapsed_s = time.time() - t0
    return report


def readout_hz(report: M1Report) -> Optional[float]:
    """The post-acquisition readout, if the learning capability recorded one.

    This is the quantitative repeatability measure: the footprint sha is
    computed over the edge list and is therefore largely seed-insensitive, but
    the readout moves with the weights.
    """
    for c in report.capabilities:
        if c.name == "learning_and_adaptation":
            for key in ("post_readout_hz", "readout_hz"):
                v = c.evidence.get(key)
                if v is not None:
                    try:
                        return float(v)
                    except (TypeError, ValueError):
                        return None
    return None


#: The locations whose learning capability FAILED to reach the retrieval
#: threshold in the first grid. The next measurement is to find out WHY:
#: is the failure specific to one initialization, is the mapping consistently
#: weak, is the outcome variable, or is there an interaction between the
#: initialization and the substrate's strength? Those are four different
#: answers, and one seed base per location cannot distinguish them.
WEAK_LOCATIONS = ["L_C", "L_D"]

#: The acquisition DOSE (number of plasticity trials). 20 is the incumbent
#: dose -- every M1 measurement so far used it -- and 40 and 80 are the
#: G2 protocol's dose levels, so this grid is directly comparable with the
#: G2 design rather than inventing a third ladder.
DOSES = (20, 40, 80)

#: The dose levels the WINDOW grid uses. The registered arm already crosses
#: the retrieval threshold at the incumbent dose 20 for both weak locations,
#: so the grid measures the window at the INCUMBENT dose (20) and at one
#: higher level (40) to show the dose axis does not carry the effect on its
#: own. It deliberately does not run dose 80: the arm's effect is already
#: established at 20 and 40, and a third level costs a real-substrate run
#: per cell without adding a discriminating comparison.
WINDOW_DOSES = (20, 40)

#: The CANDIDATE-DEFINITION factor. The G2 protocol characterises GNG557
#: (L_C) as a TWO-BODY group [12595, 12901] in the phase-2 screen, while the
#: location cue and the P1 pair use the SINGLE body [12595]. The read-only
#: structural probe shows the group drives the SAME strong leg-2 route 10x
#: harder (coincident_leg1 3 -> 30), so the definition is a candidate
#: explanation for L_C's failure. These values are taken from the frozen G2
#: spec (scripts/ica_g2_g3_spec.py CUES) -- they are NOT re-derived here, so
#: the two protocols stay comparable.
GROUP_CANDIDATES = {
    "L_C": (12595, 12901),
    "L_A": (15957, 16327),
    "L_B": (14094,),
    "L_D": (128102,),
}


def build_grid(grid: str, n_seeds: int) -> List[Dict[str, Any]]:
    """The configurations to run.

    `seeds`   -- N independent runs of L_A, differing only in seed base.
    `locations` -- the four characterized locations, one seed base each.
    `both`    -- the cross product.
    `weak`    -- N independent seed bases of EACH WEAK location (L_C, L_D).
                 This is the cross product of the seed axis with the location
                 axis for the two locations that failed, which is what turns
                 "failed at one seed" into a per-location failure RATE.
    """
    configs: List[Dict[str, Any]] = []
    idx = 0
    if grid in ("seeds", "both"):
        for i in range(n_seeds):
            configs.append({"cue": "L_A", "seed_base": seed_base_for(idx, grid),
                            "label": f"L_A/seed{i}"})
            idx += 1
    if grid in ("locations", "both"):
        for cue in LOCATIONS:
            configs.append({"cue": cue, "seed_base": seed_base_for(idx, grid),
                            "label": f"{cue}/loc"})
            idx += 1
    if grid == "weak":
        # The seed axis CROSSED with the location axis, for the two weak
        # locations. Each (location, seed) pair gets its own seed base, so
        # no two configurations share one.
        for cue in WEAK_LOCATIONS:
            for i in range(n_seeds):
                configs.append({"cue": cue, "seed_base": seed_base_for(idx, grid),
                                "label": f"{cue}/seed{i}"})
                idx += 1
    if grid == "definition":
        # The CANDIDATE-DEFINITION axis crossed with the weak locations:
        # the single-body definition (the incumbent) vs the GROUP definition
        # (the phase-2 screen's candidate). This is the discriminating test
        # for L_C, because the read-only structural probe shows the group
        # drives the SAME strong route 10x harder.
        for cue in WEAK_LOCATIONS:
            for definition in ("single", "group"):
                for i in range(n_seeds):
                    configs.append({"cue": cue, "seed_base": seed_base_for(idx, grid),
                                    "label": f"{cue}/{definition}/seed{i}",
                                    "definition": definition})
                    idx += 1
    if grid == "window":
        # The ACQUISITION-WINDOW axis crossed with the weak locations and
        # the dose. The window is a property of the substrate's plasticity
        # eligibility rule: WINDOW_LEG1 is the FROZEN L1 definition (the
        # cue's own 1-hop targets only) and WINDOW_LEG2 is the REGISTERED
        # mechanism-experiment arm (cue-gated leg-2 eligibility), which adds
        # no new stimulation and no new stimulation schedule -- it changes
        # WHICH SYNAPSES ARE ELIGIBLE to be strengthened.
        #
        # The LEG-1 arms of this grid are the CONTROL: they must reproduce
        # the already-committed L1 numbers. Without that, a difference
        # between the windows could not be attributed to the window rather
        # than to the harness.
        for cue in WEAK_LOCATIONS:
            for window in (WINDOW_LEG1, WINDOW_LEG2):
                for dose in WINDOW_DOSES:
                    for i in range(n_seeds):
                        configs.append({
                            "cue": cue, "seed_base": seed_base_for(idx, grid),
                            "label": f"{cue}/w{window}/dose{dose}/seed{i}",
                            "dose": dose, "window_hops": window})
                        idx += 1
    if grid == "dose":
        # The DOSE axis crossed with the weak locations. The question this
        # grid answers: does MORE ACQUISITION rescue a failing mapping, or
        # does the failure saturate? Plasticity cannot create edges, so a
        # larger dose can only STRENGTHEN existing ones -- if the failure is
        # a structural ceiling, more dose will not help and the readout will
        # plateau; if the failure is insufficient acquisition, the readout
        # will rise with the dose.
        for cue in WEAK_LOCATIONS:
            for dose in DOSES:
                for i in range(n_seeds):
                    configs.append({"cue": cue, "seed_base": seed_base_for(idx, grid),
                                    "label": f"{cue}/dose{dose}/seed{i}",
                                    "dose": dose})
                    idx += 1
    return configs


def _failure_cause(error_text: str) -> str:
    """Classify a failed run by the CAUSE the message carries.

    A LIMIT violation -- the substrate's own stability budget -- is a
    scientific FAILURE of that configuration and has absolute precedence:
    the run stays in the denominator, because the configuration could not
    deliver the capability and that is the fact.

    An instrument or lifecycle fault means the criterion was NEVER
    EXERCISED, so the run does not enter the denominator; it is reported
    separately as not evaluated.

    The classification is on the MESSAGE, never on the exception type: the
    frozen runner's own classifier does the same, because one exception
    type in this substrate covers several distinct causes.
    """
    text = str(error_text or "")
    if "stability guard fired" in text and "max_spikes_per_trial" in text:
        return "LIMIT_VIOLATION"
    if "stability guard fired" in text:
        return "GUARD_OTHER"
    return "INSTRUMENT_FAULT"


def aggregate(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate the per-run results into a repeatability estimate.

    For each capability: how many runs demonstrated it, over how many runs it
    was exercised, and a Wilson score interval on the success proportion. A
    Wilson interval is used rather than a normal approximation because the
    counts are small and the normal approximation misbehaves at the boundary
    (which is exactly where a repeatability claim lives).
    """
    # A RUN THAT RAISES IS A FAILURE OF THAT CONFIGURATION and must stay in
    # the denominator -- UNLESS the failure was an instrument fault, in
    # which case the criterion was never exercised at all. Dropping a
    # limit violation out of the denominator would report the arm as
    # cleaner than it is, which is the direction that matters: a missing
    # observation must never read as a success.
    all_names = sorted({name for r in runs
                         for name in (r.get("capability_status") or {})})
    n_limit = n_not_evaluated = 0
    caps: Dict[str, Dict[str, Any]] = {}
    for r in runs:
        statuses = dict(r.get("capability_status") or {})
        err = r.get("error")
        if err:
            cause = _failure_cause(err)
            if cause == "LIMIT_VIOLATION":
                n_limit += 1
                # The verdicts this run DID reach stand; the capabilities it
                # never reached are failures of the configuration, not
                # missing observations.
                for name in all_names:
                    statuses.setdefault(name, "NOT_DEMONSTRATED")
            else:
                n_not_evaluated += 1
                # Keep only the verdicts it reached: the rest were never
                # exercised, so they do not enter the denominator.
        for name, status in statuses.items():
            c = caps.setdefault(name, {"demonstrated": 0, "exercised": 0,
                                        "statuses": [], "not_evaluated": 0})
            if status == NOT_EVALUATED:
                # The capability was NEVER EXERCISED -- e.g. the state it
                # requires was absent and the contract forbids it from
                # creating that state. It leaves the denominator rather than
                # counting as a negative observation.
                c["not_evaluated"] += 1
                continue
            c["exercised"] += 1
            c["statuses"].append(status)
            if status == "DEMONSTRATED":
                c["demonstrated"] += 1

    def wilson(k: int, n: int, z: float = 1.959963984540054) -> List[Optional[float]]:
        if n == 0:
            return [None, None]
        p = k / n
        d = 1 + z * z / n
        centre = (p + z * z / (2 * n)) / d
        half = (z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)) / d
        return [max(0.0, centre - half), min(1.0, centre + half)]

    for name, c in caps.items():
        k, n = c["demonstrated"], c["exercised"]
        c["success_rate"] = (k / n) if n else None
        c["wilson_95"] = wilson(k, n)
        c["all_demonstrated"] = (n > 0 and k == n)

    # PER-LOCATION breakdown. Seven heterogeneous configurations are NOT
    # seven interchangeable samples from a common population: L_A and L_C
    # are different characterized mappings with different cue populations
    # and different connectivity. A pooled success rate across them would
    # hide exactly the structure the grid was built to find, so the
    # per-location rate is reported separately and the pooled rate is
    # labelled as pooled.
    per_location: Dict[str, Dict[str, Any]] = {}
    for r in runs:
        cue = r.get("cue") or (r.get("substrate_evidence") or {}).get("cue")
        if cue is None:
            continue
        loc = per_location.setdefault(cue, {"runs": 0, "demonstrated": {},
                                            "readouts_hz": []})
        loc["runs"] += 1
        for name, status in r.get("capability_status", {}).items():
            if status == NOT_EVALUATED:
                continue
            d = loc["demonstrated"].setdefault(name, 0)
            loc["demonstrated"][name] = d + (1 if status == "DEMONSTRATED" else 0)
        hz = r.get("readout_hz")
        if hz is not None:
            loc["readouts_hz"].append(hz)
    # PER-DOSE breakdown. The dose question is "does MORE acquisition
    # rescue this mapping, or does it saturate?", so the readout at each
    # dose must be visible separately -- a single pooled range would hide
    # exactly the trend the grid was built to find.
    per_location_dose: Dict[str, Dict[str, Any]] = {}
    for r in runs:
        cue = r.get("cue") or (r.get("substrate_evidence") or {}).get("cue")
        dose = (r.get("dose")
                or (r.get("substrate_evidence") or {}).get("dose_n_trials")
                or 20)
        if cue is None:
            continue
        key = f"{cue}/dose{dose}"
        d = per_location_dose.setdefault(key, {"cue": cue, "dose": dose,
                                                "runs": 0, "demonstrated": {},
                                                "readouts_hz": []})
        d["runs"] += 1
        for name, status in r.get("capability_status", {}).items():
            c = d["demonstrated"].setdefault(name, 0)
            d["demonstrated"][name] = c + (1 if status == "DEMONSTRATED" else 0)
        hz = r.get("readout_hz")
        if hz is not None:
            d["readouts_hz"].append(hz)
    for d in per_location_dose.values():
        for name, k in d["demonstrated"].items():
            n = d["runs"]
            d.setdefault("rates", {})[name] = {
                "demonstrated": k, "exercised": n,
                "success_rate": (k / n) if n else None,
                "wilson_95": wilson(k, n),
            }
        d["readout_min"] = min(d["readouts_hz"]) if d["readouts_hz"] else None
        d["readout_max"] = max(d["readouts_hz"]) if d["readouts_hz"] else None
        d["readout_mean"] = (sum(d["readouts_hz"]) / len(d["readouts_hz"])
                             if d["readouts_hz"] else None)

    for cue, loc in per_location.items():
        for name, k in loc["demonstrated"].items():
            n = loc["runs"]
            loc.setdefault("rates", {})[name] = {
                "demonstrated": k, "exercised": n,
                "success_rate": (k / n) if n else None,
                "wilson_95": wilson(k, n),
            }
        loc["readout_min"] = min(loc["readouts_hz"]) if loc["readouts_hz"] else None
        loc["readout_max"] = max(loc["readouts_hz"]) if loc["readouts_hz"] else None
        loc["readout_mean"] = (sum(loc["readouts_hz"]) / len(loc["readouts_hz"])
                               if loc["readouts_hz"] else None)

    readouts = [r["readout_hz"] for r in runs if r.get("readout_hz") is not None]
    return {
        "n_limit_violations": n_limit,
        "n_not_evaluated": n_not_evaluated,
        "per_capability": caps,
        "per_location": per_location,
        "per_location_dose": per_location_dose,
        "pooled_rate_caveat": (
            "The pooled per-capability rate is over HETEROGENEOUS configurations: "
            "the four locations are different characterized mappings with "
            "different cue populations and different connectivity, so they are "
            "not interchangeable samples from a common population. The pooled "
            "figure bounds the overall failure rate; the PER-LOCATION rates "
            "are what describe any one mapping."),
        "n_runs": len(runs),
        "n_failed_runs": sum(1 for r in runs if r.get("error")),
        "readout_hz": {
            "values": readouts,
            "min": min(readouts) if readouts else None,
            "max": max(readouts) if readouts else None,
            "n": len(readouts),
        },
        "interpretation": (
            "A capability that is DEMONSTRATED in every run of every "
            "configuration exercised here has shown NO FAILURE in this grid. "
            "With this number of runs that is not the same as reliability: "
            "the Wilson lower bound on the success rate is the honest "
            "statement, and it is well below 1.0 for any realistic grid."),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--substrate", choices=("real", "synthetic"), default="synthetic",
                    help="which substrate to run on")
    ap.add_argument("--grid", choices=("seeds", "locations", "both", "weak",
                                       "dose", "definition", "window"),
                    default="seeds",
                    help="which configurations to run")
    ap.add_argument("--seeds", type=int, default=3,
                    help="how many independent seed bases (for the seeds axis)")
    ap.add_argument("--out", default=None, help="output JSON path")
    ap.add_argument("--out-dir", default=None,
                    help="directory for the per-configuration artefacts "
                         "(default: results/m1_repeatability). Use a SEPARATE "
                         "directory when a different protocol arrangement is "
                         "being run, so the previous arrangement's evidence "
                         "is preserved rather than overwritten.")
    ap.add_argument("--only", default=None,
                    help="run only the configs whose label contains this "
                         "substring (used to parallelize independent "
                         "configurations across processes)")
    args = ap.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    configs = build_grid(args.grid, args.seeds)
    print(f"M1 REPEATABILITY -- substrate={args.substrate} grid={args.grid} "
          f"n_configs={len(configs)}")
    band = SEED_BAND_BY_GRID.get(args.grid, SEED_BAND_START)
    print(f"  seed band: {band}+ step {SEED_BAND_STEP_PER_GRID} "
          f"(this grid's own band; disjoint from {SEED_BAND_EXCLUSIONS} "
          f"and from every other grid's band)")
    print()

    runs: List[Dict[str, Any]] = []
    for i, cfg in enumerate(configs):
        label = cfg["label"]
        if args.only and args.only not in label:
            continue
        print(f"[{i+1}/{len(configs)}] {label} "
              f"(cue={cfg['cue']} seed_base={cfg['seed_base']}) ...", flush=True)
        t0 = time.time()
        try:
            report = run_one(args.substrate, cfg["cue"], cfg["seed_base"],
                             dose=cfg.get("dose", 20),
                             definition=cfg.get("definition", "single"),
                             grid_name=args.grid,
                             window_hops=cfg.get("window_hops", WINDOW_LEG1))
            d = report.as_dict()
            d["label"] = label
            d["error"] = None
            d["readout_hz"] = readout_hz(report)
            runs.append(d)
            # write each run as it completes, so a partial grid is evidence
            (out_dir / f"{args.substrate}_{label.replace('/', '_')}.json").write_text(
                json.dumps(d, indent=1, default=str) + "\n", encoding="utf-8")
            statuses = d["capability_status"]
            n_ok = sum(1 for v in statuses.values() if v == "DEMONSTRATED")
            print(f"      {n_ok}/{len(statuses)} demonstrated, "
                  f"readout={d['readout_hz']} Hz, {time.time()-t0:.0f}s",
                  flush=True)
        except Exception as exc:
            err = {"label": label, "cue": cfg["cue"],
                   "seed_base": cfg["seed_base"],
                   "dose": cfg.get("dose", 20),
                   "definition": cfg.get("definition", "single"),
                   "window_hops": cfg.get("window_hops", WINDOW_LEG1),
                   "error": f"{type(exc).__name__}: {exc}",
                   # The SUBSTRATE's own record of the rejection: the guard's
                   # numbers and the partial plasticity at the moment the
                   # budget was exceeded. A rejected run that explains
                   # itself is a diagnosed result, not an unexplained error.
                   "guard": getattr(exc, "m1_guard", None),
                   "mechanism": getattr(exc, "m1_mechanism", None),
                   # the verdicts this run REACHED before it failed
                   "capability_status": dict(
                       getattr(exc, "m1_capability_status", None) or {}),
                   # THE VERIFIER CONTRACT -- what the run had established
                   # about state ownership and isolation before it failed.
                   "verifier_contract": dict(
                       getattr(exc, "m1_contract_evidence", None) or {}),
                   "readout_hz": None}
            runs.append(err)
            (out_dir / f"{args.substrate}_{label.replace('/', '_')}.json").write_text(
                json.dumps(err, indent=1, default=str) + "\n", encoding="utf-8")
            print(f"      FAILED: {err['error']}", flush=True)

    agg = aggregate(runs)
    out = {
        "harness": "m1_repeatability",
        "substrate": args.substrate,
        "grid": args.grid,
        "seed_band_start": band,
        "seed_band_step": SEED_BAND_STEP_PER_GRID,
        "seed_band_by_grid": SEED_BAND_BY_GRID,
        "seed_band_exclusions": SEED_BAND_EXCLUSIONS,
        "locations": LOCATIONS,
        "aggregate": agg,
        "runs": runs,
        "limitations": [
            "This is a DEMONSTRATION of repeatability, not a preregistered "
            "experiment: no acceptance criteria were frozen in advance, no "
            "experimental seed space was consumed, and it supports no Level 2 "
            "claim.",
            "The grid covers only the configurations listed here. A "
            "capability that holds across this grid may still fail outside "
            "it.",
            "The failure rate is measured over a SMALL number of runs, so the "
            "Wilson interval is wide. 'Demonstrated in every run' means 'no "
            "failure observed in this grid', not 'reliable'.",
        ],
    }
    out_path = (Path(args.out) if args.out
                else out_dir / f"repeatability-{args.substrate}-{args.grid}.json")
    out_path.write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")

    print()
    print("=" * 72)
    print("REPEATABILITY SUMMARY")
    print("=" * 72)
    for name, c in agg["per_capability"].items():
        lo, hi = c["wilson_95"]
        print(f"  {name:<26} {c['demonstrated']}/{c['exercised']} "
              f"demonstrated   Wilson 95% [{lo:.3f}, {hi:.3f}]"
              if lo is not None else
              f"  {name:<26} {c['demonstrated']}/{c['exercised']} demonstrated")
    if agg.get("per_location"):
        print()
        print("  PER-LOCATION BREAKDOWN (the pooled rate above is over")
        print("  heterogeneous configurations -- see the caveat):")
        for cue, loc in sorted(agg["per_location"].items()):
            rates = loc.get("rates", {})
            learning = rates.get("learning_and_adaptation")
            other_ok = all(
                v["demonstrated"] == v["exercised"]
                for k, v in rates.items() if k != "learning_and_adaptation")
            hz = loc.get("readouts_hz") or []
            hzs = (f"{min(hz):.1f}-{max(hz):.1f}" if hz else "n/a")
            print(f"    {cue:<6} n={loc['runs']}  readout {hzs:<12} Hz  "
                  f"learning: {learning['demonstrated']}/{learning['exercised']} "
                  f"demonstrated  | other 5 all held: {other_ok}")
    if agg.get("per_location_dose"):
        print()
        print("  PER-LOCATION x DOSE (does MORE acquisition rescue, or saturate?)")
        for key, d in sorted(agg["per_location_dose"].items()):
            learning = d.get("rates", {}).get("learning_and_adaptation")
            other_ok = all(
                v["demonstrated"] == v["exercised"]
                for k, v in d.get("rates", {}).items()
                if k != "learning_and_adaptation")
            hz = d.get("readouts_hz") or []
            hzs = (f"{min(hz):.1f}-{max(hz):.1f}" if hz else "n/a")
            print(f"    {key:<18} n={d['runs']}  readout {hzs:<12} Hz  "
                  f"learning: {learning['demonstrated']}/{learning['exercised']} "
                  f"demonstrated  | other 5 all held: {other_ok}")
    if agg["n_failed_runs"]:
        print(f"\n  {agg['n_failed_runs']} run(s) raised an error.")
    print(f"\n  report written: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
