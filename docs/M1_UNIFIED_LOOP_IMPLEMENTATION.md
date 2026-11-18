# M1 — Unified Cognitive Loop: Implementation and Demonstration

**Status:** IMPLEMENTATION + DEMONSTRATION. Not a preregistered experiment, not an
authorization, not a Level 2 claim.
**Date:** 2026-11-18
**Branch:** `master` (SIR program) — implementation only; no substrate repository was modified.

---

## 1. Why this exists

The M1 Stage 3 programme measured one thing well and one thing badly.

**Measured well.** V5.1 established that a trained ALS working-memory checkpoint is
causally *necessary* for memory-dependent task completion: A1 `e2e-md` (intact ALS)
8/8 versus A2 `e2e-md-als-off` 0/8, exact McNemar p = 0.0078125 (b = 8, c = 0) —
the minimum attainable two-sided p at n = 8. H1 (necessity) and H2 (causal use) are
**SUPPORTED**.

**Measured badly.** The `icarus-only` arm (A6) scored **0/8**. So no M1 run has yet
shown Icarus contributing to task success. The substrate-specificity arm (A4) was
**void** — its shuffle manipulation was never applied — so H3 is **NOT ESTABLISHED**.

And the earlier Stage 3 run (commit `e907a95`) failed outright: acquisition 0/8, every
task arm 0/5, while the memoryless controls passed 5/5 (control not discriminating).
Root causes RC1 (per-cue-only drive, no drive port) and RC2 (`present_cue` allowlist
conflict) were fixed in `ec136e1`, which restored the characterized drive and the
85.0 Hz readout.

**The gap this work closes.** The demonstrated capabilities exist in isolation —
the ALS carries a location cue across a delay (V5.1), and Icarus acquires and
retrieves a location association on the characterized GNG521 cue (ICA-M1-1, and
measured live here at **85.0 Hz** against the frozen 41.5 Hz threshold). What has
never been shown is a **single loop** that uses both, in one task, such that neither
is redundant.

This is the engineering step toward that: an executable loop, with each of the six
capabilities an explicit and separately-falsifiable property.

---

## 2. What was built

| File | Role |
|---|---|
| `src/m1/m1_loop.py` | The loop. Substrate-agnostic over the existing `WorkingMemoryPort` / `AssociativeMemoryPort` contracts. |
| `src/m1/m1_capabilities.py` | The six capability verifiers. Each separates *arranging* from *measuring*, so each can be shown to fail. |
| `src/m1/m1_doubles.py` | Cheap deterministic doubles for fast logic testing. **Not substrates** — every result against them is labelled `synthetic`. |
| `scripts/m1_demo.py` | The executable demonstration. `--substrate real` or `--substrate synthetic`. |
| `tests/test_m1_loop.py` | 19 tests, including a failing case for every verifier. |

The loop reuses the existing `src/m1/` machinery rather than reimplementing it:
`ports.py` (the two contracts), `state.py` (the cognitive-state model), `journal.py`
(the execution journal), `persistence.py` (the checkpoint store), `location_mapping.py`
(the frozen ICA-M1-1 cue mapping), `real_als.py` and `real_icarus.py` (the real
substrate adapters).

---

## 3. The six capabilities and their acceptance conditions

Each capability is decided by mechanical evidence. **None of them can be satisfied by
the loop merely running.**

| Capability | Acceptance condition |
|---|---|
| `memory_across_tasks` | The encoded cue is still decodable after an intervening task, **and differs from a matched baseline ALS** that ran the same steps but never saw the cue. |
| `multi_step_reasoning` | The plan has ≥ 2 steps, each causally linked to its predecessor, and the loop executes them in order. |
| `goal_directed_planning` | A **different goal yields a different plan**. A fixed script fails this. |
| `learning_and_adaptation` | The cue's readout **changes** after an acquisition **and crosses** the 41.5 Hz threshold. |
| `continuity_and_recovery` | A mid-loop checkpoint restores a **continuing** loop (the step counter did not reset) that still carries the encoded cue. |
| `coordination` | Icarus supplied a value the ALS did not, **and** the ALS cue memory survived the Icarus retrieval — the two memories did not overwrite each other. |

