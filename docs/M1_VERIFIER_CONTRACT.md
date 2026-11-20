# The M1 verifier contract

**Status:** settled and enforced (2026-11-20). Implementation:
`src/m1/verifier_contract.py`; enforcement on the production path:
`scripts/m1_repeatability.py`; tests: `tests/test_m1_verifier_contract.py`;
mutation proof: `scripts/mutation_check_verifier_contract.py`.

This document states the rules that govern how a capability verifier may
interact with the substrate it measures. It exists because the M1
verification process was found to be an *experimental intervention* in
disguise, and the rules are the fix.

---

## 1. Why this exists

The M1 loop runs six capability verifiers in sequence, and each verifier
may run an *arrangement* — setup steps that change the substrate — before
it measures. When two verifiers both arranged the same state, the second
arrangement silently **modified the experimental condition between the two
measurements**.

Concretely: `verify_learning` acquired the Icarus association, and
`verify_coordination` acquired **the same association again**. The
redundant acquisition cost two things:

1. the learning verdict and the coordination verdict were taken on
   **different substrate states**, so the coordination verdict was not a
   measurement of the same learned substrate the learning verdict was; and
2. at dose 40 under the leg-2 arm, that redundant acquisition — *alone* —
   exceeded the substrate's per-trial spike budget and cost two cells
   their coordination capability.

The second cost was what made the failure look like a scientific limit of
the learning mechanism. It was not: the mechanism reaches 214–220 Hz at
dose 40 with all six capabilities held. **The verifier had become an
additional experimental intervention**, and the stability boundary was its
doing.

The contract makes that impossible to do by accident.

---

## 2. The five rules

| Rule | Statement |
|---|---|
| **R1 — state ownership** | Every capability declares the state it **produces** (`owns`), the state it must **create** if absent (`establishes`), and the state it merely **consumes** (`requires`). A capability that consumes state it does not own must not create it. |
| **R2 — reuse when present, acquire only when absent** | A capability resolves each required state through a handler: first a read-only **probe** (is it there?), and only if it is absent, and only if the contract permits acquisition (`may_acquire`), an **acquisition**. The decision is made by the enforcer, not hidden inside a closure. |
| **R3 — the branch is recorded, not assumed** | Every resolution records which branch was taken — `reused`, `acquired`, or `absent_not_acquirable` — together with the probe's own result and the substrate's acquisition record. |
| **R4 — measurement isolation** | The experimental state must not change between the start and the end of a measurement except through a **declared transition** (an acquisition, or a checkpoint restore). The state is fingerprinted before and after each measurement; an unexplained change is a recorded violation, not a silent one. |
| **R5 — the verdict is tied to a state identity** | Every capability's evidence carries the fingerprint of the substrate state it was measured against, so a reader can establish **which** substrate state each verdict belongs to. |
| **R6 — presence is not ownership** | The state a capability owns is the association **this run established**, identified by its id — not merely "an association the substrate holds for this cue". The characterized substrate ships with **innate** associations for the location cues (that is where the innate readout comes from), so a presence-only probe would report the owned state as already present, and the owner would reuse an innate association instead of establishing its own: the run would measure a substrate it never changed. |

A capability whose required state is absent and which is **not** permitted
to create it is **NOT EVALUATED** — not failed. It leaves the denominator
rather than counting as a negative observation.

**And both views are reported, because the end-to-end metric must not let a
missing prerequisite disappear.** The capability-level rule above is right
for diagnostic reporting ("this capability was never exercised here") and
wrong for an acceptance metric: a system must not be able to look more
capable because difficult cases were excluded. So the end-to-end view
counts a run as a success only if **every** capability was demonstrated in
it — a run with a missing prerequisite, a run that never reached a
capability, and a run that raised all stay in the denominator and are not
successes. The rule lives with the contract (`end_to_end_view` in
`src/m1/verifier_contract.py`), not in the reporting code, and it is
mutation-proven (`end_to_end_accepts_a_missing_prerequisite`).

---

## 3. The canonical M1 contracts

