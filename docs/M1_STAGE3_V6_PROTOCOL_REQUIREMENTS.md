# The next protocol version — requirements before protocol

**Status:** requirements only. No protocol has been written, preregistered,
frozen or authorized. No experiment has been run. This document states what
a protocol version must satisfy so that its **scientific design is
observable in the production execution**, not merely so that its files are
unchanged.

**Why this document exists.** The v5.1 package passed every integrity check
it carried — the freeze verified, the pre-flight verified, the ledger was
append-only, the oracle was isolated, the endpoints were derived from
records — and all of them passed. The defects (F10, F11) were in whether
the package executed the *scientific design*, which no integrity check was
looking at. Source integrity, execution integrity and scientific validity
are three different things, and the next protocol must check all three.

**The one-sentence requirement.** Every element of the design that a claim
depends on must be **observable in the production execution's own recorded
artefacts**, and the absence of that observation must **fail closed**.

---

## 1. The four properties that must be observable

### P1 — the acquisition actually happened

**Requirement.** The phase that is supposed to acquire the state must record
**observed** facts that it did: that the agent reached the resource, the
cell it perceived, the number of encode events, the cue presented, the
addressing used, and the step at which each occurred.

**Why.** F11: `acquisition.reached_resource` was a *declared* `False`
(`stage3_matrix_v51.py:530`) and `readback_enabled_during_acquisition` was
also declared — so the evidence block could not detect that all 56 units
encoded nothing in the acquisition phase and encoded in the test phase
instead. A declared value is a configuration; an observed value is evidence.

**Implementation requirements.**
1. The acquisition phase's step budget must be **derived from the
   preregistration**, not from a literal in the executor, and it must be
   sufficient to reach the resource — established by a *pre-execution*
   calibration on calibration seeds, recorded, and frozen.
2. `reached_resource`, `n_encode_events`, `encode_cell`, `encode_addressing`
   and `cue_presented` must be **read back from the run**, not written as
   constants. A field whose value is the same in every unit of every arm is
   a declaration and must be treated as one.
