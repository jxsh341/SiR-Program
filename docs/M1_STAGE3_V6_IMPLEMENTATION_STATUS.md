# V6 — implementation status

**What this is.** The state of the V6 implementation against the design in
`docs/M1_STAGE3_V6_PROTOCOL_DESIGN.md` and the requirements in
`docs/M1_STAGE3_V6_PROTOCOL_REQUIREMENTS.md`.

**What it is not.** An authorization, a preregistration, a freeze or an
execution. `scripts/v6_execute.py` refuses to run without an authorization
record, so "V6 has not been executed" is a property of the code, not a
promise.

---

## 1. What is implemented

| # | The reviewer's step | Where | State |
|---|---|---|---|
| 1 | the shared plan and the phase-execution contract | `src/m1/v6_contract.py` (`V6Plan`, `PhaseRecord`, `PHASE_FIELDS`) | **done** |
| 2 | acquisition, donor and distinctness enforcement | `scripts/v6_executor.py` (the three phases, `build_donor`, `build_blank_donor`), `src/m1/v6_contract.py` (`verify_donor`, I1–I3) | **done** |
| 3 | shared state fingerprinting and verdict binding | `src/m1/v6_contract.py` (`state_fingerprint`, I4–I5) | **done** |
| 4 | gate hand-off identity checks and uniform results | `src/m1/v6_contract.py` (I6, `GateResult`, `check_gate_result_uniform`, I7) | **done in the contract**; the G2/G3 path's own remediation is outstanding — see §3 |
| 5 | I1–I12 and their mutation tests | `src/m1/v6_contract.py` (`CHECK_FUNCTIONS`, `run_integrity_checks`), `tests/test_m1_v6_contract.py`, `scripts/mutation_check_v6_contract.py` | **done** |

### The principle the implementation holds to

**The checks inspect the ACTUAL production execution.** The unit of
evidence in the test suite is a REAL unit, executed by the production
executor (`scripts/v6_executor.py`) against the REAL substrate — the
trained ALS checkpoint, bound by hash, with the frozen G3 decoder. There
is no test-only representation of a V6 run: the tests take the artefacts
that execution produced, break exactly one thing in them, and assert that
the corresponding check notices.

Three consequences worth naming:

* **The acquisition is observed, not declared.** `n_encode_events` is
  re-derived by the check from the event log — the number of cue
  presentations the substrate actually received — and it is compared with
  the executor's own count. `readback_observed_disabled` is the *absence*
  of a read-back consultation in the acquisition phase, read from the same
  log. A declaration cannot satisfy either.
* **The manipulation is real or the unit fails.** A donor is constructed by
  the real substrate (a fresh ALS, the donor cell's cue, the frozen
  horizon), its identity verified, and it is installed by the substrate's
  own `restore`. A donor that cannot be constructed raises `DonorError`:
  the arm is refused, not quietly continued without the manipulation.
* **The state identity covers what the manipulation changes.** The
  fingerprint is the M1 contract's substrate fingerprint (weights,
  association registry, learning configuration) **plus the ALS's own
  runtime-state digest** — the substrate's own hash of the state the
  read-back is taken from. The first implementation of this fingerprint
  was blind to the runtime state, and it reported the intact arm and the
  shuffled arm as the *same* state, which is precisely the F10 failure
  mode the distinctness check exists to catch. The defect was found by
  running the shuffled arm, and it is now pinned by
  `test_the_manipulation_changes_the_state_identity`.

## 2. What the implementation found when it ran

Recording these because they are findings, not progress:

1. **The fingerprint was blind to the ALS's runtime state.** Fixed, as
   above; the rule is pinned by a test and by a mutant.
2. **The distinctness check could pass vacuously.** With only the intact
   arm in the unit set, "nothing shares the intact arm's state" is
   trivially true. The check now requires BOTH an intact arm and a
   manipulated arm, and otherwise reports **NOT_EVALUATED** — a pending
   check is never reported as a pass. (A pending check is also why a
   single-unit report is never `all_passed`.)
3. **Four of the eighteen first-round mutants survived.** Each survivor
   was a gap in the TEST SUITE, not in the contract: the tests were
   passing for a reason other than the rule they named. The tests were
   rewritten so that each broken record can trip ONLY the rule it names,
   and the mutation run was repeated.
4. **The verdict provenance needed a rule, not a comparison.** The first
   derivation compared an observed value with an expected *string*
   (`"> 0"`), which could never hold. A derivation now states a RULE
   (`greater_than_zero`, `equals`, `not_equals`, `is_true`, `is_false`),
   the check applies that rule to the recorded values, and the verdict's
   status must agree with the rule's outcome.

## 3. What is NOT implemented

* ~~The G2/G3 path's own remediation~~ — **DONE (2026-11-20).** The
  corrected gate path is `src/m1/g2g3_gate.py`: the read-back is resolved
  from the in-run selection only, the selection carries the identity the
  frozen record lacked, the hand-off's two sides must match, the plan
  comes from the preregistration, and the result is the V6 contract's
  uniform shape. 25 tests over the corrected path and the frozen
  package's own recorded artefacts; 11/11 mutants killed against passing
  controls. The frozen package is unchanged and still carries its
  defects — it is a historical artefact, and its remediation is a
  successor.
* **The V6 gate suite itself.** I6 and I7 are implemented and tested as
  contract rules; the gate that consumes them does not exist yet.
* **The preregistration, the freeze and the seed manifest.** These follow
  the implementation, not the other way round, and they need the owner's
  scientific decisions first.
* **The calibration** that establishes the acquisition budget. The plan
  REQUIRES a budget and refuses to execute without one
  (`V6Plan.validate`), and the executor refuses a budget that would push
  the read-back past the frozen horizon — but the calibration itself has
  not been run, because it belongs to the preregistration.

## 4. The boundary, stated as code

```text
$ python scripts/v6_execute.py --authorization results/nothing.json \
      --plan results/nothing.json --out-dir results/v6
REFUSED: no authorization record at results\nothing.json. V6 is not
authorized to execute.
```

The M1 candidate configuration is untouched by all of this: the executor
uses the substrate's own `WINDOW_HOPS_LEG1` constant rather than a
literal, and D2 remains the owner's unsigned decision.
