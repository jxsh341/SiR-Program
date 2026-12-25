# SiR NEXT-1 — Successor Capacity Characterisation: Proposal for a Separate Decision

**Status:** PROPOSED — AWAITING THE OWNER's DECISIONS. This document issues
no grant, executes no workload, and performs no merge. **The prediction
screen remains observational and is not part of this proposal's
justification**; the successor configuration will be screened under the
accepted shadow protocol only after an authority permits it, and that
screening is not counted as prospective evidence here.
**Untouched:** the original grant, its ledger, and the failure report
(digests pinned in the stop record); `fix/icarus-backend-handoff` (its
merge is proposed, not performed); WP-GCD01.

**Date:** 2026-12-24 · **Branch:** `next/next1-r3`

---

## 1. What the stopped run contributes as evidence

The stopped run (3 of 21 executions consumed, zero completed) is
evidence in four specific ways:

1. **The failure was structural, at construction, before any trial** —
   every execution died in ~5 s inside `load_real_icarus` on the
   `backend` kwarg the live fly API rejects. **No throughput, resource or
   variance data was produced**, so nothing about the measurement plan is
   discredited by it.
2. **The progression and enforcement machinery worked exactly as
   designed**: the stage-progression rule fired on the exceptions, the run
   stopped with exit 3, no resource hard stop was needed, **safe headroom
   was maintained and worker isolation held** — measured observations
   from the run report.
3. **The accounting discipline held**: the 3 executions are reserved and
   committed in the hash-chained ledger, the stop is journaled in the
   protected trust store, and the allowance cannot be inherited or reset.
4. **The root cause is fixed and proven on a branch**: the construction
   path that killed every execution now completes (§4).

## 2. The proposed execution count: 21, the identical plan

**Proposal: 21 executions — 3 at 1 worker, 6 at 2 workers, 12 at 4
workers; 3 repetitions per level — byte-identical to the original plan.**

**Why that count is sufficient:**

- **The measurement goal is unchanged**, and the plan's structure — a
  three-point worker ladder (1, 2, 4) with three repetitions per level —
  is what the approved protocol sized for projecting the full-experiment
  duration. Nothing in the stop bears on that sizing: the failure was
  pre-measurement.
- **The stopped run produced zero data**, so the successor re-runs the
  full plan fresh; nothing is salvaged, double-counted, or lost by
  starting at 21 again.
- **No new variance evidence suggests a larger count.** The only measured
  scaling prior is the orchestration characterisation
  (`results/sir_next1_duration_characterisation/`: 4/8/16 units at 1/2/4
  workers, MEASURED) — which exercises the harness's concurrency
  machinery, not the real substrate's duration, so it cannot justify
  changing the repetition count in either direction.
- **If the measured level variance proves too wide** for the projection's
  needs, the sanctioned response is a further renewal — the principle
  `the_additional_repetition_requires_renewed_authority: true` is carried
  unchanged. This proposal does not pre-spend that decision.

## 3. Do the original progression and resource limits still fit? Yes — byte-identical.

- **The progression rules fired correctly at the stop** — the strongest
  available evidence that they fit: the run stopped when its rule was
  violated, with the report recording the failed rule by name.
- **The resource limits are compatible with this host at 1 worker**
  (MEASURED: `the_safe_headroom_maintained: True`, no hard stop, no
  paging, worker isolation held). The 2- and 4-worker levels are
  unmeasured — which is precisely what the run exists to measure; the
  thresholds are the protocol's frozen values and **changing them would
  break comparability with the approved plan**, so they are carried
  byte-identical.
- **The declared 100-hard-faults-per-second inconsistency REMAINS OPEN**
  (psutil's per-process counter mixes soft and hard faults; both the
  enforcement module and the run report say so explicitly). It is a
  formal protocol inconsistency returned to the owner for decision — it
  has not blocked the engineering run before and is not proposed to block
  this one, but it is restated here as an unresolved item the owner still
  owns.

## 4. The construction path — evidence it works before any workload

**The full pre-trial construction sequence of the capacity workload unit,
executed at the fix branch's state (MEASURED, 2026-12-24, no trial run):**

| Stage | Measured |
|---|---|
| The workload unit's imports (`sir_ice_harness`, `als_real`, `icarus_real`) | 2.31 s |
| `load_real_icarus(run-007)` — the call that killed all 3 stopped-run executions | **0.28 s, 40,290 nodes** |
| `als_base_checkpoint_path(0)` + `load_real_als` (seed 0, base checkpoint) | 1.44 s |
| **Total construction** | **4.04 s** |

Supporting evidence: the fix branch's tests are green (the backend
hand-off 4/4; the replay suite 14/14 including the dedicated S7 mutation);
the mutation proof demonstrates each check's discriminator. The same
probe will be re-run as the pre-flight check immediately before the
workload starts (§6), so the construction evidence is fresh at execution,
not only at proposal time.

## 5. The merge proposal and the exact revisions

**Proposed merge:** `fix/icarus-backend-handoff` at `1fee518` into
`next/next1-r3`. The branch changes `src/integration/icarus_real.py` and
two test files — **no digest-bound file** (the protocol, the harness, the
authority module, the enforcement module, the binding), so the bound
module digests are unchanged: harness `9aab2ef5…279e6`, authority module
`0489b11d…8e0a`, enforcement module `9c40ea9…df966`.

