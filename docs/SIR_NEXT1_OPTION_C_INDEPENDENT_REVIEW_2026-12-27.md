# SiR NEXT-1 — Option C Review: Effect on the Verification Guarantee

**Status:** REVIEW — nothing implemented, the issued authority untouched,
no trials, no dispatch, no launch. Per the owner's instruction.

**Date:** 2026-12-27 · **Branch:** `next/next1-r3`

> Provenance note: the independent subagent review failed before producing
> output (its assigned provider model was end-of-lifed, HTTP 410). This
> review was conducted directly against the code
> (`prototypes/sir_next1_substrate_pinning.py`, full read) with one
> empirical import-ordering probe; every finding cites the code.

---

## R1 — Q1(a): a planted module under `src` winning an executed import — REFUTED as a live path

The ALS loader imports the **top-level** `artificial_system`, never
`src.artificial_system`. With the pin context ordered as the code orders it
(`run_with_pinned_substrate` inserts the worktree at `sys.path[0]`; the ALS
loader then inserts `<worktree>/src` in front of it), `artificial_system`
resolves to `<worktree>/src/artificial_system/…` — inside the pin, path-
checked and blob-checked (steps i and iii). Nothing in the experiment chain
executes `import src.artificial_system`, so a planted
`SIR program/src/artificial_system` is never imported by the experiment.
**Not a live attack path under Option C.**

## R2 — Q1(b): the purge interaction — the REAL finding

`purge_substrate_modules` (lines 268–284) purges only `pin.the_modules`
(`artificial_system` and children). The cached SIR `src` is **not** purged —
that cached module is precisely what trips the check today. Under Option C
it is skipped instead — which means **a tampered SIR `src` module would
flow into the experiment with the pin silent about it**, and the pin's
guarantee covers only the substrate, not the coexisting name. SIR's `src`
is bound *somewhere* (the package binds `src/integration/icarus_real.py`),
but files such as `src/m1/location_mapping.py` — which `icarus_real`
actually imports — may not be bound by **any** mechanism that the gate
digests at the inputs commit. **That is a real hole in the R9.1 guarantee
under Option C as proposed.** The remedy is the compensating binding (M3
below): every outside module under the declared coexisting top that the
execution actually loads must be bound as a **manifest input**, so the gate
digests it at the inputs commit and any tampering breaks the gate.

## R3 — Q1(c): `sys.path` ordering — empirically confirmed, and it strengthens the case for C

Empirical probe (fresh interpreter, pin roots at `sys.path[0..1]`, nothing
pre-imported):

```
import src  →  C:\Users\user\SIR program\src\__init__.py
```

SIR's `src` wins **even without any cache**: the ALS worktree's `src/` has
no `__init__.py` (namespace directory), and under PEP 420 a regular package
anywhere on the path beats a namespace portion regardless of order. Three
consequences:

1. the collision is structural, not a cache artefact — Option C's skip is
   addressing a permanent layout fact;
2. the ALS worktree's `src` is **unreachable under the name `src`** — so
   the coexistence skip can never mask a win by the pin's own `src`
   directory; it only ever skips SIR's package;
3. the skip inventory depends on **import order and state** (which outside
   modules are loaded when the verification runs) — so freshness must
   cover it (M2 below).

## R4 — Q2: do the proposed tests cover unintended coexistence? — NO; five are required

| # | Test | Status |
|---|------|--------|
| t1 | an **undeclared** outside top still fails closed | proposed ✓ |
| t2 | the skip is recorded **per module** (name + resolved outside path) and is inside `pin_record`'s digest — `verify_pin_record` recomputes over it | **missing** |
| t3 | `assert_verification_is_current` covers the skip inventory — a change between pre-dispatch and re-verification is **STALE** | **missing** |
| t4 | the compensating binding: the gate fails if a loaded coexisting module is absent from the manifest's inputs | **missing** |
| t5 | cross-contamination: an outside (SIR) module importing a pinned name resolves to the pin, verified | **missing** |

## R5 — Q3: would the recorded skip be tamper-evident? — NOT AS PROPOSED

`pin_record` (lines 705–727) hashes an **explicit body dict**; a new
`the_coexisting_tops` field would be invisible to that digest unless added
to the body. **Modification M1:** the field **and** the per-module skip
inventory (every skipped module's name and resolved outside path) go into
`pin_record`'s body, so the record digest covers the declaration and the
actual skips, and `verify_pin_record` recomputes over both.

## R6 — Q4: verdict

**Option C is acceptable WITH the following named modifications, and not
as originally proposed** — without M3 the R9.1 guarantee has the R2 hole;
with M1–M4 the guarantee is preserved and arguably strengthened (the
coexistence becomes explicit, bound, digest-covered, and freshness-checked
rather than an incidental collision):

- **M1** — `the_coexisting_tops` + the per-module skip inventory in
  `pin_record`'s hashed body (R5).
- **M2** — the skip inventory in the freshness comparison
  (`assert_verification_is_current`), so an inventory change between the
  pre-dispatch verification and any re-verification is STALE (R3.3).
- **M3** — the compensating binding: every outside module under the
  coexisting top that the execution actually loads (`src/__init__.py`,
  `src/integration/*.py`, `src/m1/location_mapping.py`, …) is bound as a
  **manifest input**, gate-digested at the inputs commit (R2).
- **M4** — the test set t1–t5 (R4).

---

## The proposed amendment to the bound-files commit (NOT applied)

If Option C is ordered with M1–M4 and the implementation passes the gate
and the probe, the issued authority (digest `dfaee968…d641`) is amended by
a **recorded dated addendum** — never silently:

> **AMENDMENT 2026-12-XX (the bound-files commit):** By the owner's order
> of 2026-12-27, following the owner-authorized instrument changes (the
> digest-verified data materialisation, commit `5cdf5ee`; the Option C
> coexistence with modifications M1–M4), this authority's
> `the_bound_files_commit` is recorded as
> `<the then-current inputs commit>`. The grant, the 336-unit allowance,
> the two-worker scope, the expiry (grant timestamp + 14 days), the frozen
> resource stops, the per-unit accounting, the no-auto-retry rule and the
> HF-CARRY disclosure are unchanged. The gate re-accepted the refreshed
> package after the re-freeze; the no-trial construction probe reached a
> clean pre-dispatch verification; no unit has been dispatched.

Until the owner orders it, the issued authority stands exactly as issued,
and a launch under it remains blocked by the stale binding.

## What this document does not do

It implements nothing, amends nothing, freezes nothing, and launches
nothing. Both closed ledgers and all stop records are untouched; the shadow
screen remains observational; WP-GCD01 is untouched.
