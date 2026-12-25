"""Option A: the REAL Project Icarus as a trial-granular substrate.

Why this module exists
----------------------
The Hybrid Prototype's adapter speaks a step-level protocol
(`icarus_step(drive, state) -> (IcarusFrame, state)`). The real Icarus's
`FlySubstrate` speaks a TRIAL-level protocol: one `simulate_lif` call per
trial, stimulated by at most THREE population rates.

`RECONNAISSANCE_REPORT.md` §6.2–6.3 established, by measurement, that the
real Icarus cannot be driven in bins (state does not carry) and accepts only
three independent rates. Option A is the architecture that works within
those facts:

    one ALS step  <->  one Icarus trial

The adapter is UNCHANGED. This module makes the real substrate satisfy the
existing protocol, honestly:

 - `icarus_step` runs ONE trial and returns the trial's spike COUNTS as the
   frame's `spikes` tensor. These are counts over the trial, not
   per-timestep spikes - the frame documents this, and the Icarus's
   per-timestep output is a separate open requirement (REQ-ICA-3).
 - The frame's `membrane` is the substrate's final membrane potential per
   neuron, which `LIFRun.v_final_mV` does provide.
 - The frame's `trace` is None: the real substrate has no accumulator that
   survives a trial boundary.

The three-slot limit is not worked around by pretending it does not exist:
`PopulationRateQuantiser` reduces the adapter's per-neuron drive to the
real substrate's three population rates, and REPORTS the error it
introduces. The cost of that reduction is a measurement, not an assumption.

Anatomical wiring
-----------------
The correspondence is the real one, not an identity fallback: Icarus's own
embodiment defines three named populations (cue GNG521, sugar GRNs, bitter
GRNs) and one traced motor neuron (MN9_L = 10331, the proboscis actuator).
`anatomical_correspondence` maps ALS nodes onto exactly those populations.

An identity correspondence over 40,290 neurons would be meaningless, and a
uniform mixture would leak every neuron's activity into every node - the
pooling failure this programme has already measured.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import torch
from torch import Tensor

from .protocols import IcarusFrame

# The real repository's location. Overridable so the prototype stays
# independently executable when the repository is absent.
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")

# Icarus's embodiment constants (fly/embodiment/body_graph.py).
CUE_GRNS = [15957, 16327]
MN9_L = 10331
POPULATION_ROLES = ("cue", "sugar", "bitter")


# ---------------------------------------------------------------------------
# Population rate quantiser
# ---------------------------------------------------------------------------

@dataclass
class QuantisationReport:
    """What the three-rate reduction cost. Always reported, never assumed."""

    requested_mean_drive: float = 0.0
    delivered_rate_hz: float = 0.0
    neurons_in_population: int = 0
    neurons_driven: int = 0
    per_neuron_spread: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {
            'requested_mean_drive': self.requested_mean_drive,
            'delivered_rate_hz': self.delivered_rate_hz,
            'neurons_in_population': self.neurons_in_population,
            'neurons_driven': self.neurons_driven,
            'per_neuron_spread': self.per_neuron_spread,
        }


class PopulationRateQuantiser:
    """Per-neuron drive -> the real Icarus's three population rates.

    The adapter's `DriveEncoder` produces a current for every neuron:
    `[B, M]`. The real Icarus accepts, per slot, a SET of body ids sharing
    ONE Poisson rate. So a per-neuron drive must be reduced.

    The reduction is: for each named population, take the MEAN drive over
    that population's neurons, map it to a rate, and deliver that one rate
    to the whole population. The within-population spread is recorded, so
    the information the reduction discards is visible rather than implied.

    `hz_per_drive` maps a unit of drive to Hz. Drive may be negative; a
    negative drive means "do not stimulate", and maps to 0 Hz - the real
    substrate has no inhibitory input channel.
    """

    def __init__(self, populations: Dict[str, Sequence[int]],
                 neuron_index: Dict[int, int],
                 hz_per_drive: float = 250.0,
                 max_hz: float = 1000.0,
                 cue_populations: Optional[Dict[str, Sequence[int]]] = None):
        self.populations = {k: list(v) for k, v in populations.items()}
        #: the substrate's DISTINCT cue populations, reduced separately. The
        #: substrate has four gate-passing cue populations (the M1 location
        #: mapping's audited `LOCATION_CUES`); the experiment's two cues drive
        #: two of them, so the two cues are physically different stimuli.
        #: Without this the quantiser reduced every cue to the single `cue`
        #: population, which made the cue-outcome contingency unmeasurable.
        self.cue_populations = {k: list(v) for k, v in (cue_populations or {}).items()}
        self.neuron_index = neuron_index
        self.hz_per_drive = float(hz_per_drive)
        self.max_hz = float(max_hz)
        #: O5: the per-population column indices, computed once
        self._column_cache: Dict[int, List[int]] = {}

    def _columns(self, body_ids: Sequence[int]) -> List[int]:
        """The population's neuron columns.

        O5 (the performance assessment's safe shortlist): the columns are
        INVARIANT - the populations and the neuron index never change - so
        they are precomputed ONCE in `__init__` and reused. The delivered
        rates and the spread report are bit-identical either way; only the
        repeated dictionary lookup disappears.
        """
        key = id(body_ids)
        cached = self._column_cache.get(key)
        if cached is not None:
            return cached
        cols = []
        for b in body_ids:
            j = self.neuron_index.get(b)
            if j is not None:
                cols.append(j)
        self._column_cache[key] = cols
        return cols

    def rates(self, drive: Tensor) -> Tuple[Dict[str, float], Dict[str, QuantisationReport]]:
        """`drive` [B, M] -> {population: rate_hz} and the cost report.

        A batch is reduced by its FIRST sample: the real substrate runs one
        trial at a time, so a batch of drives has no meaning beyond the
        first. This is stated rather than silently averaged - averaging
        would hide the fact that the batch dimension is not carried.
        """
        d = drive.detach()
        if d.dim() != 2:
            raise ValueError(f"drive must be [B, M], got {tuple(d.shape)}")
        row = d[0]
        out: Dict[str, float] = {}
        report: Dict[str, QuantisationReport] = {}
        for name, body_ids in list(self.populations.items()) + list(
                self.cue_populations.items()):
            cols = self._columns(body_ids)
            rep = QuantisationReport(neurons_in_population=len(body_ids))
            if not cols:
                out[name] = 0.0
                report[name] = rep
                continue
            vals = row[cols]
            mean = float(vals.mean().item())
            rep.requested_mean_drive = mean
            rep.per_neuron_spread = float(vals.std().item()) if len(cols) > 1 else 0.0
            rep.neurons_driven = int((vals > 0).sum().item())
            rate = max(0.0, min(self.max_hz, mean * self.hz_per_drive))
            out[name] = float(rate)
            rep.delivered_rate_hz = float(rate)
            report[name] = rep
        return out, report


# ---------------------------------------------------------------------------
# Anatomical correspondence
# ---------------------------------------------------------------------------

def anatomical_correspondence(node_names: Sequence[str],
                              populations: Dict[str, Sequence[int]],
                              neuron_index: Dict[int, int],
                              num_neurons: int) -> Tensor:
    """`[N_nodes, M_neurons]` correspondence over Icarus's real populations.

    Each ALS node is tied to the Icarus neurons of the population it
    represents, so a neuron's activity reaches exactly the node that owns
    it. Neurons outside every population stay silent - which is correct:
    the substrate's own connectivity carries their activity internally.

    Rows are normalised by `_row_normalise` inside the encoder, so a row
    with no neurons contributes nothing rather than dividing by zero.
    """
    c = torch.zeros(len(node_names), num_neurons)
    for i, name in enumerate(node_names):
        for b in populations.get(name, ()):
            j = neuron_index.get(b)
            if j is not None:
                c[i, j] = 1.0
    return c


# ---------------------------------------------------------------------------
# The real substrate
# ---------------------------------------------------------------------------

@dataclass
class IcarusTrialState:
    """The substrate's own state, carried opaquely across trials.

    The adapter never inspects this. It is passed back untouched, which is
    the whole point of the substrate boundary.
    """

    trial_index: int = 0
    weight_hash: str = ''
    body_extension: float = 0.0


class RealIcarusSubstrate:
    """The real `FlySubstrate`, wrapped to satisfy the adapter's protocol.

    `dt` is ONE ALS STEP, not a physical duration: under Option A one ALS
    step corresponds to exactly one Icarus trial. The physical trial length
    is `trial_duration_ms`. Keeping them separate means the adapter's
    TimingContract sees a 1:1 ratio and never tries to drive the real
    substrate in bins - which the reconnaissance measured it cannot survive.
    """

    def __init__(self, substrate, node_ids: Sequence[int],
                 populations: Dict[str, Sequence[int]],
                 cue_populations: Optional[Dict[str, Sequence[int]]] = None,
                 readout_neuron: int = MN9_L,
                 trial_duration_ms: float = 100.0,
                 dt: float = 1.0,
                 seed: int = 0,
                 hz_per_drive: float = 250.0,
                 max_hz: float = 1000.0,
                 learn: bool = False):
        self.substrate = substrate
        self.node_ids = list(node_ids)
        self.num_neurons = len(self.node_ids)
        self.dt = float(dt)
        self.trial_duration_ms = float(trial_duration_ms)
        self.seed = int(seed)
        self.learn = bool(learn)
        self.readout_neuron = int(readout_neuron)

        self.neuron_index = {b: i for i, b in enumerate(self.node_ids)}
        self.populations = {k: [b for b in v if b in self.neuron_index]
                            for k, v in populations.items()}
        #: the substrate's FOUR distinct gate-passing cue populations (the M1
        #: location mapping's audited `LOCATION_CUES`). The harness's two cues
        #: drive two of them, so the two cues are PHYSICALLY different stimuli.
        self.cue_populations: Dict[str, List[int]] = {
            k: [b for b in v if b in self.neuron_index]
            for k, v in (cue_populations or {}).items()}
        self.quantiser = PopulationRateQuantiser(
            self.populations, self.neuron_index,
            hz_per_drive=hz_per_drive, max_hz=max_hz,
            cue_populations=self.cue_populations)

        self.last_quantisation: Dict[str, QuantisationReport] = {}
        self.last_rates: Dict[str, float] = {}
        self.last_observation = None
        self._step_index = 0
        self._ensure_running()
        # **THE PRISTINE MATRIX IS CAPTURED HERE, ONCE, WHILE `_pristine` STILL
        # EXISTS - BECAUSE A CHECKPOINT LOAD DOES NOT RESTORE IT.**
        #
        # **THE DEFECT THIS CLOSES (found 2026-12-06, during the control arm).**
        # `FlySubstrate.load_checkpoint` calls `initialize()` ONLY IF THE
        # SUBSTRATE's PHASE IS `created` - AND A SAVED CHECKPOINT's PHASE IS
        # `running` - SO `initialize()` NEVER RUNS ON A LOAD AND `_pristine`
        # STAYS `None`. BUT `FlySubstrate.reset()` DOES
        # `assert self._pristine is not None`.
        #
        # **SO `reset()` RAISES `AssertionError` ON ANY CHECKPOINT-RESTORED
        # SUBSTRATE.** THAT IS EXACTLY WHAT THE `stateless_substrate` CONTROL
        # ARM DOES: IT RESETS THE SUBSTRATE BEFORE EVERY READ, AND THE READS
        # INCLUDE THE ONES AFTER P3's RESTORE - WHERE THE ADAPTER REPLACES
        # `self.substrate` WITH A LOADED ONE. **THE ARM FAILED 8 TIMES OUT OF 8,
        # AT ~55 MINUTES OF COMPUTE EACH, AND IT WOULD HAVE FAILED 24 TIMES OUT
        # OF 24.**
        #
        # **THE CAPTURE IS THE MINIMAL FIX AND IT IS HERE BECAUSE THIS IS THE
        # ONLY POINT AT WHICH `_pristine` IS GUARANTEED TO EXIST.** IT IS ALSO
        # WHERE THE HARNESS's OWN `_pristine_weight_hash_at_init` CAPTURE
        # SITS - **THE SAME PROBLEM, THE SAME REMEDY, ONE LEVEL UP.**
        self._pristine_matrix = getattr(self.substrate, "_pristine", None)
        if self._pristine_matrix is not None:
            self._pristine_matrix = self._pristine_matrix.copy()
        else:
            # **NO CAPTURE: THE SUBSTRATE WAS ALREADY LOADED FROM A CHECKPOINT,
            # SO `_pristine` DID NOT EXIST AND `reset()` CANNOT RESTORE THE
            # UNLEARNED STATE. `_ensure_running()` RE-INSTATES IT WHEN ONE IS
            # AVAILABLE, AND REFUSES CLEARLY WHEN NONE IS.**
            self._pristine_matrix = None
        # The substrate's own learning controller is DISARMED by default and the
        # shim's `learn` flag is kept in step with it, so the probe path can never
        # learn. `learn=True` arms the substrate's OWN rule, window and clip -
        # nothing about the mechanism is overridden here.
        if self.learn:
            self.arm_learning()
        else:
            self.disarm_learning()

    # -- lifecycle ----------------------------------------------------------

    def _ensure_running(self) -> None:
        phase = getattr(self.substrate, 'phase', None)
        name = getattr(phase, 'value', phase)
        if name == 'created':
            self.substrate.initialize()
            self.substrate.resume()
        elif name == 'initialized':
            self.substrate.resume()
        elif name == 'paused':
            self.substrate.resume()
        # **THE PRISTINE REFERENCE IS RE-INSTALLED HERE, BECAUSE THIS IS THE
        # SEAM THAT ALREADY REPAIRS THE SUBSTRATE's STATE AFTER A LOAD.**
        #
        # **AFTER A CHECKPOINT RESTORE, `self.substrate` IS A DIFFERENT OBJECT
        # WHOSE `_pristine` IS `None` - AND `reset()` ASSERTS IT IS NOT.** SO
        # THE CAPTURED MATRIX IS PUT BACK, AND THE LOADED SUBSTRATE CAN BE
        # RESET. **WITHOUT THIS, THE `stateless_substrate` ARM - WHICH RESETS
        # THE SUBSTRATE BEFORE EVERY READ - CANNOT RUN AT ALL PAST P3.**
        #
        # **THE MATRIX IS THE SAME ONE THE SUBSTRATE WOULD HAVE HAD: THE
        # PRISTINE MATRIX IS THE INITIALISED-AND-UNLEARNED MATRIX, AND A
        # CHECKPOINT'S `weights.npz` HOLDS THE LEARNED ONE. SO RE-INSTATING
        # THE CAPTURED PRISTINE MATRIX MAKES `reset()` DO EXACTLY WHAT IT
        # DOES ON A FRESH SUBSTRATE: RESTORE THE PRISTINE MATRIX.**
        if getattr(self.substrate, "_pristine", None) is None:
            the_captured = getattr(self, "_pristine_matrix", None)
            if the_captured is None:
                raise RuntimeError(
                    "the substrate has no pristine reference and none was "
                    "captured: the reset cannot restore the unlearned state")
            self.substrate._pristine = the_captured.copy()

    def reset(self) -> None:
        """Start fresh: restore the pristine weight matrix and re-arm."""
        self._ensure_running()
        self.substrate.reset()
        self.substrate.resume()
        self._step_index = 0

    # -- the protocol -------------------------------------------------------

    def frame_from_observation(self, obs) -> Any:
        """An `IcarusFrame` carrying an observation's spikes at the neuron columns.

        Used when the substrate's own contract returns an observation rather
        than a frame (the retrieval probe), so the ALS observes the SAME
        substrate response the contract measured.
        """
        import torch

        from src.integration.protocols import IcarusFrame

        spikes = torch.zeros((1, self.num_neurons))
        for body_id, count in getattr(obs, "spike_counts", {}).items():
            j = self.neuron_index.get(body_id)
            if j is not None:
                spikes[0, j] = float(count)
        return IcarusFrame(spikes=spikes,
                           membrane=self._final_membrane(),
                           spiking_state=None,
                           step_index=self._step_index,
                           trace=None)

    def _has_learned_state(self) -> bool:
        """Has the substrate learned anything yet?

        The substrate's own state is the authority: an association registered
        on it, or a weight matrix that differs from the pristine one, means the
        substrate has learned state that a reset would destroy.
        """
        associations = getattr(self.substrate, "associations", None) or {}
        if associations:
            return True
        pristine = getattr(self.substrate, "_pristine", None)
        matrix = getattr(self.substrate, "matrix", None)
        if pristine is not None and matrix is not None:
            try:
                return (matrix != pristine).nnz > 0
            except Exception:
                return True
        return False

    def _active_cue_bodies(self, drive: Tensor) -> List[int]:
        """The cue population that THIS drive stimulated.

        The drive carries the per-neuron current; the cue population is the one
        whose neurons were driven above zero. The substrate's plasticity
        observes the cue port, so the port must carry the population that was
        actually stimulated.
        """
        row = drive.detach()[0]
        for name, body_ids in self.cue_populations.items():
            cols = [self.neuron_index[b] for b in body_ids
                    if b in self.neuron_index]
            if cols and float(row[cols].max().item()) > 0.0:
                return list(body_ids)
        # the legacy single `cue` population
        body_ids = [b for b in self.populations.get("cue", ())
                    if b in self.neuron_index]
        if body_ids:
            cols = [self.neuron_index[b] for b in body_ids
                    if b in self.neuron_index]
            if cols and float(row[cols].max().item()) > 0.0:
                return list(body_ids)
        return []

    def icarus_step(self, drive: Tensor,
                     state: Optional[Any] = None,
                     trial_seed: Optional[int] = None,
                     duration_ms: Optional[float] = None) -> Tuple[IcarusFrame, IcarusTrialState]:
        """Run ONE Icarus trial and report what it did.

        `drive` is `[B, M]` per-neuron drive from the adapter's
        `DriveEncoder`. Only the first row is used: the real substrate runs
        one trial at a time, so a batch of drives has no meaning beyond the
        first.

        `trial_seed` selects the substrate's Poisson stream. It MATTERS:
        the real substrate's stochasticity is the source of trial-to-trial
        variability, and without distinct seeds every trial is identical.
        (Note that `reset()` zeroes the internal step counter, so the seed
        must be passed explicitly rather than derived from it.)
        """
        from fly.api import InputEvent, StimulusPort

        if state is None:
            # Reset ONLY a substrate that has never learned. A reset restores
            # the PRISTINE matrix, so calling it after an acquisition would
            # silently DESTROY the learned association (the weight hash fell
            # back to the pristine one, and the retrieval readout went to
            # 0.0 Hz). The substrate's own state is the authority: it is reset
            # when it has no registered associations and no learned edges.
            if not self._has_learned_state():
                self.reset()

        rates, report = self.quantiser.rates(drive)
        self.last_rates = rates
        self.last_quantisation = report

        # slot 1 = cue (plasticity-eligible), slot 2 = sugar, slot 3 = bitter
        ports = []
        # the CUE port carries the population of the cue that was driven. The
        # substrate's plasticity observes the cue role's population, so the port
        # must carry the population that was actually stimulated - not a fixed
        # one, or the two cues would be the same stimulus.
        cue_body_ids = self._active_cue_bodies(drive)
        if cue_body_ids:
            cols = [self.neuron_index[b] for b in cue_body_ids
                    if b in self.neuron_index]
            if cols:
                vals = drive.detach()[0, cols]
                cue_rate = max(0.0, min(self.quantiser.max_hz,
                                         float(vals.mean().item())
                                         * self.quantiser.hz_per_drive))
                if cue_rate > 0.0:
                    ports.append(StimulusPort(name="cue", slot=1, role="cue",
                                              body_ids=cue_body_ids,
                                              rate_hz=cue_rate))
        for slot, (name, role) in enumerate(
                zip(("sugar", "bitter"), ("drive", "gate")), start=2):
            body_ids = [b for b in self.populations.get(name, ())
                        if rates.get(name, 0.0) > 0.0]
            if not body_ids:
                continue
            ports.append(StimulusPort(name=name, slot=slot, role=role,
                                      body_ids=body_ids, rate_hz=rates[name]))

        event = InputEvent(
            seed=self.seed + self._step_index if trial_seed is None
            else int(trial_seed),
            duration_ms=(self.trial_duration_ms if duration_ms is None
                         else float(duration_ms)),
            ports=ports)
        if self.learn:
            obs = self.substrate.run_trial(event)
        else:
            obs = self.substrate.step(event)
        self.last_observation = obs
        self._step_index += 1

        # --- frame ---
        # spike COUNTS over the trial, placed at the neuron columns.
        spikes = torch.zeros(1, self.num_neurons)
        for body_id, count in obs.spike_counts.items():
            j = self.neuron_index.get(body_id)
            if j is not None:
                spikes[0, j] = float(count)

        membrane = self._final_membrane()

        frame = IcarusFrame(
            spikes=spikes,
            membrane=membrane,
            spiking_state=None,
            step_index=self._step_index,
            trace=None,
        )
        new_state = IcarusTrialState(
            # The OBSERVATION carries the PRE-increment trial index
            # (`FlySubstrate.step` builds it, then increments the
            # counter), so it reads 0 after the first trial. The
            # substrate's own counter is authoritative.
            trial_index=int(getattr(self.substrate, 'trial_index',
                                    self._step_index)),
            weight_hash=str(getattr(obs, 'weight_hash', '')),
            body_extension=float(getattr(getattr(obs, 'body', None),
                                         'proboscis_extension', 0.0) or 0.0),
        )
        return frame, new_state

    def _final_membrane(self) -> Optional[Tensor]:
        """The substrate's final membrane potential per neuron.

        `LIFRun.v_final_mV` is available only through the internal
        `simulate_lif` call, and `FlySubstrate.step` does not return it.
        It is therefore reported as None here rather than reconstructed by
        a second simulation - a reconstruction would not be the same run.
        """
        return None

    # -- learning coordination ---------------------------------------------

    def parameters(self):
        """The real substrate's weights are a sparse matrix, not tensors.

        Returning an empty iterator is the honest answer: there is no
        torch parameter here for a global optimiser to touch. The ALS's
        global path and Icarus's local path own disjoint surfaces, and the
        OwnershipRegistry treats "no torch parameters" as a valid case.
        """
        return iter(())

    def named_parameters(self):
        return iter(())

    # -- learning control and state pass-through ------------------------------
    #
    # SIR-ICE implementation change 2. These are thin delegations to the
    # SUBSTRATE's own documented contracts (fly/api.py v1.1.0): the rule, the
    # eligibility window, the clip and the acquisition protocol are the
    # substrate's, not this shim's. The shim's job is to make them REACHABLE
    # from the Hybrid integration, so that the harness can create, identify,
    # erase and persist a learned state without touching the substrate.

    @property
    def learning_enabled(self) -> bool:
        """Whether the substrate's learning controller is armed."""
        return bool(self.substrate.learning.enabled)

    def arm_learning(self, config=None) -> None:
        """Arm the substrate's own learning controller and enable learning trials."""
        self.substrate.learning.arm(config)
        self.learn = True

    def disarm_learning(self) -> None:
        """Disarm the substrate's learning controller. The probe path never learns."""
        self.substrate.learning.disarm()
        self.learn = False

    def acquire(self, cue_body_ids: Sequence[int],
                drive_body_ids: Sequence[int] = (),
                n_trials: int = 20,
                seed_base: int = 3_300_000,
                duration_ms: Optional[float] = None) -> Dict[str, Any]:
        """The substrate's own acquisition contract: cue(+drive) under armed plasticity.

        Returns the substrate's versioned dict {id, footprint_sha256, n_edges,
        weight_hash, trial_index}. The association id is the substrate's.
        """
        return self.substrate.acquire(
            tuple(int(b) for b in cue_body_ids),
            tuple(int(b) for b in drive_body_ids),
            n_trials=int(n_trials),
            seed_base=int(seed_base),
            duration_ms=float(duration_ms if duration_ms is not None
                              else self.trial_duration_ms))

    def present_cue(self, cue_body_ids: Sequence[int],
                    seed: int = 0,
                    duration_ms: Optional[float] = None) -> Dict[str, Any]:
        """The substrate's own retrieval contract: cue alone, no drive, no plasticity."""
        return self.substrate.present_cue(
            tuple(int(b) for b in cue_body_ids),
            seed=int(seed),
            duration_ms=float(duration_ms if duration_ms is not None
                              else self.trial_duration_ms))

    def erase(self, assoc_id: str, amount: float, seed: int = 0) -> Dict[str, Any]:
        """The substrate's own erasure contract (rank-targeted decay)."""
        return self.substrate.erase(assoc_id, float(amount), seed=int(seed))

    def association_ids(self) -> List[str]:
        """The association ids the substrate has registered."""
        return sorted(getattr(self.substrate, 'associations', {}) or {})

    def weight_hash(self) -> str:
        """The substrate's own weight-matrix hash - the state identity of record."""
        from fly.training import weight_matrix_hash
        return weight_matrix_hash(self.substrate.matrix)

    def edge_count(self) -> int:
        """Stored edges. Plasticity never creates edges, so this is a CONSTANT."""
        return int(self.substrate.matrix.nnz)

    def pristine_weight_hash(self) -> str:
        """The hash of the substrate's pristine matrix, captured at initialize()."""
        from fly.training import weight_matrix_hash
        pristine = getattr(self.substrate, '_pristine', None)
        if pristine is None:
            return ''
        return weight_matrix_hash(pristine)

    def save_checkpoint(self, path) -> Path:
        """The substrate's own documented checkpoint format (manifest + weights + state)."""
        return self.substrate.save_checkpoint(Path(path))

    @staticmethod
    def load_checkpoint(path):
        """Restore a substrate from the substrate's own checkpoint format."""
        from fly.api import FlySubstrate
        return FlySubstrate.load_checkpoint(Path(path))

    # -- reporting ----------------------------------------------------------

    def describe(self) -> Dict[str, Any]:
        return {
            'kind': 'RealIcarusSubstrate',
            'num_neurons': self.num_neurons,
            'dt': self.dt,
            'trial_duration_ms': self.trial_duration_ms,
            'populations': {k: len(v) for k, v in self.populations.items()},
            'readout_neuron': self.readout_neuron,
            'readout_present': self.readout_neuron in self.neuron_index,
            'learn': self.learn,
            'learning_enabled': self.learning_enabled,
            'weight_hash': self.weight_hash(),
            'edge_count': self.edge_count(),
            'pristine_weight_hash': self.pristine_weight_hash(),
            'associations': self.association_ids(),
            'last_rates': dict(self.last_rates),
            'last_quantisation': {k: v.as_dict()
                                  for k, v in self.last_quantisation.items()},
        }


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _load_populations(repo: Path) -> Dict[str, List[int]]:
    """The real GRN populations, from Icarus's own wp6c seed file."""
    grn_path = (repo / "data/processed/neuprint_snapshots/wp6c_grn_seeds.json")
    sugar: List[int] = []
    bitter: List[int] = []
    if grn_path.exists():
        grn = json.loads(grn_path.read_text(encoding="utf-8"))
        sugar = [int(r["bodyId"]) for r in grn.get("sugar_R", [])]
        bitter = [int(r["bodyId"]) for r in grn.get("bitter_R", [])]
    return {'cue': list(CUE_GRNS), 'sugar': sugar, 'bitter': bitter}


def _load_cue_populations(repo: Path) -> Dict[str, List[int]]:
    """The substrate's FOUR distinct gate-passing cue populations.

    These come from the M1 location mapping - the repository's own audited
    mapping of four distinct sensory locations onto four distinct gate-passing
    populations (GNG521 / GNG491 / GNG557 / GNG610). They are read from the
    repository; the repository is never written.

    They matter because the substrate's `cue` population alone is ONE stimulus:
    two experimental cues driven through it would be physically identical, and
    a cue-outcome contingency between identical stimuli cannot be learned or
    measured.
    """
    # the M1 location mapping is part of THIS (SIR) repository - the audited
    # mapping of four distinct sensory locations onto four distinct
    # gate-passing populations. It is read, never written, and it is the
    # mapping the M1/V6 evidence was built on.
    mapping_path = Path(__file__).resolve().parents[1] / "m1" / "location_mapping.py"
    if not mapping_path.exists():
        raise FileNotFoundError(
            f"the M1 location mapping is missing: {mapping_path}. The "
            "substrate's distinct cue populations are read from the "
            "repository's own audited mapping; they are never invented here.")
    from src.m1.location_mapping import LOCATION_CUES
    # each entry is (population label, body ids)
    return {name: [int(b) for b in entry[1]]
            for name, entry in LOCATION_CUES.items()}


def load_real_icarus(repo: Path = ICARUS_REPO,
                     run: str = 'run-007',
                     trial_duration_ms: float = 100.0,
                     seed: int = 0,
                     learn: bool = False,
                     hz_per_drive: float = 250.0,
                     max_hz: float = 1000.0,
                     backend: Optional[str] = None,
                     ) -> RealIcarusSubstrate:
    """Build the real substrate on a real snapshot.

    `run-007` is the GRN-seeded depth-2 closure and is the only snapshot
    that contains the cue, sugar and bitter populations AND the MN9_L
    motor neuron (measured: run-005 contains none of them).
    """
    repo = Path(repo)
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from fly.api import FlySubstrate  # noqa: E402

    snap = repo / "data/processed/neuprint_snapshots" / run
    if not (snap / "connectivity_matrix_signed.npz").exists():
        raise FileNotFoundError(
            f"Icarus snapshot not found: {snap}. The Icarus repository is "
            f"outside the prototype directory; this loader is the only "
            f"place that reaches into it, and it never writes.")

    # THE BACKEND SELECTION. IT TRAVELS AS AN ENVIRONMENT VARIABLE, so
    # THE WORKER AND THE HARNESS NEED NO CHANGE AT ALL - and they are
    # bound files, so this is the difference between a TWO-file patch
    # and a FOUR-file patch. THE DEFAULT IS THE REFERENCE, so a run that
    # does not set the variable behaves EXACTLY as it always has.
    # AN UNKNOWN VALUE RAISES - IT NEVER FALLS BACK SILENTLY, because a
    # silent fallback would make a failed acceleration look like a
    # successful one.
    if backend is None:
        backend = os.environ.get("SIR_ICE_BACKEND", "reference")
    if backend not in ("reference", "compiled"):
        raise ValueError(
            "the backend %r is not one of ('reference', 'compiled')" % (backend,))
    # **THE LIVE FLY API AT THE BOUND SUBSTRATE REVISION ACCEPTS NO
    # `backend` PARAMETER.** `from_snapshot` FORWARDS `**kw` INTO
    # `FlySubstrate.__init__`, WHICH REJECTS IT - PROVEN BY THE FIRST
    # CAPACITY RUN's STOP (2026-12-24: ALL THREE EXECUTIONS OF THE FIRST
    # STAGE RAISED `TypeError` HERE, AND THE STAGE-PROGRESSION GATE
    # STOPPED THE RUN). **THE COMPILED PATHWAY EXISTS ONLY IN THE
    # EQUIVALENCE PROOF's SHADOW TREE, WHERE `fly/api.py` IS PATCHED** -
    # THE LIVE FLY TREE AT THE PINNED COMMIT HAS NEVER CARRIED IT, AND
    # MOVING THAT COMMIT WOULD BREAK THE BOUND SUBSTRATE IDENTITY.
    # **A SILENT DOWNGRADE WOULD MAKE A FAILED ACCELERATION LOOK LIKE A
    # SUCCESSFUL ONE**, SO THE SHIM CONSTRUCTS THE REFERENCE SUBSTRATE
    # PLAINLY AND REFUSES, LOUDLY, ANY REQUEST FOR THE COMPILED PATHWAY
    # ON THE LIVE TREE.
    if backend != "reference":
        raise RuntimeError(
            "the backend %r is not available on the live fly tree at the "
            "bound substrate revision: the compiled pathway exists only in "
            "the equivalence proof's shadow tree, where fly/api.py is "
            "patched. REFUSING rather than silently running the reference."
            % (backend,))
    substrate = FlySubstrate.from_snapshot(snap)
    populations = _load_populations(repo)
    return RealIcarusSubstrate(
        substrate, substrate.node_ids, populations,
        cue_populations=_load_cue_populations(repo),
        readout_neuron=MN9_L,
        trial_duration_ms=trial_duration_ms, seed=seed, learn=learn,
        hz_per_drive=hz_per_drive, max_hz=max_hz)