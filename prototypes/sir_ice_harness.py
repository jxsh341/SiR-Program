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
import statistics
import os
import numpy as np
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

#: THE SIX PREREGISTERED CONTROL ARMS. **THIS IS THE SINGLE DEFINITION, AND
#: THE SCHEDULER IMPORTS IT FROM HERE** - so the execution manifest, the queue
#: and the harness cannot disagree about what a control arm is.
#:
#: **THE HARNESS's DRIVER IMPLEMENTS ALL SIX** (`set_control` and the six
#: branches behind it), **BUT NOTHING EVER PASSED A CONTROL TO `run_cell_run`**:
#: the worker called `run_cell_run(args.cell, args.seed, args.restart)` with no
#: control, and the scheduler names a control unit by the COMPOUND cell string
#: `C3/<arm>`, which `config.arm()` then refused with a KeyError. **THE 144
#: CONTROL ARMS WERE THEREFORE NEVER EXECUTABLE.** The KeyError is the SAFE
#: failure - nothing ran, and nothing could be miscounted - but it means the
#: control arm was never wired, and that was found only because the execution
#: was about to start.
CONTROL_ARMS = ("shuffled_response", "random_channel", "stateless_substrate",
                "pristine_restore", "ideal_drive", "misaligned_drive")


# ---------------------------------------------------------------------------
# PHASE-LEVEL TELEMETRY - OBSERVATION ONLY.
#
# The specification is `docs/SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md`, and it
# was frozen BEFORE this code existed, because a telemetry specification
# written after the implementation is a description, not a specification.
#
# THE GOVERNING CONSTRAINT: telemetry must not change scientific behaviour.
# So this collector:
#   * only READS the clock and the process's own resource counters;
#   * never touches the substrates, the seeds, the RNG, the parameters, or the
#     order of any operation;
#   * writes to its OWN file, never into `cell_run.json`, so the cell-run's
#     evidence stays byte-identical with and without it;
#   * samples resources only at PHASE BOUNDARIES, never inside the hot loop,
#     because sampling inside the loop would distort the thing being measured.
#
# AND THE DECISIVE TEST is the acceptance test in the specification: the
# cell-run's artefacts must be byte-identical with and without this
# collector. That test is in `tests/test_sir_ice_telemetry.py`.
# ---------------------------------------------------------------------------

