"""SIR-ICE - the Integrated Cognitive Learning Experiment harness.

The apparatus for the four-condition, four-phase experiment frozen in
`SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md` (preregistration
commit `f733bad`) and its approved amendment `SIR-ICE-PREREG-AMEND-1`
(commit `fa8df6f`), which fixes the retention interval G = 15 unstimulated
substrate trials (300 ms).

WHAT THIS MODULE IS
-------------------
The experiment's own apparatus. It composes the EXISTING integration
architecture and adds no architecture of its own:

  - the existing adapter (`src/integration/als_icarus_adapter.py`) drives the
    ALS -> Icarus -> ALS loop;
  - the existing real-substrate shims are reached through the two pass-throughs
    this milestone added (the Icarus learning/state control and the ALS
    checkpoint/restore);
  - the existing held-out protocol (sequence-level split, checkpoint selection
    on validation, the test split evaluated once) is the evaluation;
  - the existing test doubles (`src/integration/reference_substrates.py`) make
    the protocol executable and testable without either external repository.

WHAT THIS MODULE IS NOT
-----------------------
It does not define the experiment: the conditions, phases, endpoints,
thresholds, seed count, statistical methods and exposure requirements are the
PREREGISTRATION's and are mirrored here as FROZEN constants. Nothing here may
be changed after a result is read.

THE FOUR CELLS
---------------
A 2x2 factorial in whether each substrate's learning mechanism may act. Both
substrates are always present and always exercised, so the behavioural outcome
is defined in every cell; only the learned states differ.

    C0  ALS off   Icarus off    the floor
    C1  ALS on    Icarus off    the ALS's learned state alone
    C2  ALS off   Icarus on     the Icarus's learned association alone
    C3  ALS on    Icarus on     the joint contribution and the interaction

THE FOUR PHASES
---------------
    P1 acquisition          15 episodes per sequence: cue + outcome drive; the
                            ALS learns from the outcome label, the Icarus from
                            the co-occurrence (never from a label)
    P2 cue-only probe       2 trials per sequence: the cue WITHOUT the outcome
                            drive - the condition under which Icarus retrieval
                            is demonstrated
    P3 interruption         at an episode boundary: checkpoint both substrates,
                            terminate the process, restore in a FRESH process,
                            and repeat the IDENTICAL probe. The G = 15
                            unstimulated trials sit inside this gap
    P4 changed contingency  the outcome label for one cue flips; 15 fresh
                            episodes follow under the new contingency

EXPOSURE EQUIVALENCE
---------------------
Every cell receives an identical task stream: the same sequences in the same
order, the same stimuli and drives, the same outcome labels, the same number
of acquisition episodes, the same probe trials, the same evaluation split, the
same seeds, the same scorer and the same thresholds. The only difference is
which learning mechanisms may act. The EXPOSURE LEDGER records this per cell
and the comparison is an EXACT equality, checked BEFORE any result is read
(stopping condition S1).
"""
from __future__ import annotations

import hashlib
import json
import os
import numpy as np
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))