### The comparison baseline, and why it is built the way it is

Four separate confounds had to be removed before the memory claim meant anything.
Each was found by a test that was *supposed* to fail and did not.

1. **Bookkeeping, not memory.** A live ALS has run N steps; a fresh one has run 0.
   Comparing them reports a difference even when no cue was ever encoded. The
   baseline is therefore advanced the **same number of steps**.
2. **Different implementations.** A real-ALS baseline compared against a synthetic
   loop has a different probe key set, so the distance compared different quantities
   and meant nothing. The baseline is now built by the loop's own
   `new_als_like()` factory — the **same class**, constructed identically.
3. **Counters inside the probe.** Even with a matched, same-class baseline, the
   probes differed on `encoded_cues` (0 vs 3) — a row-count artefact, not memory
   content. The comparison now excludes bookkeeping fields and measures **content
   only**.

4. **The right control for the trained ALS.** The baseline must run the **identical
   protocol with a DIFFERENT cue** — the same `present_cue` call, the same codebook,
   the same hold, the same number of steps — so that only the cue identity differs.
   A no-cue baseline is not usable here: the trained ALS's state after a blank-only
   trajectory is close enough to the cued one that the frozen decoder names the
   **same** cell for both, so the comparison would not isolate the memory at all.

Without these four fixes the "memory across tasks" capability would have been
reported as DEMONSTRATED on the basis of a step-counter difference, or rejected for a
reason that had nothing to do with memory. That is the specific failure mode this
work is written to avoid.

---

## 4. The demonstration

```
python scripts/m1_demo.py --substrate real        # real ALS + real Icarus
python scripts/m1_demo.py --substrate synthetic   # fast logic check
```

The real run is **minute-scale**: loading the Icarus snapshot and acquiring one
association dominates the wall clock (measured ~274 s for the acquisition, ~12 s for a
retrieval, ~13 s for the ALS load on this host).

### Measured on the real substrates

The real-substrate run (`results/m1_demo/m1-demo-real.json`, 545 s) reports **all six
capabilities DEMONSTRATED**, with this evidence:

> **READ THIS WITH THE REPEATABILITY RESULT.** This single run is not the whole
> claim. Two follow-up grids (`docs/M1_REPEATABILITY_REPORT.md`) — 7 independent
> runs across the characterized configurations, then 4 more independent seed bases
> of each weak location — found that **five capabilities held in every
> configuration, and `learning_and_adaptation` did not**.
>
> The second grid **separated two distinct mechanisms**:
> - **L_C** — *deterministically weak*: 4 independent bases all gave exactly
>   5.0 Hz, the same 8 edges and the same footprint. No seed would fix it; the
>   cue-to-drive pathway is too sparse.
> - **L_D** — *variable but insufficient*: 15.0 / 17.0 / 23.0 / 31.0 Hz across
>   4 bases (a rising trend, max 0.75× the threshold). It forms the same edge
>   count as L_B, which reaches 62 Hz, so the edge **strength** is the
>   difference, not the count.
>
> The failure is a property of the **characterized Icarus mappings**, not of the
> M1 loop and not of any single initialization: both locations failed at every
> seed base tested, with the other five capabilities holding **8/8** in every run.
> The single-run success below is accurate for that run and does not establish
> generalization.

| Capability | Substrate | Evidence (Run 5, one configuration) |
|---|---|---|
| `memory_across_tasks` | real_als | encoded cue `[1, 4]` decoded back to `[1, 4]` after the intervening task, while the control-cue baseline decoded to `None` |
| `multi_step_reasoning` | loop | a 3-step causally ordered plan constructed and executed in order |
| `goal_directed_planning` | loop | a different goal yields a different plan |
| `learning_and_adaptation` | real_icarus | readout **0.0 Hz → 83.0 Hz** after acquisition, above the 41.5 Hz threshold; 25 edges; footprint `43313db60de5…` — the **exact** footprint of the characterized ICA-M01-1 acquisition |
| `continuity_and_recovery` | both | mid-loop checkpoint restored a continuing loop still carrying the cue |
| `coordination` | both | Icarus supplied the retrieved location (`L_A`) and the ALS cue memory survived the retrieval |

