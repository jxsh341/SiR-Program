# SiR Hybrid — Prediction-Screen Prototype: Replay Record

**Status:** PROTOTYPE REPLAYED — every preregistered criterion (V1–V5, in
`docs/SIR_HYBRID_PREDICTION_SCREEN_FRAMEWORK_PROPOSED.md` at `a1f40e8`,
unchanged) holds on the historical corpus. **This record proposes broader
integration only as a recommendation; it grants nothing.**

**Date:** 2026-12-24 · **Branch:** `next/next1-r3` · **The prototype:**
`scripts/sir_prediction_screen.py` (the engine), the corpus manifests and
the lifecycle contract under `tests/fixtures/prediction_screen/`, the
replay assertions in `tests/test_prediction_screen_replay.py` (13 tests,
all green).

**Authorization:** the owner's instruction of 2026-12-24 ("Proceed with a
minimal offline prototype … using the preregistered V1–V5 criteria in
`a1f40e8` unchanged"). Offline only: file reads, AST parses, graph
arithmetic. No workload, no execution grant, no authorization-record
change; the stopped NEXT-1 run, its grant and ledger, `fix/icarus-
backend-handoff`, and WP-GCD01 are untouched.

---

## 1. The replay, per configuration

| Configuration | Verdict | Decisive check | Screening cost (MEASURED) |
|---|---|---|---|
| **V-ICE137** — the run-era configuration that produced 137 verified real units | **PASS** (all seven checks) | — | 2.631 s |
| **B1** — the stopped capacity run | **RULED-OUT** | **S4**: the call site passes `backend` through `FlySubstrate.from_snapshot`'s `**kw` forwarding into `__init__`, whose signature rejects it — the exact defect that consumed 3 of 21 | 0.297 s |
| **B2** — the `stateless_substrate` arm, pre-fix | **RULED-OUT** | **S5**: the protocol resets after a checkpoint restore and the bound loader does not re-institute a pristine reference (the 8/8 × ~55-min burn's root cause) | 0.265 s |
| **B3** — the verifier, pre-fix | **RULED-OUT** | **S7**: the bound verifier declares NO arm contract — an unchecked membership test scored a typo as "the learning is off" (103 false failures; 144 control units would have failed for the wrong reason) | 0.299 s |

Per-check detail for the viable configuration (the false-rejection anchor):
S1 PASS (5 bindings resolved at their revisions), S2 PASS (all four
required populations present in run-007's 40,290-node list), S3 PASS (the
cue → MN9_L pathway reachable), S4 PASS (the run-era shim passes no
unaccepted kwarg), S5 PASS (no reset follows a restore), S6 PASS
(240 ≤ 240; no schedule projection declared), S7 PASS (all five declared
arms are in the verifier's contract).

## 2. The criteria, as preregistered — and their results

- **V1 (zero false rejections): PASS.** The viable configuration returns
  PASS on every check; no RULED-OUT anywhere.
- **V2 (3/3 burns detected): PASS.** Each burn is RULED-OUT by the check
  class the framework named, with its decisive citation.
- **V3 (mutation discrimination): PASS.** Six mutations each flip exactly
  their own check to RULED-OUT and back: a fabricated digest (S1); the
  run-005 substitution (S2 — "ZERO members", the measured absence); the
  cue → MN9_L pathway on run-005 (S3 — the target absent from the node
  list, the matrix-independent decisive form); the backend kwarg on the
  viable tree (S4); a reset-after-restore injected into the viable
  protocol (S5); the plan inflated to 24 against 21 (S6, arithmetic).
- **V4 (measured cost): PASS.** The whole screen costs **2.63 s per
  configuration at the maximum** (S2's node-file read dominates at
  2.06 s); S3's reachability over the 40,290-node matrix is 0.236 s —
  both far below the preregistered 33 s bound (1% of one arm's 3300 s
  worker-time).
- **V5 (the UNKNOWN rate): PASS.** Zero UNKNOWNs across the corpus —
  every check evaluated from existing artifacts. **No blocked check was
  counted as passed.**

## 3. The measured savings ledger — stated exactly

- **The screen's own cost (MEASURED):** 2.63 s per configuration; 10.5 s
  for the whole four-configuration corpus.
- **The historical burns it detects (MEASURED):** the
  `stateless_substrate` burn alone is 8 × ~55 min ≈ **7.3 worker-hours**;
  the capacity stop burned 3 of 21 executions (~15 s of compute, but 3 of
  a single-use allowance); the mis-verification round invalidated a whole
  verification campaign (103 units reported failed that were valid).
- **The retrospective net, stated with its condition:** on this corpus
  the screen's measured cost is negligible against the measured burns.
  **The condition, stated plainly:** B2's detection uses the lifecycle
  invariant as declared **today** — the invariant itself was learned from
  the 8 × 55-min burn, so the retrospective detection demonstrates the
  check's power, not that the screen would have existed. B1's detection
  (S4) has no such condition: the signature facts predate the run. The
  prospective savings claim belongs to real use and is not claimed here.

## 4. A named correction to the framework's worked example

The framework's worked example (§6) marked the stopped run's S6 as
UNKNOWN. The prototype's manifest records the historical fact: **the
issued authority declared no schedule projection** — its plan was 21
executions with no wall-clock claim — so S6's arithmetic half passes and
its capacity half is NOT-APPLICABLE. The UNKNOWN would arise only when a
manifest actually claims a schedule before a throughput is measured. The
V1–V5 criteria are unchanged; this corrects one narrative cell of the
worked example to match the artifact facts, and is recorded here rather
than edited into the proposed framework's bytes.

## 5. What the prototype does not establish

- The checks were validated on a corpus of four configurations; a broader
  corpus (every recoverable historical configuration) is the next replay's
  work, not this record's claim.
- S2 and S3 evaluate the snapshot data through the audited loaders at the
  screen's own revision; a snapshot whose manifest requires a different
  derivation is future work.
- The lifecycle contract is PROTOTYPE-DECLARED (provenance: commit
  `529d07d`'s measured fix), standing in for the substrate owner's formal
  declaration — the framework's minimal change 3 remains open.
- The engine is prototype-grade: single-threaded, unparameterized
  call-site discovery, and the S4 chain check follows exactly one `**kw`
  forwarding hop. Deeper forwarding chains return UNKNOWN (named), never
  PASS.
- No net prospective savings are claimed; the screen has not yet screened
  a configuration before a real run.

## 6. Recommendation — the integration proposal, staged

The prototype met every preregistered criterion on the historical corpus
at a measured cost ~12,500× below one arm's worker-time. The staged
integration, each step its own decision:

1. **Merge the prototype** (engine + tests + fixtures + this record) into
   `next/next1-r3` as the screen of record for OFFLINE screening — no run
   is gated by it yet.
2. **Require a screen verdict record** (commit-digest-bound) for any
   future configuration manifest submitted with an execution request — the
   record accompanies the request; the gate remains the binding authority.
3. **Close the two input gaps** (the framework's minimal changes 2 and 3):
   the digest-bound population manifest and the owner-declared lifecycle
   contract — REQUESTED from the owning workstreams.
4. **Re-run the replay on the broadened corpus** (every recoverable
   historical configuration) before the screen's verdicts become a
   standing requirement.

No implementation beyond the offline prototype, no execution, and no
authorization change follows from this record.
