# SiR NEXT-1 — Option C, Revised: the M1–M4 Specification

**Status:** REVISED PROPOSAL — submitted for a completed independent
review before any implementation is authorized. Nothing implemented, the
issued authority untouched, no trials, no dispatch, no launch.

**Date:** 2026-12-27 · **Branch:** `next/next1-r3`

**Basis:** the review of 2026-12-27
(`docs/SIR_NEXT1_OPTION_C_INDEPENDENT_REVIEW_2026-12-27.md`) found that
Option C as originally proposed leaves a real hole in the R9.1 guarantee
(a tampered, unbound SIR `src` module flows in with the pin silent) and
that its skip would not have been tamper-evident or freshness-checked.
The review's modifications M1–M4 are therefore treated as **necessary
conditions of approval**, not optional refinements. This document
specifies them concretely. **No broad redesign** — the change is scoped to
closing the specific `src`-collision blocker.

---

## The revised design

`PinnedSubstrate` gains one optional, manifest-declared field:

```
the_coexisting_tops: tuple[str, ...] = ()
```

The ALS pin declares `["src"]`. Step (ii) of `verify_pinned_modules`
skips a top-level name that the pin declares as coexisting — **under the
four conditions below**. A top-level name NOT declared fails closed,
exactly as today.

### M1 — the declaration and the actual skips are digest-covered (tamper-evident)

`pin_record`'s hashed body (lines 705–727) gains two entries:

- `"the_coexisting_tops"` — the declaration itself;
- `"the_skipped_outside_modules"` — **the per-module inventory of every
  module actually skipped by the coexistence**: each entry's module name
  and its resolved outside `__file__` path at verification time.

`verify_pin_record` then recomputes the digest over both, so a post-hoc
edit of the declaration OR a divergence between the recorded skips and
what actually happened is detected. A skip that is not in the inventory
cannot exist: step (ii) builds the inventory as it skips.

### M2 — the skip inventory is part of the freshness comparison

`assert_verification_is_current` (lines 505–546) compares
`the_skipped_outside_modules` between the sealed evidence and the fresh
verification, exactly as it compares the loaded-module inventory and the
verified digests. A change in the outside-module set between the
pre-dispatch verification and any re-verification — a module loaded,
unloaded, or re-resolved — is **STALE**, and the dispatch is refused.

### M3 — the compensating binding (closes the R2 hole)

Every outside module under a declared coexisting top that the execution
**actually loads** is bound as a **manifest input**, so the gate digests
it at the inputs commit. The minimum set, established from the current
harness chain: `src/__init__.py`, `src/integration/icarus_real.py`,
`src/integration/als_real.py`, `src/m1/location_mapping.py`, and any
further `src/...` module the probe's loaded-module inventory shows. The
builder enumerates the set **from the probe's inventory, not a hand
list** — it collects every `sys.modules` entry under a coexisting top
after the no-trial probe, and binds exactly those files. If the set is
empty at manifest-build time, the declaration is refused (a coexistence
with nothing coexisting is a misdeclaration). The gate then fails if any
loaded coexisting module is absent from the manifest's inputs.

### M4 — the five tests

1. **t1 (fail-closed preserved):** an undeclared outside top still fails
   step (ii) exactly as today.
2. **t2 (tamper-evidence):** `the_coexisting_tops` and
   `the_skipped_outside_modules` are inside `pin_record`'s body;
   `verify_pin_record` recomputes over them; editing either the
   declaration or the inventory breaks the digest.
3. **t3 (freshness):** changing the outside-module inventory between the
   pre-dispatch verification and the re-verification is STALE, and the
   dispatch is refused.
4. **t4 (the compensating binding):** the builder binds the probe-derived
   coexisting inventory; the gate fails if one is removed from the
   manifest's inputs.
5. **t5 (cross-contamination):** an outside (SIR) module importing a
   pinned name resolves to the pin, and the resolution is path- and
   blob-checked.

All five run through `make_temporary_pinned_substrate` fixtures (real
repositories, real worktrees, real imports) — the same standard the
existing suite set.

---

## Scope of the change, in full

| File | Change |
|------|--------|
| `prototypes/sir_next1_substrate_pinning.py` | the optional field; step (ii) honours it and builds the inventory; `pin_record` body + digest; the freshness comparison |
| `scripts/sir_next1_build_preregistration_package.py` | the builder derives the coexisting inventory from the probe and binds it as manifest inputs; refuses an empty inventory |
| `tests/test_sir_next1_substrate_pinning.py` | the five tests |
| the manifest | the ALS block gains `the_coexisting_tops: ["src"]` with the justification inline; the compensating input bindings |

**Not touched:** `icarus_real.py`, `als_real.py`, the harness, any frozen
SiR-ICE binding, the live source dataset, the November package, the
runner's semantics, the ledger's accounting.

**Effect on the experiment: none behavioural.** The same code, the same
digests, the same pins; the pin records gain the declared coexistence and
its verified inventory.

## The sequence after review acceptance

1. implementation (this document, in full);
2. the manifest re-freeze and the inputs commit;
3. the gate — it must accept;
4. the no-trial construction probe — it must reach a clean pre-dispatch
   verification;
5. the formal authority amendment — the recorded dated addendum changing
   `the_bound_files_commit` from `1cb0428e…abf1f` to the then-current
   inputs commit, by the owner's explicit order (the exact addendum text
   is in the review document);
6. launch — a separate owner decision.

**Constraints carried unchanged:** the 336-unit allowance (all unspent),
the two-worker scope, the expiry (grant + 14 days → 2027-01-09
22:33:26 UTC), the frozen resource stops, the per-unit accounting, the
no-auto-retry rule, the HF-CARRY disclosure. Both closed ledgers and all
stop records remain intact; the shadow screen remains observational;
WP-GCD01 remains untouched.
