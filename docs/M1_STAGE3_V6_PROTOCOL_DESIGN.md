# V6 — protocol design

**Status: DESIGN.** Not frozen, not preregistered, not authorized, not
executed. This document constructs the protocol against the requirements in
`docs/M1_STAGE3_V6_PROTOCOL_REQUIREMENTS.md` (P1–P4, I1–I12) and records
what each requirement means concretely — the fields, the checks and the
fail-closed behaviour — so that the protocol can be implemented, reviewed
and then preregistered.

**Boundaries this document respects.**

* The requirements document stays **requirements**. It is not converted into
  a protocol here.
* **No hypothesis, endpoint, threshold or candidate definition is changed by
  this document.** Where the design must state scientific content, it states
  what v5.1 intended, marks it for the owner's ratification, and does not
  decide it.
* Nothing is executed. No seed is allocated. No artefact is written by the
  protocol itself.
* The v5.1 package stays closed and immutable; this is a new protocol.

---

## 1. What V6 is for

V5.1 asked whether the ALS read-back **carries information across a state
boundary** and whether the coordinator **follows the encoded content** rather
than always answering the true cell. Its execution could not answer either:
the A4 specificity control never ran (F10) and the acquisition phase never
encoded (F11), so the anti-circularity premise was never demonstrated.

V6 is the same scientific question, designed so that both halves can be
answered **from the execution's own records**:

* **Q1 (non-circularity).** The memory is acquired in a phase that has no
  access to the read-back, and the test phase retrieves what that phase
  encoded.
* **Q2 (specificity).** When the encoded content is changed, the read-back
  follows the change rather than the world.

Both are **observable facts of the run**, not inferences.

## 2. The phase structure

Three phases, with an explicit boundary between them.

| Phase | What happens | Read-back | What is recorded |
|---|---|---|---|
| **P-A — acquisition** | the agent explores, **reaches the resource by sensing**, encodes the perceived cell into the ALS under the cue | **disabled** — and the disabled state is *observed*, not declared | `phase_a`: `reached_resource`, `perceived_cell`, `n_encode_events`, `encode_cell`, `encode_addressing`, `cue_presented`, `encode_step`, `steps`, `readback_observed_disabled` |
| **P-B — checkpoint / manipulation** | the ALS state is checkpointed; the manipulation for this arm is applied to a **constructed and verified** donor or blank state; the perturbed state is restored into a fresh substrate | n/a | `phase_b`: `requested`, `applied`, `applied_at_step`, `state_hash_before`, `state_hash_after`, `donor_state_hash`, `donor_identity`, `donor_verified` |
| **P-C — test** | the agent must retrieve the encoded content and act on it; the read-back is enabled and its influence on action selection is measured | **enabled** | `phase_c`: `readback_trace`, `readback_identity`, `retrieved_cell`, `confidence`, `delay`, `target_with_readback`, `target_without_readback`, `state_hash_final` |

**The P-A budget is derived from the preregistration, not from a literal.**
It is established by a **pre-execution calibration** on calibration seeds:
the calibration finds the smallest budget at which the resource is reached
and encoded, with a margin; the preregistration records that budget; the
executor reads it from the preregistration and **fails closed** if the
recorded budget is missing or exceeds the calibrated maximum. (F11's
`interrupt_after: 6` truncates the phase before the resource can be found;
a literal in the executor is exactly what made that invisible.)

**The read-back's disabled state during P-A is observed.** The coordinator
reports the read-back's state at the time of the encode event, and the
record contains the observation — not a configuration constant. (F11:
`readback_enabled_during_acquisition` was a declared `False`.)

## 3. The arms

The v5.1 arm structure is preserved, with the donor made real. The **arm
list and the scientific claims attached to each arm are the owner's to
ratify**; the design fixes what each arm must *do*.

| Arm | Manipulation | What the design requires |
|---|---|---|
| `e2e-md` | none — the intact arm | the reference condition; its state hash must differ from every manipulated arm's |
| `e2e-md-als-blanked` | the ALS state is blanked at the perturbation moment | `applied == "blanked"`, with the before/after state hashes recorded and distinct |
| `e2e-md-als-shuffled` | the ALS state is replaced by a **constructed donor** | the donor is built from the seed manifest's specified source seed, its identity verified and recorded, and the resulting state hash must differ from the intact arm's. If the donor cannot be built, the executor **fails closed** — it does not skip the manipulation |
| `e2e-md-als-off` | the ALS is disabled | the read-back is absent; the arm's target-without-read-back is expected to differ |
| `e2e-md-icarus-only` | the ALS is disabled, the Icarus retained | as above |
| `e2e-md-no-perturbation` | no perturbation | the no-perturbation reference |
| `e2e-md-stateless` | no ALS and no Icarus | the floor |