The Icarus footprint `43313db60de5c3faad5ed932a5c0fe31649a21628fbfbf7444a230acdf9f2589`
reproduces the characterized Icarus artefact recorded in
`fly-cognition/docs/ICA_M1_LOCATION_ENCODING_AUDIT.md` — the same value the WP6-A/B
engineering check reported.

**The footprint is not a repeatability measure.** It is computed over the EDGE LIST,
not over the weights, so it is largely seed-insensitive: three independent seed
bases of L_A all share it while their readouts differ (87, 88, 82 Hz). The
repeatability measures are the readout Hz and the capability verdicts.

### The two failures that preceded this result, and what caused them

The first two real runs reported `memory_across_tasks` and `continuity_and_recovery` as
**NOT DEMONSTRATED** and `coordination` as **PARTIALLY DEMONSTRATED**. Both failures
were diagnosed and fixed, and the failures are preserved in the record rather than
overruled:

1. **Wrong addressing.** The loop presented a flat one-node feature vector. The
   trained ALS was trained in its own cue regime — one cue prototype per location,
   marker channels clean — and the existing codebase says plainly what a flat vector
   costs: *"A flat one-node feature vector measures 0/8 at EVERY horizon — it is the
   ADDRESSING, not the substrate."* The loop now drives the native cue protocol and
   decodes with the frozen G3 ridge decoder.
2. **The read-back horizon was never armed.** The trained ALS's read-back is only
   meaningful at the frozen delay: the state must be captured after exactly
   `readback_delay` blank steps, because that is where G3 fitted the decoder. Without
   `hold_after_delay` the port correctly reports "no state to read back" — the cue was
   present but the measurement protocol was never armed.

A third defect was found while fixing the second: the comparison baseline. See §3.

### What the report does and does not say

Every capability result carries the substrate it was measured on (`real_als`,
`real_icarus`, `both`, `loop`, or `synthetic`) and the specific evidence that produced
its verdict. A result obtained on a double is never reported as a substrate result.

---

## 5. Limitations — stated in the artefact, not just in prose

1. **This is a demonstration, not a preregistered experiment.** No acceptance criteria
   were frozen in advance and no experimental seed space was consumed. It cannot
   support a Level 2 claim.
2. **One run, one configuration.** A demonstration that a capability *can* hold is not
   evidence that it holds reliably. No failure rate and no confidence interval is
   available from a single run.
3. **The Icarus arm uses the characterized ICA-M1-1 configuration only** — GNG521 cue,
   `sugar_R` drive, single MN9_L readout. Location identity is carried by
   cue/association identity, never by the readout. The acquisition evidence behind it
   is **n = 1 exploratory** pending the reviewed n = 8 protocol. The G2/G3 VAL
   population question is **open** (see the Gate 2 review: `NOT READY` at `38c930c`,
   remediation at `7231c28`, independent review at `638a6e7`).
4. **The ALS arm uses the ALS's own delivered trained checkpoint** under the G3
   codebook addressing. It measures what that checkpoint can carry under that
   addressing, not that the ALS can carry an arbitrary code.
5. **The two memories are kept separate by construction.** The ALS cue memory and the
   Icarus association are distinct stores and the coordinator never merges them.
   Coordination is therefore shown as **non-interference plus joint contribution**, not
   as a shared state.
6. **The `n = 8` execution authorization for the V5.1 result remains UNRESOLVED**, and
   the recovered `8/8` was **not** promoted to confirmatory evidence. This document
   does not change that.
7. **This does not solve Icarus's generalization problem.** The loop uses one
   characterized cue population. Whether P-6 predicts acquisition across the wider
   candidate population is the G2/G3 question and is still open.

---

## 6. What the next M1 step should be

