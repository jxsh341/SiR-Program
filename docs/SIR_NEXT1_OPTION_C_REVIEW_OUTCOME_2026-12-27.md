# SiR NEXT-1 — the Independent Review Outcome on the Revised Option C (M1–M4)

**Date:** 2026-12-27 · **Branch:** `next/next1-r3`
**Status:** the completed independent review, recorded verbatim in
substance; its verdict governs the next step per the owner's decision rule.

## Provenance

Two earlier review dispatches died at first inference: Hermes's delegation
was pinned to `nvidia` / `mistralai/mistral-large-4-1t-a52b`, a route the
provider end-of-lifed (HTTP 410) on 2026-12-15. Delegation was re-pinned to
the session's own working route (`custom` / `z-ai/glm-5.3-flash`); the dead
pin is NOT restored, since restoring it guarantees the same failure. This
review ran on the working route and completed (4 API calls, ~70 s).

## Verdict: ACCEPT_WITH_MODIFICATIONS (MOD-A through MOD-G)

The review confirms the revised proposal "correctly diagnoses R2 and M1 is
mechanically sound", but finds it "closes only the unbound-half of R2". The
seven required modifications, summarised:

- **MOD-A** — skip-inventory entries must carry the outside file's
  normalised digest, and `verify_pinned_modules` must digest-compare every
  skipped outside module against the coexisting binding at EVERY
  verification (path-only inventories leave the post-gate, pre-dispatch and
  during-execution tamper windows open).
- **MOD-B** — the gate rule must be DIGEST verification of the coexisting
  inputs, not presence (a listed-but-tampered file passes a presence check).
- **MOD-C** — the coexisting binding is a MINIMUM set, fail-closed at every
  verification: any loaded module under a declared coexisting top not
  covered by the binding is a hard failure (closes the unit-time
  lazy-import hole).
- **MOD-D** — M2's comparison semantics: per-module path stability +
  digest match + fail-closed on uncovered modules, growth-tolerant for
  covered additions; whole-set equality is subsumed by the M1 record-digest
  check and would falsely refuse finalisation of any unit that lazily
  imports a new `src` module.
- **MOD-E** — the sequence contradiction: the builder derives the binding
  FROM the probe, but the gate runs BEFORE the probe in the proposal's own
  sequence. The builder performs its own enumeration at manifest-build time
  (pre-gate).
- **MOD-F** — `pinned_substrate_from_manifest` drops unknown keys; it must
  read and validate `the_coexisting_tops` (and the bindings), or the
  declaration never reaches `PinnedSubstrate` and the design is inert.
- **MOD-G** — the additional tests: coexisting FILE tamper after the gate;
  an uncovered coexisting module at unit time; benign-growth
  non-staleness; the empty-inventory builder refusal; the gate's digest
  verification; the manifest declaration's round-trip through
  `pinned_substrate_from_manifest`; build-as-you-skip divergence.

The full review (per-question findings with line references, the
attack-window walk, the test-coverage table) is preserved in the session
record; the seven modifications above are its operative content and are
incorporated into the implementation per the owner's decision rule:
revisions requested → address only those findings.

## The decision rule, applied

- Option C as originally proposed: **not approved** (the prior review).
- The revised M1–M4 proposal: **accepted with modifications** — the
  modifications are necessary conditions, and the implementation proceeds
  ONLY as this document + the implementation commit state them.
- The issued authority: **unchanged**; the amendment remains a separate,
  owner-ordered step after the gate and the probe.
- Launch: **blocked**, a separate owner decision.

## Constraints carried unchanged

The 336-unit allowance (all unspent), the two-worker scope, the expiry
(grant + 14 days → 2027-01-09 22:33:26 UTC), the frozen resource stops,
the per-unit accounting, the no-auto-retry rule, the HF-CARRY disclosure.
Both closed ledgers and all stop records intact; the shadow screen
observational; WP-GCD01 untouched.