**The exact revisions the successor authority will bind, after the merge
and the re-sign:**

| Item | Revision / digest |
|---|---|
| The implementation revision | **The merge commit** (created by decision D1; unresolved in the draft by design) |
| The enforcement module | `9c40ea9ab03b141154487952546f7ecca2b6746e511e659706f0d499bb4df966` (unchanged) |
| The capacity harness | `9aab2ef5f1c0198a18729cc04c29e98f663519ba2e7514084576ef893b1279e6` (unchanged) |
| The authority module | `0489b11d64ecd87c68549e51015f35a9009f335fcad0b1c781a1ab5308b58e0a` (unchanged) |
| The protocol document | The pin moves to the merge commit by D2's supersession (scope text unchanged — the same one-boundary mechanism approved for `55a34ec`) |
| The approved binding | Re-signed by the same approver key (fingerprint `1df5d77a…bc87`) over the moved pin |
| The Icarus repository | `0b912b6bc064704f6132c94f321c7fff5d1f9b5d` — **MUST NOT move**; the fix branch does not touch it |
| The Icarus dataset | run-007 (the bound matrix, nodes and GRN-seed files) |
| The ALS source and the four base checkpoints | unchanged; re-verified live at issuance |

## 6. The run-time safeguards, unchanged

- The gate verifies **every bound identity live** at check time — the
  binding, the protocol at its revision, the protected trust store, the
  host, all fourteen substrate identities, all three module digests —
  and mints the permit only on full acceptance.
- **A pre-flight construction probe** (the §4 sequence, no trial) runs
  immediately before the workload as a fresh confirmation.
- The single-use allowance is counted from the successor's own ledger;
  a hard stop or a failed check ends the run and is reported, never
  bypassed; no automatic retry; additional repetitions require renewed
  authority.
- **The shadow screening applies automatically** once the authority
  exists (the configuration then meets the standing eligibility rule) —
  recorded as observational evidence, not as this proposal's
  justification.

## 7. The successor's own authority and ledger — the draft

The draft is filed at
`authorization/ungranted/sir_next1_performance_characterisation_authority_SUCCESSOR_DRAFT.json`:
**43 fields carried byte-identical from the issued authority** (the frozen
thresholds, the plan, the worker counts, the evidence class, the host and
substrate identities, the single-use and no-retry constraints), with
exactly five issuance-dependent fields modified — the activation state
(PROPOSED/NOT ISSUED, grants 0), the binding digest, the implementation
revision, and the expiry, each carrying an explicit **UNRESOLVED** record
naming the decision that resolves it. **The successor's ledger is named
by its own digest at issuance** — the original's spent 3 of 21 are
neither inherited, reset, nor extended, and the original grant, ledger
and failure report remain untouched (digests pinned in the stop record).

## 8. The exact decisions needed, in order

| # | Decision | What it resolves |
|---|---|---|
| **D1** | Approve the merge of `fix/icarus-backend-handoff` at `1fee518` into `next/next1-r3` | The implementation revision comes into existence |
| **D2** | Approve the protocol pin-move supersession (55a34ec → the merge commit, no scope-text change) and the binding re-sign | The one-boundary cross-check; the binding digest the successor records |
| **D3** | Approve and issue the successor authority (the draft; the seven-day expiry set at issuance; the single-use 21 in its own ledger) | The run's permission; the ledger's name |
| **D4** (standing, non-blocking) | Rule on the psutil hard-faults formal inconsistency | The protocol's formal completeness; documented in the enforcement module and every run report |

## 8a. Amendment after Decision A (2026-12-24, the merge commit `db113d9`)

Decision A is **executed**: `fix/icarus-backend-handoff` at `1fee518` is
merged into `next/next1-r3` at `db113d96705560624b909db0071736231d43fe50`,
with no digest-bound file change (the three module digests re-read
identical at the merge commit) and the full capacity-related sweep green.
The binding is **not** re-signed; the successor authority remains
ungranted.

**Decision B's package now carries the hard-fault disposition
explicitly.** The draft authority gains
`the_hard_fault_threshold_disposition`: the inconsistency stated, three
options — **HF-CARRY** (carry the documented deviation; recommended; zero
scope change, full comparability), **HF-AMEND** (remove the unenforceable
threshold by protocol revision; a scope change, breaking comparability),
**HF-PROXY** (a calibrated combined-fault rate; requires calibration data
that does not exist yet) — and the recommendation. **Decision B cannot be
taken without the disposition chosen**, and the choice is recorded in the
successor authority at issuance.

## 9. Unresolved blockers

**One formal item, non-blocking for the engineering run:** the
100-hard-faults-per-second threshold inconsistency (D4), carried open
since the original binding and restated in every run report. **No other
blocker is known**: the construction path is proven (§4), the substrate
identities were verified live at the last gate check and will be
re-verified at issuance, the fix branch's tests are green, and the draft
authority's unresolved fields resolve mechanically through D1–D3.

## 10. Governance

This proposal grants nothing and executes nothing. The original grant
(`72ed1079…`), its ledger (`810314f6…`), and the failure report
(`66c576d0…`) are preserved unchanged. The prediction screen remains
observational: it will screen the successor configuration under the
accepted shadow protocol once an authority exists, and nothing in this
document relies on it. WP-GCD01 is untouched.