3. **The read-back's enabled/disabled state during each phase must be
   observed** (from the coordinator's own state at the time), not asserted.
4. A fail-closed check: if the acquisition phase recorded no encode, the
   unit is **INVALID**, and an arm whose units are invalid cannot be
   reported as a demonstration.

**The check that must exist:** `acquisition_observed` — true only if the
acquisition phase's own recorded facts show a completed encode, with the
cue, the cell and the step.

### P2 — the manipulation was actually applied

**Requirement.** For every arm that *requests* a manipulation, the
execution must record whether that manipulation was **applied**, and the
record must be compared against the request. A requested-but-not-applied
manipulation must invalidate the unit.

**Why.** F10: all 8 `e2e-md-als-shuffled` units recorded
`{"requested": "shuffled", "applied": "none"}` — and nothing compared the
two fields, so the arm silently became a duplicate of the intact arm
(identical state hash `619ac4b668b1bc4e`), and its 8/8 result was
indistinguishable from the intact arm's.

**Implementation requirements.**
1. The donor state must be **constructed and verified** before the arm
   runs: built from the manifest's specified source seed, and its identity
   (state hash, cue, cell) recorded.
2. If the donor cannot be built, the executor must **fail closed** —
   refuse the arm, not skip the manipulation.
3. Every manipulation record must carry `requested`, `applied`, `applied_at_step`
   and the **state hash before and after**. `applied` must never be `none`
   for a unit whose request was not `none`.
4. A fail-closed endpoint: `memory_manipulation.applied == memory_manipulation.requested`,
   or the unit is INVALID.
5. A **distinctness** check: an arm whose state hash equals another arm's
   state hash is flagged as a duplicate — a control that is a copy of the
   thing it controls is not a control. (This catches the whole class, not
   just the one instance.)

**The check that must exist:** `manipulation_applied` and
`arm_state_distinct` — both must be true for a specificity control to count.

### P3 — the verdict names the state it was measured against

**Requirement.** Every verdict — every capability verdict, every gate
verdict, every endpoint — must be bound to an **identifiable state**: a
fingerprint of the substrate/state that the verdict was measured against,
recorded in the same record as the verdict.

**Why.** F3 (v5.1's `GateResult` carries no state identity), F9 (G7's
observed `decoder_sha256` was empty or stale in the recorded prior gate
runs), and the M1 contract's R4/R5 — which had to be *built* for the M1
loop because no other path had it.

**Implementation requirements.**
1. A single `state_fingerprint` function, used by every path, over a
   canonical projection of the substrate state (weights + associations +
   the substrate identity), not a per-path ad-hoc hash.
2. Every verdict record carries the fingerprint **and** the fingerprint it
   was expected to match, when the expectation exists.
3. The fingerprint must be recorded **before and after** each measurement
   window; a difference that is not explained by a recorded manipulation is
   a **violation**, and a verdict with an unexplained violation is invalid.
4. An audit trail: a reader must be able to reconstruct, for any recorded
   verdict, exactly which state produced it, from the artefacts alone.

**The check that must exist:** `verdict_state_identified` — every verdict
in the execution carries a fingerprint, and the fingerprint is consistent
with the phase it belongs to.

### P4 — the gate hand-offs are the real ones

**Requirement.** When a gate or a phase passes an artefact to another
component, the receiving component must use **the artefact it was given**,
and the two must be **verifiably the same**.

**Why.** F9: G7 built its read-back from the in-run G3 selection, but
`run_arm_unit_v5` **overwrote** it with the one loaded from the on-disk
`gates.json` (`stage3_matrix_v51.py:435-440`) — and `gates.json` is only
written *after* all gates complete (`v51_gates.py:930`). So the gate that
certifies "the same production pathway" was, in the recorded runs, not
checking the decoder the same run selected. The same class: G7 validates a
plan (`interrupt_after: None`) the executor never runs (`6`).

**Implementation requirements.**
1. A component must never silently replace a caller-supplied artefact with
   one it loads itself. If it loads one instead, the substitution must be
   **explicit and recorded**, and the two identities compared.
2. Every hand-off must record both sides' identities, and a mismatch must
   **fail closed** — not warn.
3. A gate must build its plan from the **same frozen preregistration** the
   executor uses. If the gate and the executor can differ, the gate certifies
   a configuration that was never run.
4. The gate's result must be structurally identical to every other gate's
   result (F12: G7's `detail` and `evidence` are swapped, so a uniform
   consumer reads a string where it expects the checks).

**The checks that must exist:** `handoff_identity_matches` and
`gate_plan_equals_executor_plan`.

---

## 2. The integrity evidence the next protocol must carry

Beyond file immutability. A package that is byte-identical to its freeze
can still have failed to execute its design; these are the checks that
address that.

| # | Check | Fails closed when |
|---|---|---|
| I1 | `acquisition_observed` | the acquisition phase recorded no encode |
| I2 | `manipulation_applied` | a requested manipulation was not applied |
| I3 | `arm_state_distinct` | two arms that must differ share a state hash |
| I4 | `verdict_state_identified` | any verdict lacks a state fingerprint |
| I5 | `measurement_isolation` | a measurement changed the state it measured without a recorded cause |
| I6 | `handoff_identity_matches` | a hand-off's two identities differ |
| I7 | `gate_plan_equals_executor_plan` | a gate and the executor can run different plans |
| I8 | `expected_field_canonical` | the expected-class field is missing, empty or in two representations (F13) |
| I9 | `denominator_explicit` | a rate's denominator is not the population the preregistration names (F14) |
| I10 | `scope_guards_called` | a scope guard defined by the protocol has no production caller (F10 in the G2/G3 audit) |
| I11 | `instrument_isolation` | an instrument (oracle, peek, best-possible-memory) is reachable without its opt-in |
| I12 | `verdict_provenance` | a verdict's status is derived from anything other than its recorded endpoints |

Each check must be **mutation-proven**: reverting the rule must fail a
test that names the property, and the mutation ledger must include a
**control run** — a scratch copy with no mutation — so that a copy artefact
cannot be mistaken for a catch.

## 3. The sequence, and what each step must not do

1. **Requirements** — this document. Agreed before any code is written.
2. **Implementation** — against the requirements, with the checks I1–I12
   written *as* the implementation, not as a review afterwards. No
   hypothesis, endpoint, threshold or candidate definition changes during
   implementation; any necessary amendment is recorded, with its reason,
   before the freeze.
3. **Preregistration** — frozen constants, endpoints, thresholds, seed
   bands, the expected-cell list, the planned analysis, and the **planned
   checks** I1–I12. The preregistration binds to a git commit; the commit
   must contain the code it freezes (see the provenance reconciliation).
4. **Freeze** — a manifest of pinned files, hashed by content, plus the
   seed manifest and the authorization record. The freeze must cover
   everything the checks read.
5. **Independent review** — of the protocol, the implementation and the
   checks, by someone who did not write them. **The review must confirm
   that the checks I1–I12 can fail** — a check that cannot fail is worse
   than no check, because it is trusted.
6. **Execution authorization** — an independent read-only review of the
   frozen package, after the freeze.
7. **Execution** — with the append-only ledger, and with every unit's
   artefacts written as they happen, so a crash cannot lose the evidence of
   what was attempted.
8. **Analysis and reporting** — from the recorded endpoints, with the
   checks I1–I12 reported alongside the results, and with any unit that
   failed a check **excluded from the claim and counted as a failure**.

**What this sequence must not do.** It must not reopen the v5.1 historical
experiment, alter the frozen package, or re-label any recorded result. The
v5.1 narrowing (`docs/M1_STAGE3_V51_CLAIM_NARROWING.md`) is a statement
about the historical experiment; the next protocol is a new experiment.

## 3a. Where the protocol design lives

This document is the **requirements**. The protocol constructed against them
is a separate document — `docs/M1_STAGE3_V6_PROTOCOL_DESIGN.md` — which
spells out the fields, the checks and the fail-closed behaviour concretely.
The boundary is deliberate: the requirements are not converted into a
protocol here, and the design is not a frozen or preregistered protocol.

---

## 4. The scope question this does not answer

The next protocol's *scientific* content — what it hypothesises, which
arms it runs, what it can conclude — is a separate decision from the
requirements above, and it is the programme owner's. This document fixes
only the constraint that the design must be **observable in the production
execution**. It does not propose a hypothesis, and it does not authorise
any execution.

