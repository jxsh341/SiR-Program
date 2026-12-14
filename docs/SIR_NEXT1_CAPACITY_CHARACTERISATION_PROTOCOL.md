# NEXT-1 Real-Workload Capacity Characterisation Protocol — R2

**Status:** Draft for review — **not authorised to run.**
**Boundary:** Engineering performance characterisation only. This protocol does **not** authorise, consume, or execute any part of the 336-unit NEXT-1 experiment, and it does **not** test any preregistered experimental outcome. Protocol approval and issuance of the separate performance-characterisation authority remain two independent decisions.

---

## 1. Purpose

Establish, by direct measurement on the current Windows workstation, whether the real ALS–Icarus workload can sustain concurrent execution at one, two and four workers, and whether the projected 8.69-day four-worker duration is supported by real workload behaviour rather than test-double performance.

This protocol is explicitly **not**:

- a NEXT-1 experimental execution;
- a preregistered endpoint test;
- a substitute for experimental execution authority;
- a scientific-evidence claim.

Its only purpose is to establish safe, sustainable execution capacity.

## 2. Out of scope

The following are out of scope and must not occur under this protocol:

- consumption of any of the 336 NEXT-1 units;
- running the NEXT-1 runner, D3/D5 acquisition capture, or the independence gate;
- testing any preregistered experimental outcome;
- granting or implying any NEXT-1 experimental execution authority;
- producing scientific evidence about the ALS–Icarus hypotheses;
- interpreting any measured quantity as a NEXT-1 result.

## 3. Host baseline

The following host facts were captured for this protocol revision:

| Quantity | Value |
|---|---:|
| Platform | Windows-11-10.0.26300-SP0, AMD64 |
| Physical CPUs | 8 |
| Logical CPUs | 12 |
| Total memory | 15.71 GiB |
| Available memory at capture | 2.72 GiB |
| Memory in use | 83.9% |
| Swap total | 26.05 GiB |
| Swap used | 2.65 GiB |
| Swap percent | 10.2% |
| GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU |
| GPU memory | 6144 MiB total, 0 MiB used at capture |

These values are the pre-characterisation baseline only. They do not substitute for measurement under the staged protocol.

## 4. Workload boundary

### 4.1 Pinned implementation

The capacity harness is pinned to the implementation present at commit `c01d736`. The only later commits touching the protocol are documentation commits. The authority must record the exact commit hash of the approved revision of this protocol document, not a branch or tag.

### 4.2 Entry point and workload identity

The characterisation uses the **real ALS–Icarus substrate workload** through the existing capacity harness:

- script: `scripts/sir_next1_real_capacity_characterisation.py`;
- harness entry point: `Harness.run_cell_run()` in `prototypes/sir_ice_harness.py`;
- driver: `RealSubstrateDriver`;
- real substrate loaders:
  - `load_real_icarus(run="run-007", seed=0, trial_duration_ms=config.gap_trial_duration_ms)`;
  - `load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM, seed=<task seed>, base_checkpoint=als_base_checkpoint_path(<task seed>), use_base_architecture=True)`.
- cells: `C0`, `C1`, `C2`, `C3`;
- seed pattern: the execution index modulo 4;
- restart: `0`;
- successful completion status: `COMPLETE`, as returned by `Harness.run_cell_run()`;
- returned non-success: any other returned status, including the harness's explicit `STOPPED` path;
- execution exception: any exception raised by the future itself.

The workload is **not** the complete NEXT-1 execution path. It does **not** run the NEXT-1 runner, D3/D5 acquisition capture, or the independence gate.

### 4.3 Configuration

The harness uses `DEFAULT_CONFIG` from `prototypes.sir_ice_harness` with exactly these replacements:

| Field | Value |
|---|---:|
| `sequences_per_seed` | 10 |
| `split` | `{"train": 10, "validation": 0, "test": 0}` |
| `acquisition_episodes` | 1 |
| `probe_trials_per_sequence` | 1 |
| `retention_gap_trials` | 0 |