**The distinctness rule is general, not per-arm.** After every unit, the
executor compares its state hash against every other unit in the same seed
family: a manipulated arm whose state hash equals the intact arm's is
**INVALID**, with the reason recorded. (F10: `e2e-md` and
`e2e-md-als-shuffled` shared `619ac4b668b1bc4e` — the shuffled arm was a
duplicate of the intact arm, and nothing noticed.)

## 4. The state identity scheme (P3)

One fingerprint function, used by every path, over a canonical projection of
the state: the substrate identity (api version, schema version, snapshot,
pristine hash), the ALS state hash, and the association registry's identity
list. Not a per-path ad-hoc hash.

**Where it is recorded.**

| Record | Fields |
|---|---|
| every unit | `state_fingerprint` at each phase boundary (`phase_a`, `phase_b`, `phase_c`), plus `state_fingerprint_final` |
| every verdict | `state_fingerprint` — the fingerprint of the state the verdict was measured against — and `expected_state_fingerprint` where an expectation exists |
| every gate | `state_fingerprint` of the state the gate evaluated, in the gate's evidence |
| every hand-off | both sides' fingerprints (see §5) |

**The rules.**
1. A verdict without a fingerprint is **INVALID** — it cannot be audited.
2. A fingerprint that changes across a measurement window **without a
   recorded cause** is a **violation**, and the verdict is invalid. (This is
   the M1 contract's R4, generalised.)
3. A fingerprint that changes across a *manipulation* must match the
   manipulation's recorded before/after hashes.

## 5. The gate hand-offs (P4)

**The plan comes from one place.** The gate builds its plan from the
**same frozen preregistration** the executor reads; a plan built in the
gate's code is a defect. (F9 / F11: G7 built
`{"task": {"interrupt_after": None}}` while the executor ran `6`, so G7
validated a configuration the experiment never runs.)

**The hand-off is checked, not assumed.** When the gate suite selects a
decoder in G3 and hands it to G7, the runner must use **the decoder it was
given**. If it loads one instead, the substitution is explicit, recorded,
and the two identities compared. A mismatch **fails closed**. (F9: the
runner overwrote the caller's read-back with the one loaded from the
on-disk `gates.json`, which during a gate run is the *previous* run's
file.)

