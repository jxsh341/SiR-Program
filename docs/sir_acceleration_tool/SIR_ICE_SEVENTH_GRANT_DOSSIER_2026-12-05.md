# THE SEVENTH GRANT: WHAT THE OWNER IS BEING ASKED TO SIGN, AND WHY

**Date:** 2026-12-05
**THE KIND OF EVIDENCE THIS IS:** OPERATIONAL AND ENGINEERING EVIDENCE. **Nothing here is a finding about cognition.**
**Why this document exists:** the sixth grant's scope is fully consumed, the reconciliation it enabled moved the package's digest, and the remaining 144 units need a fresh authorisation. **This is the one-document summary of what the owner is being asked to authorise, what changed, and what did not.**

---

## 1. WHAT THE OWNER IS BEING ASKED TO DO

**ONE ACT: write an explicit grant naming this package's digest, the control package's digest, the config digest, and the 144-unit scope.**

**THE TEMPLATE IS `authorization/templates/sir_integrated_cognitive_experiment_execution_successor_grant_2026-12-05_seventh_TEMPLATE.json`.** It is a **TEMPLATE, NOT A GRANT**: every execution flag is false, its status says `AWAITING THE OWNER'S EXPLICIT GRANT - NOT AUTHORIZED`, and it is filed under `authorization/templates/` because it grants nothing.

**THE DIGESTS THE GRANT MUST NAME:**

| the digest | the value |
|---|---|
| **the package's sha256** | `a96e7b4ee76af65bb5fb52b540bf24e0e6cbaa8bae8661dc73e0f04fc99733f6` |
| **the config digest** | `e9d51b3543008cca5f75214e38154b22f38da9928c3a29625420814068bd393c` |
| **the control package's sha256** | `4affb4fa93f5fc1202f4e953eed15a8b6bafd1d85b2fa551454ce7ca41efb59b` |

**THE PACKAGE BINDS 47 OF 47 LIVE FILES, AND EVERY ONE OF THEM VERIFIES.**

---

## 2. WHY A SEVENTH GRANT IS NEEDED

**THE SIXTH GRANT AUTHORISED THE 96-UNIT EXPERIMENTAL ARM. THAT ARM COMPLETED.**

```
the scope consumed: 96 of 240
the experimental arm: 96 of 96 consumed
the completed units: 96
the failed units: 0
the cells: C0 24, C1 24, C2 24, C3 24
```

**AND THEN THE RECONCILIATION MOVED THE DIGEST.** `scripts/sir_ice_execution_ledger.py`'s `reconcile_to_register_rows` **RETURNS the register's rows as text and does not write them** — because the register is **BOUND**, and writing it while the execution was in flight would have moved the package's digest and invalidated the very grant that authorised the execution. **That is deferred by design, and the execution has now completed, so the reconciliation was performed.** The register's 100 ledger rows are now bound into the record.

**THE OWNER'S STANDING RULE APPLIES: A CHANGE TO AN AUTHORIZATION-BOUND DIGEST MEANS STOP AND NEEDS A FRESH GRANT.** An expired decision window is not permission, and semantic equivalence is not authorisation equivalence. **So the sixth grant is SPENT, not rebound, and the 144 remaining units need a fresh one.**

**THE SIXTH GRANT'S OWN STATUS RECORD SAYS THE SAME THING** about its predecessors: *"the owner's grant of 2026-11-28 does not match the rebuilt package; a fresh explicit grant is required."*

---

## 3. WHAT CHANGED, EXACTLY

**ONE OF THE 47 BOUND FILES MOVED: `docs/SIR_DECISIONS_REGISTER.md`.** The seal reports exactly that one violation, and nothing else:

```
the seal's bound set: 46/47 verify | the MOVED: ['docs/SIR_DECISIONS_REGISTER.md']
the package's bound set: 46/47 verify | the MOVED: ['docs/SIR_DECISIONS_REGISTER.md']
-> the package was rebuilt against the new register, so it now binds 47/47
```

**AND THE CHANGE TO THE REGISTER IS ADDITIVE: it RECORDS what the execution did.** It does not change a single executed unit's outcome, a single artefact, a single bound code path, or a single scientific parameter. **The 96 completed units ran under the same bound code and produced the same artefacts.**

**THE READINESS REVIEW STILL PASSES 39 OF 39**, including the implementation and substrate test suites, and both external repositories remain untouched.

---

## 4. TWO LEDGER DEFECTS WERE FOUND AND REPAIRED — AND BOTH ARE DISCLOSED

**THESE ARE THE MOST IMPORTANT THINGS IN THIS DOCUMENT, BECAUSE THEY WERE FOUND BY THE CONTROL MECHANISM DOING ITS JOB AND THEY ARE NOT COSMETIC.**