No other configuration change is permitted under this protocol.

### 4.4 Data and state boundary

The following must hold:

- canonical experimental inputs, checkpoints and programme state are read-only;
- the harness may write only inside the designated output root;
- each workload execution has a distinct output directory;
- no experimental outcome is collected or interpreted;
- no canonical experimental artefact is overwritten or reused.

## 5. Repetition accounting

The protocol uses **three repetitions per worker level**. Each repetition is one concurrent batch. The individual workload executions inside that batch are counted separately.

| Stage | Concurrent workers | Repetitions per stage | Workload executions per repetition | Workload executions per stage |
|---|---:|---:|---:|---:|
| 1 | 1 | 3 | 1 | 3 |
| 2 | 2 | 3 | 2 | 6 |
| 3 | 4 | 3 | 4 | 12 |
| **Total** | | **9** | | **21** |

The total is **21 individual workload executions**, not 21 independent repetitions.

## 6. Staged assessment

The measurement proceeds in stages. Each stage must complete and be reviewed before the next stage starts.

| Stage | Worker count | Primary question | Required before proceeding |
|---|---:|---|---|
| 1 | 1 | What is the real-workload baseline? | Stable single-worker runtime and resource profile |
| 2 | 2 | Does two-worker concurrency preserve isolation? | Measured contention, memory headroom and no cross-contamination |
| 3 | 4 | Does four-worker concurrency improve wall-clock time safely? | Measured throughput, resource peaks and no unsafe paging |

If a stage fails a stop condition, execution stops and the next stage is not attempted.

## 7. Required measurements

At each stage, capture:

- wall-clock time per run and total;
- CPU utilisation and process-level CPU time;
- RSS and peak concurrent memory, both per process and aggregated over the process tree;
- available system memory;
- page faults, including hard page faults where the platform reports them;
- swap or paging pressure;
- GPU utilisation and VRAM usage where the platform reports them;
- storage I/O, including read and write totals and derived rates;
- checkpoint behaviour, checkpoint I/O and any checkpoint recovery path exercised;
- startup and shutdown overhead for the parent and each worker;
- runtime variability across repeated runs;
- completed units, returned failures and execution exceptions, separately;
- worker process isolation and output identity.

Resource sampling must record its sampling interval and distinguish cumulative I/O counters from derived rates. If the platform cannot report a quantity, the report must say so explicitly rather than omit it silently.

The harness must be extended to record any of the above quantities that it does not already capture before the performance-characterisation authority is issued.

## 8. Frozen stop and progression thresholds

The following thresholds are frozen before the first run and must not be relaxed after results are seen.

### 8.1 Definitions

- **Safe headroom:** available system memory is at least **0.75 GiB** at every sample.
- **Unsafe paging:** swap percent rises more than **5 percentage points** above the pre-run baseline and remains there for **30 seconds**, or swap percent exceeds **20%**.
- **Instability:** any execution exception, returned failure, or hard-stop condition.
- **Measurably improves:** throughput at the next worker level is at least **10%** higher than at the previous level.

### 8.2 Hard-stop conditions

Execution must stop immediately if any of the following occurs:

- available system memory falls below **0.5 GiB**;
- swap percent exceeds **20%**;
- aggregated process-tree RSS exceeds **3.0 GiB**;
- GPU VRAM usage exceeds **5.5 GiB**;
- worker isolation fails;
- checkpoint output collides between workers;
- the harness returns an unexpected fatal error.

### 8.3 Progression rules

The next worker level may start only if all of the following hold:

- no hard-stop condition occurred;
- no execution exception occurred;
- no returned failure occurred;
- safe headroom was maintained throughout the stage;
- unsafe paging did not occur;
- worker isolation held;
- throughput at the current level was at least **10%** higher than the previous level.

If any of these fail, the protocol stops and no further stage is attempted.

