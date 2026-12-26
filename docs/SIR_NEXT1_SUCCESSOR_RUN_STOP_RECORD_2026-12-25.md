# SiR NEXT-1 — SUCCESSOR CAPACITY CHARACTERISATION: RUN AND STOP RECORD

**Date:** 2025-12-25 → 2026-12-26 (the run window) · **Authority:**
`sir_next1_performance_characterisation_authority_SUCCESSOR_ISSUED_2026-12-24.json`,
digest `3280c4f414a1172be9926f2a49547194cf09624d4a654d68dd90ee7a2944a7d5`
· **Decision C authorized by the owner; the gate accepted at launch; the
permit was minted.**

## Outcome

**All 21 fresh executions ran and committed — 3 at 1 worker, 6 at 2
workers, 12 at 4 workers — every one COMPLETE. No execution exception, no
returned failure, no hard stop; safe headroom was maintained and worker
isolation held at every level.** After the 4-worker stage completed, the
frozen stage-progression rule
`throughput at the current level was at least 10% higher than the
previous level` **failed** (4 workers measured **0.88×** the 2-worker
throughput; the rule requires ≥ 1.10×), and the runtime enforcement
stopped the run with exit 3 — the same machinery that stopped the
predecessor, firing this time on a **measured negative scaling result**,
not a crash.

## The measured ladder (from the successor's own ledger spans)

| Level | Executions | Stage span | Throughput | Per-execution wall |
|---|---|---|---|---|
| 1 worker | 3 | 1045.7 s | 0.002869 units/s | 348.6 s |
| 2 workers | 6 | 1222.3 s | 0.004909 units/s | 407.4 s |
| 4 workers | 12 | 2765.8 s | 0.004339 units/s | 921.9 s |

1→2 workers: **+71 %** throughput (the rule passed). 2→4 workers:
**−12 %** (the rule failed). Total run wall: **83.9 minutes**.

**The mechanism is measured, not speculated:** each cell's own timed work
inflates with concurrency — the long cells C2/C3 went 862 s → 1004 s →
1525 s (C2) and 1026 s → 1524 s (C3) across 1/2/4 workers, and even the
short C0 went 60 s → 94 s. Four concurrent real substrates contend for
memory bandwidth and cache (the per-cell CPU rose with the wall — 798 s →
1093 s for C2 — the signature of cache-miss inflation, **not** paging:
`the_unsafe_paging_occurred: false`, the aggregate RSS peaked near
1.76 GB, far under the 3 GiB hard stop and the 0.5 GiB available-memory
floor). **The characterisation's engineering conclusion: on this host, 2
workers is the throughput optimum for this workload; 4 workers is
counterproductive.** The full-experiment duration prior this produces:
at 2 workers, ≈ 407 s wall per execution (the serial-equivalent).

## The accounting

- **The successor's own ledger**
  (`the_execution_ledger_3280c4f4….jsonl`): **46 entries — 21 reserved,
  21 committed, 3 stage-started, 1 stage-failed-progression — the hash
  chain verified intact through all 46.** The journal's tail line digest
  is `54337961ddac8942b52f5373e84042a96f6c7e756146224e3767750a099211fe`
  (the failing stage's progression entry, 2026-12-26T00:03:29Z). The
  single-use 21 is fully spent; nothing remains, nothing was extended.
- **The predecessor's ledger** (`the_execution_ledger_72ed1079….jsonl`):
  8 entries (3 spent), **untouched**.
- **The stop report** (`results/sir_next1_real_capacity_characterisation/
  sir_next1_capacity_report.json`, digest
  `13c73a89f78c75fd16db8d74f59749e352a04ca8d5ce9597c4b5d9faf68d5e07`):
  the enforcement stop,
  the failing rule named, `the_capacity_executions_completed: 0` in the
  template (the stop path does not carry the stage tables — the 21
  COMPLETE verdicts are in the run directories'
  `cell_run.json`/`telemetry.json`, all read and aggregated for this
  record).

## Deviations recorded

1. **The predecessor's stop report was deleted by a housekeeping `rm`
   during the Decision-A sweep** and was restored **byte-exact** against
   the stop record's pinned digest `66c576d0…833aa8` (committed
   `199a9ce`). During this run the successor's stop report then
   **overwrote the restored copy at the canonical path** — the recovery
   document's prediction that this could not happen was wrong. The
   predecessor's copy is re-restored, byte-exact (the same digest pin),
   at the archived name
   `results/sir_next1_real_capacity_characterisation_execution_ledger/
   sir_next1_capacity_report_PREDECESSOR_2026-12-24.json`; the successor's
   stop report holds the canonical path. The recovery document is
   corrected in the same commit as this record.
2. **HF-CARRY in force:** the 100-hard-faults/s threshold was **not
   reported as enforced** — the paging evidence is the system-level
   counter set, and the combined counter is labelled insufficient in the
   harness and in every report, per the owner's disposition.

## The boundary

No NEXT-1 unit was consumed (`the_next1_units_consumed: 0`); no
preregistered outcome was touched; the prediction screen remained
observational throughout; WP-GCD01 was untouched. **The allowance is
exhausted and closed: any further run requires a new decision and a new
authority.**