class PhaseTelemetry:
    """PER-PHASE TIMING AND RESOURCE ACCOUNTING. OBSERVATION ONLY.

    Every value it records is MEASURED, and every stage entry carries its
    call count - a stage measured once and a stage measured 2,175 times are
    not comparable, and a profile that does not say which it is will mislead
    exactly as the frozen cost model did.
    """

    #: THE STAGES. Named here so that a typo cannot silently create an
    #: unlabelled stage, and so the specification and the code agree.
    STAGES = ("input_preparation", "substrate_trial", "als_forward",
              "als_backward", "substrate_acquisition", "checkpoint_serialise",
              "checkpoint_restore", "coordination", "probe", "gap",
              "acquisition", "verification", "storage")

    #: THE NESTING RELATION, DECLARED IN ONE PLACE. A stage's INCLUSIVE
    #: duration CONTAINS its children's INCLUSIVE durations, so the stages
    #: CANNOT BE SUMMED AS INDEPENDENT WORK. `acquisition` wraps
    #: `present_sequence`, which runs the substrate's trials, the input
    #: preparation, the ALS's forward and backward passes, AND the
    #: substrate's own acquisition protocol.
    #:
    #: IT WAS OMITTED, AND THE COST WAS A FACTOR OF 1.94: the reported total
    #: was 198.7 minutes where the true timed work was 102.6. The stages'
    #: SUM DOUBLE-COUNTS the nested stages.
    NESTING = {
        "acquisition": ("substrate_trial", "input_preparation", "als_forward",
                        "als_backward", "substrate_acquisition"),
        "substrate_acquisition": (),
        "substrate_trial": (),
        "input_preparation": (),
        "als_forward": (),
        "als_backward": (),
        "checkpoint_serialise": (),
        "checkpoint_restore": (),
        "coordination": (),
        "probe": (),
        "gap": (),
        "verification": (),
        "storage": (),
    }

    def __init__(self, enabled: bool = True):
        self.enabled = bool(enabled)
        self._wall: Dict[str, float] = {s: 0.0 for s in self.STAGES}
        self._cpu: Dict[str, float] = {s: 0.0 for s in self.STAGES}
        self._calls: Dict[str, int] = {s: 0 for s in self.STAGES}
        self._bytes: Dict[str, int] = {s: 0 for s in self.STAGES}
        self._samples: List[Dict[str, Any]] = []
        self._run: Dict[str, Any] = {}

    # -- the timer ----------------------------------------------------------

    def stage(self, name: str):
        """A context manager timing ONE stage. Returns immediately if off."""
        import time

        if not self.enabled:
            return _NullStage()
        if name not in self._wall:
            raise KeyError(f"unknown telemetry stage {name!r}; the stages are "
                           f"{sorted(self.STAGES)}")
        return _TimedStage(self, name, time.perf_counter, time.process_time)

    def _record(self, name: str, wall: float, cpu: float) -> None:
        self._wall[name] += wall
        self._cpu[name] += cpu
        self._calls[name] += 1

    def add_bytes(self, name: str, n: int) -> None:
        """Count bytes written in a stage. It does not write anything."""
        if self.enabled and name in self._bytes:
            self._bytes[name] += int(n)

    # -- the resource samples ----------------------------------------------

    def sample(self, at: str) -> None:
        """Sample the process's resources at a PHASE BOUNDARY.

        Not inside the hot loop: `psutil`'s RSS read costs microseconds and
        the disk counters cost more, and either would distort the stage it
        was measuring.
        """
        if not self.enabled:
            return
        import os
        import time
        record: Dict[str, Any] = {"at": at}
        try:
            import psutil
            proc = psutil.Process(os.getpid())
            with proc.oneshot():
                mem = proc.memory_info()
                record["rss_bytes"] = int(mem.rss)
                record["rss_peak_bytes"] = int(proc.memory_info().peak_wset
                                               if hasattr(proc.memory_info(), "peak_wset")
                                               else mem.rss)
                record["cpu_s"] = float(sum(proc.cpu_times()[:2]))
                io = proc.io_counters()
                record["read_bytes"] = int(getattr(io, "read_bytes", 0) or 0)
                record["write_bytes"] = int(getattr(io, "write_bytes", 0) or 0)
        except Exception:
            # THE TELEMETRY MUST NEVER BREAK THE RUN. If the resource
            # counters are unavailable, the stage timings still stand.
            record["rss_bytes"] = None
        record["wall_s"] = time.perf_counter()
        self._samples.append(record)

    def set_run(self, **fields: Any) -> None:
        """Record the run's identity, for provenance."""
        self._run.update(fields)

    # -- the output ---------------------------------------------------------

    #: THE TOP-LEVEL STAGES: THOSE THAT ARE NOT A CHILD OF ANY STAGE. NOT
    #: "those with no children" - the leaves have no children and are still
    #: nested inside their parent. (An early version of the corrected
    #: analyser made exactly that mistake, and the independent clock caught
    #: it: C2's timed work came out at 120.0 min against the clock's 239.1.)
    @classmethod
    def _the_top_level_stages(cls) -> Tuple[str, ...]:
        children = set()
        for kids in cls.NESTING.values():
            children.update(kids)
        return tuple(s for s in cls.STAGES if s not in children)

    def as_dict(self) -> Dict[str, Any]:
        _TOP_LEVEL = self._the_top_level_stages()
        stages = {}
        for name in self.STAGES:
            if not self._calls[name]:
                continue
            wall = self._wall[name]
            cpu = self._cpu[name]
            children = self.NESTING.get(name, ())
            exclusive_wall = wall - sum(self._wall[c] for c in children)
            stages[name] = {
                "n_calls": self._calls[name],
                "wall_s": round(wall, 6),
                "cpu_s": round(cpu, 6),
                # THE INCLUSIVE duration is `wall_s`; the EXCLUSIVE duration
                # is this stage's own work, with its children's time removed.
                "the_inclusive_s": round(wall, 6),
                "the_exclusive_s": round(exclusive_wall, 6),
                "the_children": list(children),
                "the_mean_wall_s": round(wall / self._calls[name], 6),
                "the_mean_cpu_s": round(cpu / self._calls[name], 6),
                "bytes_written": self._bytes[name],
            }
        return {
            "schema": "sir-ice-phase-telemetry-v1",
            # WHAT KIND OF EVIDENCE THIS IS, DECLARED IN THE FILE ITSELF. The
            # engineering evidence and the scientific evidence are different
            # kinds of thing and must never be conflated: this file is about
            # where the computational resources went, and it is evidence about
            # NOTHING in the experiment's hypotheses. No value here may enter
            # an endpoint, an analysis, or a claim about what the experiment
            # demonstrated.
            "the_kind_of_evidence": "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE",
            "the_separation_from_the_scientific_evidence": (
                "`cell_run.json` is the SCIENTIFIC EVIDENCE: the preregistered "
                "endpoints, the ledger, the receipts and the probes. THIS FILE "
                "is the ENGINEERING EVIDENCE: where the computational "
                "resources went. The two are never conflated - no value in "
                "this file may enter an endpoint, an analysis, or a claim "
                "about what the experiment demonstrated. A cost profile is not "
                "a finding about cognition."),
            "the_run": self._run,
            "the_stages": stages,
            "the_resource_samples": self._samples,
            # THE CELL'S TIMED WORK: THE TOP-LEVEL STAGES' INCLUSIVE SUM.
            # NOT THE SUM OF EVERY STAGE - the stages nest, and that sum
            # double-counts. The top-level stages are those that are not a
            # child of any other stage.
            "the_totals": {
                "wall_s": round(sum(self._wall[s] for s in _TOP_LEVEL), 6),
                "cpu_s": round(sum(self._cpu[s] for s in _TOP_LEVEL), 6),
                "the_calculation": (
                    "the sum of the TOP-LEVEL stages' inclusive wall_s, where "
                    "the top-level stages are those that are not a child of "
                    "any other stage. THIS IS THE CELL'S TIMED WORK. It is "
                    "NOT the sum of every stage: the stages nest, and that "
                    "sum double-counts the nested ones."),
            },
            # THE OLD SUM, PRESERVED AND LABELLED. It is kept so that a
            # reader can see the defect rather than have it disappear.
            "the_sum_of_every_stage_wall_s": round(sum(self._wall.values()), 6),
            "the_sum_of_every_stage_wall_s_is_NOT_the_cell_cost": (
                "THIS DOUBLE-COUNTS. The stages nest: `acquisition` contains "
                "the substrate's trials, the input preparation, the ALS's "
                "forward and backward passes and the substrate's acquisition "
                "protocol. Kept only so the correction is auditable."),
            "the_provenance": {
                "the_observed": (
                    "DIRECTLY OBSERVED IN THIS RUN: every stage's wall_s, "
                    "cpu_s and n_calls (the collector's clock), every "
                    "resource sample's wall_s, cpu_s, rss_bytes and io "
                    "counters (the phase clock), and the run's identity."),
                "the_calculated": (
                    "CALCULATED FROM THE OBSERVED VALUES, NOT OBSERVED: each "
                    "stage's the_exclusive_s (the inclusive duration minus "
                    "its children's inclusive durations), the_totals (the "
                    "top-level stages' inclusive sum), the CPU/wall ratio, "
                    "and the_sum_of_every_stage_wall_s."),
                "the_calculation_of_the_exclusive_duration": (
                    "the_exclusive_s[stage] = wall_s[stage] - "
                    "sum(wall_s[child] for child in NESTING[stage])"),
                "the_calculation_of_the_totals": (
                    "the_totals.wall_s = sum(wall_s[s] for s in the top-level "
                    "stages), where a top-level stage is one that is not a "
                    "child of any other stage"),
                "there_are_no_estimates_and_no_projections_in_this_file": (
                    "Every value is either observed or calculated from "
                    "observed values by the arithmetic stated above."),
            },
        }

    def write(self, path: Path) -> Optional[Path]:
        """Write the telemetry to its OWN file. Never into `cell_run.json`."""
        if not self.enabled:
            return None
        path = Path(path)
        path.write_text(json.dumps(self.as_dict(), indent=1, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
        return path


class _NullStage:
    """The no-op context manager used when telemetry is disabled."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _TimedStage:
    """Times ONE stage with both clocks."""

    def __init__(self, telemetry: "PhaseTelemetry", name: str, wall_clock, cpu_clock):
        self._telemetry = telemetry
        self._name = name
        self._wall_clock = wall_clock
        self._cpu_clock = cpu_clock
        self._w0 = 0.0
        self._c0 = 0.0

    def __enter__(self):
        self._w0 = self._wall_clock()
        self._c0 = self._cpu_clock()
        return self

    def __exit__(self, *exc):
        self._telemetry._record(self._name,
                                 self._wall_clock() - self._w0,
                                 self._cpu_clock() - self._c0)
        return False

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
    #: the ACQUISITION/PROBE trial duration.
    #:
    #: This is a MEASUREMENT, not a preference. The substrate's retrieval
    #: readout was measured against the trial duration on the real run-007
    #: substrate, with the cue's own population and the characterised drive
    #: (15 acquisition trials, then the substrate's own `present_cue`):
    #:
    #:     100 ms ->  10.0 Hz   (below the 41.5 Hz threshold)
    #:     120 ms ->  33.3 Hz   (below)
    #:     150 ms ->   6.7 Hz   (below)
    #:     180 ms ->  55.6 Hz   (ABOVE - retrieved)
    #:     200 ms ->  60.0 Hz   (above)
    #:     250 ms ->  64.0 Hz   (above)
    #:    1000 ms ->  77.0 Hz   (above; the M1/V6 characterised regime)
    #:
    #: 180 ms is the shortest measured duration that retrieves, and it costs
    #: 5.6x less than 1000 ms. The cost is decisive: the full 240-unit set at
    #: 1000 ms would take ~756 h on four workers (~504 h on six), which is not
    #: a feasible execution envelope, while 180 ms is ~180 h.
    #:
    #: The RETENTION GAP is a separate quantity (G = 15 unstimulated trials at
    #: `gap_trial_duration_ms`, 300 ms total) and is NOT affected by this
    #: parameter.
    substrate_trial_duration_ms: float = 180.0
    #: the unstimulated GAP trial's duration. G = 15 x 20 ms = 300 ms - the
    #: approved retention interval, unchanged.
    gap_trial_duration_ms: float = 20.0
    #: the approved retention interval: 15 unstimulated substrate trials = 300 ms
    retention_gap_trials: int = 15
    retention_gap_ms_substrate: int = 300
    gap_unit: str = ("one unstimulated Icarus trial at gap_trial_duration_ms=20.0 "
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
    #: A5's erasure amount, FROZEN (readiness correction 4).
    #:
    #: The substrate's own `erase()` contract defines `amount` in [0,1] as
    #: `cycles = round(25 * amount)` of the rank-targeted decay. The Icarus
    #: repository's own frozen erasure validation (PHASE_7P4_PREG: "c1
    #: selective erasure: aloneA mn9 == 0 at cycle 25") pins the substrate's
    #: demonstrated COMPLETE erasure at 25 cycles, i.e. `amount = 1.0`.
    #:
    #: A5's contrast is "erased vs. non-erased half of the sequences", so the
    #: erased half must be ERASED - a partial amount would make the contrast a
    #: dose comparison, not an erasure contrast, and would change the
    #: preregistered manipulation. The amount is therefore fixed at the
    #: substrate's validated complete-erasure point, in EVERY arm that erases
    #: (C2 and C3, both parities of the A5 sub-contrast), and the parity
    #: allocation is unchanged.
    #:
    #: This does NOT change the preregistered manipulation: the preregistration
    #: fixes the parity allocation and the 0.10 threshold, and leaves the
    #: amount as an implementation constant of the substrate's own contract.
    erasure_amount: float = 1.0
    #: the substrate's own erasure contract: amount -> cycles = round(25*amount)
    erasure_contract_cycles_per_unit: int = 25
    #: the arms in which the A5 erasure contrast is measured (the preregistration
    #: scopes A5 "within C2 and C3")
    erasure_contrast_cells: Tuple[str, ...] = ("C2", "C3")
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
    #: the VALIDATION-split probes used for checkpoint selection. They are
    #: substrate operations and are therefore counted and compared across cells
    #: exactly like the test probes (readiness correction 3).
    validation_probe_trials: int = 0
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
                self.acquisition_trials, self.probe_trials,
                self.validation_probe_trials, self.gap_trials,
                tuple(sorted(self.split.items())))


@dataclass
class ParticipationReceipts:
    """Evidence that each substrate's learned state REACHED and INFLUENCED the decision.

    Recorded per run, per substrate. A cell that claims learning and shows no
    state change is a FAILED RUN, not a null result (stopping condition S2).
    """

    icarus_weight_hash: str = ""
    #: THE SUBSTRATE'S PRISTINE WEIGHT HASH, CAPTURED AT RESET.
    #:
    #: preregistration §8 requires "the substrate's pristine weight hash before
    #: acquisition". It read EMPTY in the first authorized real cell-run, for
    #: a MECHANICAL reason: the substrate's `_pristine` attribute is set only
    #: by `initialize()`, and a CHECKPOINT LOAD produces a substrate whose
    #: `_pristine` is None - so `pristine_weight_hash()` returned '' after the
    #: P3 restore. The hash is therefore CAPTURED AT RESET, while `_pristine`
    #: still exists, and THAT captured value is what the receipt reports. A
    #: required receipt that is present-but-empty is an ABSENT receipt, and
    #: preregistration S2 stops the analysis on an absent one.
    icarus_pristine_weight_hash: str = ""
    icarus_edge_count: int = 0
    icarus_total_spikes: int = 0
    #: THE MN9_L READOUT POPULATION'S RATE, IN Hz.
    #:
    #: preregistration §8 requires "the per-node response for the cued, driven
    #: and readout populations". This field held the WHOLE-BRAIN MEAN SPIKE
    #: RATE (`frame.spikes.mean() * 1000`), not the readout population's rate
    #: - a different quantity under the same name, which is worse than an
    #: absent one: it looks like a measurement of the readout and is not.
    #: It is now the MN9_L readout's OWN rate, read at the readout
    #: population's columns.
    icarus_readout_hz: float = 0.0
    #: THE CUED AND DRIVEN POPULATIONS' SPIKE COUNTS. preregistration §8
    #: requires the receipts to carry "the per-node response for the cued,
    #: driven and readout populations". These two fields were DECLARED and
    #: NEVER WRITTEN, so every evidence record carried a constant 0 for
    #: them - indistinguishable from a MEASURED zero, and therefore evidence
    #: of nothing. They are now Optional[int] defaulting to None: None means
    #: "NOT MEASURED", and a measured zero is a real measurement. The
    #: distinction is the whole point.
    icarus_cued_population_spikes: Optional[int] = None
    icarus_driven_population_spikes: Optional[int] = None
    als_parameter_hash: str = ""
    als_optimiser_steps: int = 0
    als_loss: List[float] = field(default_factory=list)
    #: the ALS's OWN training report (readiness correction 1): which mechanism
    #: ran, how many episodes, what the loss function was, whether the
    #: gradient was clipped, and whether a checkpoint was selected on the
    #: VALIDATION split.
    als_training: Dict[str, Any] = field(default_factory=dict)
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
    seed: int = 0


def build_task(config: ExperimentConfig, seed: int, phase: str,
               rewarded_cue: str = "A") -> List[TaskItem]:
    """The task stream for one (seed, phase).

    Deterministic in the seed: the same stream in every cell, so the exposure is
    identical by construction and the ledger merely RECORDS that it was.
    """
    import random

    # THE PHASE HASH MUST BE DETERMINISTIC. Python's builtin `hash()` is
    # randomised per process for str (PYTHONHASHSEED), so the harness's first
    # implementation drew a DIFFERENT task stream for the same (seed, phase)
    # in every run - the seed did not identify the task. The test suite passed
    # only when a run happened not to collide; a run with a colliding phase
    # hash produced an identical P1 and P4 stream and failed.
    #
    # `hashlib.blake2b` is stable across processes, platforms and releases.
    phase_digest = hashlib.blake2b(phase.encode("utf-8"), digest_size=8).digest()
    phase_hash = int.from_bytes(phase_digest, "big")
    rng = random.Random((seed * 1_000_003) ^ (phase_hash & 0xFFFFFFFF))
    items: List[TaskItem] = []
    for sequence_id in range(config.sequences_per_seed):
        # THE SEQUENCE'S CUE IS FIXED. The preregistration's P1 is "15
        # acquisition episodes per sequence. Each presents A cue population and
        # an outcome drive as co-occurring stimuli", and P2 probes "the cue
        # population" of that sequence without the drive. A sequence is
        # therefore ONE cue-outcome association, repeated for its 15 episodes.
        #
        # The harness's first implementation drew a RANDOM cue for every
        # episode, so a sequence mixed cues while the substrate acquired only
        # the FIRST item's association: the two substrates were trained on
        # different tasks, and the ALS's label did not correspond to the cue
        # the probe presented.
        cue = CUES[rng.randrange(len(CUES))]
        # THE CONTINGENCY (readiness correction 1, consequence of it).
        # The preregistration's task is "cue-outcome conditioning": the
        # outcome follows the cue. The rewarded cue is paired with sugar
        # and the other cue with bitter, and the ALS's supervised label is
        # that cue's OUTCOME class - E2's own POP mapping
        # ({"sugar": 0, "bitter": 1}).
        #
        # The implementation milestone's task stream drew the outcome
        # INDEPENDENTLY of the cue and gave the ALS a constant label
        # (the rewarded cue's index). Under that wiring the ALS could not
        # learn the mapping at all: the primary endpoint was pinned at
        # chance before any measurement, because the training label and
        # the probe's expected answer were different quantities.
        # The contingency follows the CUE. P4's changed contingency is
        # expressed by the CALLER passing the other cue as `rewarded_cue`
        # (the harness's own P4 block does exactly that), so P1 and P4 differ.
        outcome = "sugar" if cue == rewarded_cue else "bitter"
        label = OUTCOMES.index(outcome)
        for episode in range(config.acquisition_episodes):
            items.append(TaskItem(sequence_id=sequence_id, episode=episode,
                                  cue=cue, outcome=outcome, label=label))
    return items


def group_by_sequence(items: Sequence[TaskItem]) -> List[Tuple[int, List[TaskItem]]]:
    """The task items grouped by sequence, in order.

    The ALS's training episode is one sequence's acquisition episodes, so the
    harness must present a sequence's items together.
    """
    grouped: Dict[int, List[TaskItem]] = {}
    for item in items:
        grouped.setdefault(item.sequence_id, []).append(item)
    return [(sequence_id, grouped[sequence_id]) for sequence_id in sorted(grouped)]


def the_next1_unit_id(cell: str, seed: int, restart: int) -> str:
    """The canonical unit id shared by the harness's evidence binding and the runner."""
    return f"{cell}_seed{int(seed):02d}_restart{int(restart):02d}"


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

    #: **THE `stateless_substrate` ARM's RESET IS SUPPRESSED FOR THE VALIDATION
    #: PROBES** (found 2026-12-06). **THE DEFECT: THE ARM RESETS THE SUBSTRATE
    #: BEFORE *EVERY* PROBE - INCLUDING THE VALIDATION PROBES THAT CHECKPOINT
    #: SELECTION USES. SO THE ASSOCIATION WAS WIPED BEFORE IT WAS EVER
    #: MEASURED, THE SUBSTRATE's STATE HASH WAS THE PRISTINE ONE, AND S2 FIRED:
    #: THE ARM STOPPED ITSELF ON THE VERY CONDITION IT CREATES.**
    #:
    #: **THE PREREGISTRATION's §5.2 READS: "the substrate's state RESET before
    #: THE READ - the same information flow, no temporal continuity". THE READS
    #: ARE THE FOUR PREREGISTERED PROBE BLOCKS. THE VALIDATION PROBES ARE NOT
    #: READS - THEY ARE CHECKPOINT SELECTION, AND THEIR OWN CONTRACT SAYS THEY
    #: MEASURE "the substrate's CURRENT state".** SO THE ARM's SEMANTICS APPLY
    #: TO THE MEASUREMENT BLOCKS AND NOT TO THE SELECTION.
    #:
    #: **IT IS ON THE BASE CLASS, FOR THE SAME REASON `_telemetry_stage` IS: SO
    #: THAT BOTH DRIVERS INHERIT IT AND THE DEFECT CANNOT RECUR IN ONE OF
    #: THEM.** AND THE NUMBER OF SUPPRESSED PROBES IS COUNTED, SO THE ARTEFACT
    #: SAYS HOW MANY VALIDATION PROBES RAN WITHOUT THE ARM's RESET - A CONTROL
    #: THAT SILENTLY DEVIED FROM ITS OWN SEMANTICS WOULD BE THE WORST KIND OF
    #: CONTROL.
    _control_reset_suppressed: bool = False
    _control_reset_suppressed_count: int = 0

    def set_control_reset_suppressed(self, suppressed: bool) -> None:
        """Suppress the control arm's reset for one measurement.

        **USED ONLY BY THE HARNESS, AROUND THE CHECKPOINT-SELECTION CALLS.**
        """
        self._control_reset_suppressed = bool(suppressed)

    def control_reset_suppressed_count(self) -> int:
        """How many probes ran with the arm's reset suppressed."""
        return int(self._control_reset_suppressed_count)

    def record_control_restore(self, restored: Mapping[str, Any],
                               pristine_hash: str) -> None:
        """**THE `pristine_restore` ARM's EFFECT, RECORDED** (found 2026-12-07).

        **ON THE BASE CLASS, FOR THE SAME REASON `_telemetry_stage` IS: SO BOTH
        DRIVERS INHERIT IT AND NO ARM CAN SILENTLY BECOME INERT.** THE DEFAULT
        RECORDS NOTHING, WHICH IS CORRECT FOR AN ARM THAT DOES NOT RESTORE.
        """
        self._control_restored_icarus_weight_hash = str(
            restored.get("icarus_weight_hash", ""))
        self._control_pristine_icarus_weight_hash = str(pristine_hash)

    def control_effect(self) -> Dict[str, Any]:
        """WHAT THE CONTROL ARM ACTUALLY DID - SO AN INERT ONE IS REFUSED.

        (found 2026-12-07) **TWO OF THE SIX ARMS RAN, COMPLETED, WROTE A FULL
        ARTEFACT, AND WERE BITWISE IDENTICAL TO THE PLAIN C3 THEY ARE SUPPOSED
        TO CONTROL.** THE `shuffled_response` ARM PERMUTED A SPIKE TENSOR THE
        CHANNEL NEVER READ, AND THE `pristine_restore` ARM HAD **NO
        IMPLEMENTATION AT ALL** - THERE WAS NO `if self.control ==
        "pristine_restore"` ANYWHERE IN THE DRIVER.

        **SO THE EFFECT IS RECORDED, PER ARM, IN TERMS THE VERIFIER CAN CHECK:**
        - `shuffled_response`: THE NUMBER OF PERMUTATIONS APPLIED TO THE
          OBSERVATION - **WHICH MUST BE NON-ZERO, BECAUSE THE PERMUTATION IS
          WHAT THE ARM IS**;
        - `pristine_restore`: THE RESTORED STATE'S HASH, WHICH MUST BE THE
          **PRISTINE** ONE - **BECAUSE RESTORING THE LEARNED STATE IS THE
          PLAIN C3**;
        - `stateless_substrate`: THE NUMBER OF RESETS - **WHICH MUST BE
          NON-ZERO**;
        - `random_channel`, `ideal_drive`, `misaligned_drive`: THE CHANNEL
          DELIVERY AND THE REQUESTED DRIVE, WHICH MUST DIFFER FROM THE PLAIN
          C3's.

        **IT IS ON THE BASE CLASS, FOR THE SAME REASON `_telemetry_stage` IS:
        SO BOTH DRIVERS INHERIT IT AND NO ARM CAN SILENTLY BECOME INERT.**
        """
        return {"the_control": getattr(self, "control", None),
                "the_permutations_applied": int(
                    getattr(self, "_control_permutations_applied", 0)),
                "the_resets_applied": int(
                    getattr(self, "_control_resets_applied", 0)),
                "the_restored_icarus_weight_hash": str(
                    getattr(self, "_control_restored_icarus_weight_hash", "")),
                "the_pristine_icarus_weight_hash": str(
                    getattr(self, "_control_pristine_icarus_weight_hash", ""))}

    def _telemetry_stage(self, name: str):
        """THE DRIVER's TELEMETRY STAGE, or a no-op when there is none.

        The DRIVER owns the hot path, so the driver needs the collector. The
        driver holds it as `self.telemetry` - the HARNESS sets it on the
        driver it holds - and when that is None, a driver used on its own,
        the stage costs nothing.

        IT IS A METHOD OF THIS BASE CLASS, AND IT MUST BE. It was a
        MODULE-LEVEL FUNCTION until the first instrumented real execution
        found it: the real driver called `self._telemetry_stage("als_backward")`
        and raised `AttributeError: 'RealSubstrateDriver' object has no
        attribute '_telemetry_stage'`. Because the failing call was inside
        the ALS-LEARNING branch, the defect was INVISIBLE in the cells that
        do not learn and FATAL in the cells that do - C1 and C3 failed while
        C0 and C2 ran. It is here, on the BASE class, so that BOTH drivers
        inherit it and the defect cannot recur in one of them.
        """
        tel = getattr(self, "telemetry", None)
        if tel is None:
            return _NullStage()
        return tel.stage(name)

    def _readout_neuron_columns(self) -> List[int]:
        """The READOUT population's NEURON columns.

        The readout is MN9_L (body 10331), the frozen M1 readout, and it is
        the FOURTH column of the preregistered channel. The receipt's readout
        rate must be measured at the SAME neurons the channel uses, or the
        receipt and the channel would be describing different things.

        ON THE REAL PATH the readout's column comes from the substrate's own
        channel definition - the preregistration's (cue / sugar / bitter /
        MN9_L) - so the receipt and the channel cannot diverge.

        ON THE REHEARSAL PATH there is no MN9_L and no anatomical index. The
        readout is then the substrate's LAST column: an EXPLICIT, NAMED
        choice, so the receipt's readout rate is a measurement of a specific
        neuron and never a silent whole-brain mean.
        """
        neuron_index = getattr(self.icarus, "neuron_index", None)
        if neuron_index:
            try:
                columns = self._channel_columns()
                if len(columns) >= 4:
                    bodies = [int(b) for b in columns[3]]
                    idx = [int(neuron_index[b]) for b in bodies
                           if b in neuron_index]
                    if idx:
                        return idx
            except Exception:
                pass
            try:
                from src.m1.location_mapping import READOUT_BODY_ID

                idx = neuron_index.get(int(READOUT_BODY_ID))
                if idx is not None:
                    return [int(idx)]
            except Exception:
                pass
            return []
        num_neurons = int(getattr(self.icarus, "num_neurons", 0) or 0)
        return [num_neurons - 1] if num_neurons > 0 else []

    def _accumulate_spikes(self, frame: Any, cue_columns: List[int],
                           outcome_columns: List[int]) -> None:
        """Accumulate the substrate's spike counts, BY POPULATION.

        preregistration §8 requires the receipts to carry "the per-node
        response for the cued, driven and readout populations". The total
        spike count and the whole-frame mean rate were recorded, but the
        CUED and DRIVEN populations' own counts were declared and never
        written - so every evidence record carried a constant 0 for them,
        which is indistinguishable from a MEASURED zero.

        The counts come from the substrate's OWN spike vector at the
        population's columns: the cue population's columns for the cued
        count, the outcome population's columns for the driven count. A
        population with no columns contributes 0 rather than an error,
        because a population that does not exist in this substrate cannot
        have spiked.
        """
        import torch

        spikes = frame.spikes
        self._total_spikes += int(spikes.sum().item())
        # THE READOUT POPULATION'S OWN RATE, IN Hz - NOT THE WHOLE-BRAIN MEAN.
        #
        # The receipt's `icarus_readout_hz` used to hold `spikes.mean() * 1000`,
        # the mean spike rate over EVERY neuron in the substrate. That is a
        # different quantity under the readout's name, and preregistration §8
        # asks for "the per-node response for the cued, driven and READOUT
        # populations" - so the receipt must carry the READOUT POPULATION's
        # response.
        #
        # THE READOUT'S COLUMNS COME FROM THE HARNESS'S OWN CHANNEL DEFINITION,
        # so the receipt and the channel read the SAME neurons. If the readout
        # has no columns in this substrate, the rate is left at 0.0 rather than
        # silently replaced by the whole-brain mean - a readout that does not
        # exist has no rate, and that is a different fact from a readout at
        # some average rate.
        readout_idx = [int(c) for c in (getattr(self, "_readout_columns", None) or [])
                       if 0 <= int(c) < int(spikes.shape[-1])]
        if readout_idx:
            sel = spikes[..., readout_idx].float()
            duration_s = max(float(getattr(frame, "duration_s", 0.0) or 0.0), 1e-3)
            self._readout_hz = float(sel.sum().item()) / (duration_s * len(readout_idx))
        width = int(spikes.shape[-1])
        for columns, attribute in ((cue_columns, "_cued_population_spikes"),
                                    (outcome_columns, "_driven_population_spikes")):
            idx = [int(c) for c in (columns or []) if 0 <= int(c) < width]
            if not idx:
                continue
            count = int(spikes[..., idx].sum().item())
            setattr(self, attribute, int(getattr(self, attribute)) + count)

    def reset(self) -> None:
        raise NotImplementedError

    def set_learning(self, als_learning: bool, icarus_learning: bool) -> None:
        raise NotImplementedError

    def set_als_training_allowed(self, allowed: bool) -> None:
        """Bind whether the ALS may UPDATE ITS WEIGHTS for the next item.

        The preregistration's held-out protocol (§6.1) requires that the
        TEST split is never used for training or model selection, and the
        VALIDATION split is used for selection only. The ALS's supervised
        updates therefore happen on the TRAIN split's sequences only; on the
        validation and test sequences the label is still DELIVERED (so the
        information access is identical in every cell) but the ALS's readout
        stays frozen, as the preregistration's cells require.
        """
        self.als_training_allowed = bool(allowed)

    def set_erasure_amount(self, amount: float) -> None:
        """Bind the FROZEN A5 erasure amount (readiness correction 4)."""
        self.erasure_amount = float(amount)

    def set_next1_cue_drive_amplitudes(self, amplitudes: Mapping[str, float]) -> None:
        """Bind the outcome-independent, cue-specific drive amplitudes.

        The outcome population receives the SAME amplitude as the cue population
        for the CURRENT cue. The values are applied to the drive tensor and then
        read back from that tensor; they are never inferred from the outcome.
        """
        import math

        bound = {str(cue): float(value) for cue, value in amplitudes.items()}
        if not bound or any(not math.isfinite(value) or value <= 0.0
                            for value in bound.values()):
            raise ValueError("NEXT-1 cue drive amplitudes must be finite and positive")
        self._next1_cue_drive_amplitudes = bound

    def _next1_cue_amplitude(self, cue: str) -> float:
        """The declared amplitude for this cue, independent of its outcome."""
        return float(getattr(self, "_next1_cue_drive_amplitudes", {}).get(cue, 1.0))

    def configure_next1_independence(
            self, generated_mapping: Mapping[str, Any],
            identity_set: Sequence[str], expected_trial_count: int) -> None:
        """Arm D3/D5 evidence capture for ONE acquisition phase.

        The mapping is generated before the first acquisition trial. The expected
        count is the PLANNED count, not len(records), so an incomplete acquisition
        cannot make the completeness check vacuous.
        """
        if not isinstance(expected_trial_count, int) or expected_trial_count <= 0:
            raise ValueError("the NEXT-1 expected acquisition count must be positive")
        if not identity_set or not isinstance(generated_mapping.get("the_mapping"), Mapping):
            raise ValueError("the NEXT-1 mapping and identity set are required")
        self._next1_generated_mapping = dict(generated_mapping)
        self._next1_identity_set = tuple(str(v) for v in identity_set)
        self._next1_identity_columns = {
            identity: index for index, identity in enumerate(self._next1_identity_set)}
        self._next1_expected_trial_count = expected_trial_count
        self._next1_records: List[Dict[str, Any]] = []
        self._next1_recording = True

    def _next1_visible_identity(self, cue: str) -> str:
        """The identity the ALS must see for the NEXT acquisition trial."""
        if not getattr(self, "_next1_recording", False):
            return cue
        index = len(self._next1_records)
        mapping = self._next1_generated_mapping["the_mapping"]
        if str(index) not in mapping:
            raise KeyError(f"the generated D3 mapping has no trial index {index}")
        return str(mapping[str(index)])

    def _record_next1_trial(self, item: "TaskItem") -> None:
        """Capture ONE realised trial from the actual applied drive tensor.

        This runs only after the graph was assembled and the substrate step was
        invoked. Both amplitudes were read back in `_drive`, at the application
        point; missing observations are not defaulted.
        """
        if not getattr(self, "_next1_recording", False):
            return
        from prototypes.sir_next1_independence import (
            derive_misaligned_drive, derive_outcome_blind_drive)

        index = len(self._next1_records)
        visible_identity = self._next1_visible_identity(item.cue)
        sources = dict(getattr(self, "_last_applied_amplitudes", {}))
        # Deliberately index, rather than .get(): an absent applied amplitude is
        # an instrument failure and must stop the acquisition.
        if getattr(self, "control", None) == "misaligned_drive":
            the_misrouted = getattr(self, "_last_misrouted_drive", None)
            if not isinstance(the_misrouted, dict) or not the_misrouted:
                raise RuntimeError(
                    "the misaligned-drive control left no misrouted-population "
                    "observation, so its evidence cannot be captured")
            sources["the_misrouted_population_amplitude"] = float(
                the_misrouted["the_amplitude"])
            drive_record = derive_misaligned_drive(
                item.cue, {item.cue: float(the_misrouted["the_amplitude"])},
                item.outcome, the_source_values=sources,
                the_misrouted_population=str(the_misrouted["the_population"]))
        else:
            cue_amplitude = sources["the_cue_population_amplitude"]
            drive_record = derive_outcome_blind_drive(
                item.cue, {item.cue: cue_amplitude}, item.outcome,
                the_source_values=sources)
        self._next1_records.append({
            "the_trial_index": index,
            "the_true_cue": item.cue,
            "the_visible_identity": visible_identity,
            "the_outcome": item.outcome,
            "the_drive": drive_record,
        })

    def next1_independence_evidence(
            self, *, the_unit_id: Optional[str] = None,
            the_cell: Optional[str] = None, the_seed: Optional[int] = None,
            the_restart: Optional[int] = None,
            the_config_digest: Optional[str] = None) -> Dict[str, Any]:
        """Freeze and return the gate's mandatory realised-evidence object.

        Calling this ends P1 capture, so P4 trials cannot silently enter the P1
        outcome stream. Cue magnitudes are re-derived from the realised records;
        disagreement within a cue fails closed. When the unit identity is
        supplied, the evidence is bound to that identity and to a content digest,
        which the runner can verify before dispatch.
        """
        from prototypes.sir_next1_independence import (
            derive_misaligned_drive, derive_outcome_blind_drive)

        self._next1_recording = False
        records = list(getattr(self, "_next1_records", []))
        if not records:
            raise RuntimeError("no realised NEXT-1 acquisition records were captured")
        the_control_arm = ("misaligned_drive"
                           if getattr(self, "control", None) == "misaligned_drive"
                           else None)
        magnitudes: Dict[str, float] = {}
        for record in records:
            cue = str(record["the_true_cue"])
            if the_control_arm == "misaligned_drive":
                value = float(record["the_drive"]["the_source_values"][
                    "the_misrouted_population_amplitude"])
            else:
                value = float(record["the_drive"]["the_source_values"][
                    "the_cue_population_amplitude"])
            if cue in magnitudes and repr(magnitudes[cue]) != repr(value):
                raise RuntimeError(f"cue {cue!r} has inconsistent applied amplitudes")
            magnitudes[cue] = value
        the_evidence: Dict[str, Any] = {
            "the_records": records,
            "the_generated_mapping": dict(self._next1_generated_mapping),
            "the_identity_set": tuple(self._next1_identity_set),
            "the_expected_trial_count": int(self._next1_expected_trial_count),
            "the_cue_magnitudes": magnitudes,
            "the_derive": (derive_misaligned_drive
                           if the_control_arm == "misaligned_drive"
                           else derive_outcome_blind_drive),
        }
        if the_control_arm is not None:
            the_evidence["the_control_arm"] = the_control_arm
        if the_unit_id is not None:
            from prototypes.sir_next1_independence_gate import (
                the_realised_evidence_capture_digest,
                THE_REALISED_EVIDENCE_BINDING_SCHEMA)

            the_evidence["the_unit_id"] = str(the_unit_id)
            the_evidence["the_binding"] = {
                "the_schema": THE_REALISED_EVIDENCE_BINDING_SCHEMA,
                "the_unit_id": str(the_unit_id),
                "the_cell": None if the_cell is None else str(the_cell),
                "the_seed": None if the_seed is None else int(the_seed),
                "the_restart": None if the_restart is None else int(the_restart),
                "the_config_digest": the_config_digest,
                "the_capture_digest": the_realised_evidence_capture_digest(the_evidence),
            }
        return the_evidence

    def set_substrate_acquisition_allowed(self, allowed: bool) -> None:
        """Whether a sequence's presentation may ACQUIRE a substrate association.

        The preregistration's P4 is explicit: "the Icarus's association is
        **left in place** (its reversal is a known negative)". The substrate
        must therefore NOT re-acquire under the changed contingency.
        """
        self._substrate_acquisition_allowed = bool(allowed)

    def present(self, item: TaskItem, seed: int,
                train_als: bool = True) -> Dict[str, Any]:
        raise NotImplementedError
    def present(self, item: TaskItem, seed: int,
                train_als: bool = True) -> Dict[str, Any]:
        raise NotImplementedError

    def present_sequence(self, items: Sequence[TaskItem], seed: int,
                         train_als: bool = True) -> Dict[str, Any]:
        """Present a SEQUENCE's acquisition episodes, in one ALS training episode.

        The ALS's own Trainer unrolls `sequence_length` environment steps and
        takes ONE optimiser step at the episode boundary. The preregistered
        acquisition episode is the 15 episodes of a sequence, so the ALS's
        training episode IS one sequence: the recurrent state is reset per
        sequence and the optimiser steps once per sequence.
        """
        raise NotImplementedError

    def probe(self, cue: str, seed: int) -> Dict[str, Any]:
        raise NotImplementedError

    def _substrate_probe_observation(self, bodies, seed: int):
        """The substrate's OWN observation of the cue-only probe.

        The substrate's `present_cue` returns a summary contract and does not
        expose the observation, so the probe's observation is taken through
        the substrate's own `step` with the identical cue stimulus and the
        identical duration. No plasticity is armed on this path.
        """
        import importlib

        cls = type(self.icarus.substrate)
        mod = importlib.import_module(cls.__module__)
        InputEvent = getattr(mod, "InputEvent", None)
        StimulusPort = getattr(mod, "StimulusPort", None)
        if InputEvent is None or StimulusPort is None:
            return None
        event = InputEvent(
            duration_ms=self.substrate_trial_duration_ms, seed=seed,
            ports=(StimulusPort("cue", tuple(bodies), 200.0, slot=1,
                                role="cue"),))
        try:
            return self.icarus.substrate.step(event)
        except Exception:
            return None

    def probe_expected(self, cue: str, rewarded_cue: str, seed: int) -> Dict[str, Any]:
        """The cue-only probe, reporting the EXPECTED class for that cue.

        The expected class is the cued cue's outcome class under the current
        contingency - the same quantity the ALS is trained on and the same
        quantity the probe block scores against.
        """
        outcome = self.probe(cue, seed)
        expected = OUTCOMES.index("sugar" if cue == rewarded_cue else "bitter")
        outcome["expected"] = expected
        return outcome

    def _frame_from_retrieval(self, retrieval: Dict[str, Any]):
        """A frame carrying the retrieval probe's substrate response.

        The substrate's `present_cue` returns its versioned contract, whose
        `readout_hz` is the MN9_L readout's rate. The ALS observes the
        substrate's CHANNEL, so the frame is built from the substrate's own
        observation of that same probe, at the same neuron columns.
        """
        # THE SUBSTRATE'S OWN OBSERVATION OF THE PROBE.
        #
        # The substrate's `present_cue` returns a SUMMARY CONTRACT and does
        # not leave a full observation behind, so the harness's first
        # implementation always took the all-zeros fallback: the retrieval
        # probe's channel was STRUCTURALLY EMPTY, and the ALS never saw the
        # substrate's response at probe time. The probe's observation is now
        # taken from the substrate's own `step`, at the same cue and the same
        # duration, and the summary contract's `readout_hz` remains the
        # authoritative retrieval measurement.
        obs = self._probe_observation
        if obs is None:
            import torch

            from src.integration.protocols import IcarusFrame
            return IcarusFrame(spikes=torch.zeros((1, self.icarus.num_neurons)),
                               membrane=self.icarus._final_membrane(),
                               spiking_state=None, step_index=0, trace=None)
        return self.icarus.frame_from_observation(obs)

    def gap_trial(self, seed: int) -> Dict[str, Any]:
        raise NotImplementedError

    def state_identity(self) -> Dict[str, str]:
        raise NotImplementedError

    def checkpoint(self, path: Path) -> Dict[str, Any]:
        raise NotImplementedError

    def restore(self, path: Path) -> Dict[str, Any]:
        raise NotImplementedError

    def pristine_checkpoint(self, path: Path) -> Dict[str, Any]:
        """Write the UNLEARNED state as a checkpoint, through the SAME
        checkpoint path the learned state uses (readiness correction 2)."""
        return self.checkpoint(path)

    def restore_in_fresh_process(self, path: Path) -> Dict[str, Any]:
        """Restore in a FRESH PROCESS - the interruption the preregistration
        specifies. The default is an in-process restore, which is a REHEARSAL
        only; the real driver overrides this with a subprocess restore."""
        return self.restore(path)

    def optimiser_steps(self) -> int:
        """How many optimiser steps the ALS has taken (0 when none is bound)."""
        return 0

    def snapshot_als_state(self) -> Dict[str, Any]:
        """The ALS's parameter state, for checkpoint selection."""
        raise NotImplementedError

    def restore_als_state(self, state: Dict[str, Any]) -> None:
        """Put a selected ALS parameter state back into the live ALS."""
        raise NotImplementedError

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
        self._cued_population_spikes = 0
        self._driven_population_spikes = 0
        self._last_cue_cols: List[int] = []
        self._last_outcome_cols: List[int] = []
        #: the READOUT population's neuron columns. See `_accumulate_spikes`.
        self._readout_columns: List[int] = []
        self._last_drive = torch.zeros((1, num_neurons))
        self._als_loss: List[float] = []
        self._als_model = None
        self._als_optimizer = None
        self._als_training_report = None
        self.erasure_amount = 1.0
        self.als_training_allowed = True
        self.learning = (False, False)
        self._als_updates = 0
        self.control: Optional[str] = None
        self._pre_acquisition_gain = None
        self._last_misrouted_drive: Optional[Dict[str, Any]] = None
        # THE SUBSTRATE'S LAST OBSERVATION - initialised to None, for the
        # SAME reason as in RealSubstrateDriver above: the encoder reads it on
        # every graph the ALS sees, and it is assigned only later. Without
        # this, the REHEARSAL path raised the same AttributeError the real
        # path did - which is why the doubles rehearsal could not have caught
        # the real defect. A rehearsal that shares the defect cannot witness
        # it.
        self._probe_observation = None
        # THE TELEMETRY HANDLE. It is DISABLED by default here and ENABLED by
        # the harness that owns the run, because the driver must be usable on
        # its own without instrumentation. It is observation-only: it reads the
        # clock and the process's own counters, and it writes nothing.
        self.telemetry: Optional["PhaseTelemetry"] = None

    # -- lifecycle -----------------------------------------------------------

    def reset(self) -> None:
        import torch

        self._als_state = None
        self._icarus_state = None
        self._total_spikes = 0
        self._readout_hz = 0.0
        self._cued_population_spikes = 0
        self._driven_population_spikes = 0
        self._last_cue_cols = []
        self._last_outcome_cols = []
        # THE READOUT POPULATION'S NEURON COLUMNS, so the receipt's readout
        # rate is the readout's OWN and not the whole-brain mean. See
        # `_accumulate_spikes`.
        self._readout_columns = self._readout_neuron_columns()
        self._receipts = ParticipationReceipts()
        self._last_drive = torch.zeros((1, self.icarus.num_neurons))
        self._last_misrouted_drive = None

    def set_learning(self, als_learning: bool, icarus_learning: bool) -> None:
        self.learning = (bool(als_learning), bool(icarus_learning))

    def set_als_training_allowed(self, allowed: bool) -> None:
        """Bind whether the ALS may UPDATE ITS WEIGHTS for the next item."""
        self.als_training_allowed = bool(allowed)

    def set_erasure_amount(self, amount: float) -> None:
        """Bind the FROZEN A5 erasure amount (readiness correction 4)."""
        self.erasure_amount = float(amount)

    def snapshot_als_state(self) -> Dict[str, Any]:
        """The double's ALS parameter state, cloned (readiness correction 3)."""
        import torch

        return {name: tensor.detach().clone()
                for name, tensor in self.als.state_dict().items()}

    def restore_als_state(self, state: Dict[str, Any]) -> None:
        """Restore a selected ALS parameter state into the live double."""
        self.als.load_state_dict(state)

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
        cue_amplitude = self._next1_cue_amplitude(cue)
        drive[0, cue_cols] = cue_amplitude
        # D5: the outcome population's amplitude is the CURRENT CUE's amplitude,
        # never a function of sugar versus bitter. The outcome still selects the
        # anatomical population; it no longer selects the magnitude.
        drive[0, outcome_cols] = cue_amplitude
        # THE CUE AND DRIVEN POPULATION COLUMNS, RECORDED. The doubles have
        # no anatomy, so their populations are these explicit column ranges -
        # and the ranges are now RECORDED, so the cued and driven
        # populations' spike counts are a MEASUREMENT rather than a constant.
        self._last_cue_cols = list(range(cue_cols.start, cue_cols.stop))
        self._last_outcome_cols = list(range(outcome_cols.start, outcome_cols.stop))
        self._last_drive = drive
        # READBACK AT THE APPLICATION POINT. These are the realised tensor values,
        # not the declared settings and not values invented by the record builder.
        self._last_applied_amplitudes = {
            "the_cue_population_amplitude": float(drive[0, cue_cols].mean().item()),
            "the_outcome_population_amplitude": float(
                drive[0, outcome_cols].mean().item()),
        }
        return drive

    def present_sequence(self, items: Sequence[TaskItem], seed: int,
                         train_als: bool = True) -> Dict[str, Any]:
        """Present a sequence's items, training the ALS on them in ONE episode.

        THE ALS-LEARNING WORK IS TIMED, EXACTLY AS THE REAL DRIVER TIMES IT.
        This was NOT the case until the first instrumented real execution
        found the defect: the doubles' ALS path was not wrapped in the
        telemetry stage, so the acceptance test - which runs the doubles -
        COULD NOT REACH the code that failed on the real substrate. A test
        that cannot reach the failing path cannot find the failure.

        So the doubles now take the SAME WRAPPER on the SAME BRANCH as the
        real driver: the ALS-learning stage is timed when the ALS's learning
        is armed, the training split allows it, and the ALS is allowed to
        train. The stage's NAME is the same, so the telemetry's schema is
        the same for both drivers.
        """
        losses = []
        if self.learning[0] and train_als and self.als_training_allowed:
            with self._telemetry_stage("als_backward"):
                for item in items:
                    outcome = self.present(item, seed, train_als=train_als)
                    losses.append(outcome.get("loss", 0.0))
        else:
            for item in items:
                outcome = self.present(item, seed, train_als=train_als)
                losses.append(outcome.get("loss", 0.0))
        return {"loss": (sum(losses) / len(losses)) if losses else 0.0,
                "readout_hz": self._readout_hz,
                "total_spikes": self._total_spikes,
                "episodes": len(items)}

    def present(self, item: TaskItem, seed: int,
                train_als: bool = True) -> Dict[str, Any]:
        """Present one item and perform the ALS's learning (if enabled).

        The ALS's learning uses the ALS's OWN Trainer through the adapter, so
        the doubles rehearse the SAME mechanism the real substrate uses
        (readiness correction 1).
        """
        import torch

        item = TaskItem(sequence_id=item.sequence_id, episode=item.episode,
                        cue=item.cue, outcome=item.outcome, label=item.label,
                        seed=seed)
        if self.learning[0]:
            loss_value = self._train_als_on_items([item])
        else:
            graph = self._present_for_als(item)
            als_frame, _ = self.als.als_step(graph, self._als_state)
            self._als_state = als_frame.continuous_state.detach()
            logits = self.als.predictions(als_frame)
            loss_value = float(torch.nn.functional.cross_entropy(
                logits, torch.tensor([item.label])).item())
        if self.learning[1]:
            import torch

            with torch.no_grad():
                self.icarus.input_gain.add_(
                    self.icarus.local_plasticity_update(lr=1e-4))
        return {"loss": loss_value, "readout_hz": self._readout_hz,
                "total_spikes": self._total_spikes}

    def _present_for_als(self, item: TaskItem):
        """Present one item to the substrate and return the ALS's observation."""
        import torch

        tel = self.telemetry
        visible_identity = self._next1_visible_identity(item.cue)
        if tel is None:
            drive = self._drive(item.cue, item.outcome)
            frame, self._icarus_state = self.icarus.icarus_step(drive, self._icarus_state)
            self._accumulate_spikes(frame, self._last_cue_cols, self._last_outcome_cols)
            # D3 changes only the ALS-visible identity; the true substrate cue is
            # still item.cue. The realised record is captured after graph assembly.
            graph = self._graph(torch.zeros((1, self.icarus.num_neurons)),
                                cue=visible_identity)
            self._record_next1_trial(item)
            return graph
        # THE INSTRUMENTED PATH. It performs EXACTLY the same operations in
        # EXACTLY the same order as the path above; the only difference is
        # that each block is timed. The `if tel is None` branch above exists
        # so that the uninstrumented path costs literally nothing.
        with tel.stage("input_preparation"):
            drive = self._drive(item.cue, item.outcome)
        with tel.stage("substrate_trial"):
            frame, self._icarus_state = self.icarus.icarus_step(drive, self._icarus_state)
        with tel.stage("input_preparation"):
            self._accumulate_spikes(frame, self._last_cue_cols, self._last_outcome_cols)
        # the ALS observes an AMBIGUOUS feature set plus the substrate's channel
        with tel.stage("input_preparation"):
            graph = self._graph(torch.zeros((1, self.icarus.num_neurons)),
                                cue=visible_identity)
        self._record_next1_trial(item)
        return graph

    def _batch_graphs(self, graphs: List[Any]):
        """Stack per-item observations into the double's batched graph."""
        import torch

        node_features = torch.stack([g.node_features for g in graphs], dim=0)
        return self._GraphData(node_features=node_features,
                               edge_index=torch.zeros((2, 0), dtype=torch.long),
                               edge_features=None, node_mask=None, batch=None,
                               metadata={})

    def _train_als_on_items(self, items: List[TaskItem]) -> float:
        """The ALS's OWN training episode (readiness correction 1)."""
        import torch

        from prototypes.sir_ice_learner import DoubleAlsModelAdapter, train_als

        if self._als_model is None:
            self._als_model = DoubleAlsModelAdapter(self.als)
            self._als_optimizer = torch.optim.Adam(self.als.parameters(), lr=1e-3)
        report = train_als(
            model=self._als_model,
            optimiser=self._als_optimizer,
            items=items,
            presenter=self._present_for_als,
            batcher=self._batch_graphs,
            episodes=1,
            batch_size=1,
            sequence_length=len(items),
        )
        self._als_training_report = report
        self._als_updates = int(report.optimiser_steps)
        if report.episode_losses:
            self._als_loss.append(float(report.episode_losses[-1]))
            return float(report.episode_losses[-1])
        return 0.0

    def _graph(self, activity: Any, cue: Optional[str] = None) -> Any:
        import torch

        features = torch.zeros((self._num_nodes, self._feature_dim))
        # D3 writes the generated visible identity into the ALS's own cue-feature
        # columns and leaves the reserved substrate-channel column untouched.
        identity_column = getattr(self, "_next1_identity_columns", {}).get(str(cue))
        if identity_column is not None:
            if identity_column >= self._feature_dim - 1:
                raise ValueError("the D3 identity column would overwrite the substrate channel")
            features[:, identity_column] = 1.0
        features[:, -1] = activity[0, :self._num_nodes]
        return self._GraphData(node_features=features,
                               edge_index=torch.zeros((2, 0), dtype=torch.long),
                               edge_features=None, node_mask=None, batch=None,
                               metadata={})

    def probe(self, cue: str, seed: int) -> Dict[str, Any]:
        import torch

        drive = self._drive(cue, "sugar")
        frame, self._icarus_state = self.icarus.icarus_step(drive, self._icarus_state)
        self._accumulate_spikes(frame, self._last_cue_cols, self._last_outcome_cols)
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
        self._receipts.icarus_cued_population_spikes = int(self._cued_population_spikes)
        self._receipts.icarus_driven_population_spikes = int(self._driven_population_spikes)
        self._receipts.als_loss = list(self._als_loss[-50:])
        report = getattr(self, "_als_training_report", None)
        self._receipts.als_training = report.as_dict() if report is not None else {}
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
        return {"erased": True, "mechanism": "doubles-stand-in",
                "amount": getattr(self, "erasure_amount", 1.0)}

# ---------------------------------------------------------------------------
# Validation-based checkpoint selection (readiness correction 3)
# ---------------------------------------------------------------------------

class AlsCheckpointSelection:
    """Selects the ALS's checkpoint on the VALIDATION split; the TEST split is
    evaluated ONCE (preregistration §6.1).

    The preregistration's analysis protocol is: "Stratified train/validation/
    test split at sequence level; checkpoint selection on validation; the test
    split evaluated once". The harness's probe set is the TEST split, so a
    checkpoint selected on the TEST split would leak the evaluation data into
    the selection - the exact defect this correction removes.

    The selection therefore measures the ALS's accuracy on the VALIDATION
    sequences only, and never on the TEST sequences.

    EXPOSURE EQUIVALENCE. The validation probes are SUBSTRATE operations, so
    they must happen in EVERY cell - including the cells whose ALS is frozen -
    or the exposure ledger would differ across cells (S1). The selection is
    therefore performed in all four cells; in the cells whose ALS does not
    learn, the weights do not change between observations, so the selected
    checkpoint is simply the current one.
    """

    def __init__(self, config: ExperimentConfig):
        self.config = config
        self.best_accuracy: Optional[float] = None
        self.best_state: Optional[Dict[str, Any]] = None
        self.history: List[Dict[str, Any]] = []
        self.observations = 0
        self.validation_probe_trials = 0
        self.test_evaluated = False

    def observe(self, driver: SubstrateDriver, seed: int,
                rewarded_cue: str = "A",
                ledger: Optional["ExposureLedger"] = None) -> None:
        """Measure the ALS's validation-split accuracy and keep the best state."""
        if not self.config.split.get("validation"):
            return
        accuracy = self._validation_accuracy(driver, seed, rewarded_cue, ledger)
        self.observations += 1
        self.history.append({"observation": self.observations,
                             "validation_accuracy": accuracy})
        if accuracy is None:
            return
        if self.best_accuracy is None or accuracy > self.best_accuracy:
            self.best_accuracy = accuracy
            self.best_state = driver.snapshot_als_state()

    def finalise(self, driver: SubstrateDriver) -> None:
        """Restore the selected checkpoint into the live ALS."""
        if self.best_state is not None:
            driver.restore_als_state(self.best_state)

    def as_dict(self) -> Dict[str, Any]:
        """The selection's evidence: what was measured, on which split."""
        return {"observations": self.observations,
                "validation_probe_trials": self.validation_probe_trials,
                "selected_validation_accuracy": self.best_accuracy,
                "history": list(self.history),
                "split_used": "validation",
                "test_evaluated": self.test_evaluated}

    def _validation_accuracy(self, driver: SubstrateDriver, seed: int,
                             rewarded_cue: str = "A",
                             ledger: Optional["ExposureLedger"] = None) -> Optional[float]:
        """The ALS's accuracy on the VALIDATION sequences.

        The validation sequences are probed with the ALS's current weights and
        the substrate's current state. The substrate's state is not rewound:
        the validation probe is a measurement of the CURRENT state, exactly as
        the E2 arms' per-epoch validation was, and the substrate's own state
        identity is unchanged by a probe (the probe never learns).
        """
        correct = 0
        total = 0
        for sequence_id in range(self.config.sequences_per_seed):
            if sequence_split(self.config, sequence_id) != "validation":
                continue
            for probe_index in range(self.config.probe_trials_per_sequence):
                cue = CUES[probe_index % len(CUES)]
                outcome = driver.probe_expected(cue, rewarded_cue, seed)
                total += 1
                if ledger is not None:
                    ledger.validation_probe_trials += 1
                if outcome.get("decision") is not None:
                    correct += int(outcome.get("decision") == outcome.get("expected"))
        self.validation_probe_trials += total
        if not total:
            return None
        return correct / total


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
                 outdir: Path, telemetry: Optional[PhaseTelemetry] = None):
        self.config = config
        self.driver = driver
        self.outdir = Path(outdir)
        self.outdir.mkdir(parents=True, exist_ok=True)
        # THE TELEMETRY IS ON BY DEFAULT, and it is an EXPLICIT constructor
        # argument rather than an environment variable, because the executed
        # path's behaviour must not depend on ambient state. The acceptance
        # test passes `PhaseTelemetry(enabled=False)` to prove the cell-run's
        # artefacts are byte-identical with and without it.
        self.telemetry = telemetry if telemetry is not None else PhaseTelemetry()
        # The driver gets the SAME collector, so the hot path is timed in the
        # place where the hot path actually is.
        try:
            self.driver.telemetry = self.telemetry
        except AttributeError:
            pass

    def next1_independence_capture_spec(
            self, cell: str, seed: int, restart: int, *,
            rewarded_cue: str = "A", control: Optional[str] = None,
            next1_master_seed: Optional[int] = None,
            next1_identity_set: Optional[Sequence[str]] = None,
            next1_cue_amplitudes: Optional[Mapping[str, float]] = None
            ) -> Dict[str, Any]:
        """**THE CAPTURE SPEC **A PROVIDER MAY REQUEST. **IT CARRIES **NO EVIDENCE.****"""
        if next1_master_seed is None:
            raise ValueError(
                "a NEXT-1 acquisition capture requires the D3 master seed")
        return {
            "the_schema": "sir-next1-p1-acquisition-capture-spec-v1",
            "the_cell": str(cell),
            "the_seed": int(seed),
            "the_restart": int(restart),
            "the_rewarded_cue": str(rewarded_cue),
            "the_control": control,
            "the_next1_master_seed": int(next1_master_seed),
            "the_identity_set": tuple(next1_identity_set or ()),
            "the_cue_amplitudes": None if next1_cue_amplitudes is None else {
                str(key): float(value)
                for key, value in next1_cue_amplitudes.items()},
        }

    def capture_next1_independence_evidence(
            self, cell: str, seed: int, restart: int, *,
            rewarded_cue: str = "A", control: Optional[str] = None,
            next1_master_seed: Optional[int] = None,
            next1_identity_set: Optional[Sequence[str]] = None,
            next1_cue_amplitudes: Optional[Mapping[str, float]] = None
            ) -> Dict[str, Any]:
        """**RUN ONLY **THE P1 ACQUISITION AND RETURN **THE RAW REALISED EVIDENCE.****

        **THIS METHOD IS **THE TRUSTED ACQUISITION COMPLETION PATH's WORKHORSE.
        **IT DOES NOT ATTEST: **ATTESTATION BELONGS TO **THE RUNNER's CAPTURE
        GATEWAY AFTER **THIS PATH RETURNS.
        """
        from prototypes.sir_next1_independence import (
            THE_DEFAULT_IDENTITY_SET, generate_dissociation_mapping,
            the_true_cue_blocks)

        if next1_master_seed is None:
            raise ValueError(
                "a NEXT-1 acquisition capture requires the D3 master seed")
        arms = self.config.arm(cell)
        self.driver.reset()
        self.driver.set_learning(*arms)
        self.driver.set_control(control)
        if next1_cue_amplitudes is not None:
            self.driver.set_next1_cue_drive_amplitudes(next1_cue_amplitudes)
        the_p1_items = build_task(self.config, seed, "P1_acquisition", rewarded_cue)
        the_shell_records = [{"the_true_cue": item.cue} for item in the_p1_items]
        the_identity_set = tuple(next1_identity_set or THE_DEFAULT_IDENTITY_SET)
        the_mapping = generate_dissociation_mapping(
            int(next1_master_seed), int(seed), the_true_cue_blocks(the_shell_records),
            the_identity_set)
        self.driver.configure_next1_independence(
            the_mapping, the_identity_set, len(the_p1_items))
        for _sequence_id, sequence_items in group_by_sequence(the_p1_items):
            self.driver.present_sequence(sequence_items, seed)
        return self.driver.next1_independence_evidence(
            the_unit_id=the_next1_unit_id(cell, seed, restart),
            the_cell=cell, the_seed=seed, the_restart=restart,
            the_config_digest=self.config.config_digest())

    def next1_trusted_capture(
            self, cell: str, seed: int, restart: int, *,
            rewarded_cue: str = "A", control: Optional[str] = None,
            next1_master_seed: Optional[int] = None,
            next1_identity_set: Optional[Sequence[str]] = None,
            next1_cue_amplitudes: Optional[Mapping[str, float]] = None
            ) -> Any:
        """**THE STRUCTURED TRUSTED ACQUISITION SOURCE **THE RUNNER BINDS.****

        **THIS IS **NOT **A BARE CALLABLE. **IT ACCEPTS **ONLY **THE EXACT SPEC
        THE HARNESS PREPARED AND RETURNS RAW EVIDENCE; **THE RUNNER's GATEWAY,
        NOT **THE PROVIDER, ATTESTS **IT.
        """
        the_expected_spec = Harness.next1_independence_capture_spec(
            self, cell, seed, restart, rewarded_cue=rewarded_cue, control=control,
            next1_master_seed=next1_master_seed,
            next1_identity_set=next1_identity_set,
            next1_cue_amplitudes=next1_cue_amplitudes)

        def the_trusted_capture(the_context: Any,
                                the_spec: Mapping[str, Any]) -> Dict[str, Any]:
            if dict(the_spec) != the_expected_spec:
                raise ValueError(
                    "the capture provider requested a spec other than the unit's "
                    "prepared acquisition capture")
            return Harness.capture_next1_independence_evidence(
                self, cell, seed, restart, rewarded_cue=rewarded_cue, control=control,
                next1_master_seed=next1_master_seed,
                next1_identity_set=next1_identity_set,
                next1_cue_amplitudes=next1_cue_amplitudes)

        from prototypes.sir_next1_independence_gate import (
            Next1TrustedAcquisitionSource)
        return Next1TrustedAcquisitionSource._the_issued_source(
            self, the_trusted_capture)

    def next1_independence_evidence_provider(
            self, cell: str, seed: int, restart: int, *,
            rewarded_cue: str = "A", control: Optional[str] = None,
            next1_master_seed: Optional[int] = None,
            next1_identity_set: Optional[Sequence[str]] = None,
            next1_cue_amplitudes: Optional[Mapping[str, float]] = None
            ) -> Callable[[Any], Dict[str, Any]]:
        """**THE PROVIDER **THE RUNNER CALLS. **IT CAN REQUEST, **NOT ATTEST.****

        **THIS IS **THE EXACT CAPABILITY SPLIT: **THE PROVIDER RECEIVES **A
        CONTEXT, ASKS **IT TO RUN **THE BOUND TRUSTED PATH, AND RETURNS **THE
        GATEWAY's ATTESTED RESULT.
        """
        the_spec = self.next1_independence_capture_spec(
            cell, seed, restart, rewarded_cue=rewarded_cue, control=control,
            next1_master_seed=next1_master_seed,
            next1_identity_set=next1_identity_set,
            next1_cue_amplitudes=next1_cue_amplitudes)

        def the_capture(the_capture_context: Any) -> Dict[str, Any]:
            return the_capture_context.the_request_capture(the_spec)

        return the_capture

    def run_cell_run(self, cell: str, seed: int, restart: int,
                     rewarded_cue: str = "A",
                     control: Optional[str] = None,
                     next1_master_seed: Optional[int] = None,
                     next1_identity_set: Optional[Sequence[str]] = None,
                     next1_cue_amplitudes: Optional[Mapping[str, float]] = None
                     ) -> Dict[str, Any]:
        # **THE COMPOUND CELL STRING IS HOW THE EXECUTION MANIFEST AND THE
        # SCHEDULER NAME A CONTROL UNIT: `C3/<arm>`. IT IS PARSED HERE, IN THE
        # ONE PLACE THAT OWNS THE CELL, AND THE ARM IS VALIDATED AGAINST THE
        # REGISTERED SIX - SO AN UNKNOWN ARM IS REFUSED RATHER THAN SILENTLY
        # RUNNING AS A PLAIN C3.** A control unit that ran as a plain C3 would
        # be a control arm that measured nothing, and it would be counted.
        the_unit = cell
        the_control = control
        if "/" in cell:
            the_cell, the_arm = cell.split("/", 1)
            if the_arm not in CONTROL_ARMS:
                raise ValueError(
                    "the control arm %r is not one of the registered six: %s"
                    % (the_arm, list(CONTROL_ARMS)))
            cell = the_cell
            the_control = the_arm
        arms = self.config.arm(cell)
        self.driver.reset()
        self.driver.set_learning(*arms)
        self.driver.set_control(the_control)
        self._next1_gate_report: Optional[Dict[str, Any]] = None
        self._next1_evidence_record: Optional[Dict[str, Any]] = None
        the_p1_items = build_task(self.config, seed, "P1_acquisition", rewarded_cue)
        if next1_master_seed is not None:
            from prototypes.sir_next1_independence import (
                THE_DEFAULT_IDENTITY_SET, generate_dissociation_mapping,
                the_true_cue_blocks)

            if next1_cue_amplitudes is not None:
                self.driver.set_next1_cue_drive_amplitudes(next1_cue_amplitudes)
            # D3 IS GENERATED BEFORE THE FIRST ACQUISITION DISPATCH. The planned
            # count is bound here so a short realised record cannot pass completeness.
            the_shell_records = [{"the_true_cue": item.cue} for item in the_p1_items]
            the_mapping = generate_dissociation_mapping(
                int(next1_master_seed), int(seed),
                the_true_cue_blocks(the_shell_records),
                tuple(next1_identity_set or THE_DEFAULT_IDENTITY_SET))
            self.driver.configure_next1_independence(
                the_mapping, tuple(next1_identity_set or THE_DEFAULT_IDENTITY_SET),
                len(the_p1_items))
        elif next1_cue_amplitudes is not None or next1_identity_set is not None:
            raise ValueError("NEXT-1 identity or amplitude configuration requires the master seed")

        # **THE LEDGER AND THE ARTEFACT RECORD THE UNIT's COMPOUND IDENTITY**,
        # so a control unit is distinguishable from the plain C3 unit it
        # shadows - in the ledger, in the artefact and in the analysis.
        ledger = ExposureLedger(cell=the_unit, seed=seed, restart=restart,
                                 split=dict(self.config.split))
        identity_start = self.driver.state_identity()

        # ---- the PRISTINE checkpoint, written BEFORE any learning ----------
        # (readiness correction 2). It must be the UNLEARNED state, so it is
        # captured here, at the start of the cell-run, through the SAME
        # checkpoint writer the learned state uses.
        self.driver.set_erasure_amount(self.config.erasure_amount)
        with self.telemetry.stage("checkpoint_serialise"):
            pristine_checkpoint = self.driver.pristine_checkpoint(
                self.outdir / "pristine_checkpoint")
        self.telemetry.sample("after_pristine_checkpoint")
        ledger.icarus_weight_hash_at_start = identity_start.get("icarus_weight_hash", "")
        ledger.als_parameter_hash_at_start = identity_start.get("als_parameter_hash", "")

        # ---- P1 acquisition -------------------------------------------------
        # The ALS's checkpoint is selected on the VALIDATION split and the TEST
        # split is evaluated ONCE (preregistration §6.1, readiness correction 3).
        # The selection is over the ALS's parameter state after each sequence's
        # acquisition; the best-validation state is the one the cell-run keeps
        # and the one the probes use.
        selection = AlsCheckpointSelection(self.config)
        # The ALS's TRAINING EPISODE is one SEQUENCE's acquisition episodes:
        # the ALS's own Trainer unrolls `sequence_length` environment steps and
        # takes ONE optimiser step at the episode boundary, and the preregistered
        # acquisition episode is the 15 episodes of a sequence. The ALS's
        # recurrent state is therefore reset per sequence, as the
        # preregistration's §3.2 requires.
        for sequence_id, sequence_items in group_by_sequence(the_p1_items):
            # the acquisition stage is timed around the SEQUENCE, which is the
            # unit the ALS's own Trainer works in
            # the ALS's WEIGHTS may only be updated on the TRAIN split: the
            # preregistration's held-out protocol (§6.1) requires that the test
            # split is never used for training or model selection, and the
            # validation split is used for selection only. The label is still
            # DELIVERED in every cell, so the information access is identical.
            train_split = sequence_split(self.config, sequence_id) == "train"
            self.driver.set_als_training_allowed(train_split)
            with self.telemetry.stage("acquisition"):
                self.driver.present_sequence(sequence_items, seed, train_als=train_split)
            ledger.episodes_presented += len(sequence_items)
            # The label is SUPPLIED in every cell: the ALS's forward pass runs
            # and its loss is computed against the label whether or not the
            # ALS's weights may change. Only the WEIGHT UPDATE is gated by
            # the cell's arm. The counter used to be gated by arms[0], which
            # recorded 0 labels in C0/C2 and 1800 in C1/C3 - and the
            # preregistration's S1 requires "exact equality of episodes,
            # labels, drives, probe trials", so the miscount would have VOIDED
            # every seed of a legitimate run set (S1: "STOP the run set. Void;
            # report the difference; no result") on a bookkeeping artefact.
            ledger.labels_supplied += len(sequence_items)
            ledger.drives_delivered += len(sequence_items)
            ledger.acquisition_trials += len(sequence_items)
        if next1_master_seed is not None:
            # THE ACCEPTED COMBINED GATE IS IN FRONT OF EVERY POST-P1 DISPATCH:
            # no validation probe, retention gap, cue-only probe, interruption,
            # changed-contingency trial or endpoint is dispatched before it passes.
            # P1 supplies the realised records the accepted gate requires.
            from prototypes.sir_next1_independence_gate import the_pre_dispatch_gate

            the_evidence = self.driver.next1_independence_evidence(
                the_unit_id=the_next1_unit_id(the_unit, seed, restart),
                the_cell=the_unit, the_seed=seed, the_restart=restart,
                the_config_digest=self.config.config_digest())
            self._next1_gate_report = the_pre_dispatch_gate(the_evidence)
            self._next1_evidence_record = dict(the_evidence)
            self._next1_evidence_record["the_derive"] = (
                f"{getattr(the_evidence['the_derive'], '__module__', '')}."
                f"{getattr(the_evidence['the_derive'], '__qualname__', '')}")
        # CHECKPOINT SELECTION ON VALIDATION (readiness correction 3), after the
        # acquisition phase: one selection point per phase, on the acquired
        # substrate, using the VALIDATION split only. The TEST split is never
        # consulted for selection.
        # **THE `stateless_substrate` ARM's RESET IS SUPPRESSED FOR THE
        # VALIDATION PROBES** (found 2026-12-06). **THE DEFECT: THE ARM RESETS
        # THE SUBSTRATE BEFORE *EVERY* PROBE - INCLUDING THESE - SO THE
        # ASSOCIATION WAS WIPED BEFORE IT WAS EVER MEASURED, THE SUBSTRATE's
        # STATE HASH WAS THE PRISTINE ONE, AND S2 FIRED: THE ARM STOPPED ITSELF
        # ON THE VERY CONDITION IT CREATES.**
        #
        # **THE SELECTION MUST MEASURE THE ACQUIRED STATE - ITS OWN CONTRACT
        # SAYS IT MEASURES "the substrate's CURRENT state" - AND THE ARM's
        # SEMANTICS (RESET BEFORE THE READ) APPLY TO THE FOUR PREREGISTERED
        # READS, NOT TO CHECKPOINT SELECTION.** THE SUPPRESSION IS COUNTED AND
        # RECORDED, SO THE ARTEFACT SAYS EXACTLY HOW MANY PROBES RAN WITHOUT
        # THE ARM's RESET.
        self.driver.set_control_reset_suppressed(the_control == "stateless_substrate")
        try:
            selection.observe(self.driver, seed, rewarded_cue, ledger)
        finally:
            self.driver.set_control_reset_suppressed(False)
        selection.finalise(self.driver)
        weight_hash_after_acquisition = self.driver.state_identity().get("icarus_weight_hash", "")

        # ---- the retention gap: G unstimulated trials ------------------------
        # The gap contains NO stimulus. The learned state must survive it
        # bit-identically (S7).
        with self.telemetry.stage("gap"):
            for _ in range(self.config.retention_gap_trials):
                self.driver.gap_trial(seed)
                ledger.gap_trials += 1
        weight_hash_after_gap = self.driver.state_identity().get("icarus_weight_hash", "")
        stop = check_state_survived_gap(weight_hash_after_acquisition, weight_hash_after_gap)
        if stop:
            return self._write_stopped(cell, seed, restart, ledger, stop)

        # ---- P2 cue-only probe ----------------------------------------------
        with self.telemetry.stage("probe"):
            probes = self._probe_block(seed, "P2", rewarded_cue, ledger)

        # ---- P3 interruption -------------------------------------------------
        # TWO restorations, ONE path. The learned checkpoint and the pristine
        # (unlearned) checkpoint are restored by the SAME `restore()` method,
        # so the ONLY difference between the two measurements is the
        # checkpoint's CONTENT. That is what makes the pristine-restore control
        # a control rather than a second experiment (readiness correction 2).
        #
        # The fresh-process restore is the preregistration's R1 evidence: the
        # restore completes in a process that never held the learned state and
        # the restored identity verifies.
        with self.telemetry.stage("checkpoint_serialise"):
            checkpoint = self.driver.checkpoint(self.outdir / "checkpoint")
        # THE COORDINATION OVERHEAD IS SEPARATED FROM THE RESTORATION. The
        # fresh-process restore is a SUBPROCESS: its spawn, its interpreter
        # start-up and its serialisation are the coordination cost, and they
        # are not the same thing as the restoration itself.
        with self.telemetry.stage("coordination"):
            # **THE `pristine_restore` ARM RESTORES THE PRISTINE CHECKPOINT**
            # (the arm was INERT - found 2026-12-07). **THERE WAS NO
            # `if self.control == "pristine_restore"` ANYWHERE IN THE DRIVER,
            # SO THE ARM WAS THE PLAIN C3 WITH A DIFFERENT LABEL: EVERY ONE OF
            # ITS 8 UNITS WAS BITWISE IDENTICAL TO THE PLAIN C3's AT THE
            # RECEIPT LEVEL.** THE PREREGISTRATION's MEANING IS "the same
            # restore path against an UNLEARNED state", SO THE ARM MUST USE THE
            # SAME PATH WITH THE UNLEARNED FILE - **AT THE INTERRUPTION's
            # RESTORE, WHICH IS THE INTERRUPTION THE PREREGISTRATION NAMES.**
            the_restore_target = (self.outdir / "pristine_checkpoint"
                                   if the_control == "pristine_restore"
                                   else self.outdir / "checkpoint")
            restored = self.driver.restore_in_fresh_process(the_restore_target)
        # **THE ARM's EFFECT IS RECORDED, SO THE VERIFIER CAN REFUSE AN INERT
        # CONTROL** (found 2026-12-07). **THE RESTORED STATE'S HASH MUST BE THE
        # PRISTINE ONE FOR THE `pristine_restore` ARM, BECAUSE RESTORING THE
        # LEARNED STATE IS THE PLAIN C3.**
        if hasattr(self.driver, "record_control_restore"):
            self.driver.record_control_restore(
                restored, pristine_checkpoint.get("icarus_weight_hash", ""))
        self.telemetry.sample("after_interruption")
        if the_control == "pristine_restore":
            # **THE ARM's S3: THE RESTORE MUST HAVE RETURNED THE **PRISTINE**
            # STATE - NOT THE LEARNED ONE.** THE PLAIN C3's S3 IS "THE RESTORE
            # RETURNED THE SAVED LEARNED STATE"; THE CONTROL's QUESTION IS "DOES
            # THE RESTORE PATH BRING BACK THE FUNCTION OR JUST THE FILE?", AND
            # FOR THE CONTROL THE FILE IS SUPPOSED TO BE THE UNLEARNED ONE.
            # **AND THE THIRD CLAUSE IS THE ARM's OWN PROOF: IF THE RESTORE
            # RETURNED THE LEARNED STATE, THE ARM IS THE PLAIN C3 AND IT MUST
            # STOP RATHER THAN PASS AS A CONTROL.**
            the_pristine_hash = pristine_checkpoint.get("icarus_weight_hash", "")
            the_learned_hash = checkpoint.get("icarus_weight_hash", "")
            stop = None
            if not restored.get("restored"):
                stop = ("S3_failed_restoration: the pristine-restore control did not "
                        "restore: " + str(restored.get("error", ""))[:200])
            elif restored.get("icarus_weight_hash") != the_pristine_hash:
                stop = (f"S3_failed_restoration: the pristine-restore control restored "
                        f"{restored.get('icarus_weight_hash')} instead of the pristine "
                        f"{the_pristine_hash}")
            elif the_pristine_hash == the_learned_hash:
                stop = ("S3_failed_restoration: the pristine-restore control's pristine "
                        "state IS the learned state, so the arm cannot control anything")
        else:
            stop = check_restoration(checkpoint, restored)
        if stop:
            return self._write_stopped(cell, seed, restart, ledger, stop)

        # THE LEARNED RESTORE, through the shared path, then the probe.
        #
        # THE RESTORE'S IDENTITY IS NOW RECORDED. It used to be DISCARDED:
        # `self.driver.restore(...)` returns the restored state identity, and
        # the return value was thrown away, so the record carried NO evidence
        # of what the restore actually produced. A control that is RUN but
        # NOT RECORDED is not a control - it is an unobservable step. The
        # preregistration's R3 asks whether restoring a checkpoint restores
        # the relevant FUNCTIONAL state, and that question cannot be answered
        # from a record that does not carry the restored identity.
        # **THE ARM's OWN MEASUREMENT MUST READ THE STATE THE ARM's RESTORE
        # PRODUCED** (found 2026-12-08). **THE INTERRUPTION's RESTORE TARGET IS
        # `the_restore_target` ABOVE - THE **UNLEARNED** CHECKPOINT FOR THE
        # `pristine_restore` ARM - BUT THE IN-PROCESS RESTORE THAT SETS UP THE
        # PROBE WAS HARD-CODED TO THE **LEARNED** CHECKPOINT, **WHICH OVERWROTE
        # THE ARM's RESTORE BEFORE ANY MEASUREMENT READ IT.** **SO THE ARM's
        # P3 PROBE READ THE LEARNED STATE AND ITS ARTEFACT WAS BITWISE IDENTICAL
        # TO THE PLAIN C3's: 24 OF 24 UNITS, EVERY RECEIPT FIELD, EVERY PROBE
        # ROW.** **THE FIX: THE IN-PROCESS RESTORE USES THE ARM's OWN TARGET.**
        the_measured_target = (self.outdir / "pristine_checkpoint"
                               if the_control == "pristine_restore"
                               else self.outdir / "checkpoint")
        with self.telemetry.stage("checkpoint_restore"):
            restored_in_process = self.driver.restore(the_measured_target)
        with self.telemetry.stage("probe"):
            probes_after = self._probe_block(seed, "P3", rewarded_cue, ledger,
                                             tag="after_interruption")

        # THE PRISTINE-RESTORE CONTROL, through the SAME path.
        #
        # ITS IDENTITY IS RECORDED TOO, and this is the field the acceptance
        # instrument checks. `restored_pristine["als_parameter_hash"]` is the
        # ALS's parameter hash AFTER the pristine checkpoint was restored
        # through the identical restore path. The pristine-restore control
        # separates "a file came back" from "the function came back": the
        # behavioural probe rows below say what the system DID, and this
        # identity says what the ALS WAS. Without both, R3 cannot be
        # interpreted.
        with self.telemetry.stage("checkpoint_restore"):
            restored_pristine = self.driver.restore(self.outdir / "pristine_checkpoint")
        with self.telemetry.stage("probe"):
            probes_pristine = self._probe_block(seed, "P3", rewarded_cue, ledger,
                                                tag="after_pristine_restore")

        # **AND THE SAME FOR P4** (found 2026-12-08). **THE RECEIPTS ARE
        # CAPTURED AT THE **END** OF THE RUN, **AFTER P4** - SO IF P4 RESTORED
        # THE LEARNED CHECKPOINT, THE ARM's FINAL STATE WOULD BE THE PLAIN C3's
        # AGAIN AND ITS RECEIPTS WOULD STILL BE IDENTICAL. **THE ARM's P4 MUST
        # CONTINUE FROM THE STATE THE ARM's RESTORE PRODUCED.**
        self.driver.restore(the_measured_target)

        # ---- P4 changed contingency -----------------------------------------
        flipped = CUES[1 - CUES.index(rewarded_cue)]
        # THE SUBSTRATE'S ASSOCIATION IS LEFT IN PLACE. The preregistration:
        # "the Icarus's association is **left in place** (its reversal is a
        # known negative)". So P4 must NOT re-acquire: the substrate's state
        # is held exactly as P1 left it, and the ALS relearns from the
        # unchanged channel. Re-acquiring would silently measure a substrate
        # reversal - a negative the substrate has already been shown not to
        # perform - instead of the preregistered contrast.
        self.driver.set_substrate_acquisition_allowed(False)
        for sequence_id, sequence_items in group_by_sequence(
                build_task(self.config, seed, "P4_changed_contingency", flipped)):
            train_split = sequence_split(self.config, sequence_id) == "train"
            self.driver.set_als_training_allowed(train_split)
            with self.telemetry.stage("acquisition"):
                self.driver.present_sequence(sequence_items, seed, train_als=train_split)
            ledger.episodes_presented += len(sequence_items)
            # The label is SUPPLIED in every cell: the ALS's forward pass runs
            # and its loss is computed against the label whether or not the
            # ALS's weights may change. Only the WEIGHT UPDATE is gated by
            # the cell's arm. The counter used to be gated by arms[0], which
            # recorded 0 labels in C0/C2 and 1800 in C1/C3 - and the
            # preregistration's S1 requires "exact equality of episodes,
            # labels, drives, probe trials", so the miscount would have VOIDED
            # every seed of a legitimate run set (S1: "STOP the run set. Void;
            # report the difference; no result") on a bookkeeping artefact.
            ledger.labels_supplied += len(sequence_items)
            ledger.drives_delivered += len(sequence_items)
            ledger.acquisition_trials += len(sequence_items)
        self.driver.set_substrate_acquisition_allowed(True)
        # ---- the A5 sub-contrast: the erased half of the sequences -----------
        # The preregistration erases the acquired association in HALF the
        # sequences (sequence-index parity), so that the erased and non-erased
        # halves can be compared within the same cell.
        # P4's own checkpoint selection, again on the VALIDATION split: the
        # ALS relearns under the new contingency, so the checkpoint that
        # carries the adaptation is selected the same way.
        p4_selection = AlsCheckpointSelection(self.config)
        # **THE SAME SUPPRESSION FOR P4's SELECTION** - IT IS CHECKPOINT
        # SELECTION TOO, AND IT MUST MEASURE THE CURRENT STATE.
        self.driver.set_control_reset_suppressed(the_control == "stateless_substrate")
        try:
            p4_selection.observe(self.driver, seed, flipped, ledger)
        finally:
            self.driver.set_control_reset_suppressed(False)
        p4_selection.finalise(self.driver)

        probes_changed = self._probe_block(seed, "P4", flipped, ledger, tag="changed",
                                           erase_odd_sequences=True)

        # ---- receipts and the cell's endpoint scores --------------------------
        probe_rows = probes.get("rows", [])
        after_rows = probes_after.get("rows", [])
        changed_rows = probes_changed.get("rows", [])
        pristine_rows = probes_pristine.get("rows", [])
        with self.telemetry.stage("verification"):
            receipts = self.driver.receipts()
            receipts.als_optimiser_steps = self.driver.optimiser_steps()
        # **THE `stateless_substrate` ARM's RECEIPT (found 2026-12-06).**
        #
        # **THE ARM RESETS THE SUBSTRATE BEFORE EVERY READ - INCLUDING THE LAST
        # ONE - SO THE LIVE WEIGHT HASH AT THE END IS THE **PRISTINE** HASH.
        # AND `substrate_state_changed("icarus")` COMPARES THE LIVE HASH
        # AGAINST THE PRISTINE HASH - SO S2 FIRED, AND **THE ARM STOPPED ITSELF
        # ON THE VERY CONDITION IT IS DESIGNED TO CREATE.** THAT IS A CONTROL
        # THAT CANNOT BE RUN, FOR THE SECOND AND DEEPER REASON.**
        #
        # **THE FIX: THE RECEIPT RECORDS THE SUBSTRATE's STATE AS IT WAS AT THE
        # END OF ITS ACQUISITION - THE STATE THE ARM IS SUPPOSED TO ERASE -
        # WHICH IS ALREADY MEASURED, AS `weight_hash_after_acquisition`.** THE
        # QUESTION S2 ASKS IS "DID THE SUBSTRATE's LEARNED STATE CHANGE?", AND
        # THAT QUESTION IS ABOUT THE ACQUISITION, NOT ABOUT WHAT THE ARM DID
        # TO IT AFTERWARDS. **THE OTHER FIVE ARMS ARE UNAFFECTED: THEY DO NOT
        # RESET, SO THE LIVE HASH AND THE ACQUISITION-TIME HASH ARE BOTH
        # RECORDED, AND THE LIVE ONE IS STILL WHAT THE ARTEFACT CARRIES.**
        if the_control == "stateless_substrate":
            receipts.icarus_weight_hash = weight_hash_after_acquisition
        identity_end = self.driver.state_identity()
        ledger.icarus_weight_hash_at_end = identity_end.get("icarus_weight_hash", "")
        ledger.als_parameter_hash_at_end = identity_end.get("als_parameter_hash", "")
        ledger.als_optimiser_steps = receipts.als_optimiser_steps

        stop = check_missing_contribution(receipts, arms)
        if stop:
            # **THE UNIT's COMPOUND IDENTITY IS RECORDED EVEN WHEN IT STOPS.**
            # **A STOPPED CONTROL UNIT RECORDED AS A PLAIN `C3` WOULD BE
            # MISFILED BY THE SCOPE's IDENTITY MAPPING - IT WOULD LOOK LIKE A
            # PRIMARY C3 UNIT - AND THE STOP's REASON WOULD BE ATTACHED TO THE
            # WRONG CELL.**
            return self._write_stopped(the_unit, seed, restart, ledger, stop)

        # ---- the preregistered endpoints, COMPUTED (not merely defined) ----
        # L1-L5 (learning), R1-R3 (retention), A1-A5 (adaptation). The L5
        # non-learning control and the interaction are CROSS-CELL quantities and
        # are computed by the analyser from the per-cell results.
        endpoints = {
            "learning": learning_endpoint(
                probes_before=pristine_rows,
                probes_after=probe_rows,
                receipts=receipts,
                arms=arms,
                config=self.config),
            "retention": retention_endpoint(
                probes_before=probe_rows,
                probes_after=after_rows,
                pristine_restore=pristine_rows,
                checkpoint=checkpoint,
                restored=restored,
                config=self.config),
            "adaptation": adaptation_endpoint(
                probes_before=probe_rows,
                probes_changed=changed_rows,
                receipts=receipts,
                config=self.config),
        }
        # A5's erasure sub-contrast: the erased vs. non-erased half of the
        # sequences, within the cell (the preregistration scopes A5 to C2/C3).
        endpoints["adaptation"]["A5_erasure_contrast"] = erasure_contrast(
            changed_rows, config=self.config)
        endpoints["adaptation"]["A5_scope"] = list(self.config.erasure_contrast_cells)
        endpoints["adaptation"]["A5_erasure_amount"] = self.config.erasure_amount

        result = {
            "cell": the_unit, "seed": seed, "restart": restart,
            "arms": {"als_learning": arms[0], "icarus_learning": arms[1]},
            "control": the_control,
            # **THE NUMBER OF VALIDATION PROBES THAT RAN WITHOUT THE ARM's
            # RESET** - SO A CONTROL THAT DEVIATED FROM ITS OWN SEMANTICS IS
            # VISIBLE IN ITS OWN ARTEFACT.
            "the_control_reset_suppressed_probes": (
                self.driver.control_reset_suppressed_count()
                if hasattr(self.driver, "control_reset_suppressed_count") else 0),
            # **THE CONTROL ARM's OWN EFFECT, RECORDED SO AN INERT CONTROL CAN
            # BE REFUSED** (found 2026-12-07). **TWO OF THE SIX ARMS RAN,
            # COMPLETED, WROTE A FULL ARTEFACT, AND WERE BITWISE IDENTICAL TO
            # THE PLAIN C3 - 9 OF 9 `shuffled_response` AND 8 OF 8
            # `pristine_restore`, WHILE ALL FOUR OTHER ARMS DIFFERED IN EVERY
            # UNIT.** **A CONTROL THAT CANNOT BE SHOWN TO HAVE HAD AN EFFECT IS
            # NOT A CONTROL, SO THE EFFECT IS RECORDED HERE AND THE VERIFIER
            # REFUSES AN ARM WITH NO EFFECT.**
            "the_control_effect": self.driver.control_effect(),
            # **FOR THE `stateless_substrate` ARM, TWO DIFFERENT HASHES ARE BOTH
            # TRUE AND THEY ARE DIFFERENT QUANTITIES, SO BOTH ARE NAMED HERE:**
            # the receipt's `icarus_weight_hash` IS THE **ACQUISITION-TIME** HASH
            # (WHICH IS WHAT S2's QUESTION IS ABOUT), WHILE THE LEDGER's
            # `icarus_weight_hash_at_end` IS THE **LIVE** HASH (WHICH IS THE
            # PRISTINE ONE, BY THE ARM's DESIGN). **A READER WHO SAW ONLY ONE
            # OF THEM WOULD CONCLUDE THE ARM HAD DONE NOTHING.**
            "the_receipts_icarus_hash_is_the_acquisition_time_hash": (
                the_control == "stateless_substrate"),
            "status": "COMPLETE",
            "endpoints": endpoints,
            "ledger": ledger.as_dict(),
            "receipts": receipts.as_dict(),
            "probes": probes,
            "probes_after_interruption": probes_after,
            "probes_after_pristine_restore": probes_pristine,
            "probes_changed_contingency": probes_changed,
            "pristine_checkpoint": pristine_checkpoint,
            "checkpoint_selection": {
                "protocol": "validation-split selection; the test split is never used",
                "p1": selection.as_dict(),
                "p4": p4_selection.as_dict(),
                "test_evaluated_for_selection": False},
            "state_identity": {"start": identity_start,
                               "after_acquisition": weight_hash_after_acquisition,
                               "after_gap": weight_hash_after_gap,
                               "end": identity_end},
            "checkpoint": checkpoint,
            "restored": restored,
            # THE RESTORED IDENTITIES. `restored` is the FRESH-PROCESS restore
            # of the LEARNED checkpoint (the preregistration's R1 evidence).
            # `restored_in_process` is the in-process restore of the learned
            # checkpoint through the shared path, and `restored_pristine` is
            # the SAME path applied to the PRISTINE checkpoint - the control
            # that separates "a file came back" from "the function came
            # back". Both were RUN but NOT RECORDED before; a control whose
            # result is not in the record cannot be checked by any verifier,
            # which is exactly how the R3 control went unverified in every
            # cell of the first authorised execution.
            "restored_in_process": restored_in_process,
            "restored_pristine": restored_pristine,
            "config_digest": self.config.config_digest(),
        }
        if self._next1_gate_report is not None:
            result["next1_independence"] = {
                "the_pre_dispatch_gate": self._next1_gate_report,
                "the_realised_evidence": self._next1_evidence_record,
                "the_gate_position": (
                    "after realised P1 capture; before every post-P1 phase and endpoint"),
            }
        payload = json.dumps(result, indent=1, sort_keys=True, default=str) + "\n"
        with self.telemetry.stage("storage"):
            (self.outdir / "cell_run.json").write_text(payload, encoding="utf-8")
            self.telemetry.add_bytes("storage", len(payload.encode("utf-8")))
        # THE TELEMETRY IS WRITTEN TO ITS OWN FILE, NEVER INTO `cell_run.json`.
        # That is what keeps the cell-run's evidence byte-identical with and
        # without the collector - the acceptance test in the specification.
        self.telemetry.set_run(cell=cell, seed=seed, restart=restart)
        self.telemetry.sample("end")
        self.telemetry.write(self.outdir / "telemetry.json")
        return result

    def _probe_block(self, seed: int, phase: str, rewarded_cue: str,
                     ledger: ExposureLedger, tag: str = "probe",
                     erase_odd_sequences: bool = False) -> Dict[str, Any]:
        """The cue-only probes for one phase.

        The probe presents the cue WITHOUT the outcome drive - the condition
        under which Icarus retrieval is demonstrated - and never learns.
        """
        rows: List[Dict[str, Any]] = []
        # The A5 parity allocation is over the PROBED sequences - the TEST
        # split - so the contrast always has two halves of equal size. A global
        # sequence-index parity would make the split between the halves depend
        # on where the split starts, which is an artefact of the split sizes
        # rather than a preregistered allocation.
        probed = [sequence_id for sequence_id in range(self.config.sequences_per_seed)
                  if sequence_split(self.config, sequence_id) == "test"]
        for index, sequence_id in enumerate(probed):
            erased = bool(erase_odd_sequences and index % 2 == 1)
            if erased:
                self.driver.erase_association()
            for probe_index in range(self.config.probe_trials_per_sequence):
                cue = CUES[probe_index % len(CUES)]
                outcome = self.driver.probe(cue, seed)
                ledger.probe_trials += 1
                # the system's response must select the CURRENTLY-CORRECT
                # cue: under the contingency, that means reporting the cued
                # cue's outcome class. The expected class is the SAME quantity
                # the ALS was trained on.
                expected = OUTCOMES.index("sugar" if cue == rewarded_cue
                                          else "bitter")
                rows.append({"sequence_id": sequence_id, "cue": cue, "erased": erased,
                             "decision": outcome.get("decision"),
                             "expected": expected,
                             "correct": int(outcome.get("decision") == expected),
                             "readout_hz": outcome.get("readout_hz")})
        # the baseline is the majority-class rate of the EXACT probe set, over
        # the expected classes (the preregistration's rule: never assume 0.5)
        majority = None
        if rows:
            counts = {c: sum(1 for r in rows if r.get("expected") == c)
                      for c in range(len(OUTCOMES))}
            majority = max(counts.values()) / len(rows)
        # THE RETRIEVAL CRITERION, per cue, over the rows this block already
        # produced (AMENDMENT 2 section 2). It is an AGGREGATION over existing
        # rows: no extra trial, no calibration, no new exposure.
        criteria = retrieval_criteria_by_cue(rows)
        return {"phase": phase, "tag": tag, "rows": rows,
                "accuracy": (sum(1 for r in rows if r["decision"] == r["expected"])
                              / len(rows)) if rows else None,
                "majority_class_rate": majority,
                "retrieval_criteria": criteria,
                # F1 - the retrieval precondition (AMENDMENT 2 section 6). It
                # can only STOP a run: the rewarded cue's multi-trial mean must
                # reach the threshold and the control cue's must not. It is
                # evaluated on the preregistration's own controls and cannot
                # cause a run to proceed that would otherwise be refused.
                "the_F1_precondition": _f1_precondition(criteria, rows)}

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

#: THE ACCURACY'S COMPARISON. **A ROW'S `correct` IS A FLAG - `1` when the
#: decision matched the expected class and `0` when it did not - AND IT IS
#: NOT A CLASS.** The accuracy must therefore compare the decision against
#: the **EXPECTED CLASS**, and never against the flag.
#:
#: **WHY THIS NOTE EXISTS: THE WRONG COMPARISON WAS HERE, IN NINE PLACES
#: ACROSS FIVE FUNCTIONS, AND IT WAS NOT CAUGHT BY 39 OF 39 READINESS CHECKS
#: OR BY THE TEST SUITE.** `r["decision"] == r["correct"]` computes the CLASS
#: BALANCE, not the accuracy: with a balanced probe set, **a perfect
#: classifier and a constant classifier both report exactly 0.5** - the
#: majority-class rate. **THE SYMPTOM WAS THE TELL: the reported accuracy
#: was EXACTLY 0.5 in all 96 completed units, against a majority-class rate
#: of EXACTLY 0.5.** A measurement that lands exactly on its baseline in
#: every single unit has stopped measuring.
#:
#: **THE TEST SUITE MISSED IT BECAUSE ITS FIXTURES OMITTED `expected`**
#: entirely - so the correct comparison could not even be written against
#: them. Worse, the fixtures were **semantically incoherent**: a row of
#: `{"decision": 0, "correct": 1}` claims "the decision was 0 and it was
#: correct", which requires `expected == 0`, and a test that asserted a
#: learning change of +1.0 was asserting an **artefact of the bug**. Every
#: fixture now carries `expected` and says what it means, and there are tests
#: that assert the VALUE.
#:
#: **THE CORRECTED NUMBERS ARE RECOMPUTABLE FROM THE RECORDED ROWS** - the
#: rows carry `decision`, `expected` and `correct` - so the fix needs no
#: re-run to be validated against the existing artefacts.
THE_ACCURACY_COMPARISON = 'r["decision"] == r["expected"]'


def learning_endpoint(probes_before: Sequence[Mapping[str, Any]],
                      probes_after: Sequence[Mapping[str, Any]],
                      receipts: ParticipationReceipts,
                      arms: Tuple[bool, bool],
                      config: ExperimentConfig) -> Dict[str, Any]:
    """L1-L5. Learning is asserted only when L1, L2/L3, L4 and L5 all hold.

    **THE ACCURACY IS `THE_ACCURACY_COMPARISON` ABOVE - THE DECISION AGAINST
    THE EXPECTED CLASS.** See that constant's note: the flag comparison was
    here, and it made every completed unit report the majority-class rate.
    """
    before = (sum(1 for r in probes_before if r["decision"] == r["expected"])
              / len(probes_before)) if probes_before else 0.0
    after = (sum(1 for r in probes_after if r["decision"] == r["expected"])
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
    before = (sum(1 for r in probes_before if r["decision"] == r["expected"])
              / len(probes_before)) if probes_before else 0.0
    after = (sum(1 for r in probes_after if r["decision"] == r["expected"])
              / len(probes_after)) if probes_after else 0.0
    pristine = None
    if pristine_restore:
        pristine = (sum(1 for r in pristine_restore if r["decision"] == r["expected"])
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
    before = (sum(1 for r in probes_before if r["decision"] == r["expected"])
              / len(probes_before)) if probes_before else 0.0
    after = (sum(1 for r in probes_changed if r["decision"] == r["expected"])
             / len(probes_changed)) if probes_changed else 0.0
    changed = receipts.als_optimiser_steps > 0 or receipts.substrate_state_changed("icarus")
    return {"A1_post_change_accuracy": after,
            "A1_change": after - before,
            "A1_threshold": config.minimum_effect_absolute,
            "A1_pass": (after - before) >= config.minimum_effect_absolute,
            "A4_state_changed": changed,
            "A4_note": "no state change in either substrate means INPUT-DRIVEN, not adaptation"}


def erasure_contrast(changed_rows: Sequence[Mapping[str, Any]],
                     config: ExperimentConfig) -> Dict[str, Any]:
    """A5's erasure sub-contrast: the erased vs. non-erased half of the
    sequences, within one cell.

    The preregistration scopes A5 to C2 and C3 ("the erasure sub-contrast
    (within C2 and C3)"). The parity allocation is the sequence index, and the
    erasure amount is the frozen one, so the two halves differ ONLY in whether
    the association was erased.
    """
    erased = [r for r in changed_rows if r.get("erased")]
    intact = [r for r in changed_rows if not r.get("erased")]

    def accuracy(rows: Sequence[Mapping[str, Any]]) -> Optional[float]:
        if not rows:
            return None
        return sum(1 for r in rows if r["decision"] == r["expected"]) / len(rows)

    erased_accuracy = accuracy(erased)
    intact_accuracy = accuracy(intact)
    difference = (None if erased_accuracy is None or intact_accuracy is None
                  else erased_accuracy - intact_accuracy)
    return {"erased_sequences": len({r.get("sequence_id") for r in erased}),
            "intact_sequences": len({r.get("sequence_id") for r in intact}),
            "erased_accuracy": erased_accuracy,
            "intact_accuracy": intact_accuracy,
            "contrast": difference,
            "minimum_effect": config.minimum_effect_absolute,
            "pass": bool(difference is not None
                         and abs(difference) >= config.minimum_effect_absolute)}


def interaction(scores: Mapping[str, float]) -> Dict[str, float]:
    """I = (C3 - C1) - (C2 - C0). The standard 2x2 additive interaction."""
    c0, c1, c2, c3 = (scores["C0"], scores["C1"], scores["C2"], scores["C3"])
    return {"C1-C0": c1 - c0, "C2-C0": c2 - c0, "C3-C1": c3 - c1, "C3-C2": c3 - c2,
            "I": (c3 - c1) - (c2 - c0)}


# ---------------------------------------------------------------------------
# The retrieval criterion - AMENDMENT 2, section 2
# ---------------------------------------------------------------------------

RETRIEVAL_THRESHOLD_HZ = 41.5


def retrieval_criterion(readings_hz: Sequence[float]) -> Dict[str, Any]:
    """The retrieval criterion: the MULTI-TRIAL MEAN of the MN9_L readout.

    The substrate's own flag is a ONE-TRIAL threshold - `fly/api.py:483`
    computes `"retrieved": bool(hz >= RETRIEVAL_HZ)` from ONE trial, and M1's
    own frozen evidence is a single reading. Every "retrieved: True" in this
    programme was therefore a one-trial determination, and the earlier
    readings the programme acted on were draws from distributions whose means
    were 39.2 +/- 19.0 Hz and 10.5 +/- 19.1 Hz.

    AMENDMENT 2 section 2 fixes the criterion's SEMANTICS. The statistic is
    the arithmetic mean of the cue's probe readings in that phase - the
    statistic the Icarus repo's own `phase2_wp0_reverify.py` applies the
    41.5 Hz threshold to - and the population is the 48 readings the run
    already produces (24 test sequences x 2 probe trials). No extra trial, no
    calibration, no new exposure.

    THE DISPERSION IS PART OF THE RESULT. A mean within one standard
    deviation of the threshold is INDETERMINATE, not retrieved and not not
    retrieved: "a mean with a large sd is not a result". The sample standard
    deviation (ddof=1), the minimum and the maximum are recorded with the
    mean so that a mean near the threshold is never reported alone.

    The substrate's own one-trial flag is NOT used as the criterion. It is
    recorded, unchanged, alongside.
    """
    vals = [float(v) for v in (readings_hz or [])]
    if not vals:
        return {"n": 0, "mean_hz": None, "sd_hz": None, "min_hz": None,
                "max_hz": None, "threshold_hz": RETRIEVAL_THRESHOLD_HZ,
                "retrieved": None, "indeterminate": None,
                "reason": "no readings"}
    mean = sum(vals) / len(vals)
    if len(vals) > 1:
        var = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)
        sd = var ** 0.5
    else:
        sd = 0.0
    retrieved = mean >= RETRIEVAL_THRESHOLD_HZ
    # A mean within one sd of the threshold is INDETERMINATE. This can only
    # ever turn a decision into "unknown"; it never manufactures a result.
    indeterminate = abs(mean - RETRIEVAL_THRESHOLD_HZ) <= sd
    return {"n": len(vals), "mean_hz": mean, "sd_hz": sd,
            "min_hz": min(vals), "max_hz": max(vals),
            "median_hz": statistics.median(vals),
            "threshold_hz": RETRIEVAL_THRESHOLD_HZ,
            "retrieved": bool(retrieved),
            "indeterminate": bool(indeterminate),
            "reason": ("the mean is within one standard deviation of the "
                       "threshold" if indeterminate else "")}


def _f1_precondition(criteria: Mapping[str, Any],
                     rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """F1 - the retrieval precondition (AMENDMENT 2, section 6).

    It can only STOP a run. The rewarded cue's multi-trial mean must reach the
    threshold and the control cue's must not. F1 is evaluated on the
    preregistration's own control arms; it adds no arm, no trial and no
    endpoint, and it cannot manufacture a positive result.

    A criterion that is INDETERMINATE (its mean within one sd of the
    threshold) is treated as NOT SATISFIED: an unknown is not a pass.
    """
    rewarded = [str(r.get("cue")) for r in (rows or ())
                if r.get("expected") == 0]
    if not rewarded:
        return {"satisfied": None, "reason": "the probe block has no rewarded-cue rows"}
    rewarded_cue = rewarded[0]
    control_cues = [c for c in criteria if c != rewarded_cue]
    if not control_cues:
        return {"satisfied": None, "reason": "the probe block has no control-cue rows"}
    rc = criteria.get(rewarded_cue) or {}
    cc = criteria.get(control_cues[0]) or {}
    r_mean, c_mean = rc.get("mean_hz"), cc.get("mean_hz")
    if r_mean is None or c_mean is None:
        return {"satisfied": False,
                "reason": "a cue's criterion has no readings"}
    ok = (r_mean >= RETRIEVAL_THRESHOLD_HZ
          and c_mean < RETRIEVAL_THRESHOLD_HZ
          and not rc.get("indeterminate")
          and not cc.get("indeterminate"))
    return {"satisfied": bool(ok),
            "rewarded_cue": rewarded_cue,
            "rewarded_cue_mean_hz": r_mean,
            "rewarded_cue_sd_hz": rc.get("sd_hz"),
            "rewarded_cue_indeterminate": bool(rc.get("indeterminate")),
            "control_cue": control_cues[0],
            "control_cue_mean_hz": c_mean,
            "control_cue_sd_hz": cc.get("sd_hz"),
            "control_cue_indeterminate": bool(cc.get("indeterminate")),
            "threshold_hz": RETRIEVAL_THRESHOLD_HZ,
            "reason": "" if ok else (
                "the rewarded cue does not retrieve on the multi-trial mean, "
                "or the control cue does, or a criterion is indeterminate")}


def retrieval_criteria_by_cue(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """The criterion for each cue, over a probe block's rows.

    The rows are the ones the run already records. Only the rows whose
    `readout_hz` is present are used, and the count is reported so a reader
    can see the population the mean was taken over.
    """
    out: Dict[str, Any] = {}
    for row in rows or ():
        cue = str(row.get("cue", "?"))
        hz = row.get("readout_hz")
        if hz is None:
            continue
        out.setdefault(cue, []).append(float(hz))
    return {cue: retrieval_criterion(vals) for cue, vals in sorted(out.items())}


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
                 learning_rate: float = 1e-3, seed: int = 0,
                 substrate_trial_duration_ms: float = 180.0,
                 gap_trial_duration_ms: float = 20.0):
        import torch

        from src.integration.als_icarus_adapter import ActivityEncoder

        self.icarus = icarus
        self.als = als
        #: the substrate's pristine weight hash, captured at reset() while the
        #: substrate's `_pristine` attribute still exists. See reset().
        self._pristine_weight_hash_at_init = ""
        # the CHARACTERISED acquisition/probe duration (the M1/V6 regime in
        # which the substrate retrieved at 84.0 Hz) and the SEPARATE gap
        # duration (G = 15 x 20 ms = 300 ms, the approved retention interval)
        self.substrate_trial_duration_ms = float(substrate_trial_duration_ms)
        self.gap_trial_duration_ms = float(gap_trial_duration_ms)
        # the ALS repository's OWN cue dimension (its `cue_feature_dim`): the
        # columns the ALS's own cue identity occupies, and the columns past it
        # that are RESERVED for the substrate's channel.
        self.cue_feature_dim = 8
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
        self._cued_population_spikes = 0
        self._driven_population_spikes = 0
        self._last_cue_cols: List[int] = []
        self._last_outcome_cols: List[int] = []
        self._als_loss: List[float] = []
        self._last_graph = None
        self._als_training_report = None
        self.learning = (False, False)
        # Whether a sequence's presentation may ACQUIRE a substrate association.
        # The preregistration's P4 is explicit: "the Icarus's association is
        # **left in place** (its reversal is a known negative)". The substrate
        # must therefore NOT re-acquire under the changed contingency, or P4
        # would measure a substrate reversal the substrate has already been
        # shown not to perform - and P4's whole point is that the ALS
        # relearns while the substrate's state is held fixed.
        self._substrate_acquisition_allowed = True
        # whether the ALS may update its weights on the NEXT item. It starts
        # permissive (the harness sets it per phase); the attribute existed only
        # after `set_als_training_allowed` was called, so a driver used
        # directly raised AttributeError.
        self.als_training_allowed = True
        self.control: Optional[str] = None
        self._acquisition_trials = 15
        self.erasure_amount = 1.0
        # THE SUBSTRATE'S LAST OBSERVATION. It is READ by
        # `_encode_preregistered_channel` on EVERY graph the ALS sees, and it
        # is ASSIGNED only later - in `present_trial` (after the frame is
        # stepped) and in `probe_cue` (from the substrate's own `step`). The
        # ALS-TRAINING path reaches the encoder BEFORE either assignment: the
        # trainer calls `_present_for_als`, which calls `_encoded`, which reads
        # this attribute. So on the FIRST acquisition sequence the attribute did
        # not exist and the cell-run died with
        #     AttributeError: 'RealSubstrateDriver' object has no attribute
        #     '_probe_observation'
        # before a single ALS step was taken.
        #
        # This is the SAME class of defect as `als_training_allowed` above,
        # whose fix is recorded in this very constructor: the attribute existed
        # only after a setter was called, so a driver used directly raised
        # AttributeError. The fix is the same - initialise it to None here, so
        # the encoder takes its documented fallback (the frame's own spikes)
        # until the substrate's observation exists.
        #
        # None is the CORRECT initial value: the encoder's contract is
        # `if obs is not None: ... else: the frame's own spikes`, so None means
        # "no substrate observation yet", not an error.
        self._probe_observation = None

    # -- lifecycle -----------------------------------------------------------

    def reset(self) -> None:
        self.icarus.reset()
        # THE PRISTINE HASH, CAPTURED HERE, ONCE.
        #
        # The substrate's `_pristine` attribute is set only by `initialize()`,
        # and a CHECKPOINT LOAD produces a substrate whose `_pristine` is
        # None. P3 restores from a checkpoint, so re-reading the substrate's
        # pristine hash at the END of the run returned '' - and preregistration
        # §8 requires "the substrate's pristine weight hash before
        # acquisition", so a present-but-empty receipt is an ABSENT receipt.
        # The hash is captured HERE, while `_pristine` still exists, and THAT
        # value is what the receipt reports.
        self._pristine_weight_hash_at_init = self.icarus.pristine_weight_hash()
        self._als_state = None
        self._icarus_state = None
        self._total_spikes = 0
        self._readout_hz = 0.0
        self._cued_population_spikes = 0
        self._driven_population_spikes = 0
        self._last_cue_cols = []
        self._last_outcome_cols = []
        self._als_loss = []
        self._last_graph = None
        self._als_training_report = None
        self._receipts = ParticipationReceipts()
        self.control = None
        self._last_misrouted_drive = None
        # THE READOUT POPULATION'S NEURON COLUMNS, so the receipt's readout
        # rate is the readout's OWN and not the whole-brain mean. See
        # `_accumulate_spikes`.
        self._readout_columns = self._readout_neuron_columns()

    def set_learning(self, als_learning: bool, icarus_learning: bool) -> None:
        # the ALS's learning is the optimiser's business; the Icarus's is the
        # SUBSTRATE's controller, reached through the pass-through
        self.learning = (bool(als_learning), bool(icarus_learning))
        if icarus_learning:
            self.icarus.arm_learning()
        else:
            self.icarus.disarm_learning()

    def set_als_training_allowed(self, allowed: bool) -> None:
        """Bind whether the ALS may UPDATE ITS WEIGHTS for the next item."""
        self.als_training_allowed = bool(allowed)

    def set_erasure_amount(self, amount: float) -> None:
        """Bind the FROZEN A5 erasure amount (readiness correction 4)."""
        self.erasure_amount = float(amount)


    def optimiser_steps(self) -> int:
        return self.als.optimiser_step_count()

    def snapshot_als_state(self) -> Dict[str, Any]:
        """The ALS's own parameter state, cloned (readiness correction 3)."""
        import torch

        return {name: tensor.detach().clone()
                for name, tensor in self.als.model.state_dict().items()}

    def restore_als_state(self, state: Dict[str, Any]) -> None:
        """Restore a selected ALS parameter state into the live ALS."""
        self.als.model.load_state_dict(state)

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
        # THIS cue's OWN population: the substrate has four distinct
        # gate-passing cue populations, and the two cues must be physically
        # different stimuli for the contingency to be learnable.
        cue_columns = [self.icarus.neuron_index[b]
                       for b in self._cue_bodies(cue)]
        outcome_name = "sugar" if outcome == "sugar" else "bitter"
        outcome_columns = [self.icarus.neuron_index[b]
                           for b in self.icarus.populations.get(outcome_name, ())
                           if b in self.icarus.neuron_index]
        # THE CUE AND DRIVEN POPULATION COLUMNS, RECORDED. The receipts must
        # carry the cued and driven populations' OWN spike counts (§8), and
        # the substrate's ANATOMY is what defines those populations.
        #
        # WITHOUT THIS, BOTH COUNTS ARE ZERO ON THE REAL PATH. The columns
        # are the NEURON indices the drive was applied to, so they are the
        # columns the spike vector must be read at. Not recording them left
        # the counters reading an empty list - a MEASURED ZERO that was not a
        # measurement at all, on the one path where it matters most.
        self._last_cue_cols = list(cue_columns)
        self._last_outcome_cols = list(outcome_columns)
        cue_amplitude = self._next1_cue_amplitude(cue)
        if cue_columns:
            drive[0, cue_columns] = cue_amplitude
        if outcome_columns:
            # D5: magnitude follows the CURRENT CUE, not the outcome label.
            drive[0, outcome_columns] = cue_amplitude
        if self.control == "misaligned_drive":
            # the cue's drive is routed to the OTHER population
            other = "bitter" if outcome == "sugar" else "sugar"
            other_columns = [self.icarus.neuron_index[b]
                             for b in self.icarus.populations.get(other, ())
                             if b in self.icarus.neuron_index]
            if cue_columns and other_columns:
                # THE DELIBERATE MANIPULATION: **THE TRUE CUE **AND **THE TRUE
                # OUTCOME POPULATION ARE BOTH SILENT; **THE CUE's AMPLITUDE IS
                # ROUTED TO **THE OTHER OUTCOME POPULATION. **THE THIRD READBACK
                # BELOW PRESERVES **THAT **ACTUAL ROUTING.
                drive[0, cue_columns] = 0.0
                drive[0, outcome_columns] = 0.0
                drive[0, other_columns] = cue_amplitude
        elif self.control == "ideal_drive":
            # the analytic upper bound of the drive's leverage: the cue and the
            # outcome population both at the maximum rate
            if cue_columns:
                drive[0, cue_columns] = 1.0
            if outcome_columns:
                drive[0, outcome_columns] = 1.0
        # THE REQUESTED DRIVE, recorded here because this is where the
        # environment's anatomical request is built. The receipt then carries
        # BOTH what was requested and what the substrate delivered, so a
        # mismatch between them is visible in the evidence. (This field was
        # declared and never written, like the other two channel receipt
        # fields - and the DOUBLES' `_drive` is NOT the place to record it,
        # because the doubles have no anatomy: their column-range drive is a
        # different thing entirely.)
        receipts = getattr(self, "_receipts", None)
        if receipts is not None:
            receipts.channel_requested_drive = [
                float(drive[0, cue_columns].mean().item()) if cue_columns else 0.0,
                float(drive[0, outcome_columns].mean().item()) if outcome_columns else 0.0,
            ]
        # READBACK AFTER EVERY DRIVE POLICY BRANCH, at the exact tensor passed to
        # the substrate. Both observations are mandatory for the D5 record.
        self._last_applied_amplitudes = {
            "the_cue_population_amplitude": (
                float(drive[0, cue_columns].mean().item()) if cue_columns else 0.0),
            "the_outcome_population_amplitude": (
                float(drive[0, outcome_columns].mean().item()) if outcome_columns else 0.0),
        }
        # THE MISALIGNED CONTROL's THIRD OBSERVATION: **THE POPULATION THAT
        # ACTUALLY RECEIVED THE MISROUTED DRIVE. **WITHOUT IT, THE CONTROL's
        # EVIDENCE WOULD LOOK LIKE A SILENT SUBSTRATE RATHER THAN A ROUTING
        # MANIPULATION.
        self._last_misrouted_drive = None
        if self.control == "misaligned_drive":
            other = "bitter" if outcome == "sugar" else "sugar"
            other_columns = [self.icarus.neuron_index[b]
                             for b in self.icarus.populations.get(other, ())
                             if b in self.icarus.neuron_index]
            self._last_misrouted_drive = {
                "the_population": other,
                "the_amplitude": (
                    float(drive[0, other_columns].mean().item())
                    if other_columns else 0.0),
            }
        return drive

    def _graph(self, encoded: Any, cue: Optional[str] = None) -> Any:
        """The ALS's graph: the ALS's OWN cue features + the CHANNEL.

        This is E0's route, and the harness's first implementation did NOT
        implement it: it wrote the substrate's channel over EVERY column, so
        the ALS's own features were never set and the two cues produced the
        SAME graph. The ALS could therefore not distinguish them at all, which
        pinned every cell at chance.

        The correct construction has two parts:

        * the ALS's OWN features carry the CUE IDENTITY, one-hot in the first
          `cue_feature_dim` columns, exactly as the ALS repository's own
          `CueLearningEnvironment` writes them. The cue identity is AMBIGUOUS
          on its own: it says which stimulus is present, never which stimulus
          is rewarded - that is the substrate's contribution to make.
        * the substrate's CHANNEL is written on the RESERVED columns (the ones
          past the ALS's cue dimensions), so the ALS consumes it through its
          ordinary `input_proj` and no ALS change is needed.

        The ALS-alone cell is therefore a floor: with the channel absent, the
        ALS's own features carry no information about which cue is rewarded.
        """
        import torch

        from src.core import GraphData

        features = torch.zeros((self._num_nodes, self._feature_dim))
        # --- the ALS's own cue features (ambiguous: identity only) ---
        if cue is not None:
            # D3 uses the generated visible identity's own feature column. The
            # true A/B mapping remains the fallback for every non-D3 graph.
            cue_index = getattr(self, "_next1_identity_columns", {}).get(str(cue))
            if cue_index is None:
                cue_index = {"A": 0, "B": 1}.get(str(cue).upper())
            if cue_index is not None and cue_index < self.cue_feature_dim:
                features[:, cue_index] = 1.0
        # --- the substrate's channel, on the RESERVED columns ---
        if encoded is not None and encoded.numel():
            reserved = self._feature_dim - self.cue_feature_dim
            if reserved > 0:
                # the channel's width is the preregistration's four channels,
                # but the ALS's reserved columns are the binding constraint:
                # the channel is truncated to fit rather than overflowing the
                # feature vector
                width = min(reserved, encoded.shape[-1])
                features[:, self.cue_feature_dim:self.cue_feature_dim + width] = (
                    encoded[0, :self._num_nodes, :width])
        return GraphData(node_features=features,
                         edge_index=torch.zeros((2, 0), dtype=torch.long),
                         edge_features=None, node_mask=None, batch=None,
                         metadata={})

    def present_sequence(self, items: Sequence[TaskItem], seed: int,
                         train_als: bool = True) -> Dict[str, Any]:
        """Present a sequence's items, training the ALS on them in ONE episode.

        The ALS's own Trainer runs one episode over the sequence's items: the
        recurrent state is reset for the episode and ONE optimiser step is
        taken at its boundary, exactly as the ALS's Trainer does.
        """
        import torch

        from prototypes.sir_ice_learner import train_als

        sequence_items = [TaskItem(sequence_id=item.sequence_id,
                                   episode=item.episode, cue=item.cue,
                                   outcome=item.outcome, label=item.label,
                                   seed=seed)
                          for item in items]
        # When the Icarus's plasticity is armed, the association is acquired
        # through the SUBSTRATE'S OWN contract (`acquire`), so the association
        # is REGISTERED and the A5 erasure contrast can remove it. The
        # substrate's acquire() runs the trials itself; the per-trial drive the
        # ALS observes is presented through the same substrate's trial path.
        if self.learning[1] and self._substrate_acquisition_allowed:
            # THE SUBSTRATE'S OWN ACQUISITION PROTOCOL, TIMED. It runs 15
            # extra trials per sequence - 1800 in a cell - and it was 111
            # MINUTES of the Icarus-learning cell: 48% of the most expensive
            # cell, and INVISIBLE, because the call sat inside the
            # `acquisition` stage with no stage of its own. A protocol is
            # not measured by timing its invocation.
            with self._telemetry_stage("substrate_acquisition"):
                self._acquire_associations(sequence_items[0])
        if self.learning[0] and train_als and self.als_training_allowed:
            # THE ALS'S TRAINING EPISODE - the forward pass, the backward
            # pass and the optimiser step, in the ALS's own Trainer. It is
            # timed as ONE stage because the Trainer's internals are the
            # ALS's own and are not ours to instrument; the per-item
            # presentation inside it IS timed, by `_present_for_als`.
            with self._telemetry_stage("als_backward"):
                report = train_als(
                    model=self.als.model,
                    optimiser=self.optimizer,
                    items=sequence_items,
                    presenter=self._present_for_als,
                    batcher=self._batch_graphs,
                    episodes=1,
                    batch_size=1,
                    sequence_length=len(sequence_items),
                )
            self._als_training_report = report
            loss_value = float(report.episode_losses[-1]) if report.episode_losses else 0.0
            self._als_loss.append(loss_value)
            return {"loss": loss_value, "readout_hz": self._readout_hz,
                    "total_spikes": self._total_spikes, "episodes": len(items)}
        # the ALS does not learn: the items still reach the substrate, so the
        # exposure is identical in every cell
        losses = []
        for item in sequence_items:
            visible_identity = self._next1_visible_identity(item.cue)
            tel = self.telemetry
            if tel is None:
                drive = self._drive(item.cue, item.outcome)
                frame, self._icarus_state = self.icarus.icarus_step(
                    drive, self._icarus_state, trial_seed=seed,
                    duration_ms=self.substrate_trial_duration_ms)
                self._accumulate_spikes(frame, self._last_cue_cols,
                                       self._last_outcome_cols)
                graph = self._graph(self._encoded(frame), cue=visible_identity)
                als_frame, _ = self.als.als_step(graph, self._als_state)
            else:
                # THE INSTRUMENTED PATH - the same operations, the same order.
                with tel.stage("input_preparation"):
                    drive = self._drive(item.cue, item.outcome)
                with tel.stage("substrate_trial"):
                    frame, self._icarus_state = self.icarus.icarus_step(
                        drive, self._icarus_state, trial_seed=seed,
                        duration_ms=self.substrate_trial_duration_ms)
                with tel.stage("input_preparation"):
                    self._accumulate_spikes(frame, self._last_cue_cols,
                                           self._last_outcome_cols)
                with tel.stage("input_preparation"):
                    graph = self._graph(self._encoded(frame), cue=visible_identity)
                with tel.stage("als_forward"):
                    als_frame, _ = self.als.als_step(graph, self._als_state)
            self._als_state = als_frame.continuous_state.detach()
            self._record_next1_trial(item)
            losses.append(float(torch.nn.functional.cross_entropy(
                self.als.last_logits, torch.tensor([item.label])).item()))
        loss_value = sum(losses) / len(losses) if losses else 0.0
        self._als_loss.append(loss_value)
        return {"loss": loss_value, "readout_hz": self._readout_hz,
                "total_spikes": self._total_spikes, "episodes": len(items)}

    def present(self, item: TaskItem, seed: int,
                train_als: bool = True) -> Dict[str, Any]:
        """Present one item and perform the ALS's learning (if enabled).

        When the ALS's learning is on, the ALS's OWN Trainer runs one episode
        over this item (readiness correction 1). When it is off, the item still
        reaches the substrate - the exposure is identical in every cell - and
        the ALS's forward pass runs without any weight change.

        `train_als` is the harness's binding of the ALS's updates to the TRAIN
        split: on the validation and test sequences the label is still
        DELIVERED (identical information access in every cell) but the ALS's
        readout stays frozen.
        """
        import torch

        item = TaskItem(sequence_id=item.sequence_id, episode=item.episode,
                        cue=item.cue, outcome=item.outcome, label=item.label,
                        seed=seed)
        if self.learning[0] and self.als_training_allowed:
            loss_value = self._train_als_on_items([item])
        else:
            graph = self._present_for_als(item)
            als_frame, _ = self.als.als_step(graph, self._als_state)
            self._als_state = als_frame.continuous_state.detach()
            loss_value = float(torch.nn.functional.cross_entropy(
                self.als.last_logits, torch.tensor([item.label])).item())
        return {"loss": loss_value, "readout_hz": self._readout_hz,
                "total_spikes": self._total_spikes}

    def _batch_graphs(self, graphs: List[Any]):
        """Stack per-item observations into the ALS's batched graph.

        The ALS's `Trainer` serves a BATCH: `env.reset(batch_size)` must
        return an observation whose leading dimension is the batch. The
        substrate's channel is per-item, so the batch is built by stacking the
        items' node features and converting them through the ALS's own
        schema - the same conversion the ALS's own pass-through uses, so the
        ALS's message passing sees a correct disjoint union.
        """
        import torch

        from src.core import GraphData

        node_features = torch.stack([g.node_features for g in graphs], dim=0)
        batched = GraphData(node_features=node_features,
                            edge_index=torch.zeros((2, 0), dtype=torch.long),
                            edge_features=None, node_mask=None, batch=None,
                            metadata={})
        als_graph, _shape = self.als._to_als_graph(batched)
        return als_graph

    def _train_als_on_items(self, items: List[TaskItem]) -> float:
        """The ALS's OWN training episode (readiness correction 1).

        The ALS's `Trainer` is driven over the harness's own task stream
        through the ALS's `Environment` ABC. Its episode is the
        preregistered acquisition episode - `acquisition_episodes` substrate
        trials - and it takes ONE optimiser step at the episode boundary,
        exactly as the ALS's own Trainer does. The ALS's own
        `classification_loss` and `grad_clip` apply, and the ALS's recurrent
        state is reset per episode, as the preregistration's §3.2 requires.
        """
        from prototypes.sir_ice_learner import train_als

        report = train_als(
            model=self.als.model,
            optimiser=self.optimizer,
            items=items,
            presenter=self._present_for_als,
            batcher=self._batch_graphs,
            episodes=1,
            batch_size=1,
            sequence_length=len(items),
        )
        self._als_training_report = report
        if report.episode_losses:
            self._als_loss.append(float(report.episode_losses[-1]))
            return float(report.episode_losses[-1])
        return 0.0

    def _present_for_als(self, item: TaskItem):
        """Present one item to the substrate and return the ALS's observation.

        This is the substrate side of the ALS's environment step: the cue and
        the outcome drive reach the substrate, the substrate's response is
        encoded onto the reserved channel columns, and the ALS's graph is
        returned. The ALS's recurrent state is NOT carried across items here -
        the ALS's Trainer owns the state and resets it per episode.
        """
        import torch

        visible_identity = self._next1_visible_identity(item.cue)
        drive = self._drive(item.cue, item.outcome)
        frame, self._icarus_state = self.icarus.icarus_step(
            drive, self._icarus_state, trial_seed=item.seed,
            duration_ms=self.substrate_trial_duration_ms)
        self._accumulate_spikes(frame, self._last_cue_cols, self._last_outcome_cols)
# THE SUBSTRATE'S OWN OBSERVATION OF THIS TRIAL. The channel is the
        # preregistered population-rate channel, so it must be read from the
        # substrate's contract, not from the frame's spike vector.
        self._probe_observation = getattr(self.icarus, "last_observation", None)
        graph = self._graph(self._encoded(frame), cue=visible_identity)
        self._record_next1_trial(item)
        return graph

    def _acquire_association(self, item: TaskItem) -> Optional[Dict[str, Any]]:
        """Register the acquired association through the SUBSTRATE'S OWN contract.

        The substrate's `erase()` can only remove a REGISTERED association, and
        only `acquire()` registers one (a plain learning-armed trial changes the
        weights but leaves no footprint). The A5 erasure contrast is therefore
        meaningless unless the acquisition goes through `acquire()`.

        The substrate's `acquire()` runs its own trials under armed plasticity,
        so the association is learned through the substrate's own protocol and
        the A5 erasure can remove it.
        """
        cue_bodies = self._cue_bodies(item.cue)
        drive_bodies = self._drive_bodies(item.outcome)
        if not cue_bodies:
            return None
        return self.icarus.acquire(cue_bodies, drive_bodies,
                                    n_trials=self._acquisition_trials,
                                    seed_base=3_300_000 + item.seed,
                                    duration_ms=self.substrate_trial_duration_ms)

    def _acquire_associations(self, item: TaskItem) -> List[Dict[str, Any]]:
        """Acquire the cue-outcome associations the task's contingency needs.

        The preregistration's task is cue-outcome conditioning and its P2
        probe presents BOTH cues (the sequence's cue and the matched control),
        each of which must report its own outcome class. The substrate must
        therefore hold BOTH associations: cue A -> the sequence's outcome for
        A, and cue B -> the outcome for B.

        The harness's first implementation acquired only the SEQUENCE's cue,
        so the other cue never retrieved and the control probe had nothing to
        distinguish it from.
        """
        out: List[Dict[str, Any]] = []
        for cue in CUES:
            outcome = "sugar" if (cue == item.cue) == (item.outcome == "sugar") \
                else ("bitter" if cue != item.cue else item.outcome)
            # the outcome follows the cue under the CURRENT contingency:
            # the sequence's cue keeps its outcome; the other cue keeps the
            # opposite one.
            if cue != item.cue:
                outcome = "bitter" if item.outcome == "sugar" else "sugar"
            rec = self._acquire_association_for(cue, outcome, item.seed)
            if rec:
                out.append(rec)
        return out

    def _acquire_association_for(self, cue: str, outcome: str,
                                  seed: int) -> Optional[Dict[str, Any]]:
        """Acquire ONE cue-outcome association through the substrate's contract."""
        cue_bodies = self._cue_bodies(cue)
        drive_bodies = self._drive_bodies(outcome)
        if not cue_bodies:
            return None
        return self.icarus.acquire(cue_bodies, drive_bodies,
                                    n_trials=self._acquisition_trials,
                                    seed_base=3_300_000 + seed
                                    + (0 if cue == "A" else 500_000),
                                    duration_ms=self.substrate_trial_duration_ms)

    def _cue_bodies(self, cue: str = "A") -> List[int]:
        """The substrate's population for THIS cue.

        The substrate has FOUR distinct gate-passing cue populations
        (GNG521 / GNG491 / GNG557 / GNG610, the `LOCATION_CUES` of the M1
        location mapping). The experiment's two cues must be PHYSICALLY
        DIFFERENT stimuli, otherwise the cue-outcome contingency cannot be
        learned or measured: the harness's first run drove the SAME `cue`
        population for both cues, which pinned every cell at chance.

        The two cues therefore use two of the substrate's own distinct cue
        populations, taken from the M1 location mapping (which is the
        repository's own audited mapping, not an invention here).
        """
        bodies = self._cue_population(cue)
        return [int(b) for b in bodies if b in self.icarus.neuron_index]

    def _cue_population(self, cue: str) -> Tuple[int, ...]:
        """The M1 location mapping's population for the harness's cue symbol."""
        from src.m1.location_mapping import LOCATION_CUES

        # The harness's cue symbols map onto two DISTINCT, MEASURED-WORKING
        # cue populations of the substrate.
        #
        # Cue A is the M1 location cue L_A (GNG521, bodies 15957+16327) - the
        # population the Icarus repo's own frozen evidence demonstrates
        # (results/ica_m1/association.json: 25-edge footprint sha
        # 43313db60de5..., cue-only retrieval 84.0 Hz >= 41.5).
        #
        # CUE B IS L_B (GNG491) - AMENDMENT 2, section 3.
        #
        # The harness's FIRST implementation used L_B. It was changed to the
        # synthetic body 514197 (DNge032) on the strength of a 180 ms-ONLY
        # sweep - the SAME single-duration error that produced the withdrawn
        # scientific blocker. AMENDMENT 2 REVERTS that change, and the reason
        # is measured, not preferred:
        #
        # THE A5 ERASURE CONTROL, 1000 ms, 60 acquisition trials, 10 probes,
        # with the erasure ASSERTED (the association id must be present and
        # the erasure must be applied - a no-op erasure is a FAILURE):
        #
        #     L_B (GNG491)   baseline 0.0 +/- 0.0 Hz
        #                    after acquisition with bitter 0.0 +/- 0.0 Hz, 0/10
        #                    after erasure 0.0 Hz
        #     514197        baseline 35.6 +/- 2.5 Hz
        #                    after acquisition with bitter 35.1 +/- 3.5 Hz, 0/10
        #                    after erasure 35.8 -> 34.6 Hz  DOES NOT RETURN TO
        #                    BASELINE, so that signal is INNATE activity, not a
        #                    learned association
        #
        # 514197's 34.6 Hz is 86% of the 41.5 Hz threshold, so its channel is
        # not empty; L_B's is EXACTLY zero, with zero spread on every probe
        # trial. And at the design's FROZEN regime (180 ms, 15 acquisition
        # trials) the discrimination holds with a working erasure: cue A
        # 66.1 -> 0.0 Hz, cue B 0.0 Hz throughout.
        #
        # WHY THE CONTROL CUE'S LEG MUST NOT REACH MN9_L. The preregistered
        # channel is (cue / sugar / bitter / MN9_L), and at the CUE-ONLY PROBE
        # the outcome columns are STRUCTURALLY DEAD (the drive is absent), so
        # MN9_L's presence is the ONLY cue-specific substrate signal at the
        # probe. MN9_L is also SUGAR-SPECIFIC: the sugar drive reaches it at
        # 82-84 Hz while the bitter drive activates the bitter population at
        # 214-218 Hz and leaves MN9_L at 0.0 Hz. A control cue whose leg DID
        # reach MN9_L would make the probe's cue-specific signal ambiguous
        # between the two cues.
        #
        # L_B is the substrate's own second location cue, from the mapping the
        # preregistration names in its anatomical correspondence. It carries
        # NO inherited measurement: it is NOT on the frozen G2/G3 E3
        # "previously measured" list of thirteen types (which includes
        # TPMN2), and it appears instead in E4 "never previously acquired".
        # The frozen cue screen (the Icarus owner's own criteria, applied
        # read-only) was NOT modified; its own validation gate had failed on a
        # borderline case and suppressed its candidate list, and its criteria
        # are not needed now.
        symbol = str(cue).upper()
        if symbol == "A":
            return tuple(LOCATION_CUES["L_A"][1])
        if symbol == "B":
            # cue B: the M1 location mapping's OWN second cue (AMENDMENT 2)
            return tuple(LOCATION_CUES["L_B"][1])
        raise KeyError(f"unknown cue symbol: {cue!r}")

    def _drive_bodies(self, outcome: str) -> List[int]:
        """The substrate's outcome population for this drive."""
        name = "sugar" if outcome == "sugar" else "bitter"
        return [int(b) for b in self.icarus.populations.get(name, ())
                if b in self.icarus.neuron_index]

    def _channel_columns(self) -> List[List[int]]:
        """The preregistered channel's neuron columns.

        The preregistration names the channel explicitly: "(cue / sugar /
        bitter / MN9_L), the E0-proven channel". The harness's first
        implementation used the ActivityEncoder's LEARNED 8-node x
        num-neuron bijection, which is not that channel: it pools the first
        few neurons through a trained correspondence that drifts during
        training, so the outcome populations (sugar / bitter) and the MN9_L
        readout were not in the channel at all. The ALS was therefore blind
        to the outcome identity, which is why the second cue could not be
        learned.

        These are the substrate's own populations, taken from the Icarus
        repo's own audited seeds and the frozen M1 mapping - not invented
        here.
        """
        from src.m1.location_mapping import LOCATION_CUES, READOUT_BODY_ID

        cols: List[List[int]] = []
        # the cue population: the harness's own two cue populations
        cue_bodies = sorted(set(self._cue_bodies("A")) | set(self._cue_bodies("B")))
        cols.append([int(b) for b in cue_bodies])
        # the outcome populations
        cols.append([int(b) for b in self.icarus.populations.get("sugar", ())
                     if b in self.icarus.neuron_index])
        cols.append([int(b) for b in self.icarus.populations.get("bitter", ())
                     if b in self.icarus.neuron_index])
        # the readout: MN9_L (body 10331), the frozen M1 readout
        cols.append([int(READOUT_BODY_ID)])
        return cols

    def _encoded(self, frame: Any):
        """The substrate's response, encoded onto the reserved channel columns.

        The control arms act HERE, on the encoded channel, so that the
        substrate's response itself is untouched by the control.
        """
        import torch

        frame = self._apply_control_to_frame(frame)
        # THE PREREGISTERED CHANNEL. Four columns, in the preregistration's
        # own order: cue / sugar / bitter / MN9_L. Each column holds the
        # population's rate for the ALS's nodes, so the ALS observes the
        # substrate's outcome state and its retrieval readout directly.
        encoded = self._encode_preregistered_channel(frame)
        if self.control == "random_channel":
            scale = float(encoded.abs().max().item()) if encoded.numel() else 1.0
            encoded = torch.randn(encoded.shape,
                                  generator=self._control_generator()) * scale
        return encoded

    def _record_channel_receipt(self, obs: Any) -> None:
        """Record WHAT THE CHANNEL DELIVERED to the ALS, and what it discarded.

        The delivered rate is the population MEAN the ALS actually consumed;
        the discarded spread is the population's spread, which the mean
        reduction threw away. Recording both lets a reader tell a genuinely
        quiet population from a variable one whose mean happened to be small,
        and a DELIVERED channel from a MISSING one - the difference the
        receipts exist to establish.
        """
        columns = self._channel_columns()
        rates = (getattr(obs, "rates_hz", {}) or {}) if obs is not None else {}
        delivered: List[float] = []
        discarded: List[float] = []
        for bodies in columns:
            vals = [float(rates.get(int(b), 0.0)) for b in bodies]
            if not vals:
                continue
            delivered.append(sum(vals) / len(vals))
            discarded.append(max(vals) - min(vals))
        receipts = getattr(self, "_receipts", None)
        if receipts is None:
            return
        # the requested drive: the ALS asked the substrate for a drive, and
        # the substrate's answer is the channel
        receipts.channel_delivered_rate_hz = delivered
        receipts.channel_discarded_spread = discarded

    def _encode_preregistered_channel(self, frame: Any):
        """Encode the frame into the preregistered (cue/sugar/bitter/MN9_L)
        channel.

        The channel is the substrate's own population rates, read directly at
        the named neurons. It is NOT the ActivityEncoder's learned
        correspondence: that encoder's columns are trained and drift, and
        they do not contain the outcome populations.
        """
        import torch

        import torch

        columns = self._channel_columns()
        n_nodes = self._num_nodes
        out = torch.zeros((1, n_nodes, len(columns)))
        obs = self._probe_observation
        # **THE CONTROL's PERMUTED OBSERVATION** (the `shuffled_response` arm).
        # **THE PERMUTATION MUST REACH THE CHANNEL, AND THE CHANNEL IS THE
        # ONLY CONSUMER OF THE SUBSTRATE's RESPONSE** - so the permutation is
        # APPLIED TO THE OBSERVATION HERE, WHERE THE CHANNEL IS BUILT, AND NOT
        # TO A SPIKE TENSOR NOBODY READS (found 2026-12-07).
        obs = self._apply_control_to_observation(obs)
        # THE CHANNEL-DELIVERY RECEIPT. The three receipt fields
        # (`channel_requested_drive`, `channel_delivered_rate_hz`,
        # `channel_discarded_spread`) were DECLARED and NEVER WRITTEN, so the
        # evidence could not distinguish "the channel was delivered and was
        # quiet" from "the channel was never delivered at all" - which is
        # precisely the question the participation receipts exist to answer.
        # They are recorded HERE, in the one place the preregistered channel
        # reaches the ALS.
        self._record_channel_receipt(obs)
        if obs is not None:
            # THE SUBSTRATE's OWN RATES, in Hz. This is the preregistration's
            # channel read directly from the substrate's contract - the cue
            # population's rate, the sugar population's rate, the bitter
            # population's rate, and the MN9_L readout's rate.
            rates = getattr(obs, "rates_hz", {}) or {}
            # **THE PERMUTED RATES, FOR THE PATH WHERE THE OBSERVATION IS NOT A
            # DATACLASS AND COULD NOT BE REBUILT** (found 2026-12-07).
            the_permuted = getattr(self, "_control_permuted_rates", None)
            if the_permuted:
                rates = {**rates, **the_permuted}
            for k, bodies in enumerate(columns):
                vals = [float(rates.get(int(b), 0.0)) for b in bodies]
                if not vals:
                    continue
                # the population's MEAN rate in Hz
                out[0, :, k] = sum(vals) / len(vals)
            return out
        # fallback: the frame's own spikes, as a rate over the population
        spikes = frame.spikes.float()
        duration_s = max(float(getattr(frame, "duration_s", 0.0) or 0.0), 1e-3)
        for k, bodies in enumerate(columns):
            idx = [self.icarus.neuron_index[b] for b in bodies
                   if b in self.icarus.neuron_index]
            if not idx:
                continue
            rate = spikes[:, idx].sum(dim=1) / (duration_s * len(idx))
            out[:, :, k] = rate.unsqueeze(-1)
        return out

    def probe(self, cue: str, seed: int) -> Dict[str, Any]:
        import torch

        # the probe NEVER learns: the substrate's controller is disarmed for it
        was_armed = self.icarus.learning_enabled
        self.icarus.disarm_learning()
        if self.control == "stateless_substrate":
            if self._control_reset_suppressed:
                # **THE VALIDATION PROBE: NO RESET.** THE SELECTION MUST
                # MEASURE THE ACQUIRED STATE, NOT A RESET ONE.
                self._control_reset_suppressed_count += 1
            else:
                # the learned state IS the weights for this substrate: resetting
                # it removes the state while the information flow stays identical
                self.icarus.reset()
                # **THE RESET IS COUNTED, SO THE ARTEFACT PROVES THE ARM DID
                # SOMETHING** (found 2026-12-07).
                self._control_resets_applied = int(
                    getattr(self, "_control_resets_applied", 0)) + 1
        try:
            # the SUBSTRATE'S OWN retrieval contract: the cue ALONE, no drive,
            # no plasticity, and the characterised trial duration. Driving the
            # cue through `icarus_step` instead (the harness's first
            # implementation) delivered the cue WITH the outcome drive, which
            # is not a retrieval probe at all.
            bodies = self._cue_bodies(cue)
            # THE SUBSTRATE'S OWN OBSERVATION OF THE PROBE. `present_cue`
            # returns a SUMMARY CONTRACT and leaves no observation behind, so
            # the probe's channel would otherwise be structurally empty. The
            # observation is taken through the substrate's own `step`, with
            # the identical cue stimulus (slot 1, role "cue", 200 Hz) and the
            # identical duration. `step` is a pure simulation step: no
            # plasticity on this path.
            self._probe_observation = self._substrate_probe_observation(
                bodies, seed)
            retrieval = self.icarus.present_cue(
                bodies, seed=seed,
                duration_ms=self.substrate_trial_duration_ms)
            frame = self._frame_from_retrieval(retrieval)
        finally:
            if was_armed:
                self.icarus.arm_learning()
        # THE PROBE'S CUE POPULATION, and no driven population: the probe
        # presents the cue ALONE, with no outcome drive, so the driven
        # population is not driven during a probe. The cued population's
        # spikes are still counted - the cue IS stimulated.
        # THE PROBE'S CUE POPULATION, and no driven population: the probe
        # presents the cue ALONE, with no outcome drive, so the driven
        # population is not driven during a probe. The cued population's
        # spikes are still counted - the cue IS stimulated.
        #
        # THE CUE'S NEURON COLUMNS, NOT ITS BODY IDS. `_cue_bodies` returns
        # the substrate's BODY ids (15957, 16327); the spike vector is indexed
        # by NEURON (3719, 3890). Passing the body ids read the WRONG
        # neurons - and, because the body ids are large, they fell outside the
        # spike vector's width and were silently DROPPED, so the count was a
        # constant zero on the real path. The mapping is the same one the
        # drive itself uses.
        probe_cue_columns = [self.icarus.neuron_index[b]
                             for b in self._cue_bodies(cue)
                             if b in self.icarus.neuron_index]
        self._accumulate_spikes(frame, probe_cue_columns, [])
        # THE PREREGISTERED CHANNEL: (cue / sugar / bitter / MN9_L), read
        # from the substrate's own rates.
        encoded = self._encoded(frame)
        graph = self._graph(encoded, cue=cue)
        als_frame, _ = self.als.als_step(graph, self._als_state)
        self._als_state = als_frame.continuous_state.detach()
        logits = self.als.last_logits
        decision = int(torch.argmax(logits, dim=-1).item())
        return {"decision": decision,
                "logits": [float(v) for v in logits[0].tolist()],
                "readout_hz": float(retrieval.get("readout_hz", 0.0)),
                "retrieved": bool(retrieval.get("retrieved", False)),
                "associations": list(retrieval.get("associations", [])),
                "cue": list(retrieval.get("cue", []))}

    def gap_trial(self, seed: int) -> Dict[str, Any]:
        """An UNSTIMULATED trial: the substrate runs with no drive at all."""
        import torch

        drive = torch.zeros((1, self.icarus.num_neurons))
        # the GAP trial is the UNSTIMULATED trial of the retention interval:
        # G = 15 x gap_trial_duration_ms = 300 ms. Its duration is a different
        # quantity from the acquisition/probe duration and is NOT changed.
        frame, self._icarus_state = self.icarus.icarus_step(
            drive, self._icarus_state, trial_seed=seed,
            duration_ms=self.gap_trial_duration_ms)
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

    def pristine_checkpoint(self, path: Path) -> Dict[str, Any]:
        """Write the UNLEARNED state as a checkpoint, through the SAME
        checkpoint path the learned state uses (readiness correction 2).

        The preregistration's R3 requires the pristine-restore control to go
        through the IDENTICAL restore path with an unlearned checkpoint
        ("restoration reproducing a state without restoring functional
        influence | the pristine-restore control in R3"). Writing it through
        `checkpoint()` is what makes the two paths identical: the same file
        format, the same loader, the same fresh-process restore.
        """
        return self.checkpoint(path)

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
        # THE CAPTURED PRISTINE HASH, not a re-read of the substrate's
        # `_pristine` attribute - which is None after a checkpoint load, and
        # which made this receipt read EMPTY in the first authorized real
        # cell-run. See the field's documentation.
        self._receipts.icarus_pristine_weight_hash = (
            self._pristine_weight_hash_at_init
            or self.icarus.pristine_weight_hash())
        self._receipts.icarus_edge_count = self.icarus.edge_count()
        self._receipts.icarus_total_spikes = self._total_spikes
        self._receipts.icarus_readout_hz = self._readout_hz
        self._receipts.icarus_cued_population_spikes = int(self._cued_population_spikes)
        self._receipts.icarus_driven_population_spikes = int(self._driven_population_spikes)
        self._receipts.als_parameter_hash = self.als.parameter_hash()
        self._receipts.als_optimiser_steps = self.als.optimiser_step_count()
        self._receipts.als_loss = list(self._als_loss[-50:])
        report = getattr(self, "_als_training_report", None)
        self._receipts.als_training = report.as_dict() if report is not None else {}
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

        **THE `shuffled_response` ARM WAS INERT HERE (found 2026-12-07).** THE
        PERMUTATION BELOW **DOES** CHANGE `frame.spikes` - MEASURED: `the spikes
        changed by the permutation: True` - **BUT `_encode_preregistered_channel`
        NEVER READS `frame.spikes` ON THE REAL PATH: IT RETURNS EARLY FROM THE
        OBSERVATION's `rates_hz`, AND THE `frame.spikes` FALLBACK BELOW THAT
        EARLY RETURN IS DEAD CODE. SO THE PERMUTATION WAS DISCARDED AND EVERY
        RECEIPT WAS BITWISE IDENTICAL TO THE PLAIN C3's.** **THE PERMUTATION IS
        NOW APPLIED TO THE OBSERVATION's `rates_hz` - THE THING THE CHANNEL
        ACTUALLY READS - BY `_apply_control_to_observation`.**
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

    def _apply_control_to_observation(self, obs: Any) -> Any:
        """**THE `shuffled_response` ARM, APPLIED TO WHAT THE CHANNEL READS.**

        **THE ARM WAS INERT (found 2026-12-07).** THE PERMUTATION WAS APPLIED
        TO `frame.spikes`, BUT `_encode_preregistered_channel` **RETURNS EARLY
        FROM THE OBSERVATION's `rates_hz` AND NEVER READS `frame.spikes`** - THE
        FALLBACK IS DEAD CODE ON THE REAL PATH. **SO THE PERMUTATION WAS
        DISCARDED, AND THE PROOF IS THAT EVERY RECEIPT WAS BITWISE IDENTICAL TO
        THE PLAIN C3's: 9 OF 9 `shuffled_response` UNITS AND 8 OF 8
        `pristine_restore` UNITS, WHILE ALL FOUR OTHER ARMS DIFFERED IN EVERY
        UNIT.**

        **THE FIX: THE PERMUTATION IS OVER THE CHANNEL's **COLUMNS** - THE
        QUANTITIES THE ALS ACTUALLY READS.** **THE FIRST ATTEMPT AT THIS FIX
        PERMUTED THE *BODIES* WITHIN EACH POPULATION, AND THAT WAS INVISIBLE:
        THE CHANNEL READS EACH POPULATION's **MEAN** RATE, AND A PERMUTATION
        WITHIN A SET DOES NOT CHANGE ITS MEAN. MEASURED: THE CHANNELS WERE
        STILL BITWISE IDENTICAL. SO THE PERMUTATION MUST MOVE A COLUMN's RATE
        TO A DIFFERENT COLUMN.**

        **WHAT THE ARM DOES, IN THE PREREGISTRATION's OWN TERMS ("the substrate's
        response shuffled across samples", "the right amount of activity with
        the wrong content"):** **THE CUE, SUGAR AND BITTER COLUMNS' RATES ARE
        PERMUTED AMONG THEMSELVES - SO THE CHANNEL CARRIES THE SAME AMOUNT OF
        ACTIVITY, BUT IN THE WRONG COLUMNS.** **THE READOUT's COLUMN (MN9_L) IS
        NOT PERMUTED: IT IS THE MEASUREMENT OF THE SUBSTRATE's ANSWER, AND
        MOVING IT WOULD DESTROY THE MEASUREMENT RATHER THAN SHUFFLE THE
        RESPONSE.**

        **THE OBSERVATION IS A FROZEN DATACLASS, SO IT IS REBUILT WITH
        `dataclasses.replace` - AND THE ORIGINAL IS NOT MUTATED, SO THE
        SUBSTRATE's OWN STATE IS UNTOUCHED BY THE CONTROL.**
        """
        # **THE SLOT IS CLEARED FIRST, SO A STALE PERMUTATION CAN NEVER LEAK
        # INTO A LATER PROBE** (found 2026-12-07).
        self._control_permuted_rates = None
        if self.control != "shuffled_response" or obs is None:
            return obs
        the_rates = getattr(obs, "rates_hz", None)
        if not the_rates:
            return obs
        import dataclasses

        import torch

        # **THE CHANNEL's OWN COLUMNS: THE POPULATIONS THE ALS READS.**
        the_columns = self._channel_columns()
        # **THE CUE AND THE TWO OUTCOME COLUMNS - THE READOUT IS EXCLUDED, FOR
        # THE REASON IN THE DOCSTRING.**
        the_content = [the_pop for the_pop in the_columns[:-1]]
        # **EACH COLUMN's RATE: THE MEAN THE ALS READS FOR THAT COLUMN.**
        the_column_rates = []
        for the_pop in the_content:
            the_vals = [float(the_rates.get(int(the_b), 0.0)) for the_b in the_pop]
            the_column_rates.append(sum(the_vals) / len(the_vals) if the_vals else 0.0)
        if len(the_content) < 2:
            return obs
        # **A DETERMINISTIC PERMUTATION OF THE **COLUMNS**, FROM THE ARM's OWN
        # GENERATOR, SO THE ARM IS REPRODUCIBLE.**
        the_order = torch.randperm(len(the_content),
                                   generator=self._control_generator()).tolist()
        # **THE NEW RATES: COLUMN k CARRIES THE RATE THAT COLUMN
        # `the_order[k]` CARRIED. THE AMOUNT IS PRESERVED; THE CONTENT IS
        # WRONG.**
        the_new_rates = dict(the_rates)
        for the_k, the_pop in enumerate(the_content):
            the_rate = the_column_rates[the_order[the_k]]
            # **EVERY BODY IN THE COLUMN CARRIES THE COLUMN's RATE, SO THE
            # COLUMN's MEAN IS EXACTLY THE PERMUTED RATE.**
            for the_b in the_pop:
                the_b = int(the_b)
                if the_b in the_new_rates:
                    the_new_rates[the_b] = the_rate
        # **THE PERMUTATION IS COUNTED, SO THE ARTEFACT PROVES THE ARM DID
        # SOMETHING** (found 2026-12-07). **THE COUNT IS THE PROOF: A CONTROL
        # ARM WHOSE EFFECT COUNT IS ZERO IS INERT AND THE VERIFIER REFUSES
        # IT.**
        self._control_permutations_applied = int(
            getattr(self, "_control_permutations_applied", 0)) + 1
        # **AND THE PERMUTED COLUMN RATES ARE RECORDED, SO THE ARTEFACT SHOWS
        # THE CONTROL'S EFFECT RATHER THAN MERELY ITS OCCURRENCE.**
        self._control_permuted_column_rates = {
            "the_before": list(the_column_rates),
            "the_after": [the_column_rates[the_order[the_k]]
                          for the_k in range(len(the_column_rates))]}
        try:
            return dataclasses.replace(obs, rates_hz=the_new_rates)
        except Exception:
            # **THE OBSERVATION IS NOT A DATACLASS: THE PERMUTED RATES GO
            # THROUGH THE DRIVER's OWN SLOT INSTEAD, AND THE ENCODING READS THE
            # SLOT.** SO THE FIX CANNOT SILENTLY BECOME A NO-OP AGAIN.
            self._control_permuted_rates = the_new_rates
            return obs


    def erase_association(self) -> Optional[Dict[str, Any]]:
        """The substrate's OWN erasure contract (rank-targeted decay)."""
        ids = self.icarus.association_ids()
        if not ids:
            return None
        # the FROZEN amount (readiness correction 4): the substrate's validated
        # complete-erasure point (25 cycles), identical in every arm.
        return self.icarus.erase(ids[-1], self.erasure_amount, seed=self._seed)


def _restore_worker(icarus_path: str, als_path: str) -> int:
    """The fresh-process restore worker.

    It loads the substrate's own checkpoint and the ALS's own resumable
    execution state, and prints the restored state identity as JSON. It runs in
    a process that never held the learned state.
    """
    import torch

    from src.integration.als_real import load_real_als
    from src.integration.icarus_real import load_real_icarus

    from src.integration.als_real import (ALS_BASE_NODE_FEATURE_DIM,
                                         load_real_als)

    icarus = load_real_icarus(run="run-007", seed=0,
                              trial_duration_ms=20.0)
    icarus.substrate = type(icarus.substrate).load_checkpoint(Path(icarus_path))
    als = load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM,
                        seed=0, use_base_architecture=True)
    als.load_checkpoint(Path(als_path))
    print(json.dumps({"icarus_weight_hash": icarus.weight_hash(),
                      "als_parameter_hash": als.parameter_hash()}))
    return 0


if __name__ == "__main__":
    if "--restore-worker" in sys.argv:
        raise SystemExit(_restore_worker(sys.argv[sys.argv.index("--restore-worker") + 1],
                                         sys.argv[sys.argv.index("--restore-worker") + 2]))
    raise SystemExit(0)