| Capability | owns | establishes | requires | may acquire |
|---|---|---|---|---|
| `memory_across_tasks` | `als_memory` | — | — | no |
| `multi_step_reasoning` | — | — | — | no |
| `goal_directed_planning` | — | — | — | no |
| `learning_and_adaptation` | `icarus_association:<cue>` | `icarus_association:<cue>` | — | **yes** |
| `continuity_and_recovery` | — | — | `icarus_association:<cue>` | no |
| `coordination` | — | — | `icarus_association:<cue>` | no |

The association is **owned by the learning capability**. The continuity and
coordination capabilities *consume* it: they measure what the learned state
does, they do not create it. This is the rule whose absence allowed the
redundant acquisition.

### The state is identified by an association id

Under R6, "the Icarus association for cue X" means *the association with id
Y that this run established*, and it is present only if the substrate still
holds an association whose id is in the run's established set. The ids are
read from the substrate through the adapter's own read-only retrieval APIs
(`retrieve_location` / `present_cue`), and the established set comes from
the contract's own ledger.

This is not a detail: the first implementation of the contract used a
presence-only probe, and the consequence was visible immediately — the
learning capability "reused" an innate association, never acquired, and
the run produced a 0.0 Hz readout and a NOT-DEMONSTRATED learning verdict
while the contract reported **zero violations**. The contract was working
exactly as specified; the specification was wrong. The rule that caught it
is now pinned by
`test_an_INNATE_association_is_not_the_state_this_run_owns`, and by the
mutation `ownership_by_association_id_dropped`.

---

## 4. The mechanism

```
resolve(capability, handlers)
    for each state the capability needs:
        present = probe(loop)                    # read-only FACT
        if present:            action = "reused"              # substrate untouched
        elif not may_acquire:  action = "absent_not_acquirable" + violation
        elif no handler:       action = "absent_not_acquirable" + violation
        else:                  action = "acquired"            # owner only

begin_measurement(capability) -> fingerprint the substrate state
    ... the verifier runs ...
end_measurement(capability)   -> fingerprint again
    changed and unexplained  -> recorded isolation violation
```

The enforcer **instruments** the adapter: every acquisition is recorded
(append-only, attributed to the capability that was running) and every
restore is recorded as a declared transition. The instrumentation is
additive and composes with the harness's own mechanism instrumentation
rather than replacing it.

### The state fingerprint

The fingerprint covers the substrate's own **weight hash**, its
**association registry** and its **learning configuration** — the
experimental condition. It deliberately does **not** cover runtime
bookkeeping (trial counters, body state): a read-only probe advances those,
and including them would make the isolation detector fire on every
measurement. This is verified on the real substrate, not assumed —
`test_a_read_only_probe_does_not_change_the_fingerprint` drives the real
Icarus substrate and asserts the fingerprint is unchanged by a read-only
probe, and `test_an_acquisition_changes_the_fingerprint_on_the_real_substrate`
asserts it *does* change after an acquisition.

The weight hash is the substrate's **own** function
(`fly.training.weight_matrix_hash`), not a restatement: a second
implementation would drift from the one the substrate uses for its own
integrity checks.

---

## 5. What the evidence carries

Each run's artefact carries `substrate_evidence.verifier_contract`:

* `contracts` — each capability's declared ownership and permissions;
* `resolutions` — every state resolution: the key, whether it was present,
  the branch taken, the probe that decided it, the association ids the
  substrate currently holds for the cue, the ids this run established, and
  the substrate's own acquisition record;
* `measurements` — for every capability: the state fingerprint **before**
  and **after**, whether the state changed, whether the change was
  explained, and how many acquisitions and transitions occurred inside the
  window;
* `acquisitions` — every acquisition, append-only, attributed to the
  capability that was running;
* `transitions` — every declared transition (e.g. a checkpoint restore);
* `violations` — every contract violation, with its kind.

A reader can therefore answer, for any verdict: *which state did it
require, was that state reused or acquired, which substrate state was the
verdict measured against, and did anything change the substrate while the
verdict was being taken?*