| the defect | the cause | the repair |
|---|---|---|
| **the sequence gap** | the 2026-12-03 deduplication correctly removed a duplicate entry but left the sequence numbers un-renumbered | the ledger was re-sequenced and the chain re-hashed; **the artefact hashes, the timestamps and the kinds are untouched** |
| **the genesis form** | the reconciliation wrote `previous_hash: null` while the bound verifier requires the `"0" * 64` form | the chain was rebuilt from the verifier's genesis; **the chain was never broken — it was in a different genesis form** |
| **38 UNRECORDED UNITS** | the v2 driver called the scheduler directly and **bypassed the launcher, which is where the ledger's append lives** | the 38 units were appended using **the launcher's own `record_unit_outcome` — the same code path that should have run** — in the order they completed |

**THE THIRD ONE MATTERS MOST, AND THE WAY IT WAS FOUND MATTERS MOST OF ALL.** Nothing errored: the scope accounting was authoritative and correct, the seal held, and the driver exited cleanly. **The defect was found because someone COUNTED — 58 ledger entries against 96 completed units.** **A count is cheap, so it is now a standing check:** `scripts/sir_ice_ledger_coverage_check.py`, which is **UNBOUND on purpose** (a check that moved the digest it was checking could not be run) and **proven to catch a gap by removing an entry from a copy and watching it fail**.

**THE DISCLOSURES:** `docs/sir_acceleration_tool/SIR_ICE_LEDGER_DEFECT_DISCLOSURE_2026-12-04.md` and `docs/sir_acceleration_tool/SIR_ICE_EXPERIMENTAL_ARM_COMPLETION_AND_LEDGER_DEFECT_2026-12-05.md`.

---

## 5. THE SCOPE: 144 UNITS, NOT 240

**THE 96 PRIMARY UNITS ARE CONSUMED AND MUST NOT BE REPEATED.** The manifest's 240 units split exactly:

- **the 96 PRIMARY units** (C0, C1, C2, C3 at 24 each) — **DONE**;
- **the 144 CONTROL units** — C3's six control arms (`shuffled_response`, `random_channel`, `stateless_substrate`, `pristine_restore`, `ideal_drive`, `misaligned_drive`) at 24 each — **REMAINING**.

**A grant naming 240 would authorise a repetition of 96 units that already carry evidence, and a repeated unit is a silent scope inflation.** The launcher refuses a repeated unit for exactly that reason.

---

## 5b. THE THIRD FINDING: THE ACCEPTANCE INSTRUMENT'S ACCURACY IS WRONG, AND THE REPORTED NULL IS NOT A NULL

**READ THIS BEFORE SIGNING. IT CHANGES WHAT THE GRANT SHOULD COVER.**

**THE INSTRUMENT COMPUTES THE WRONG NUMBER.** `prototypes/sir_ice_harness.py` computed every accuracy as `r["decision"] == r["correct"]` — **comparing the decision against the correctness FLAG instead of the expected CLASS.** On the balanced probe set, **a perfect classifier and a constant classifier both report exactly 0.5** — the majority-class rate. **AND THE REPORTED ACCURACY IS EXACTLY 0.5 IN ALL 96 COMPLETED UNITS, AGAINST A MAJORITY-CLASS RATE OF EXACTLY 0.5.**

**THE NINE OCCURRENCES, IN FIVE FUNCTIONS:** the probe block, and the learning (L1), retention (R3), adaptation (A1/A4) and erasure (A5) endpoints. **39 OF 39 READINESS CHECKS PASSED WITH IT IN PLACE.**

**THE CORRECTED NUMBERS, RECOMPUTED FROM THE RECORDED ROWS — NO RE-RUN NEEDED:**

| the cell | the probe accuracy | the L1 | the A4 | the A5 |
|---|---|---|---|---|
| C0 | 0.5000 → **0.5833** | +0.0000 | −0.1667 | +0.0000 |
| C1 | 0.5000 → **0.4583** | **−0.1198** | −0.0781 | +0.0000 |
| C2 | 0.5000 → **0.5417** | −0.0365 | −0.1198 | +0.0000 |
| **C3** | 0.5000 → **0.7083** | **+0.1337** | **−0.2830** | +0.0000 |

**THE PREREGISTERED INTERACTION I = +0.1667, AGAINST A 0.10 MINIMUM EFFECT.** **THE C3 IS THE ONLY CELL WITH A POSITIVE L1 (8 OF 24 UNITS).** **THE A5's ERASURE CONTRAST IS GENUINELY ZERO UNDER BOTH RULES — A REAL NULL, NOT A BUG ARTEFACT.**

**THE FIX IS PREPARED AND VALIDATED: `ACCEPTANCE_INSTRUMENT_ACCURACY_FIX.diff`.** It applies cleanly, its syntax is valid, and **the patched endpoints reproduce the re-derivation exactly on the real recorded rows.** Applying it moves the package digest — **so it belongs in THIS re-issue, not the next one.**