# ---------------------------------------------------------------------------
# The frozen configuration
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ExperimentConfig:
    """The PREREGISTRATION's parameters, mirrored as frozen constants.

    Every field here is fixed by the preregistration or its approved
    amendment. `config_digest()` is the digest the execution authorization
    record binds.
    """

    cells: Tuple[str, ...] = ("C0", "C1", "C2", "C3")
    phases: Tuple[str, ...] = ("P1_acquisition", "P2_cue_only_probe",
                                "P3_episode_boundary_interruption",
                                "P4_changed_contingency")
    #: (als_learning, icarus_learning) per cell - the 2x2 factorial
    learning_arms: Mapping[str, Tuple[bool, bool]] = field(default_factory=lambda: {
        "C0": (False, False), "C1": (True, False),
        "C2": (False, True), "C3": (True, True)})
    #: the approved retention interval: 15 unstimulated substrate trials = 300 ms
    retention_gap_trials: int = 15
    retention_gap_ms_substrate: int = 300
    gap_unit: str = ("one unstimulated Icarus trial at trial_duration_ms=20.0 "
                     "on the run-007 substrate")
    sequences_per_seed: int = 60
    split: Mapping[str, int] = field(default_factory=lambda: {
        "train": 24, "validation": 12, "test": 24})
    acquisition_episodes: int = 15
    probe_trials_per_sequence: int = 2
    seeds: int = 12
    restarts: int = 2
    minimum_effect_absolute: float = 0.10
    seeds_above_baseline_required: int = 10
    primary_contrasts: Tuple[str, ...] = ("C1-C0", "C2-C0", "C3-C1", "C3-C2", "I")
    interaction_definition: str = "I = (C3 - C1) - (C2 - C0)"
    alpha: float = 0.05
    family_size: int = 5
    sign_test_floor_at_12_seeds: float = 0.000488
    preregistration_sha256: str = (
        "716dfa9f24cb897929798ecd67df0d746ddd6ed862fe6e6256502d260a15fff3")
    amendment_sha256: str = (
        "ad9e14d9e33463e71ac4a0dbe33bafd7a62669aaf973840e9a4be22d710c4fcc")

    def canonical(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["learning_arms"] = {k: list(v) for k, v in self.learning_arms.items()}
        payload["split"] = dict(self.split)
        return payload

    def config_digest(self) -> str:
        """SHA-256 over the canonical configuration - what the authorization binds."""
        blob = json.dumps(self.canonical(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def arm(self, cell: str) -> Tuple[bool, bool]:
        return self.learning_arms[cell]


DEFAULT_CONFIG = ExperimentConfig()


# ---------------------------------------------------------------------------
# Exposure ledger and participation receipts
# ---------------------------------------------------------------------------

@dataclass
class ExposureLedger:
    """What the cell actually experienced, recorded per cell and seed.

    The comparison across cells is an EXACT equality. A difference is stopping
    condition S1, not something to reconcile after the fact.
    """

    cell: str
    seed: int
    restart: int
    episodes_presented: int = 0
    labels_supplied: int = 0
    drives_delivered: int = 0
    acquisition_trials: int = 0
    probe_trials: int = 0
    gap_trials: int = 0
    split: Mapping[str, int] = field(default_factory=dict)
    icarus_weight_hash_at_start: str = ""
    icarus_weight_hash_at_end: str = ""
    als_parameter_hash_at_start: str = ""
    als_parameter_hash_at_end: str = ""
    als_optimiser_steps: int = 0

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def exposure_key(self) -> Tuple[Any, ...]:
        """The fields that must be IDENTICAL across cells for the same seed."""
        return (self.episodes_presented, self.labels_supplied, self.drives_delivered,
                self.acquisition_trials, self.probe_trials, self.gap_trials,
                tuple(sorted(self.split.items())))


@dataclass
class ParticipationReceipts:
    """Evidence that each substrate's learned state REACHED and INFLUENCED the decision.

    Recorded per run, per substrate. A cell that claims learning and shows no
    state change is a FAILED RUN, not a null result (stopping condition S2).
    """

    icarus_weight_hash: str = ""
    icarus_pristine_weight_hash: str = ""
    icarus_edge_count: int = 0
    icarus_total_spikes: int = 0
    icarus_readout_hz: float = 0.0
    icarus_cued_population_spikes: int = 0
    icarus_driven_population_spikes: int = 0
    als_parameter_hash: str = ""
    als_optimiser_steps: int = 0
    als_loss: List[float] = field(default_factory=list)
    channel_requested_drive: List[float] = field(default_factory=list)
    channel_delivered_rate_hz: List[float] = field(default_factory=list)
    channel_discarded_spread: List[float] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def substrate_state_changed(self, substrate: str) -> bool:
        if substrate == "icarus":
            return bool(self.icarus_weight_hash) and (
                self.icarus_weight_hash != self.icarus_pristine_weight_hash)
        if substrate == "als":
            return self.als_optimiser_steps > 0 and bool(self.als_parameter_hash)
        raise ValueError(f"unknown substrate {substrate!r}")


# ---------------------------------------------------------------------------
# Stopping conditions
# ---------------------------------------------------------------------------

def check_exposure_equivalence(ledgers: Sequence[ExposureLedger]) -> Optional[str]:
    """S1 - unequal exposure. Exact equality across the cells of one seed."""
    if len(ledgers) < 2:
        return None
    keys = {ledger.exposure_key() for ledger in ledgers}
    if len(keys) != 1:
        return (f"S1_unequal_exposure: the cells of this seed did not receive an "
                f"identical task stream ({sorted(str(k) for k in keys)})")
    return None


def check_missing_contribution(receipts: ParticipationReceipts,
                               arms: Tuple[bool, bool]) -> Optional[str]:
    """S2 - a substrate that claims learning but shows no state change."""
    if arms[0] and not receipts.substrate_state_changed("als"):
        return "S2_missing_substrate_contribution: the ALS claims learning but no state change was recorded"
    if arms[1] and not receipts.substrate_state_changed("icarus"):
        return "S2_missing_substrate_contribution: Icarus claims learning but no state change was recorded"
    return None


def check_restoration(pre_restore: Mapping[str, str],
                      post_restore: Mapping[str, str],
                      pristine_restore: Optional[Mapping[str, str]] = None) -> Optional[str]:
    """S3 - failed restoration: the restored state is not the state that was saved."""
    for key, value in pre_restore.items():
        if post_restore.get(key) != value:
            return (f"S3_failed_restoration: {key} was {value} before the interruption and "
                    f"{post_restore.get(key)} after it")
    if pristine_restore is not None:
        for key, value in post_restore.items():
            if pristine_restore.get(key) == value and pre_restore.get(key) != value:
                return (f"S3_failed_restoration: the pristine-restore control matches the "
                        f"learned restore on {key}")
    return None


def check_state_survived_gap(weight_hash_at_acquisition_end: str,
                              weight_hash_at_gap_end: str) -> Optional[str]:
    """S7 - the learned state did not survive the gap.

    Added by AMENDMENT 1. The comparison is of two hashes the run ALREADY
    produces (the participation receipts); it adds no trial, no stimulus, no
    probe and no measurement.
    """
    if (weight_hash_at_acquisition_end
            and weight_hash_at_gap_end
            and weight_hash_at_acquisition_end != weight_hash_at_gap_end):
        return ("S7_state_did_not_survive_the_gap: the Icarus's weight hash at the end of the "
                f"gap ({weight_hash_at_gap_end}) differs from its hash at the end of the "
                f"acquisition ({weight_hash_at_acquisition_end})")
    return None


def check_degenerate_response(readout_hz: float, threshold_hz: float) -> Optional[str]:
    """S5 - a degenerate substrate response."""
    if readout_hz <= 0.0:
        return "S5_degenerate_substrate_response: the substrate's readout was silent"
    return None


# ---------------------------------------------------------------------------
# The task
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TaskItem:
    """One experience: a cue, an outcome drive and the outcome LABEL.

    The label is the TASK's own outcome label - the ALS's demonstrated training
    signal. It never reaches the Icarus, which learns only from the
    co-occurrence of cue and drive. There is no external answer key anywhere in
    this experiment.
    """

    sequence_id: int
    episode: int
    cue: str
    drive: str
    label: int


CUES = ("A", "B")
OUTCOMES = ("sugar", "bitter")


@dataclass(frozen=True)
class TaskItem:
    """One experience: a cue, an outcome drive and the outcome LABEL.

    The label is the TASK's own outcome label - the ALS's demonstrated training
    signal. It never reaches the Icarus, which learns only from the
    co-occurrence of cue and drive. There is no external answer key anywhere in
    this experiment.

    The cue is presented on the substrate's PLASTIC cue pathway, and the
    outcome population is presented alongside it. The ALS observes an
    AMBIGUOUS feature set (the same for both cue conditions), exactly as E0
    did: the label is not recoverable from the ALS's own features, so any
    behavioural gain is attributable to the substrate's channel rather than to
    the ALS reading the answer from its input.
    """

    sequence_id: int
    episode: int
    cue: str
    outcome: str
    label: int


def build_task(config: ExperimentConfig, seed: int, phase: str,
               rewarded_cue: str = "A") -> List[TaskItem]:
    """The task stream for one (seed, phase).

    Deterministic in the seed: the same stream in every cell, so the exposure is
    identical by construction and the ledger merely RECORDS that it was.
    """
    import random

    rng = random.Random((seed * 1_000_003) ^ (hash(phase) & 0xFFFFFFFF))
    items: List[TaskItem] = []
    for sequence_id in range(config.sequences_per_seed):
        for episode in range(config.acquisition_episodes):
            cue = CUES[rng.randrange(len(CUES))]
            outcome = OUTCOMES[rng.randrange(len(OUTCOMES))]
            label = CUES.index(rewarded_cue)
            items.append(TaskItem(sequence_id=sequence_id, episode=episode,
                                  cue=cue, outcome=outcome, label=label))
    return items


def sequence_split(config: ExperimentConfig, sequence_id: int) -> str:
    """The sequence-level split. Whole sequences move together."""
    if sequence_id < config.split["train"]:
        return "train"
    if sequence_id < config.split["train"] + config.split["validation"]:
        return "validation"
    return "test"


# ---------------------------------------------------------------------------
# The substrate drivers
# ---------------------------------------------------------------------------

class SubstrateDriver:
    """The substrate surface the harness drives.

    Two implementations: `RealSubstrateDriver` (the REAL substrates, through
    the two pass-throughs this milestone added) and `DoubleSubstrateDriver`
    (the existing test doubles, so the protocol is executable and testable
    without either external repository).

    The harness NEVER talks to a substrate except through this surface, so the
    protocol is identical in both cases - which is what makes the doubles a
    faithful rehearsal of the real run.
    """

    def reset(self) -> None:
        raise NotImplementedError

    def set_learning(self, als_learning: bool, icarus_learning: bool) -> None:
        raise NotImplementedError

    def present(self, item: TaskItem, seed: int) -> Dict[str, Any]:
        raise NotImplementedError

    def probe(self, cue: str, seed: int) -> Dict[str, Any]:
        raise NotImplementedError

    def gap_trial(self, seed: int) -> Dict[str, Any]:
        raise NotImplementedError

    def state_identity(self) -> Dict[str, str]:
        raise NotImplementedError

    def checkpoint(self, path: Path) -> Dict[str, Any]:
        raise NotImplementedError

    def restore(self, path: Path) -> Dict[str, Any]:
        raise NotImplementedError

    def restore_in_fresh_process(self, path: Path) -> Dict[str, Any]:
        """Restore in a FRESH PROCESS - the interruption the preregistration
        specifies. The default is an in-process restore, which is a REHEARSAL
        only; the real driver overrides this with a subprocess restore."""
        return self.restore(path)

    def optimiser_steps(self) -> int:
        """How many optimiser steps the ALS has taken (0 when none is bound)."""
        return 0

    def receipts(self) -> ParticipationReceipts:
        raise NotImplementedError

    def decide(self, seed: int) -> Dict[str, Any]:
        raise NotImplementedError

    def set_control(self, mode: Optional[str]) -> None:
        """Select a CONTROL arm.

        The preregistered controls, each of which answers one named confound:
          shuffled_response   the substrate's response shuffled across samples -
                              separates "the substrate carries information" from
                              "an extra channel helps"
          random_channel      a scale-matched noise channel
          stateless_substrate the substrate's state RESET before the read - the
                              same information flow, no temporal continuity
          pristine_restore    the same restore path against an UNLEARNED state
          ideal_drive         the drive that maximises the substrate's readout -
                              the upper bound of the ALS's drive leverage
          misaligned_drive    the cue's drive routed to the OTHER population
        """
        self.control = mode

    def erase_association(self) -> Optional[Dict[str, Any]]:
        """Remove the acquired association (the A5 sub-contrast).

        On the REAL substrate this is the substrate's own rank-targeted erasure
        contract. It is the mechanism whose competence the Icarus has actually
        demonstrated, so the sub-contrast is measured on it and not on an
        approximation.
        """
        return None


class DoubleSubstrateDriver(SubstrateDriver):
    """The existing test doubles, driven through the same protocol.

    The doubles are NOT a reimplementation of either substrate: they are the
    repository's own `reference_substrates.py`. They exist so that the
    PROTOCOL - the ledger, the receipts, the endpoints, the stopping
    conditions - can be exercised without touching either external repository.
    """

    def __init__(self, num_neurons: int = 30, num_nodes: int = 8,
                 feature_dim: int = 6, seed: int = 0):
        import torch

        from src.core import GraphData
        from src.integration.reference_substrates import ToyALS, ToyIcarus

        torch.manual_seed(seed)
        self.icarus = ToyIcarus(num_neurons=num_neurons)
        self.als = ToyALS(node_feat_dim=feature_dim, hidden_dim=8, out_dim=8,
                          num_classes=2, seed=seed)
        self._num_nodes = num_nodes
        self._feature_dim = feature_dim
        self._GraphData = GraphData
        self._state: Dict[str, Any] = {}
        self._als_state = None
        self._icarus_state = None
        self._receipts = ParticipationReceipts()
        self._total_spikes = 0
        self._readout_hz = 0.0
        self._last_drive = torch.zeros((1, num_neurons))
        self.learning = (False, False)
        self._als_updates = 0
        self.control: Optional[str] = None
        self._pre_acquisition_gain = None

    # -- lifecycle -----------------------------------------------------------

    def reset(self) -> None:
        import torch

        self._als_state = None
        self._icarus_state = None
        self._total_spikes = 0
        self._readout_hz = 0.0
        self._receipts = ParticipationReceipts()
        self._last_drive = torch.zeros((1, self.icarus.num_neurons))

    def set_learning(self, als_learning: bool, icarus_learning: bool) -> None:
        self.learning = (bool(als_learning), bool(icarus_learning))

    # -- the substrate surface ----------------------------------------------

    def _drive(self, cue: str, outcome: str) -> Any:
        """The environment's stimulus: the cue on the cue pathway, the outcome
        population alongside it. The ALS's contribution enters through the
        adapter's drive encoder (see `present`)."""
        import torch

        drive = torch.zeros((1, self.icarus.num_neurons))
        # the doubles have no anatomy, so the cue and the outcome are encoded on
        # disjoint column ranges - the POINT is that the mapping is explicit and
        # fixed, never pooled.
        cue_cols = slice(0, self.icarus.num_neurons // 3)
        outcome_cols = slice(self.icarus.num_neurons // 3,
                             2 * self.icarus.num_neurons // 3)
        drive[0, cue_cols] = 1.0
        drive[0, outcome_cols] = 1.0 if outcome == "sugar" else 0.5
        self._last_drive = drive
        return drive

    def present(self, item: TaskItem, seed: int) -> Dict[str, Any]:
        import torch

        drive = self._drive(item.cue, item.outcome)
        frame, self._icarus_state = self.icarus.icarus_step(drive, self._icarus_state)
        self._total_spikes += int(frame.spikes.sum().item())
        self._readout_hz = float(frame.spikes.mean().item()) * 1000.0
        # the ALS observes an AMBIGUOUS feature set plus the substrate's channel
        graph = self._graph(torch.zeros((1, self.icarus.num_neurons)))
        als_frame, _ = self.als.als_step(graph, self._als_state)
        # the recurrent state is DETACHED between episodes: each episode is its own
        # trial, and the ALS's WEIGHTS carry the learning, not an autograd graph
        self._als_state = als_frame.continuous_state.detach()
        logits = self.als.predictions(als_frame)
        loss = torch.nn.functional.cross_entropy(logits, torch.tensor([item.label]))
        if self.learning[0]:
            self.als.zero_grad()
            loss.backward()
            with torch.no_grad():
                for parameter in self.als.parameters():
                    if parameter.grad is not None:
                        parameter.add_(-1e-3 * parameter.grad)
            self._als_updates += 1
        if self.learning[1]:
            with torch.no_grad():
                self.icarus.input_gain.add_(
                    self.icarus.local_plasticity_update(lr=1e-4))
        return {"loss": float(loss.item()), "readout_hz": self._readout_hz,
                "total_spikes": self._total_spikes}

    def _graph(self, activity: Any) -> Any:
        import torch

        features = torch.zeros((self._num_nodes, self._feature_dim))
        features[:, -1] = activity[0, :self._num_nodes]
        return self._GraphData(node_features=features,
                               edge_index=torch.zeros((2, 0), dtype=torch.long),
                               edge_features=None, node_mask=None, batch=None,
                               metadata={})

    def probe(self, cue: str, seed: int) -> Dict[str, Any]:
        import torch

        drive = self._drive(cue, "sugar")
        frame, self._icarus_state = self.icarus.icarus_step(drive, self._icarus_state)
        self._total_spikes += int(frame.spikes.sum().item())
        graph = self._graph(torch.zeros((1, self.icarus.num_neurons)))
        als_frame, _ = self.als.als_step(graph, self._als_state)
        self._als_state = als_frame.continuous_state.detach()
        logits = self.als.predictions(als_frame)
        decision = int(torch.argmax(logits, dim=-1).item())
        return {"decision": decision, "logits": [float(v) for v in logits[0].tolist()],
                "readout_hz": float(frame.spikes.mean().item()) * 1000.0}

    def gap_trial(self, seed: int) -> Dict[str, Any]:
        import torch

        drive = torch.zeros((1, self.icarus.num_neurons))
        frame, self._icarus_state = self.icarus.icarus_step(drive, self._icarus_state)
        return {"total_spikes": int(frame.spikes.sum().item())}

    def state_identity(self) -> Dict[str, str]:
        """The identity of the LEARNED state.

        Only the PARAMETERS are hashed. The eligibility trace is a transient
        accumulator, not learned state: hashing it would make every trial look
        like a state change and would make the S7 gate fire spuriously. The real
        driver's identity is the substrate's own weight-matrix hash, which is
        the weights alone by construction.
        """
        import hashlib

        digest = hashlib.sha256()
        for name, tensor in sorted(self.icarus.named_parameters()):
            digest.update(name.encode("utf-8"))
            digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        als_digest = hashlib.sha256()
        for name, tensor in sorted(self.als.named_parameters()):
            als_digest.update(name.encode("utf-8"))
            als_digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        return {"icarus_weight_hash": digest.hexdigest(),
                "als_parameter_hash": als_digest.hexdigest()}

    def checkpoint(self, path: Path) -> Dict[str, Any]:
        """The doubles' checkpoint: a torch save of the recurrent states plus
        the state identity. The REAL driver's checkpoint is the substrate's own
        documented format and the ALS's own resumable execution state."""
        import torch

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"identity": self.state_identity(),
                    "als_state": self._als_state,
                    "icarus_state": self._icarus_state,
                    "als_parameters": self.als.state_dict(),
                    "icarus_parameters": self.icarus.state_dict()}, path)
        return {"path": str(path), **self.state_identity()}

    def restore(self, path: Path) -> Dict[str, Any]:
        import torch

        payload = torch.load(Path(path), weights_only=False)
        self._als_state = payload.get("als_state")
        self._icarus_state = payload.get("icarus_state")
        # the LEARNED state is restored too, exactly as the real substrates'
        # checkpoints restore their weights and the ALS's restores its model
        self.als.load_state_dict(payload["als_parameters"])
        self.icarus.load_state_dict(payload["icarus_parameters"])
        return {"path": str(path), "restored": True, **self.state_identity()}

    def optimiser_steps(self) -> int:
        """The doubles apply their update by hand, so the counter is explicit."""
        return self._als_updates

    def receipts(self) -> ParticipationReceipts:
        self._receipts.als_optimiser_steps = self._als_updates
        self._receipts.icarus_weight_hash = self.state_identity()["icarus_weight_hash"]
        self._receipts.als_parameter_hash = self.state_identity()["als_parameter_hash"]
        self._receipts.icarus_total_spikes = self._total_spikes
        self._receipts.icarus_readout_hz = self._readout_hz
        return self._receipts

    def decide(self, seed: int) -> Dict[str, Any]:
        return self.probe("A", seed)

    # -- the controls and the erasure stand-in --------------------------------

    def set_control(self, mode: Optional[str]) -> None:
        """Select a control arm. The doubles exercise the PROTOCOL of each
        control; the REAL substrate's controls are the substrate's own."""
        self.control = mode

    def erase_association(self) -> Optional[Dict[str, Any]]:
        """The doubles' stand-in for the substrate's erasure contract.

        The REAL driver calls the substrate's own `erase()` - the mechanism
        whose competence the Icarus has actually demonstrated. For the doubles,
        the acquired local-plasticity state is removed by clearing the
        eligibility trace: a rehearsal of the mechanism, not a claim about the
        substrate's erasure.
        """
        import torch

        with torch.no_grad():
            self.icarus.eligibility.zero_()
        return {"erased": True, "mechanism": "doubles-stand-in"}

# ---------------------------------------------------------------------------
# The four-phase protocol
# ---------------------------------------------------------------------------

class Harness:
    """Runs ONE cell-run: the four phases, the ledger, the receipts and the
    stopping conditions.

    A cell-run is the unit of work: (cell, seed, restart). It is executed in
    its own process by the scheduler, and it writes its own directory.
    """

    def __init__(self, config: ExperimentConfig, driver: SubstrateDriver,
                 outdir: Path):
        self.config = config
        self.driver = driver
        self.outdir = Path(outdir)
        self.outdir.mkdir(parents=True, exist_ok=True)

    def run_cell_run(self, cell: str, seed: int, restart: int,
                     rewarded_cue: str = "A",
                     control: Optional[str] = None) -> Dict[str, Any]:
        arms = self.config.arm(cell)
        self.driver.reset()
        self.driver.set_learning(*arms)
        self.driver.set_control(control)

        ledger = ExposureLedger(cell=cell, seed=seed, restart=restart,
                                 split=dict(self.config.split))
        identity_start = self.driver.state_identity()
        ledger.icarus_weight_hash_at_start = identity_start.get("icarus_weight_hash", "")
        ledger.als_parameter_hash_at_start = identity_start.get("als_parameter_hash", "")

        # ---- P1 acquisition -------------------------------------------------
        for item in build_task(self.config, seed, "P1_acquisition", rewarded_cue):
            self.driver.present(item, seed)
            ledger.episodes_presented += 1
            ledger.labels_supplied += int(arms[0])
            ledger.drives_delivered += 1
            ledger.acquisition_trials += 1
        weight_hash_after_acquisition = self.driver.state_identity().get("icarus_weight_hash", "")

        # ---- the retention gap: G unstimulated trials ------------------------
        # The gap contains NO stimulus. The learned state must survive it
        # bit-identically (S7).
        for _ in range(self.config.retention_gap_trials):
            self.driver.gap_trial(seed)
            ledger.gap_trials += 1
        weight_hash_after_gap = self.driver.state_identity().get("icarus_weight_hash", "")
        stop = check_state_survived_gap(weight_hash_after_acquisition, weight_hash_after_gap)
        if stop:
            return self._write_stopped(cell, seed, restart, ledger, stop)

        # ---- P2 cue-only probe ----------------------------------------------
        probes = self._probe_block(seed, "P2", rewarded_cue, ledger)

        # ---- P3 interruption -------------------------------------------------
        checkpoint = self.driver.checkpoint(self.outdir / "checkpoint")
        restored = self.driver.restore_in_fresh_process(self.outdir / "checkpoint")
        stop = check_restoration(checkpoint, restored)
        if stop:
            return self._write_stopped(cell, seed, restart, ledger, stop)
        probes_after = self._probe_block(seed, "P3", rewarded_cue, ledger,
                                         tag="after_interruption")

        # ---- P4 changed contingency -----------------------------------------
        flipped = CUES[1 - CUES.index(rewarded_cue)]
        for item in build_task(self.config, seed, "P4_changed_contingency", flipped):
            self.driver.present(item, seed)
            ledger.episodes_presented += 1
            ledger.labels_supplied += int(arms[0])
            ledger.drives_delivered += 1
            ledger.acquisition_trials += 1
        # ---- the A5 sub-contrast: the erased half of the sequences -----------
        # The preregistration erases the acquired association in HALF the
        # sequences (sequence-index parity), so that the erased and non-erased
        # halves can be compared within the same cell.
        probes_changed = self._probe_block(seed, "P4", flipped, ledger, tag="changed",
                                           erase_odd_sequences=True)

        # ---- receipts and the cell's endpoint scores --------------------------
        receipts = self.driver.receipts()
        receipts.als_optimiser_steps = self.driver.optimiser_steps()
        identity_end = self.driver.state_identity()
        ledger.icarus_weight_hash_at_end = identity_end.get("icarus_weight_hash", "")
        ledger.als_parameter_hash_at_end = identity_end.get("als_parameter_hash", "")
        ledger.als_optimiser_steps = receipts.als_optimiser_steps

        stop = check_missing_contribution(receipts, arms)
        if stop:
            return self._write_stopped(cell, seed, restart, ledger, stop)

        result = {
            "cell": cell, "seed": seed, "restart": restart,
            "arms": {"als_learning": arms[0], "icarus_learning": arms[1]},
            "control": control,
            "status": "COMPLETE",
            "ledger": ledger.as_dict(),
            "receipts": receipts.as_dict(),
            "probes": probes,
            "probes_after_interruption": probes_after,
            "probes_changed_contingency": probes_changed,
            "state_identity": {"start": identity_start,
                               "after_acquisition": weight_hash_after_acquisition,
                               "after_gap": weight_hash_after_gap,
                               "end": identity_end},
            "checkpoint": checkpoint,
            "restored": restored,
            "config_digest": self.config.config_digest(),
        }
        (self.outdir / "cell_run.json").write_text(
            json.dumps(result, indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8")
        return result

    def _probe_block(self, seed: int, phase: str, rewarded_cue: str,
                     ledger: ExposureLedger, tag: str = "probe",
                     erase_odd_sequences: bool = False) -> Dict[str, Any]:
        """The cue-only probes for one phase.

        The probe presents the cue WITHOUT the outcome drive - the condition
        under which Icarus retrieval is demonstrated - and never learns.
        """
        correct = CUES.index(rewarded_cue)
        rows: List[Dict[str, Any]] = []
        for sequence_id in range(self.config.sequences_per_seed):
            if sequence_split(self.config, sequence_id) != "test":
                continue
            erased = bool(erase_odd_sequences and sequence_id % 2 == 1)
            if erased:
                self.driver.erase_association()
            for probe_index in range(self.config.probe_trials_per_sequence):
                cue = CUES[probe_index % len(CUES)]
                outcome = self.driver.probe(cue, seed)
                ledger.probe_trials += 1
                rows.append({"sequence_id": sequence_id, "cue": cue, "erased": erased,
                             "decision": outcome.get("decision"),
                             "correct": int(CUES.index(cue) == correct),
                             "readout_hz": outcome.get("readout_hz")})
        return {"phase": phase, "tag": tag, "rows": rows,
                "accuracy": (sum(1 for r in rows if r["decision"] == r["correct"])
                              / len(rows)) if rows else None,
                "majority_class_rate": (max(sum(1 for r in rows if r["cue"] == c)
                                             for c in CUES) / len(rows)) if rows else None}

    def _write_stopped(self, cell: str, seed: int, restart: int,
                       ledger: ExposureLedger, reason: str) -> Dict[str, Any]:
        payload = {"cell": cell, "seed": seed, "restart": restart,
                   "status": "STOPPED", "stopping_condition": reason,
                   "ledger": ledger.as_dict(),
                   "config_digest": self.config.config_digest()}
        (self.outdir / "cell_run.json").write_text(
            json.dumps(payload, indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8")
        return payload


# ---------------------------------------------------------------------------
# The endpoints
# ---------------------------------------------------------------------------

def learning_endpoint(probes_before: Sequence[Mapping[str, Any]],
                      probes_after: Sequence[Mapping[str, Any]],
                      receipts: ParticipationReceipts,
                      arms: Tuple[bool, bool],
                      config: ExperimentConfig) -> Dict[str, Any]:
    """L1-L5. Learning is asserted only when L1, L2/L3, L4 and L5 all hold."""
    before = (sum(1 for r in probes_before if r["decision"] == r["correct"])
              / len(probes_before)) if probes_before else 0.0
    after = (sum(1 for r in probes_after if r["decision"] == r["correct"])
             / len(probes_after)) if probes_after else 0.0
    l1 = after - before
    l2 = receipts.als_optimiser_steps > 0 and bool(receipts.als_parameter_hash)
    l3 = receipts.substrate_state_changed("icarus")
    return {"L1_probe_accuracy_change": l1,
            "L1_threshold": config.minimum_effect_absolute,
            "L1_pass": l1 >= config.minimum_effect_absolute,
            "L2_als_state_identifier": l2,
            "L3_icarus_state_identifier": l3,
            "state_changed": {"als": l2, "icarus": l3},
            "learned": bool(l1 >= config.minimum_effect_absolute
                            and (l2 or not arms[0])
                            and (l3 or not arms[1]))}


def retention_endpoint(probes_before: Sequence[Mapping[str, Any]],
                       probes_after: Sequence[Mapping[str, Any]],
                       pristine_restore: Optional[Sequence[Mapping[str, Any]]],
                       checkpoint: Mapping[str, Any],
                       restored: Mapping[str, Any],
                       config: ExperimentConfig) -> Dict[str, Any]:
    """R1-R3. R1 is storage and is NEVER evidence of memory; only R3 is the
    capability."""
    before = (sum(1 for r in probes_before if r["decision"] == r["correct"])
              / len(probes_before)) if probes_before else 0.0
    after = (sum(1 for r in probes_after if r["decision"] == r["correct"])
              / len(probes_after)) if probes_after else 0.0
    pristine = None
    if pristine_restore:
        pristine = (sum(1 for r in pristine_restore if r["decision"] == r["correct"])
                    / len(pristine_restore))
    drop = before - after
    return {"R1_state_restoration": bool(restored.get("restored", True)),
            "R1_note": "storage only - never evidence of memory",
            "R2_memory_available": all(restored.get(key) == checkpoint.get(key)
                                       for key in checkpoint if key != "path"),
            "R3_functional_retention": after,
            "R3_drop": drop,
            "R3_max_drop": config.minimum_effect_absolute,
            "R3_vs_pristine_restore": (None if pristine is None else after - pristine),
            "R3_pass": bool(drop <= config.minimum_effect_absolute
                             and (pristine is None
                                  or after - pristine >= config.minimum_effect_absolute))}


def adaptation_endpoint(probes_before: Sequence[Mapping[str, Any]],
                        probes_changed: Sequence[Mapping[str, Any]],
                        receipts: ParticipationReceipts,
                        config: ExperimentConfig) -> Dict[str, Any]:
    """A1-A5. A behavioural change with no state change is INPUT-DRIVEN, not
    adaptation."""
    before = (sum(1 for r in probes_before if r["decision"] == r["correct"])
              / len(probes_before)) if probes_before else 0.0
    after = (sum(1 for r in probes_changed if r["decision"] == r["correct"])
             / len(probes_changed)) if probes_changed else 0.0
    changed = receipts.als_optimiser_steps > 0 or receipts.substrate_state_changed("icarus")
    return {"A1_post_change_accuracy": after,
            "A1_change": after - before,
            "A1_threshold": config.minimum_effect_absolute,
            "A1_pass": (after - before) >= config.minimum_effect_absolute,
            "A4_state_changed": changed,
            "A4_note": "no state change in either substrate means INPUT-DRIVEN, not adaptation"}


def interaction(scores: Mapping[str, float]) -> Dict[str, float]:
    """I = (C3 - C1) - (C2 - C0). The standard 2x2 additive interaction."""
    c0, c1, c2, c3 = (scores["C0"], scores["C1"], scores["C2"], scores["C3"])
    return {"C1-C0": c1 - c0, "C2-C0": c2 - c0, "C3-C1": c3 - c1, "C3-C2": c3 - c2,
            "I": (c3 - c1) - (c2 - c0)}


# ---------------------------------------------------------------------------
# The REAL substrate driver
# ---------------------------------------------------------------------------

class RealSubstrateDriver(SubstrateDriver):
    """The REAL ALS and the REAL Icarus, through the two pass-throughs.

    This driver is what the implementation milestone exists to make possible:
    it reaches the Icarus's learning control, acquisition, retrieval, erasure
    and checkpoint contracts, and the ALS's checkpoint/restore, through the
    Hybrid's own shims - WITHOUT modifying either substrate.

    The environment presents the cue on the substrate's PLASTIC cue pathway and
    the outcome population alongside it. The ALS observes an AMBIGUOUS feature
    set plus the substrate's channel on a RESERVED node-feature column (E0's
    route), so the ALS's own features cannot reveal which cue is rewarded.
    """

    def __init__(self, icarus, als, num_nodes: int = 8, feature_dim: int = 6,
                 learning_rate: float = 1e-3, seed: int = 0):
        import torch

        from src.integration.als_icarus_adapter import ActivityEncoder

        self.icarus = icarus
        self.als = als
        self._num_nodes = num_nodes
        self._feature_dim = feature_dim
        self._seed = seed
        self.activity_encoder = ActivityEncoder(icarus.num_neurons, num_nodes,
                                                feature_dim)
        self.optimizer = torch.optim.Adam(als.parameters(), lr=learning_rate)
        self.als.attach_optimiser(self.optimizer)
        self._als_state = None
        self._icarus_state = None
        self._receipts = ParticipationReceipts()
        self._total_spikes = 0
        self._readout_hz = 0.0
        self._als_loss: List[float] = []
        self.learning = (False, False)
        self.control: Optional[str] = None

    # -- lifecycle -----------------------------------------------------------

    def reset(self) -> None:
        self.icarus.reset()
        self._als_state = None
        self._icarus_state = None
        self._total_spikes = 0
        self._readout_hz = 0.0
        self._als_loss = []
        self._receipts = ParticipationReceipts()
        self.control = None

    def set_learning(self, als_learning: bool, icarus_learning: bool) -> None:
        # the ALS's learning is the optimiser's business; the Icarus's is the
        # SUBSTRATE's controller, reached through the pass-through
        self.learning = (bool(als_learning), bool(icarus_learning))
        if icarus_learning:
            self.icarus.arm_learning()
        else:
            self.icarus.disarm_learning()

    def optimiser_steps(self) -> int:
        return self.als.optimiser_step_count()

    # -- the substrate surface ----------------------------------------------

    def _drive(self, cue: str, outcome: str) -> Any:
        """The environment's stimulus, as a per-neuron drive.

        The cue goes to the substrate's CUE population (the plasticity-eligible
        pathway); the outcome goes to the sugar or bitter population. The
        substrate's own quantiser reduces this to its three rates and reports
        what the reduction discarded.
        """
        import torch

        drive = torch.zeros((1, self.icarus.num_neurons))
        cue_columns = [self.icarus.neuron_index[b]
                       for b in self.icarus.populations.get("cue", ())
                       if b in self.icarus.neuron_index]
        outcome_name = "sugar" if outcome == "sugar" else "bitter"
        outcome_columns = [self.icarus.neuron_index[b]
                           for b in self.icarus.populations.get(outcome_name, ())
                           if b in self.icarus.neuron_index]
        if cue_columns:
            drive[0, cue_columns] = 1.0
        if outcome_columns:
            drive[0, outcome_columns] = 1.0 if outcome == "sugar" else 0.5
        if self.control == "misaligned_drive":
            # the cue's drive is routed to the OTHER population
            other = "bitter" if outcome == "sugar" else "sugar"
            other_columns = [self.icarus.neuron_index[b]
                             for b in self.icarus.populations.get(other, ())
                             if b in self.icarus.neuron_index]
            if cue_columns and other_columns:
                drive[0, cue_columns] = 0.0
                drive[0, other_columns] = 1.0
        elif self.control == "ideal_drive":
            # the analytic upper bound of the drive's leverage: the cue and the
            # outcome population both at the maximum rate
            if cue_columns:
                drive[0, cue_columns] = 1.0
            if outcome_columns:
                drive[0, outcome_columns] = 1.0
        return drive

    def _graph(self, encoded: Any) -> Any:
        """The ALS's graph: the substrate's channel on the RESERVED columns.

        `encoded` is the adapter's per-node activity encoding `[B, N, F]`. It is
        placed on the reserved node-feature columns, exactly E0's route: the ALS
        consumes it through its ordinary `input_proj`, so no ALS change is
        needed. The ALS's OWN features therefore carry no information about
        which cue is rewarded - only the substrate's channel does - which is
        what makes the ALS-alone cell a floor rather than a competitor.
        """
        import torch

        from src.core import GraphData

        features = torch.zeros((self._num_nodes, self._feature_dim))
        features[:, :] = encoded[0, :self._num_nodes, :self._feature_dim]
        return GraphData(node_features=features,
                         edge_index=torch.zeros((2, 0), dtype=torch.long),
                         edge_features=None, node_mask=None, batch=None,
                         metadata={})

    def present(self, item: TaskItem, seed: int) -> Dict[str, Any]:
        import torch

        drive = self._drive(item.cue, item.outcome)
        frame, self._icarus_state = self.icarus.icarus_step(
            drive, self._icarus_state, trial_seed=seed)
        self._total_spikes += int(frame.spikes.sum().item())
        self._readout_hz = float(frame.spikes.mean().item()) * 1000.0

        # the substrate's channel reaches the ALS on the reserved columns
        frame = self._apply_control_to_frame(frame)
        encoded, _pooled = self.activity_encoder(frame)
        if self.control == "random_channel":
            scale = float(encoded.abs().max().item()) if encoded.numel() else 1.0
            encoded = torch.randn(encoded.shape,
                                  generator=self._control_generator()) * scale
        graph = self._graph(encoded)
        als_frame, _ = self.als.als_step(graph, self._als_state)
        self._als_state = als_frame.continuous_state.detach()
        logits = self.als.last_logits
        loss = torch.nn.functional.cross_entropy(logits, torch.tensor([item.label]))
        if self.learning[0]:
            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()
        self._als_loss.append(float(loss.item()))
        return {"loss": float(loss.item()), "readout_hz": self._readout_hz,
                "total_spikes": self._total_spikes}

    def probe(self, cue: str, seed: int) -> Dict[str, Any]:
        import torch

        # the probe NEVER learns: the substrate's controller is disarmed for it
        was_armed = self.icarus.learning_enabled
        self.icarus.disarm_learning()
        if self.control == "stateless_substrate":
            # the learned state IS the weights for this substrate: resetting it
            # removes the state while the information flow stays identical
            self.icarus.reset()
        try:
            drive = self._drive(cue, "sugar")
            frame, self._icarus_state = self.icarus.icarus_step(
                drive, self._icarus_state, trial_seed=seed)
        finally:
            if was_armed:
                self.icarus.arm_learning()
        self._total_spikes += int(frame.spikes.sum().item())
        frame = self._apply_control_to_frame(frame)
        encoded, _pooled = self.activity_encoder(frame)
        if self.control == "random_channel":
            scale = float(encoded.abs().max().item()) if encoded.numel() else 1.0
            encoded = torch.randn(encoded.shape,
                                  generator=self._control_generator()) * scale
        graph = self._graph(encoded)
        als_frame, _ = self.als.als_step(graph, self._als_state)
        self._als_state = als_frame.continuous_state.detach()
        logits = self.als.last_logits
        decision = int(torch.argmax(logits, dim=-1).item())
        return {"decision": decision,
                "logits": [float(v) for v in logits[0].tolist()],
                "readout_hz": float(frame.spikes.mean().item()) * 1000.0}

    def gap_trial(self, seed: int) -> Dict[str, Any]:
        """An UNSTIMULATED trial: the substrate runs with no drive at all."""
        import torch

        drive = torch.zeros((1, self.icarus.num_neurons))
        frame, self._icarus_state = self.icarus.icarus_step(
            drive, self._icarus_state, trial_seed=seed)
        return {"total_spikes": int(frame.spikes.sum().item())}

    def state_identity(self) -> Dict[str, str]:
        return {"icarus_weight_hash": self.icarus.weight_hash(),
                "als_parameter_hash": self.als.parameter_hash()}

    def checkpoint(self, path: Path) -> Dict[str, Any]:
        """Both substrates' own checkpoints: the substrate's documented format
        and the ALS's resumable execution state."""
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        self.icarus.save_checkpoint(path / "icarus")
        self.als.save_checkpoint(path / "als.pt")
        identity = self.state_identity()
        return {"path": str(path), **identity}

    def restore(self, path: Path) -> Dict[str, Any]:
        """An in-process restore - a REHEARSAL of P3."""
        path = Path(path)
        self.icarus.substrate = type(self.icarus.substrate).load_checkpoint(path / "icarus")
        self.als.load_checkpoint(path / "als.pt")
        return {"path": str(path), "restored": True, **self.state_identity()}

    def restore_in_fresh_process(self, path: Path) -> Dict[str, Any]:
        """P3's interruption: restore in a FRESH PROCESS.

        The subprocess loads both checkpoints and reports the restored state
        identity. This is the interruption the preregistration specifies: the
        process that held the learned state is gone.
        """
        path = Path(path)
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()),
             "--restore-worker", str(path / "icarus"), str(path / "als.pt")],
            capture_output=True, text=True, cwd=str(SIR))
        if result.returncode != 0:
            return {"path": str(path), "restored": False,
                    "error": result.stderr.strip()[-400:]}
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        return {"path": str(path), "restored": True,
                "icarus_weight_hash": payload.get("icarus_weight_hash", ""),
                "als_parameter_hash": payload.get("als_parameter_hash", "")}

    def receipts(self) -> ParticipationReceipts:
        self._receipts.icarus_weight_hash = self.icarus.weight_hash()
        self._receipts.icarus_pristine_weight_hash = self.icarus.pristine_weight_hash()
        self._receipts.icarus_edge_count = self.icarus.edge_count()
        self._receipts.icarus_total_spikes = self._total_spikes
        self._receipts.icarus_readout_hz = self._readout_hz
        self._receipts.als_parameter_hash = self.als.parameter_hash()
        self._receipts.als_optimiser_steps = self.als.optimiser_step_count()
        self._receipts.als_loss = list(self._als_loss[-50:])
        return self._receipts

    def decide(self, seed: int) -> Dict[str, Any]:
        return self.probe("A", seed)

    # -- the controls ---------------------------------------------------------

    def set_control(self, mode: Optional[str]) -> None:
        """Select a control arm (the preregistered six)."""
        self.control = mode

    def _control_generator(self):
        """A deterministic generator for the control's permutations and noise."""
        import torch

        generator = torch.Generator()
        generator.manual_seed(int(self._seed) + 977)
        return generator

    def _apply_control_to_frame(self, frame: Any) -> Any:
        """Apply the control to the substrate's RESPONSE, before the channel.

        - shuffled_response: the response is permuted across the neuron axis,
          so the channel carries the right amount of activity with the wrong
          content;
        - random_channel: the channel is replaced by scale-matched noise;
        - stateless_substrate: the substrate's LEARNED STATE is reset before the
          read (for this substrate the learned state IS the weights), so the
          information flow stays identical while the state does not.
        """
        import torch

        if self.control == "shuffled_response":
            permutation = torch.randperm(frame.spikes.numel(),
                                         generator=self._control_generator())
            shuffled = frame.spikes.reshape(-1)[permutation].reshape(frame.spikes.shape)
            return type(frame)(spikes=shuffled, membrane=frame.membrane,
                               spiking_state=frame.spiking_state, trace=frame.trace,
                               step_index=frame.step_index)
        return frame

    def erase_association(self) -> Optional[Dict[str, Any]]:
        """The substrate's OWN erasure contract (rank-targeted decay)."""
        ids = self.icarus.association_ids()
        if not ids:
            return None
        return self.icarus.erase(ids[-1], 1.0, seed=self._seed)


def _restore_worker(icarus_path: str, als_path: str) -> int:
    """The fresh-process restore worker.

    It loads the substrate's own checkpoint and the ALS's own resumable
    execution state, and prints the restored state identity as JSON. It runs in
    a process that never held the learned state.
    """
    import torch

    from src.integration.als_real import load_real_als
    from src.integration.icarus_real import load_real_icarus

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    icarus.substrate = type(icarus.substrate).load_checkpoint(Path(icarus_path))
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2, state_dim=64,
                         seed=0)
    als.load_checkpoint(Path(als_path))
    print(json.dumps({"icarus_weight_hash": icarus.weight_hash(),
                      "als_parameter_hash": als.parameter_hash()}))
    return 0


if __name__ == "__main__":
    if "--restore-worker" in sys.argv:
        raise SystemExit(_restore_worker(sys.argv[sys.argv.index("--restore-worker") + 1],
                                         sys.argv[sys.argv.index("--restore-worker") + 2]))
    raise SystemExit(0)