The immediate engineering follow-on is to run the same loop **across the characterized
Icarus cue set** (L_A–L_D) and under **recovery perturbations**, so that each
capability is exercised on more than one configuration. That is an M1 experiment and
would need its own preregistration and authorization; it is not started here.

The G2/G3 VAL question remains the parallel track. It does not block M1 engineering,
and M1 engineering does not resolve it.

---

## 7. Test status, including a pre-existing failure

- **M1 loop suite: 20 passed.** The existing M1 suites are unaffected (50 passed,
  3 skipped across the scaffold, stage-2 integration, location-mapping and
  real-Icarus tests).
- **Full SIR program suite: 2 failures, both PRE-EXISTING and unrelated to this
  work.** `tests/test_m1_stage3_v3_preflight.py::test_preflight_v3_passes_on_frozen_package`
  and `::test_run_matrix_v3_dispatch_fail_closed` fail because the **v3 freeze
  manifest pins `src/m1/real_icarus.py`**, and that file carries pre-existing
  working-tree edits that predate this work (it was already listed as modified
  before the first commit here). The freeze check correctly reports the mismatch
  and fails closed — that is the intended behaviour, not a bug.

  **Proof that the failures are pre-existing:** the same two tests, with the same
  `assert (2 == 0)` signature, fail on a materialised `ec136e1` checkout carrying
  **only** the pre-existing edits and **none** of the changes in this work. The
  commits here touch only `src/m1/m1_loop.py`, `m1_capabilities.py`, `m1_doubles.py`,
  `m1_als_readback.py`, `m1_als_native.py`, `scripts/m1_demo.py`,
  `tests/test_m1_loop.py` and this document — **none** of which is pinned by the v3
  freeze.

  These failures are therefore **not repaired here**: the v3 freeze is closed
  historical evidence, and repairing a freeze mismatch is a separate
  authorization (a re-freeze with new hashes and a fresh review), not something to
  absorb into an M1 implementation task.

## 8. The five real-substrate runs are preserved

The demonstration was not a single lucky run. Five runs are retained, and the
failures are the evidence that the two substantive defects were found by
observation rather than by assertion:

| Run | Outcome | What it established |
|---|---|---|
| 1 | **CRASHED** — `KeyError: "cue 'L_A' has no population mapping"` | the real substrate could not be driven with the demo's cue at all |
| 2 | **CRASHED** — `AttributeError: 'RealALSWorkingMemory' object has no attribute 'steps'` | the demo was using the flat-feature probe path on the real ALS |
| 3 | completed, 505.6 s — `memory_across_tasks` **NOT DEMONSTRATED**, `continuity_and_recovery` **NOT DEMONSTRATED**, `coordination` **PARTIAL** | the read-back horizon was never armed |
| 4 | completed, 488.2 s — same three verdicts | the arming fix was not yet complete; the control baseline was wrong |
| 5 | completed, 545.2 s — **all six DEMONSTRATED** | after the horizon fix and the control-cue baseline |

**A failed measurement produced a failed verdict, not a false positive.** Run 3
is the load-bearing observation: the un-armed read-back yielded "no state", and
the capability was reported NOT DEMONSTRATED rather than passing on a
step-counter difference. That is the specific failure mode this work is written
to avoid, and it is worth noting that the suite produced the honest verdict
*before* the fix existed.

Run 5's own limitations remain in force: this is a DEMONSTRATION on **one run of
one configuration** — not a preregistered experiment, with no failure rate, no
confidence interval, and no claim beyond "this capability can hold under this
configuration".

## 9. Boundaries observed

- **No experimental execution**, no experimental seed space consumed, no freeze, no
  execution authorization.
- **No substrate repository was modified.** The ALS (`artificial_cns`) and Icarus
  (`fly-cognition`) are read-only inputs; the loop drives them through their existing
  public contracts.
- **No closed historical evidence was modified.**
- The demonstration seed base (`7_100_000`) is a fixed parameter chosen to be
  disjoint from the Icarus protocol's own ranges. It is not an experimental seed
  space and no experimental seed was consumed.
