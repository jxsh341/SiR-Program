"""The REAL Icarus port — `fly/api.py` v1.1.0 behind the coordinator's
associative-memory contract.

This is the port that makes the M1 memory criterion runnable against the
actual substrate rather than the reference one. It uses only the delivered
v1.1.0 API (`acquire`, `present_cue`, `erase`, `save_checkpoint`,
`load_checkpoint`, `export_state`, `import_state`) — it never touches
membrane potentials, weight matrices, or plasticity internals.

EVIDENCE LABELLING. A result produced through this port is evidence about
**Icarus's contract behaviour and the coordinator's use of it**. It is not, by
itself, evidence that Icarus can solve the M1 task: the cue/body correspondence
below is a fixed, documented mapping, not a learned sensory code, and WP2
records that transfer beyond the characterized regime is unproven (P1
NEGATIVE-ACQUISITION) and that reversal fails.

The cue mapping. The coordinator's cue is a *symbol* ("resource_location").
To drive the substrate, the cue is mapped to a population of body ids, and the
mapped value (the resource's location) is carried in the coordinator's own
record of the association. Retrieval is judged by the substrate's own frozen
criterion: the MN9_L readout crossing `RETRIEVAL_HZ` (41.5 Hz), which is the
threshold every Phase 4-7 verdict uses.

M1 uses a location's *index* to select a cue population, so different
locations have different cues and the retrieval is genuinely cue-selective.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import location_mapping as lm

from .ports import RetrievalResult

ICARUS_REPO = Path(os.environ.get("ICARUS_REPO", r"C:\Users\user\fly-cognition"))
DEFAULT_RUN = "run-007"

# The characterized cue population: GNG521, the two GRN bodies that Icarus's
# own embodiment module defines and that WP2's P2 acquisition used.
#
# It is duplicated here (rather than imported from
# `src.integration.icarus_real`) on purpose: that module's package import
# pulls in torch, and this port runs inside Icarus's own venv, which has no
# torch. The provenance is `src/integration/icarus_real.py: CUE_GRNS`, and
# `tests/test_m1_real_icarus.py` pins the two values against that source.
CUE_GRNS = (15957, 16327)

#: The coordinator's cue symbol for the acquired resource location (the
#: generic associative-memory contract's symbol, see ``src/m1/ports.py``).
RESOURCE_SYMBOL = "resource_location"

#: Fallback stability budget (the substrate's own value is used when
#: available; this mirrors ``PlasticityGuard(StabilityThresholds(150_000, ...))``
#: in fly/api.py and is only used for reporting).
DEFAULT_MAX_SPIKES_PER_TRIAL = 150_000


def characterized_drive_bodies(repo: Path = ICARUS_REPO) -> Tuple[int, ...]:
    """The characterized acquisition drive: ``sugar_R`` = 17 bodies at 200 Hz.

    This is the drive of the ICA-M01-1 acquisition (fly-cognition@8a757c7
    ``scripts/ica_m1_experiment.py:177``), which ran **guard-silent**
    (criterion c4: ``n_spikes < 150_000`` everywhere) and retrieved at 84.0 Hz.

    The configuration that DID trip the stability guard is a different one:
    the whole ``sugar_R`` population used as the **cue** (Hybrid attempt A,
    ``fly-cognition/docs/ICA_M1_LOCATION_ENCODING_AUDIT.md`` §5: "Hybrid
    attempt A (whole sugar_R as cue) fired the guard — do not broaden
    stimuli"). The cue must therefore stay the 2-body GNG521 population; this
    helper restores the drive that the characterized regime actually used.
    """
    return tuple(load_cue_populations(repo).get("sugar", ()))


class RealIcarusAssociativeMemory:
    """`AssociativeMemoryPort` backed by the real Icarus substrate."""

    name = "real-icarus-v1.1.0"

    def __init__(
        self,
        repo: Path = ICARUS_REPO,
        run: str = DEFAULT_RUN,
        cue_populations: Optional[Dict[str, List[int]]] = None,
        drive_body_ids: Sequence[int] = (),
        n_trials: int = 20,
        seed_base: int = 3_300_000,
        learning_enabled: bool = True,
    ):
        self.repo = Path(repo)
        self.run = run
        self.cue_populations = cue_populations or {}
        self.drive_body_ids = tuple(drive_body_ids)
        self.n_trials = int(n_trials)
        self.seed_base = int(seed_base)
        self.learning_enabled = bool(learning_enabled)
        self._substrate = None
        self._locations: Dict[str, List[int]] = {}
        #: evidence of the last guard event (or None) — populated by
        #: acquire_location, consumed by the runner's evidence record
        self.last_guard: Optional[Dict[str, Any]] = None
        #: per-location detail of the last RESOURCE_SYMBOL sweep
        self.last_retrieval_details: Dict[str, Any] = {}

    # ------------------------------------------------------------- substrate

    def _load(self):
        if self._substrate is not None:
            return self._substrate
        if str(self.repo) not in sys.path:
            sys.path.insert(0, str(self.repo))
        from fly.api import FlySubstrate  # noqa: E402

        snap = self.repo / "data/processed/neuprint_snapshots" / self.run
        matrix = snap / "connectivity_matrix_signed.npz"
        if not matrix.exists():
            raise FileNotFoundError(
                f"Icarus snapshot not found: {snap}. The Icarus repository is "
                f"outside the prototype directory; this loader is the only "
                f"place that reaches into it, and it never writes."
            )
        substrate = FlySubstrate.from_snapshot(snap)
        substrate.initialize()
        substrate.resume()
        if self.learning_enabled:
            substrate.learning.arm()
        self._substrate = substrate
        return substrate

    def _cue_bodies(self, cue: str) -> Tuple[int, ...]:
        """The body ids that stand for a cue.

        The coordinator's cue symbols are mapped onto the substrate's own
        populations. A cue with no population cannot be driven on the real
        substrate, and that is reported as a failure rather than faked.
        """
        if cue in self.cue_populations:
            return tuple(self.cue_populations[cue])
        raise KeyError(
            f"cue {cue!r} has no population mapping; the real substrate cannot "
            f"be driven with an unmapped cue"
        )

    # -------------------------------------------------------------- contract

    def acquire(self, cue: str, drive: Dict[str, Any], n_trials: int, seed_base: int) -> Dict[str, Any]:
        substrate = self._load()
        cue_bodies = self._cue_bodies(cue)
        out = substrate.acquire(
            cue_body_ids=cue_bodies,
            drive_body_ids=self.drive_body_ids,
            n_trials=int(n_trials or self.n_trials),
            seed_base=int(seed_base or self.seed_base),
        )
        # The value lives in the coordinator's association record; the
        # substrate keeps the neural footprint.
        self._locations[out["id"]] = list(drive.get("value") or [])
        return out

    def present_cue(self, cue: str) -> RetrievalResult:
        """Read-only retrieval (no drive, no plasticity — the probe path).

        Two modes:

        * a cue symbol present in ``cue_populations`` -> that population only
          (the original behaviour);
        * the coordinator's ``RESOURCE_SYMBOL`` -> every ICA-M01-1 location cue
          is presented **in turn** (one readout at a time, never together) and
          the associations that come back are returned with their location id
          as the value. Location identity therefore comes from the
          cue/association identity, never from the readout (the frozen
          single-readout limitation).
        """
        substrate = self._load()
        if cue in self.cue_populations:
            out = substrate.present_cue(cue_body_ids=self._cue_bodies(cue), seed=0)
            associations = []
            for assoc_id in out.get("associations", []):
                associations.append(
                    {
                        "id": assoc_id,
                        "value": self._locations.get(assoc_id),
                        "footprint_sha256": None,
                        "readout_hz": out.get("readout_hz"),
                    }
                )
            return RetrievalResult(
                cue=cue,
                associations=associations,
                confidence=float(out.get("confidence", 0.0)),
                source=self.name,
            )
        if cue == RESOURCE_SYMBOL:
            associations: List[Dict[str, Any]] = []
            details: Dict[str, Any] = {}
            for location_id in lm.LOCATION_IDS:
                body_ids = lm.cue_for_location(location_id)
                out = substrate.present_cue(cue_body_ids=body_ids, seed=0)
                assoc_ids = list(out.get("associations", []))
                details[location_id] = {
                    "readout_hz": out.get("readout_hz"),
                    "associations": assoc_ids,
                    "retrieved": bool(out.get("retrieved")),
                    "confidence": out.get("confidence"),
                    "weight_hash": out.get("weight_hash"),
                }
                for assoc_id in assoc_ids:
                    associations.append({
                        "id": assoc_id,
                        "value": self._locations.get(assoc_id, location_id),
                        "location_id": location_id,
                        "footprint_sha256": None,
                        "readout_hz": out.get("readout_hz"),
                    })
            best = max((float(d.get("readout_hz") or 0.0) for d in details.values()), default=0.0)
            # RetrievalResult is a frozen dataclass, so the per-location detail
            # is exposed on the adapter (and per association) instead.
            self.last_retrieval_details = details
            return RetrievalResult(
                cue=cue,
                associations=associations,
                confidence=min(1.0, best / lm.RETRIEVAL_THRESHOLD_HZ) if lm.RETRIEVAL_THRESHOLD_HZ else 0.0,
                source=self.name,
            )
        raise KeyError(
            f"cue {cue!r} has no population mapping; the real substrate cannot "
            f"be driven with an unmapped cue"
        )

    def erase(self, association_id: str, amount: float) -> Dict[str, Any]:
        substrate = self._load()
        out = substrate.erase(association_id, float(amount))
        self._locations.pop(association_id, None)
        return out

    def snapshot(self) -> Dict[str, Any]:
        substrate = self._load()
        return {
            "exported_state": substrate.export_state(),
            "locations": dict(self._locations),
        }

    def restore(self, handle: Dict[str, Any]) -> None:
        """Restore a substrate snapshot, respecting the Icarus lifecycle contract.

        ``FlySubstrate.import_state`` restores the phase recorded at export time
        (fly/api.py:563), so a snapshot taken while the substrate was RUNNING
        imports as RUNNING. The previous implementation called
        ``substrate.initialize()`` unconditionally, which the substrate forbids
        from any phase other than CREATED (fly/api.py:266-268) — it raised
        ``LifecycleError: initialize() from running`` and failed every
        Icarus-enabled e2e unit in the V3 execution.

        The restore is therefore PHASE-AWARE: it inspects the imported phase and
        performs only the transitions that phase legally allows.

        * CREATED    -> initialize(), then resume()
        * INITIALIZED-> resume()
        * PAUSED     -> resume()
        * RUNNING    -> already running; nothing to do
        * SHUTDOWN   -> refused (import_state maps it to INITIALIZED, so this is
          defensive only)

        Learning is re-armed only when this adapter is configured with learning
        enabled, exactly as ``_load`` does, so a restore never leaves plasticity
        armed on a probe-only adapter.
        """
        from fly.api import FlySubstrate  # noqa: E402

        substrate = FlySubstrate.import_state(handle["exported_state"])
        phase = getattr(substrate, "phase", None)
        phase_value = getattr(phase, "value", str(phase))
        if phase_value == "created":
            substrate.initialize()
            phase_value = "initialized"
        if phase_value == "initialized":
            substrate.resume()
        elif phase_value == "paused":
            substrate.resume()
        elif phase_value == "running":
            pass                      # already running; resume() is illegal here
        else:
            raise RuntimeError(
                f"cannot restore a substrate in phase {phase_value!r}: the "
                "Icarus lifecycle contract offers no legal transition to RUNNING")
        if self.learning_enabled:
            substrate.learning.arm()
        self._substrate = substrate
        self._locations = dict(handle.get("locations", {}))

    def probe(self, cue: str) -> Dict[str, Any]:
        substrate = self._load()
        cue_bodies = self._cue_bodies(cue)
        out = substrate.present_cue(cue_body_ids=cue_bodies, seed=0)
        return {
            "cue": cue,
            "readout_hz": out.get("readout_hz"),
            "retrieved": out.get("retrieved"),
            "n_associations": len(out.get("associations", [])),
            "weight_hash": out.get("weight_hash"),
            "confidence": out.get("confidence"),
        }

    # ------------------------------------------------- ICA-M1-1 location API
    #
    # Location-aware acquisition/retrieval over the delivered v1.1.0 contract.
    # Location identity is carried by the cue/association id (single MN9_L
    # readout limitation, preserved from the Icarus audit); the readout only
    # signals retrieved / not.

    def acquire_location(
        self, location_id: str, n_trials: int, seed_base: int,
        duration_ms: float = 1000.0
    ) -> Dict[str, Any]:
        """Acquire the association for an environmental location via its
        ICA-M01-1 cue, with the characterized drive, and record per-trial
        spike counts so the stability budget is auditable.

        The guard stays ABSOLUTE: it is the substrate's own check inside
        ``run_trial``. A guard event raises ``LifecycleError``; the evidence
        captured up to that point is kept in ``self.last_guard`` and the
        exception is re-raised unchanged.

        The drive population is whatever the adapter was constructed with
        (``characterized_drive_bodies()`` for the Stage 3 protocol). With an
        empty drive the acquisition stimulates the cue alone, which does not
        produce the characterized MN9_L response — that is the configuration
        that produced 0.0 Hz in the 2026-11-12 Stage 3 run.
        """
        cue = lm.cue_for_location(location_id)
        substrate = self._load()
        trials: List[Dict[str, Any]] = []
        original = substrate.run_trial

        def traced(event):
            obs = original(event)
            trials.append({
                "trial_index": obs.trial_index,
                "n_spikes": obs.n_spikes,
                "readout_hz": float(obs.rates_hz.get(lm.READOUT_BODY_ID, 0.0)),
                "weight_hash": obs.weight_hash,
            })
            return obs

        self.last_guard = None
        substrate.run_trial = traced
        try:
            out = substrate.acquire(
                cue_body_ids=cue,
                drive_body_ids=self.drive_body_ids,
                n_trials=int(n_trials),
                seed_base=int(seed_base),
                duration_ms=float(duration_ms),
            )
        except Exception as exc:
            budget = DEFAULT_MAX_SPIKES_PER_TRIAL
            try:
                budget = int(substrate.learning.guard.thresholds.max_spikes_per_trial)
            except Exception:
                pass
            self.last_guard = {
                "fired": "stability guard fired" in str(exc),
                "error": str(exc),
                "exception": type(exc).__name__,
                "trial_spikes": trials[-1] if trials else None,
                "trials_completed": len(trials),
                "max_spikes_per_trial": budget,
            }
            raise
        finally:
            try:
                del substrate.run_trial
            except AttributeError:
                substrate.run_trial = original
        budget = DEFAULT_MAX_SPIKES_PER_TRIAL
        try:
            budget = int(substrate.learning.guard.thresholds.max_spikes_per_trial)
        except Exception:
            pass
        out.update({
            "location_id": location_id,
            "grn": lm.grn_for_location(location_id),
            "mapping_id": lm.MAPPING_ID,
            "mapping_version": lm.MAPPING_VERSION,
            "cue_body_ids": list(cue),
            "drive_body_ids": list(self.drive_body_ids),
            "n_trials": int(n_trials),
            "seed_base": int(seed_base),
            "duration_ms": float(duration_ms),
            "trial_spikes": trials,
            "max_trial_spikes": max((t["n_spikes"] for t in trials), default=0),
            "spike_budget_per_trial": budget,
            "guard_fired": False,
        })
        self._locations[out["id"]] = location_id
        return out

    def retrieve_location(self, location_id: str, seed: int = 0) -> Dict[str, Any]:
        """Present the location's cue and judge retrieval by the FROZEN
        criterion (41.5 Hz) plus the innate-baseline and association checks.

        Distinguishes: correct-cue retrieval, wrong-cue response (readout below
        threshold / no association for that cue), innate activity (readout at
        or below the cue's measured innate MN9_L baseline), and unsupported
        results (unknown location id).
        """
        if location_id not in lm.LOCATION_CUES:
            return {
                "supported": False,
                "location_id": location_id,
                "reason": f"unknown location id; known: {list(lm.LOCATION_CUES)}",
            }
        cue = lm.cue_for_location(location_id)
        out = self._load().present_cue(cue_body_ids=cue, seed=int(seed))
        assoc_ids = list(out.get("associations", []))
        readout = float(out.get("readout_hz") or 0.0)
        registered = any(self._locations.get(a) == location_id for a in assoc_ids)
        retrieved = lm.is_retrieval(readout, location_id, registered)
        return {
            "supported": True,
            "location_id": location_id,
            "grn": lm.grn_for_location(location_id),
            "cue_body_ids": list(cue),
            "readout_hz": readout,
            "threshold_hz": lm.RETRIEVAL_THRESHOLD_HZ,
            "innate_mn9_hz": lm.INNATE_MN9_HZ[location_id],
            "association_registered": registered,
            "associations": assoc_ids,
            "retrieved": retrieved,
            "raw_retrieved_flag": bool(out.get("retrieved")),
            "confidence": out.get("confidence"),
            "weight_hash": out.get("weight_hash"),
            "mapping_id": lm.MAPPING_ID,
            "mapping_version": lm.MAPPING_VERSION,
            "classification": (
                "correct_cue_retrieval"
                if retrieved
                else (
                    "innate_activity"
                    if readout > 0.0 and readout <= lm.INNATE_MN9_HZ[location_id] + 1e-9
                    else "wrong_cue_or_not_retrieved"
                )
            ),
        }

    def blank_trials(self, n: int, seeds: Sequence[int], duration_ms: float = 1000.0) -> Dict[str, Any]:
        """Retention blanks: substrate steps with NO stimulus ports at all —
        the exact blank of the characterized ICA-M01-1 protocol
        (`sub2.step(InputEvent(duration_ms=1000.0, seed=...))` with no ports).

        Plasticity is not armed by a blank, so the weight hash must be
        unchanged afterwards; per-trial observations are returned so the
        retention evidence is auditable (weight hash + readout per blank).
        """
        substrate = self._load()
        from fly.api import InputEvent  # noqa: E402

        trials: List[Dict[str, Any]] = []
        for seed in list(seeds)[: int(n)]:
            obs = substrate.step(InputEvent(duration_ms=float(duration_ms), seed=int(seed)))
            trials.append({
                "seed": int(seed),
                "n_spikes": obs.n_spikes,
                "readout_hz": float(obs.rates_hz.get(lm.READOUT_BODY_ID, 0.0)),
                "weight_hash": obs.weight_hash,
            })
        return {
            "n_blanks": len(trials),
            "trials": trials,
            "weight_hash_first": trials[0]["weight_hash"] if trials else None,
            "weight_hash_last": trials[-1]["weight_hash"] if trials else None,
            "weight_hash_unchanged": bool(trials)
            and all(t["weight_hash"] == trials[0]["weight_hash"] for t in trials),
            "max_spikes": max((t["n_spikes"] for t in trials), default=0),
        }

    def location_of(self, association_id: str) -> Optional[str]:
        """Reverse mapping: association id -> location id (caller-side
        metadata, per the Icarus audit; the substrate itself keys by cue)."""
        return self._locations.get(association_id)


def load_cue_populations(repo: Path = ICARUS_REPO, run: str = DEFAULT_RUN) -> Dict[str, List[int]]:
    """The substrate's own cue populations.

    `cue` is the characterized cue population (GNG521 — the two GRN bodies the
    embodiment module defines and that WP2's P2 acquisition used), and
    `sugar`/`bitter` are the reward-driving populations from Icarus's own GRN
    seed file.
    """
    grn_path = Path(repo) / "data/processed/neuprint_snapshots" / "wp6c_grn_seeds.json"
    populations: Dict[str, List[int]] = {"cue": list(CUE_GRNS)}
    if grn_path.exists():
        grn = json.loads(grn_path.read_text(encoding="utf-8"))
        for name, key in (("sugar", "sugar_R"), ("bitter", "bitter_R")):
            ids = [int(r["bodyId"]) for r in grn.get(key, [])]
            if ids:
                populations[name] = ids
    return populations