**THE CONSEQUENCE FOR THE GRANT'S SCOPE, AND IT IS THE ONE DECISION THE OWNER MUST MAKE:**

| the option | the scope | the cost | the trade |
|---|---|---|---|
| **A — grant the 144 control units now, on the UNFIXED instrument** | 144 units | ~124 h | **the controls and the primary units would be measured by two different instruments. The A5's erasure contrast — the control that tests whether the system learned a contingency — would be computed correctly in one arm and wrongly in the other.** **UNACCEPTABLE.** |
| **B — apply the fix, then grant the 144 control units against the FIXED instrument** | 144 units | ~124 h | **the 144 units are measured correctly; the 96 primary units' ENDPOINTS ARE RE-DERIVED from their rows (zero cost, zero re-runs), and the whole 240-unit experiment is analysed by one instrument.** **RECOMMENDED.** |

**THE EXPERIMENT DID NOT RUN WRONG. THE MEASUREMENT WAS WRONG. AND THE FIX COSTS NOTHING BUT A RE-DERIVATION.**

**THE DISCLOSURE: `docs/sir_acceleration_tool/SIR_ICE_ACCEPTANCE_INSTRUMENT_ACCURACY_BUG_2026-12-05.md`.**

---

## 6. WHAT IS **NOT** IN THIS GRANT

**THE COMPILED BACKEND IS NOT IN IT.** The acceleration tool's integration is a **separate, later** change to `ICARUS/fly/api.py` — a bound file — so applying it moves the package digest again and requires its own fresh grant. **The seventh grant's package is the REFERENCE path.**

**THE SEVENTH GRANT IS THEREFORE THE 144 CONTROL UNITS ON THE REFERENCE PATH**, at the run's own measured cost: **264.7 min (C2), 258.8 min (C3), and the control units are C3's**, so roughly **144 units × ~4.3 h / 5 workers ≈ 124 h** with the P-core pinning active.

**THE ACCELERATION SWITCH IS THE CHANGE THAT MAKES THE 144 UNITS CHEAPER** — 3.1–3.6× on the full-length measurement, with the caveat that the concurrent-worker case must be re-measured on the real switch. **The order is the owner's:** grant the 144 control units on the reference path now, or switch first and grant the control units on the compiled path against a package that binds the patched `api.py`.

---

## 7. THE DECISION, IN ONE PLACE

| the option | the cost | the risk |
|---|---|---|
| **A — grant the 144 control units now, on the reference path** | ~124 h | none; the reference path is what the completed 96 used, so the whole 240-unit experiment is on ONE implementation |
| **B — switch first: apply the patch, rebuild the package, then grant the 144 control units on the compiled path** | ~35 h | the control units would run on a different implementation from the primary units — **which the bitwise-equivalence property makes comparable, but which is a different claim than "one implementation throughout"** |

**THE EVIDENCE FOR B EXISTS AND IS STRONG:** the full-length in-harness equivalence proof, the path gate that says which implementation each arm ran, the mutation proof that shows the check can fail, and the interoperability argument that the completed units remain comparable under bitwise identity. **BUT THE FULL-LENGTH PROOF'S FINAL VERDICT IS STILL BEING RUN** (see §8), and **B's real cost is not yet measured under the real concurrency.**

---

## 8. THE PROOF'S STATE AT THE TIME OF WRITING

**THE FULL-LENGTH IN-HARNESS PROOF IS RUNNING**, at the preregistered length (15 acquisition episodes per sequence, 60 sequences per split — which makes the split **exactly** the preregistered `{train: 24, validation: 12, test: 24}`).

**WHAT IS ALREADY VERIFIED, ARM BY ARM:**

| the cell | the reference vs the reference | the compiled vs the compiled | **the reference vs the compiled** |
|---|---|---|---|
| **C0** | identical | identical | **IDENTICAL** |
| **C1** | identical | identical | **IDENTICAL** |
| **C2** | identical | identical | **IDENTICAL** |
| **C3** | — | — | **IDENTICAL** (the first reference against the first compiled) |

**AND THE FULL-LENGTH TIMINGS, ON A HOST RUNNING NOTHING ELSE:**

| the cell | the reference | the compiled | the ratio |
|---|---|---|---|
| C0 | 30.3 / 28.6 min | 8.3 / 8.1 min | **3.59×** |
| C1 | 27.4 / 26.1 min | 8.1 / 8.2 min | **3.28×** |
| C2 | 93.5 / 90.7 min | 26.7 / 28.8 min | **3.32×** |
| C3 | 90.5 min | 29.4 min | **3.08×** |

**THE HOST'S DRIFT IS 12–23× SMALLER THAN THE COMPILED ADVANTAGE ON EVERY CELL**, measured from the two reference arms that bracket the two compiled arms.

**THE REMAINING WORK: two more C3 arms and the mutation proof.** **THE PROOF'S VERDICT IS NOT YET FINAL, AND IT IS NOT CLAIMED TO BE.**
