# SiR NEXT-1 — the `src` Collision: Proposed Resolution (analysis only)

**Status:** PROPOSED — nothing implemented, the issued authority untouched,
no trials, no dispatch, no launch. Per the owner's instruction.

**Date:** 2026-12-26 · **Branch:** `next/next1-r3`

---

## 1. The mechanism, exactly

The pre-dispatch verification's fail-closed shadow check
(`verify_pinned_modules`, step ii) derives the **pinned top-level package
names** from two sources: the declared modules (`artificial_system` for the
ALS) **and the first path component of every bound file**. The ALS pin's
bound files include `src/artificial_system/…` — so **`src` becomes a pinned
top-level name**. Step (ii) then refuses any `sys.modules` entry under a
pinned top that was loaded from outside the pin root.

SIR's own harness chain legitimately imports **its** `src` package (e.g.
`icarus_real`'s `from src.m1.location_mapping import LOCATION_CUES`), which
lands in `sys.modules["src"]` pointing at `SIR program/src/__init__.py` —
outside the ALS pin root. The check fires.

**This is a real ambiguity, not a false positive.** With the ALS worktree
on `sys.path`, the name `src` genuinely denotes two things: SIR's package
and the ALS repository's own `src/` layout. The check cannot distinguish
"SIR's own package, unrelated to the substrate" from "a live shadow that
won the import" by name alone — so it fails closed, exactly as designed.
The R9.1-class bypass it guards (a shadow that won by being loaded first)
is real; the remedy must preserve that guarantee.

## 2. The options, with their consequences

**A. Move the ALS pin root to `<worktree>/src`.** The pin's files become
`artificial_system/…` (no `src/` component) and the collision disappears
from the derivation. **Consequence:** the ALS pin also binds
`configs/base.yaml`, which lives at the repository root — outside
`<worktree>/src` — so the config binding would have to split into a second,
file-level mechanism, splitting one substrate's integrity across two
verification paths. More binding-form change than the problem requires.

**B. Rename SIR's `src` package.** Every import across the SIR tree moves;
`icarus_real.py` and `als_real.py` are **frozen package bindings** — the
closed SiR-ICE 48-file evidence forbids rewriting them to make a new
experiment look stronger. **Rejected on the programme's own rule.**

**C. Declare the coexistence (RECOMMENDED).** The pin gains an optional,
**manifest-declared** `the_coexisting_tops` field; the ALS pin declares
`["src"]`. Step (ii) skips a top-level name that the pin explicitly
declares as coexisting with SIR's own package — **and records the skip in
every pin record**, so the coexistence is visible and auditable rather than
silent. The guarantee is preserved because it is preserved by *each name's
own binding*:

- the substrate the experiment actually imports — `artificial_system`,
  resolved from the ALS pin root — is still path-checked, blob-checked
  against the pinned commit file-by-file (step iii), and sealed;
- SIR's `src` package is bound by its own instrument bindings (the
  manifest's input digests at the inputs commit; the package's binding of
  `src/integration/icarus_real.py`), verified by the gate;
- the residual risk — a planted `SIR program/src/artificial_system` winning
  over the pin — is closed by the pin roots being inserted at `sys.path[0]`
  ahead of every live entry, and by the loaded-from-root inventory check.

**Effect on the experiment: none behavioural.** The same code, the same
digests, the same pins; the pin records gain a declared-coexistence entry.

**Scope of the instrument change (C), if ordered:**

1. `sir_next1_substrate_pinning.py` — the optional field on
   `PinnedSubstrate`, read by `pinned_substrate_from_manifest`, honoured by
   step (ii), **recorded** in `pin_record` (the skip is never silent).
2. The manifest re-frozen by its builder — the ALS pin block gains
   `the_coexisting_tops: ["src"]` with the justification inline.
3. The tests: a fixture asserting that a declared top is skipped **and
   recorded**, and that an undeclared outside top still fails closed.
4. The gate re-run; the no-trial probe re-run — expected to reach a clean
   pre-dispatch verification.

**Not touched:** `icarus_real.py`, `als_real.py`, the harness, any frozen
SiR-ICE binding, the live source dataset, the November package.

## 3. The authority consequence

The manifest re-freeze moves the inputs commit again, so **the issued
authority's `the_bound_files_commit` must be amended (recommended) or the
authority superseded before launch — by the owner's explicit order, never
silently.** The grant, the 336-unit allowance, the two-worker scope, the
expiry rule, the stop conditions and the HF-CARRY disclosure are unaffected
by this proposal and remain exactly as issued.

## 4. What this document does not do

It implements nothing, amends nothing, freezes nothing, and launches
nothing. Both closed ledgers and all stop records are untouched; the shadow
screen remains observational; WP-GCD01 is untouched.
