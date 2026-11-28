"""SIR-ICE: the REVISED cost model for the 240-run set.

Readiness correction 5. The implementation milestone's scheduler plans 240
cell-runs: the 96 preregistered primary runs (12 seeds x 2 restarts x 4 cells)
plus 144 control runs (6 control arms x 12 seeds x 2 restarts). The owner
required a revised cost model that:

  * SEPARATES the 96 primary runs from the 144 control runs;
  * ESTIMATES each run type using the EXISTING MEASURED timings;
  * ACCOUNTS for checkpointing, restoration and evidence collection;
  * REASSESSES four-worker memory and throughput;
  * REPORTS expected wall time and a CONSERVATIVE UPPER estimate.

NO EXPERIMENTAL CONDITION IS EXECUTED. Every input below is either a MEASURED
timing from the performance assessment (timed on this host on 2026-11-26 by
bounded performance probes of the existing code paths) or an explicitly
labelled ESTIMATE derived from those measurements. Nothing here is a
measurement of an experimental condition.

THE MEASURED INPUTS (from SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PERFORMANCE_ASSESSMENT.md)

  stimulated substrate trial (learning disarmed)   0.114 s   measured
  unstimulated substrate trial (the retention gap)  0.217 s   measured
  HebbianRule.apply() per learning-armed trial     0.307 s   measured
  ALS forward step                                  0.00368 s measured
  ALS training (backward ~3x forward)               ~20 s/cell-seed  estimate
  ALS checkpoint save + load                        0.0293 s  measured
  Icarus matrix copy (pristine/reset)               0.0023 s  measured
  per-trial matrix hash                             0.0048 s  measured
  evidence serialisation + ledger                   <1 s/cell-run  estimate
  worker startup (Icarus shim load)                 0.8-10.2 s  measured
  ALS build                                         0.518 s   measured
  per-worker peak RSS                               305 MiB   measured
  host: 12 logical cores, 15.7 GiB RAM total, 2.5 GiB available, GPU unused

THE RUN-TYPE MODEL

The 240 runs are NOT 240 copies of one run. They differ in:
  * whether the Icarus's plasticity is armed (the 0.307 s/trial cost);
  * how many substrate trials the protocol actually runs (the control arms
    differ in what they exercise);
  * how many checkpoint/restore round trips they perform;
  * how much ALS training they do.

This module derives each run type's cost from the MEASURED unit costs and the
protocol's actual trial counts, and reports the totals, the four-worker
throughput with the measured memory ceiling, and a conservative upper
estimate.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List

# ---------------------------------------------------------------- measurements
MEASURED: Dict[str, Any] = {
    "stimulated_trial_s": 0.114,
    "unstimulated_trial_s": 0.217,
    "hebbian_apply_s": 0.307,
    "als_forward_s": 0.00368,
    "als_training_per_cell_seed_s": 20.0,
    "als_checkpoint_save_s": 0.0225,
    "als_checkpoint_load_s": 0.0068,
    "icarus_matrix_copy_s": 0.0023,
    "per_trial_matrix_hash_s": 0.0048,
    "evidence_per_cell_run_s": 1.0,
    "worker_startup_warm_s": 0.806,
    "worker_startup_cold_s": 10.207,
    "als_build_s": 0.518,
    "worker_peak_rss_mib": 305,
    "host_logical_cores": 12,
    "host_ram_total_gib": 15.7,
    "host_ram_available_gib": 2.5,
    "parallel_efficiency_allowance_4_workers": 0.15,
}

#: the ALS's training cost is an ESTIMATE (the backward pass at ~3x forward
#: over the number of updates), so the conservative bound inflates it.
ALS_TRAINING_ESTIMATE_INFLATION = 2.0


@dataclass
class RunType:
    """One kind of cell-run and what it costs."""

    name: str
    count: int
    kind: str                      # "primary" | "control"
    #: substrate trials per run, by arm
    stimulated_learning_armed: int = 0
    stimulated_learning_disarmed: int = 0
    unstimulated: int = 0
    #: the ALS's supervised updates per run (the ALS's Trainer episodes)
    als_updates: int = 0
    #: checkpoint saves + loads per run
    checkpoint_round_trips: int = 0
    #: evidence writes per run
    evidence_writes: int = 1
    note: str = ""

    def cpu_seconds(self) -> float:
        m = MEASURED
        armed = self.stimulated_learning_armed * (m["stimulated_trial_s"]
                                                  + m["hebbian_apply_s"])
        disarmed = self.stimulated_learning_disarmed * m["stimulated_trial_s"]
        gap = self.unstimulated * m["unstimulated_trial_s"]
        als = self.als_updates * m["als_forward_s"] * 4.0
        checkpoints = self.checkpoint_round_trips * (m["als_checkpoint_save_s"]
                                                     + m["als_checkpoint_load_s"]
                                                     + m["icarus_matrix_copy_s"])
        evidence = self.evidence_writes * m["evidence_per_cell_run_s"]
        return armed + disarmed + gap + als + checkpoints + evidence

    def conservative_seconds(self) -> float:
        """The conservative bound.

        Every ESTIMATE is inflated and every measurement is given a 25%
        margin, so the upper bound covers measurement noise as well as the
        estimate error. The substrate's own cost dominates, so this is a
        modest inflation of the expected value.
        """
        m = MEASURED
        armed = self.stimulated_learning_armed * (m["stimulated_trial_s"] * 1.25
                                                  + m["hebbian_apply_s"] * 1.25)
        disarmed = self.stimulated_learning_disarmed * m["stimulated_trial_s"] * 1.25
        gap = self.unstimulated * m["unstimulated_trial_s"] * 1.25
        als = self.als_updates * m["als_forward_s"] * 4.0 * ALS_TRAINING_ESTIMATE_INFLATION
        checkpoints = self.checkpoint_round_trips * (m["als_checkpoint_save_s"]
                                                     + m["als_checkpoint_load_s"]
                                                     + m["icarus_matrix_copy_s"]) * 1.5
        evidence = self.evidence_writes * m["evidence_per_cell_run_s"] * 2.0
        return armed + disarmed + gap + als + checkpoints + evidence

    def as_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["cpu_seconds"] = self.cpu_seconds()
        payload["conservative_cpu_seconds"] = self.conservative_seconds()
        payload["cpu_hours"] = self.cpu_seconds() / 3600.0
        payload["conservative_cpu_hours"] = self.conservative_seconds() / 3600.0
        return payload


def build_run_types(config: Any) -> List[RunType]:
    """The 240 runs, by type, from the protocol's ACTUAL trial counts.

    The counts come from the harness's own configuration:
      * 15 acquisition episodes per sequence per phase, 2 phases (P1, P4);
      * 2 probe trials per sequence per probe block, 4 test probe blocks
        (P2, P3-learned, P3-pristine-control, P4);
      * 2 validation probe blocks per phase (the checkpoint-selection probes);
      * G = 15 unstimulated gap trials;
      * 2 checkpoint round trips per run (the learned restore and the pristine
        restore control), each a fresh-process restore.
    """
    sequences = config.sequences_per_seed
    episodes = config.acquisition_episodes
    probes = config.probe_trials_per_sequence
    test_sequences = config.split["test"]
    validation_sequences = config.split["validation"]
    gap = config.retention_gap_trials

    acquisition = sequences * episodes * 2                 # P1 + P4
    test_probes = test_sequences * probes * 4              # four test blocks
    validation_probes = validation_sequences * probes * 2  # two selection blocks
    total_stimulated = acquisition + test_probes + validation_probes
    total_unstimulated = gap

    # The ALS's TRAINING EPISODE is one sequence's acquisition episodes, so the
    # ALS takes ONE optimiser step per sequence per phase, not per trial.
    als_episodes = sequences * 2

    # the ALS's supervised updates: one per acquisition episode, in the cells
    # whose ALS learns; the ALS's Trainer takes one optimiser step per episode.
    als_updates_learned = sequences * episodes * 2
    als_updates_frozen = 0

    types: List[RunType] = []
    # -- the four PRIMARY cells, 12 seeds x 2 restarts each -----------------
    for cell, icarus_armed, als_learns in (("C0", False, False),
                                           ("C1", False, True),
                                           ("C2", True, False),
                                           ("C3", True, True)):
        types.append(RunType(
            name=cell, count=24, kind="primary",
            stimulated_learning_armed=acquisition if icarus_armed else 0,
            stimulated_learning_disarmed=(0 if icarus_armed else acquisition),
            unstimulated=total_unstimulated,
            als_updates=als_episodes if als_learns else als_updates_frozen,
            checkpoint_round_trips=2,
            note=("the Icarus's plasticity is armed" if icarus_armed
                  else "the Icarus's plasticity is disarmed")
            + (", the ALS learns" if als_learns else ", the ALS is frozen")))

    # -- the SIX CONTROL arms, 12 seeds x 2 restarts each -------------------
    # Every control arm runs the same four-phase protocol on the C3 arms (both
    # substrates learn), because a control must differ from its reference ONLY
    # in the mechanism it controls.
    for control in ("shuffled_response", "random_channel", "stateless_substrate",
                    "pristine_restore", "ideal_drive", "misaligned_drive"):
        types.append(RunType(
            name=f"C3/{control}", count=24, kind="control",
            stimulated_learning_armed=acquisition,
            stimulated_learning_disarmed=0,
            unstimulated=total_unstimulated,
            als_updates=als_episodes,
            checkpoint_round_trips=2,
            note="the C3 protocol with one control arm substituted"))

    return types


def build_report(config: Any) -> Dict[str, Any]:
    """The revised cost model: totals, throughput, memory and the upper bound."""
    m = MEASURED
    types = build_run_types(config)
    primary = [t for t in types if t.kind == "primary"]
    control = [t for t in types if t.kind == "control"]

    primary_cpu = sum(t.cpu_seconds() * t.count for t in primary)
    control_cpu = sum(t.cpu_seconds() * t.count for t in control)
    total_cpu = primary_cpu + control_cpu
    conservative_cpu = sum(t.conservative_seconds() * t.count for t in types)

    workers = 4
    allowance = m["parallel_efficiency_allowance_4_workers"]
    effective = workers * (1.0 - allowance)

    def wall(cpu_seconds: float) -> float:
        return cpu_seconds / effective

    memory_4 = m["worker_peak_rss_mib"] * workers
    memory_6 = m["worker_peak_rss_mib"] * 6

    return {
        "schema": "sir-ice-cost-model-v2",
        "built_for": "readiness correction 5 (the 240-run cost envelope)",
        "execution_authorised": False,
        "measurements": dict(m),
        "estimate_labels": {
            "als_training_per_cell_seed_s": "estimate (backward ~3x forward)",
            "evidence_per_cell_run_s": "estimate (<1 s/cell-run)",
            "worker_startup_warm_s": "measured range",
        },
        "run_types": [t.as_dict() for t in types],
        "totals": {
            "primary_runs": sum(t.count for t in primary),
            "control_runs": sum(t.count for t in control),
            "total_runs": sum(t.count for t in types),
            "primary_cpu_hours": primary_cpu / 3600.0,
            "control_cpu_hours": control_cpu / 3600.0,
            "total_cpu_hours": total_cpu / 3600.0,
            "conservative_total_cpu_hours": conservative_cpu / 3600.0,
        },
        "four_worker_throughput": {
            "workers": workers,
            "parallel_efficiency_allowance": allowance,
            "effective_workers": effective,
            "expected_wall_hours": wall(total_cpu) / 3600.0,
            "conservative_wall_hours": wall(conservative_cpu) / 3600.0,
            "expected_primary_only_wall_hours": wall(primary_cpu) / 3600.0,
            "expected_control_only_wall_hours": wall(control_cpu) / 3600.0,
        },
        "memory": {
            "per_worker_peak_rss_mib": m["worker_peak_rss_mib"],
            "four_workers_mib": memory_4,
            "four_workers_gib": memory_4 / 1024.0,
            "six_workers_mib": memory_6,
            "six_workers_gib": memory_6 / 1024.0,
            "host_ram_available_gib": m["host_ram_available_gib"],
            "four_workers_fit": (memory_4 / 1024.0) <= m["host_ram_available_gib"],
            "six_workers_fit": (memory_6 / 1024.0) <= m["host_ram_available_gib"],
            "note": ("the four-worker configuration is the approved one; six workers "
                     "remain conditional on the live memory guard and are NOT used "
                     "by the scheduler"),
        },
        "comparison_with_the_preregistered_envelope": {
            "preregistered_hours_sequential": 16.1,
            "preregistered_basis": ("96 cell-runs at 0.279 s/trial with no gap term, no "
                                    "armed-trial Hebbian cost and no control arms"),
            "revised_primary_hours": primary_cpu / 3600.0,
            "revised_total_240_hours": total_cpu / 3600.0,
            "note": ("the revision separates the 96 primary runs from the 144 control "
                     "runs and uses the measured per-trial costs; the preregistered "
                     "envelope is not exceeded silently - the owner decides"),
        },
    }


def main() -> int:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from prototypes.sir_ice_harness import DEFAULT_CONFIG

    report = build_report(DEFAULT_CONFIG)
    out = Path(__file__).resolve().parent.parent / "results/sir_ice_cost_model"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "COST_MODEL.json"
    path.write_text(json.dumps(report, indent=1, sort_keys=True, default=str) + "\n",
                    encoding="utf-8", newline="\n")
    totals = report["totals"]
    throughput = report["four_worker_throughput"]
    print("SIR-ICE revised cost model written:", path)
    print(f"  primary runs {totals['primary_runs']} | control runs {totals['control_runs']}"
          f" | total {totals['total_runs']}")
    print(f"  primary {totals['primary_cpu_hours']:.2f} h CPU | "
          f"control {totals['control_cpu_hours']:.2f} h CPU | "
          f"total {totals['total_cpu_hours']:.2f} h CPU")
    print(f"  4 workers: expected {throughput['expected_wall_hours']:.2f} h | "
          f"conservative {throughput['conservative_wall_hours']:.2f} h")
    print(f"  memory: 4 workers {report['memory']['four_workers_gib']:.2f} GiB "
          f"(fits: {report['memory']['four_workers_fit']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
