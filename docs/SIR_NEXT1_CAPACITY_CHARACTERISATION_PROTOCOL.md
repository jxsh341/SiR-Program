# NEXT-1 Real-Workload Capacity Characterisation Protocol — R1

**Status:** Draft for approval — not yet authorised to run.  
**Scope boundary:** Engineering performance characterisation only. This protocol does **not** authorise, consume, or execute any part of the 336-unit NEXT-1 experiment, and it does **not** test any preregistered experimental outcome.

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
- testing any preregistered experimental outcome;
- granting NEXT-1 execution authority;
- producing scientific evidence about the ALS–Icarus hypotheses;
- interpreting any measured quantity as a NEXT-1 result.

The separate performance-characterisation authority remains required before any run.

## 3. Current baseline

The following values come from the earlier workstation evidence and are treated as the pre-characterisation baseline only:

| Quantity | Value |
|---|---:|
| Logical CPUs | 12 |
| Total memory | 15.71 GiB |
| Available memory at measurement time | 2.99 GiB |
| Highest historical real-run RSS peak | 0.52 GiB |
| Estimated four-worker RSS | 2.08 GiB |
| Estimated four-worker headroom | 0.91 GiB |

The estimated four-worker RSS fits the memory available at the time of that measurement, but the remaining headroom is small. The purpose of this protocol is to measure actual concurrent behaviour rather than rely on that estimate.

## 4. Staged assessment

The measurement proceeds in stages. Each stage must complete and be reviewed before the next stage starts.

| Stage | Worker count | Primary question | Required before proceeding |
|---|---:|---|---|
| 1 | 1 | What is the real-workload baseline? | Stable single-worker runtime and resource profile |
| 2 | 2 | Does two-worker concurrency preserve isolation? | Measured contention, memory headroom and no cross-contamination |
| 3 | 4 | Does four-worker concurrency improve wall-clock time safely? | Measured throughput, resource peaks and no unsafe paging |

If a stage shows unsafe memory pressure, paging pressure, instability, or worker isolation failure, execution stops and the next stage is not attempted.

## 5. Required measurements

At each stage, capture:

- wall-clock time per run and total;
- CPU utilisation and process-level CPU time;
- RSS and peak concurrent memory;
- available system memory;
- swap or paging pressure where reported by the OS;
- storage I/O, including read and write totals and derived rates;
- checkpoint behaviour and checkpoint I/O;
- runtime variability across repeated runs;
- completed units, returned failures and execution exceptions, separately;
- worker process isolation and output identity.

Resource sampling must record its sampling interval and distinguish cumulative I/O counters from derived rates.

## 6. Repetition

The default harness configuration is three runs per worker level, giving:

| Workers | Runs |
|---:|---:|
| 1 | 3 |
| 2 | 6 |
| 4 | 12 |
| **Total** | **21** |

Three repetitions is sufficient for a first capacity characterisation, but the result should be treated as preliminary, not as a robust statistical scaling study.

## 7. Duration recalculation

After the staged measurement, recalculate the projected execution duration using:

1. measured single-worker runtime;
2. measured two-worker throughput and efficiency;
3. measured four-worker throughput and efficiency, if that stage is reached;
4. observed resource contention and paging pressure;
5. observed failure and recovery behaviour;
6. measured checkpoint overhead.

The revised duration must distinguish:

- serial wall time;
- measured parallel wall time at each tested worker count;
- measured parallel efficiency;
- projected time for the full 336-unit workload;
- confidence in that projection.

The 8.69-day estimate remains provisional until this recalculation exists.

## 8. Decision rules

The workstation is considered suitable for four-worker execution only if all of the following hold:

- four-worker throughput measurably improves wall-clock time over two-worker execution;
- concurrent peak memory remains within safe headroom;
- paging or swap pressure does not become a limiting factor;
- checkpoint I/O does not become a bottleneck;
- worker isolation is preserved;
- failure and recovery behaviour is understood;
- no cross-contamination between workers is observed.

If any of these fail, the protocol must recommend either a lower worker count, an alternative host, or a revised execution strategy.

## 9. Required authority

A run under this protocol requires a separate performance-characterisation authority. It must be explicit, bounded, and must state:

- the authority kind;
- the performance-characterisation scope;
- that the real substrate workload is authorised;
- that the NEXT-1 unit consumption is zero.

No NEXT-1 experimental authority is implied by this protocol.

## 10. Acceptance criteria

This protocol is complete when:

1. the staged measurements have been recorded in machine-readable form;
2. the measured resource peaks and failure modes are documented;
3. a revised duration forecast has been produced from measured data;
4. a recommendation has been made on sustainable worker count;
5. a decision has been made on whether the current workstation is sufficient or alternative compute is necessary.