## 9. Duration recalculation

After the staged measurement, recalculate the projected execution duration using:

1. measured single-worker runtime;
2. measured two-worker throughput and efficiency;
3. measured four-worker throughput and efficiency, if that stage is reached;
4. observed resource contention and paging pressure;
5. observed failure and recovery behaviour;
6. measured checkpoint overhead;
7. measured startup and shutdown overhead.

The revised duration must distinguish:

- serial wall time;
- measured parallel wall time at each tested worker count;
- measured parallel efficiency;
- projected time for the full 336-unit workload;
- confidence in that projection.

The 8.69-day estimate remains provisional until this recalculation exists.

## 10. Required authority

A run under this protocol requires a separate performance-characterisation authority. The authority must be explicit, bounded, immutable and must record the exact approved protocol revision, the protocol document digest, and at least the following fields:

```json
{
  "the_kind": "sir-next1-performance-characterisation-authority-v1",
  "the_scope": "performance-characterisation",
  "the_real_substrate_workload": true,
  "the_next1_units_consumed": 0,
  "the_protocol_revision": "<exact commit hash of the approved protocol revision>",
  "the_protocol_digest": "<sha256 of the approved protocol document at that revision>",
  "the_harness_revision": "c01d736",
  "the_workload_identity": {
    "the_entry_point": "scripts/sir_next1_real_capacity_characterisation.py",
    "the_harness_entry_point": "prototypes.sir_ice_harness.Harness.run_cell_run",
    "the_driver": "RealSubstrateDriver",
    "the_cells": ["C0", "C1", "C2", "C3"],
    "the_seed_pattern": "execution_index % 4",
    "the_restart": 0,
    "the_config": {
      "sequences_per_seed": 10,
      "split": {"train": 10, "validation": 0, "test": 0},
      "acquisition_episodes": 1,
      "probe_trials_per_sequence": 1,
      "retention_gap_trials": 0
    },
    "the_successful_status": "COMPLETE"
  },
  "the_host": {
    "the_platform": "Windows-11-10.0.26300-SP0 AMD64",
    "the_cpu_physical": 8,
    "the_cpu_logical": 12,
    "the_gpu": "NVIDIA GeForce RTX 3050 6GB Laptop GPU"
  },
  "the_permitted_worker_counts": [1, 2, 4],
  "the_maximum_workload_executions": 21,
  "the_output_root": "results/sir_next1_real_capacity_characterisation/",
  "the_expiry": "<explicit expiry recorded by the authority>",
  "the_automatic_retry_prohibited": true,
  "the_additional_repetition_requires_renewed_authority": true,
  "the_preregistered_outcomes_tested": false,
  "the_next1_execution_authority_granted": false
}
```

The authority must state an explicit expiry. This protocol proposes **7 days after issuance** as a default, but the authority itself must record the actual value. Any extension or additional repetition requires a new authority.

The protocol digest is the SHA-256 of the approved protocol document at the recorded revision, computed over the exact document content. It must match the document at the recorded commit.

No NEXT-1 experimental authority is implied by this protocol.

## 11. Decision rules

The workstation is considered suitable for four-worker execution only if all of the following hold:

- four-worker throughput measurably improves wall-clock time over two-worker execution;
- concurrent peak memory remains within safe headroom;
- paging or swap pressure does not become a limiting factor;
- checkpoint I/O does not become a bottleneck;
- worker isolation is preserved;
- failure and recovery behaviour is understood;
- no cross-contamination between workers is observed.

If any of these fail, the protocol must recommend either a lower worker count, an alternative host, or a revised execution strategy.

## 12. Acceptance criteria

This protocol is complete when:

1. the staged measurements have been recorded in machine-readable form;
2. the measured resource peaks and failure modes are documented;
3. a revised duration forecast has been produced from measured data;
4. a recommendation has been made on sustainable worker count;
5. a decision has been made on whether the current workstation is sufficient or alternative compute is necessary.
