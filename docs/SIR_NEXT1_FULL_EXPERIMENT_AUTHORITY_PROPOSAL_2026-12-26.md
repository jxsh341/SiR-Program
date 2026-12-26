# SiR NEXT-1 — Full-Experiment Execution Authority: Proposal for a Separate Decision

**Status:** PROPOSED — AWAITING THE OWNER's DECISION. This document and
the draft it returns issue no grant, bind nothing, and launch nothing.
**The prediction screen remains observational.** Both closed ledgers and
all stop records are preserved untouched. WP-GCD01 is untouched.

**Date:** 2026-12-26 · **Branch:** `next/next1-r3`

---

## 1. The proposed scope — the preregistered 336 units, not a chosen number

The full NEXT-1 experiment is exactly what
`docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md` froze:

| Block | Cell-conditions | Units |
|---|---|---|
| Core | 4 cells × 24 seeds × 1 run | 96 |
| Arms | 8 C3 arms × 24 seeds | 192 |
| Dissociation floor | C1 × identity dissociation | 24 |
| **Main matrix** | **13** cell-conditions | **312** |
| Reproducibility audit | stratified re-runs (13 + 8 + 2 + 1) | 24 |
| **Total** | **13** cell-conditions | **336** |

**Executed at exactly 2 workers** — the measured optimum from the
completed successor characterisation (0.004909 units/s, the best of the
measured ladder; 4 workers measured 0.88× of that and the frozen
progression rule stopped the run on that regression). The ladder is
closed and is not rerun; its result is used, not repeated.

## 2. The runtime estimate — and what it is not

**The point estimate: ≈ 19.0 hours of 2-worker wall** (336 ÷ 0.004909
units/s = 68,446 s), derived from the ledger-verified measured throughput
of the completed characterisation.

**This is an estimate, not a guarantee.** It is engineering evidence from
a 21-execution ladder whose cells ran the real ALS-Icarus workload but
NOT the full NEXT-1 runner path. The named uncertainties, in order of
likely effect:

1. **The cell-condition mix** — the ladder's mix (C0–C3 in the capacity
   configuration) is not the experiment's 13-condition mix; the C3-family
   conditions dominate the experiment and are the long cells, so the true
   duration **may exceed** the estimate.
2. **The runner overhead** — the NEXT-1 runner's D3/D5 acquisition
   capture, the experiment ledger and the receipts are additive and
   unmeasured.
3. **The contention stability** — the ladder measured 84 minutes; this
   run proposes ~19 hours, and host-load drift is unmeasured.

The estimate may be used for **scheduling and expectation-setting only**.
It must never be used to justify an extension, a resumption, or a scope
change — those require a fresh owner decision and a fresh authority,
exactly as the characterisation lineage required. **No stop condition
references the estimate.**

## 3. The stop conditions — frozen, with the ladder's rule deliberately absent

- **The resource hard stops:** the same frozen constants the
  characterisation ran under (the 3 GiB aggregate-RSS stop, the 0.5 GiB
  available-memory stop, the GPU VRAM stop, the sustained memory pressure
  0.75 GiB/30 s), unsafe paging measured **only by the system-level
  paging counters**.
- **The worker isolation** required at all times; its loss is a stop.
- **The unit accounting:** reserve before submit, commit on completion;
  a failed or excepted unit is recorded, never retried automatically,
  never silent.
- **The allowance:** single-use, exactly 336 units, in this authority's
  own ledger (named by its own digest), the hash chain plus the protected
  anchor outside the repository; a crash cannot undercount; exhaustion
  ends the run.
- **No throughput progression rule applies** — this is fixed-level
  execution; the ladder's 10% rule governed the characterisation only.
- A hard stop or exhaustion ends the run and is reported; the run is
  never reported as completed when it stopped. **No automatic retry;**
  resumption only by a fresh owner decision and a fresh authority.

**HF-CARRY is carried explicitly:** the declared 100-hard-faults/s
threshold is not enforceable from psutil's combined per-process counter
and **must not be reported as enforced** — not in this authority, not in
any run report, not in any summary.

## 4. The authority — the draft

Filed at
`authorization/ungranted/sir_next1_experiment_execution_authority_DRAFT.json`,
in the November execution-grant lineage's form
(`sir-icarus-integrated-cognitive-experiment-execution-grant-v1` → the
NEXT-1 descendant), carrying: the scope block table, the 2-worker
condition with its measured reason, the estimate with its uncertainties
and its permitted/forbidden uses, the stop conditions above, the explicit
HF-CARRY rule, and the preservation block (both closed ledgers —
`72ed1079…` with 3 spent, `3280c4f4…` with 21 spent, chain intact — and
all three stop records).

**Unresolved by design, each naming its resolver:** the owner's grant
verbatim (written only when said); the expiry (set at issuance; the
recorded **recommendation** is grant + 14 days — long enough to cover the
estimate plus the stated uncertainties — a recommendation, not a value);
the bound-files commit and the config/package digests (computed only
after the instrument verification, because they must bind the verified
instrument).

## 5. The remaining steps, in order

1. **The owner's decision** on this draft.
2. **The instrument verification** — the full-experiment runner path
   (the NEXT-1 runner, the D3/D5 capture, the experiment ledger) verified
   against the November lineage's gate requirements for the 336-unit
   matrix. **Not yet verified; the characterisation expressly did not
   exercise it.** This is the package's one substantive open item.
3. The package/config binding computation and the digests.
4. Issuance: the expiry set, grants 0 → 1, the activation state → ISSUED,
   the gate re-check.
5. The pre-flight construction probe (no trial).
6. Launch — a separate decision, gated on all of the above.

## 6. Governance

The ladder is closed: **21 of 21 spent in the successor's ledger, the
chain intact**; the predecessor's 3 spent are preserved; no rerun. The
shadow screen stays observational. WP-GCD01 untouched. Nothing launches
until the owner's decision and the steps above.