**The results are structurally uniform.** Every gate returns the same shape:
`detail` a string, `evidence` a dict with the checks. A consumer can read
`result["evidence"]["checks"]` for every gate without a special case. (F12:
G7's `GateResult` had them swapped.)

## 6. The checks I1–I12, concretely

Each is an assertion over the **recorded artefacts**, each fails closed, and
each has a test that names it. The test is the point: a check that cannot
fail is worse than no check.

| # | Check | Assertion over the records | Fails closed when |
|---|---|---|---|
| I1 | `acquisition_observed` | `phase_a.n_encode_events ≥ 1` and `phase_a.encode_cell` is not null and `phase_a.readback_observed_disabled` is true | the acquisition phase recorded no encode, or the read-back was observed **enabled** |
| I2 | `manipulation_applied` | for every arm, `phase_b.applied == phase_b.requested` | a requested manipulation was not applied |
| I3 | `arm_state_distinct` | a manipulated arm's `state_fingerprint` differs from the intact arm's for the same seed family | two arms that must differ share a fingerprint |
| I4 | `verdict_state_identified` | every verdict carries a fingerprint, and it equals the fingerprint of the phase it belongs to | any verdict lacks a fingerprint or disagrees with its phase |
| I5 | `measurement_isolation` | the fingerprint is unchanged across each measurement window, or the change matches a recorded manipulation | a measurement changed the state without a recorded cause |
| I6 | `handoff_identity_matches` | the two sides of each hand-off carry the same identity | the identities differ |
| I7 | `gate_plan_equals_executor_plan` | the gate's plan equals the preregistration's plan, which equals the executor's plan | they differ |
| I8 | `expected_field_canonical` | the expected-class field is present, non-empty, in exactly one representation | it is missing, empty, or present in two forms |
| I9 | `denominator_explicit` | every rate's denominator is the population the preregistration names, and the recorded denominator is in the artefact | a rate's denominator is not the named population |
| I10 | `scope_guards_called` | every scope guard defined by the protocol appears in the analysis's call path | a defined guard has no production caller |
| I11 | `instrument_isolation` | no oracle/peek/instrument is reachable in a production unit; the usage flag is false | an instrument was used without its opt-in |
| I12 | `verdict_provenance` | every verdict's status is derived from its recorded endpoints, and the authoritative package contains the file the verdict names | a status came from anything else, or a named file is outside the package |

**I12's second clause is the provenance condition the review attached to the
18 untracked files:** the authoritative package must contain the file a
verdict names. The exploratory prototype outputs, the scratch probe and the
`audit/` working directory are outside it by construction, and no verdict
may name them.

## 7. Endpoints and the analysis

**The endpoints come from the recorded endpoints.** `md_complete` and its
component endpoints are derived from the unit's own recorded fields, never
from a status flag. (This was already right in v5.1 and stays right.)

**Two views, always.** As the M1 contract established, a metric that can be
improved by exclusion is not an acceptance metric:

* the **capability-level** view — a criterion that was never exercised
  leaves its own denominator, and is counted separately;
* the **end-to-end** view — a run counts as a success only if every
  criterion was met in it; a run missing a prerequisite, never reaching a
  criterion, or raising stays in the denominator and is **not** a success.

Both are reported. Neither can be mistaken for the other.

**The expected-class field has one name and one representation**, asserted
non-empty before any scoring (I8), and the analysis's confusion matrix is
scored over the **executed** set while the screen's rates are taken from the
package's **population** denominators, each recorded explicitly (I9).

## 8. What the preregistration must contain

Frozen before the freeze manifest and before any execution authorization:

1. the constants: the acquisition budget (from the calibration), the cue
   set, the delay, the thresholds, the perturbation schedule;
2. the seed bands, disjoint from the Icarus protocol base, the G2/G3 VAL
   space and the M1 demonstration base — with the collision check;
3. the arm list and the **expected class** per cell, in one canonical
   field;
4. the **plan** — the single plan the gate and the executor both read;
5. the planned analysis, including the denominators;
6. the **planned checks** I1–I12, by name, with their fail-closed
   behaviour;
7. the **calibration record** — the pre-execution calibration that
   established the acquisition budget, with its seeds and its outcome;
8. the git commit the package is frozen at, and the manifest of pinned
   files, hashed by content.

## 9. The construction plan

**Build order** — each step's tests come with it, and the checks are
written *as* the implementation, not as a review afterwards:

| # | Build | Pinned by |
|---|---|---|
| 1 | the state-fingerprint function and its per-path callers | I4, I5 |
| 2 | the observed-acquisition extraction (read the run, not the config) and the calibration | I1 |
| 3 | the donor construction, verification and fail-closed refusal | I2 |
| 4 | the distinctness comparison across the arm family | I3 |
| 5 | the single-plan mechanism (one preregistered plan, two readers) | I7 |
| 6 | the hand-off identity assertions and the uniform gate result | I6, F12 |
| 7 | the canonical expected-class field and the explicit denominators | I8, I9 |
| 8 | the scope-guard call path and the instrument isolation | I10, I11 |
| 9 | the verdict provenance and the package-membership check | I12 |
| 10 | the two-view aggregate | the M1 contract's existing rules, carried over |

**The mutation ledger's method** (upgraded after the artefact incident):
a **faithful** scratch tree — the `results/` and `data/` trees junctioned
to the originals, so the package build sees exactly what it sees in the
real tree — **plus a control run** with no mutation, so every mutant's
evidence is the difference from the control.

**The independent review's focus**, which is different from the previous
reviews': not "is the code correct" but "can each check fail, and does the
execution's own record carry the evidence each claim needs". A check that
cannot fail must be treated as absent.

## 9a. Where the implementation lives

The contract is `src/m1/v6_contract.py`, the production execution path is
`scripts/v6_executor.py`, the CLI that refuses to run without an
authorization is `scripts/v6_execute.py`, and the tests and the mutation
check are `tests/test_m1_v6_contract.py` and
`scripts/mutation_check_v6_contract.py`. What is implemented, what the
implementation found when it ran, and what is not implemented are recorded
in `docs/M1_STAGE3_V6_IMPLEMENTATION_STATUS.md`.

---

## 10. What this design does not do

* It does not authorise anything: no freeze, no preregistration, no
  execution.
* It does not change the v5.1 package, its historical execution or its
  recorded results.
* It does not claim Level 2. Neither the v5.1 narrowing nor the M1 grid
  satisfies Level 2's broader evidence requirements; V6 is a step toward
  the foundation Level 2 needs, not the achievement of it.
* It does not settle the scientific content — the arms' hypotheses, the
  thresholds and what V6 may conclude — which remains the owner's decision
  and is marked as such throughout.
