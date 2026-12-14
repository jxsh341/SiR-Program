# NEXT-1 real-workload capacity characterisation protocol (draft for approval)

> **Superseded by** `docs/SIR_NEXT1_CAPACITY_CHARACTERISATION_PROTOCOL.md`.
> This file is retained only as the earlier draft. The current protocol is the later document.

**Status:** DRAFT — awaiting reviewer approval.
**Purpose:** establish safe, sustainable execution capacity for the NEXT-1 workload on the current Windows workstation.
**Not authorised to run yet.** No NEXT-1 unit is consumed, no grant is issued, and no experimental execution authority is implied by this protocol.

## 1. Scope

This is a **bounded performance-characterisation exercise**. It exists only to answer whether the real ALS–Icarus workload can be executed concurrently on the current workstation, and at what worker count.

It explicitly does **not**:

- consume any of the 336 NEXT-1 units;
- run the NEXT-1 runner, D3/D5 acquisition capture, or the independence gate;
- test any preregistered experimental outcome;
- grant or imply any NEXT-1 experimental execution authority;
- replace the separate NEXT-1 execution-grant process.

## 2. Workload and harness

The characterisation uses the **real ALS–Icarus substrate workload** through the existing capacity harness:

- script: `scripts/sir_next1_real_capacity_characterisation.py`;
- workload: real ALS–Icarus substrate runs, not the complete NEXT-1 execution path;
- worker levels: 1, 2, and 4;
- repetitions: 3 runs per worker level by default, yielding 3, 6, and 12 runs respectively;
- total runs: 21 by default;
- output: `results/sir_next1_real_capacity_characterisation/`.

The harness refuses to run without an explicit, separate performance-characterisation authority file with:

```json
{
  "the_kind": "sir-next1-performance-characterisation-authority-v1",
  "the_real_substrate_workload": true,
  "the_scope": "performance-characterisation",
  "the_next1_units_consumed": 0
}
```

The authority must be created only after this protocol is approved.

## 3. Staged execution order

1. **One worker:** establish the real-workload baseline.
2. **Two workers:** measure throughput and resource contention.
3. **Four workers:** determine whether parallelism actually improves wall-clock time.

Each stage must complete and be reviewed before the next stage starts. If any stage shows unsafe resource pressure, the next stage must not start.

## 4. Measurements captured

Each stage records:

- **CPU:** per-sample CPU use across the worker process tree, with primed counters and unprimed samples excluded from the peak.
- **RAM:** per-sample RSS, available memory, and memory percent.
- **VRAM:** if a discrete GPU is present, VRAM usage is sampled; if the platform cannot report VRAM, the report must say so explicitly.
- **Storage I/O:** cumulative read/write counters, with derived per-second rates between samples.
- **Paging/swap:** swap used, swap free, and swap percent.
- **Runtime variability:** wall-clock mean and standard deviation across repeats.
- **Checkpoint behaviour:** checkpoint writes are inspected per run and verified not to collide across concurrent workers.
- **Failure recovery:** successful completions, returned failures/refusals, and execution exceptions are recorded separately.
- **Isolation:** distinct PIDs, distinct output directories, and no shared mutable substrate state.

The resource-sampling interval is recorded in the report. I/O counters are cumulative; rates are derived between samples.

## 5. Output artefacts

The report is written as:

`results/sir_next1_real_capacity_characterisation/sir_next1_real_capacity_characterisation.json`

The report must contain:

- the workload boundary statement;
- the authority path, kind, scope, and zero-unit statement;
- worker count, repetitions, and host metadata;
- per-stage resource summaries and samples;
- per-stage successful completions, returned failures, and execution exceptions;
- the measured throughput and wall-clock variability.

## 6. Recalculating duration

After the measurements, the report must derive:

- the **sustainable worker count**;
- the **real parallel efficiency**;
- the **revised total execution duration**;
- whether the workstation is sufficient or whether alternative compute is required.

Throughput must be calculated from **successful completions only**.

## 7. Decision rules

The sustainable worker count is the highest worker level that satisfies all of the following:

- zero or recoverable failures;
- no sustained paging pressure;
- available memory remains above a safe floor;
- throughput improves meaningfully over the previous level;
- worker isolation holds.

If four workers do not satisfy those criteria, the recalculation must use the highest sustainable level, not the projected one.

## 8. Explicit non-authorisation

This protocol does **not** authorise:

- the 336-unit NEXT-1 experiment;
- any NEXT-1 unit execution;
- any experimental execution grant;
- any preregistered outcome test.

The 8.69-day four-worker figure remains a projection until the measured capacity exists.