---

## 6. Verification

The regression suite is proven **non-vacuous by mutation**:
`scripts/mutation_check_verifier_contract.py` reverts each rule, one at a
time, in a scratch copy of the module, and runs the corresponding test
against the mutant through the production import path. A rule whose mutant
survives is a finding about the test suite.

Current state: **8/8 mutants killed** — reuse, `may_acquire`, isolation,
append-only ledger, fingerprint coverage, not-evaluated reporting,
ownership-by-association-id, and acquisition attribution are each pinned by
a test that fails when the rule is reverted.

The tests use a deterministic double for the rules, plus two tests on the
**real** substrate for the two properties a double cannot establish.

---

## 6.1 The demonstration on the REAL substrate

The contract was exercised on the real ALS and Icarus substrates, on the
decisive cells of the window grid (the same configurations, the same seed
bases, as the grid in `docs/M1_REPEATABILITY_REPORT.md`):

| Cell | readout (Hz) | capabilities | learning | continuity | coordination | violations |
|---|---:|---:|---|---|---|---:|
| L_C/w2/dose20/seed0 | 99.0 | 6/6 | acquired | reused | reused | 0 |
| L_D/w1/dose20/seed0 | 27.0 | 5/6 | acquired | reused | reused | 0 |
| L_D/w2/dose40/seed0 | 220.0 | 6/6 | acquired | reused | reused | 0 |
| L_D/w2/dose40/seed1 | 214.0 | 6/6 | acquired | reused | reused | 0 |

Every cell: the learning capability **established** the association, the
continuity capability **reused** it after the restore, the coordination
capability **reused** it, and the contract recorded **zero violations**.
The readouts reproduce the committed numbers exactly (99.0 and 27.0 Hz),
and `L_D/w2/dose40` -- the cell whose redundant acquisition previously
exceeded the substrate's spike budget -- now completes with all six
capabilities at 220.0 Hz.

The state-identity chain for each run shows what the contract is for. In
the L_C/w2 cell:

```
memory_across_tasks      before=18b9d9a90e8f  after=18b9d9a90e8f
learning_and_adaptation  before=18b9d9a90e8f  after=61840ec617b7   (1 acquisition)
continuity_and_recovery  before=61840ec617b7  after=61840ec617b7   (1 restore)
coordination             before=61840ec617b7  after=61840ec617b7
```

The learning verdict and the coordination verdict were measured on the
**same** substrate state (61840ec617b7), the restore returned exactly that
state, and the run performed **one** acquisition in total. That is the
property the redundant acquisition destroyed.

The full 16-cell grid under the contract is the natural next run; the four
cells here are the decisive ones (the control, the arm, and the two that
the stability guard had rejected).

## 7. What this is NOT

* This is **not a protocol change.** No preregistration, acceptance
  criterion, seed space, version constant or frozen artefact is touched.
  The 94 v5.1 pins are intact and the safeguards pass.
* It is **not a claim that the M1 grid is preregistered.** The grid remains
  a demonstration; adopting the extended acquisition arm
  (`window_hops=2`) into a frozen protocol is a **separate, explicit
  protocol decision** that has not been made.
* The contract governs the **verification process**, not the science: it
  makes the interaction between a verifier and its substrate explicit. It
  does not change any threshold, any criterion, or the substrate.

---

## 8. The open protocol decision (the owner's)

Two things remain, and both are protocol decisions rather than engineering:

1. **Adopt `window_hops=2` into a frozen protocol?** The extended
   acquisition mechanism is demonstrated and its mechanism is measured on
   the M1 path, but the protocol that will carry it forward has not been
   written. The decision must preserve the distinction between the
   historical window-1 experiments and the new arm.
2. **Review the remaining verifier contracts.** This contract settles the
   M1 loop's six capabilities. The G2/G3 and V5.1 runners have their own
   verification paths and have **not** been audited against these rules;
   the same class of defect (a verifier that modifies the state it
   measures) would be worth checking there before the next protocol is
   frozen.
