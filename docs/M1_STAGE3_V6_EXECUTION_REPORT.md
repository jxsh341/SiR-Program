# V6 EXECUTION REPORT — the preregistered experiment, run once, analysed as frozen

**Outcome: POSITIVE — the preregistered decision rule returned `demonstrated` (8/8 on the primary arm).**

This is an experimental result, not a validation claim. It was produced by executing the
frozen twelfth package unchanged, under an external owner authorization, and by applying
the preregistered analysis and decision rules with no post-hoc modification.

## 1. Identity

| | |
|---|---|
| Protocol | M1-STAGE3-V6, version 6.0.0 |
| Manifest | `0f0943d1564e50c9e62cb147a2fe2415e6d4568a14dc9eed9ef6e99976531b53` |
| D7 | CLOSED — PASS (2026-11-22), authorship-independence qualification preserved |
| D8 | GRANTED by the owner in writing: "authorize and execute" (2026-11-22) |
| Authorization record | `authorization/v6_execution_authorization_2026-11-22.json` |
| Authorization record sha256 | `287ef9802c416cb2d645343bccb99afb662e6f271b3e5831b527fff00964b7db` |
| Execution date | 2026-11-22 |
| Execution record | `results/m1_stage3_v6/execution/EXECUTION_RECORD.json` |
| Read-back identity | `08a9d2a70b2855ddbd19047343c82a01c29aaf6315a71f2f216111a70dee2c13` |
| Substrate / checkpoint | the pinned versions, verified before the first unit and again after the last |

Before execution, every hash the authorization record binds was recomputed from disk and
matched, and the entry point's own `_authorized()` gate accepted the record. After
execution, `freeze-check` still reports `V6 FREEZE_INTACT=True` (42 pins, 0 mismatched)
and `V5 FREEZE_INTACT=True` (94 pins). The frozen package was not edited.

## 2. What ran

**32 units: four arms × eight distinct codebook-cell replicates**, on the real substrate
and checkpoint, `window_hops=2`, followed by the preregistered analysis.

| arm | role | replicates |
|---|---|---|
| `intact` | control: the read-back must return the ENCODED cell | 8 |
| `shuffled` | primary: the read-back must return the INSTALLED DONOR's cell | 8 |
| `blanked` | read-back against a blank state: NO_CONTENT expected | 8 |
| `no-als` | no read-back exists: NO_CONTENT expected | 8 |

**Seeds.** The exact preregistered assignments were consumed: band start 10,500,000,
step 10,000, eight distinct seed bases (10,500,000 … 10,570,000). All 32 units match the
frozen seed and cell assignments — verified per unit, not sampled — and are recorded in
`results/m1_stage3_v6/execution/seed_consumption.json`. Arm order was randomised within
each replicate, seeded from the band, and the order used is recorded in
`units.json:arm_order`.

## 3. Integrity of the run

- **Set-level integrity: `all_passed: true`**, twelve checks. I3 (`arm_state_distinct`)
  is **PASS**: "4 arms carry distinct states at the checkpoint".
- Per unit, I3 is `NOT_EVALUATED` by construction: distinctness is a SET-level property
  and is decided on the set, so it is reported per unit as pending and decided in the
  set-level report that travels with the units.
- I5 (`measurement_isolation`) is `NOT_EVALUATED` on the eight **no-als** units only:
  "the no-ALS arm has no measurement window: there is no read-back to isolate".
- **Zero invalidated units** out of 32. The analysis's own rule applies: a pending check
  is REPORTED, not counted; only a FAILING check invalidates a unit.
- Every unit's read-back identity matched the protocol's, and every unit's plan hash
  matched the gate's certified plan hash (I6 and I7 held on the real records, not only on
  synthetic ones).

## 4. Result

Primary endpoint `content_follows_installed`, primary arm **shuffled**, decision view
**end_to_end**, exact one-sided binomial against the preregistered chance rate 1/14,
α = 0.01, with the 6-of-8 count convention.

| arm | end-to-end | capability-level | p (one-sided) | Wilson 95% |
|---|---|---|---|---|
| **shuffled (primary)** | **8/8 — DEMONSTRATED** | **8/8 — DEMONSTRATED** | **6.77603615458712e-10** | **[0.6756, 1.0]** |
| intact (control) | 8/8 | 8/8 | 6.776e-10 | [0.6756, 1.0] |
| blanked | 8/8 | 8/8 | 6.776e-10 | [0.6756, 1.0] |
| no-als | 0/8 — NOT_DEMONSTRATED | 0/0 (the criterion was not exercised) | 1.0 | — |

Both decision views agree on the branch, and the report records why their denominators
differ. 32 records, 32 executed, 0 invalidated.

**Reading the no-als row correctly.** The no-ALS arm behaved as the protocol requires:
its expected class was NO_CONTENT and no read-back content was returned in any of its
eight units. Its end-to-end composite is 0/8 because that composite requires every
criterion to be DEMONSTRATED, and on an arm with no read-back the read-back criteria were
never exercised — the capability-level denominator excludes all eight with the recorded
reason "the criterion was not exercised". This is the analysis reporting an arm that
cannot exercise a read-back, not a failed manipulation and not an invalidated unit.

## 5. The preregistered conclusion, in its own words

Branch `demonstrated`, conclusion key `positive`. The protocol's permitted statement is:

> Under the V6 configuration, the ALS read-back returned the installed donor's cell in
> 8/8 distinct codebook cells, while the intact arm returned the encoded cell in 8/8.
> The read-back therefore tracked the ALS's content rather than the world.

The same preregistration requires these to travel with it: checks I1–I12 ran on every
unit and their outcomes are reported with the results, including any unit they
invalidated; the frozen package and this run's artefacts are reported with their hashes;
and neither branch establishes Level 2 — V6 contributes evidence toward the foundation
Level 2 needs.

**What this result does NOT establish** (the preregistration's own prohibitions, kept):

- that the memory generalises beyond the trained checkpoint and the frozen 14-cell codebook;
- that the content drives task performance beyond the endpoints measured;
- that the memory is **necessary** for the task — that is a secondary endpoint's claim,
  and the secondary endpoints here are **descriptive only**, not corrected for multiplicity
  and not the claim;
- anything about Level 2, M1 qualification, general reasoning or general intelligence.

One chance-related caution, in the protocol's own spirit: the primary arm's eight donor
cells were all correctly returned, and the exact p-value is computed against the frozen
1/14 chance rate. The result speaks to content-following under this configuration, not to
the breadth of SiR's cognition.

## 6. What was not changed

No edit to the frozen package, the preregistration, the seed assignments, the
experimental design, the analysis or the acceptance criteria. No second run, no
re-execution of any unit, no post-hoc selection of units or seeds, and no further
validation cycle was started because of the outcome.

One unpinned safeguard expectation was updated **after** execution and is recorded here
rather than slipped past: `scripts/verify_safeguard_consistency.py` expected 13
authorization records and **fired** when the owner-granted V6 record made it 14. Its
expectation is now a named constant, `EXPECTED_AUTHORIZATION_RECORDS = 14`, with the
grant named in a comment. The sentinel was then shown still to work: adding an ungranted
probe record makes it FAIL at 15, and removing that probe restores PASS at 14. The
verifier is pinned in neither manifest.

## 7. Artefacts and hashes

All in `results/m1_stage3_v6/execution/`:

| artefact | sha256 (first 20) |
|---|---|
| `units.json` (32 unit records, raw) | `cc08068e8fee9bd7ba0f…` |
| `integrity_report.json` (set-level, 12 checks) | `26bd1a6d8546d4e4ae08…` |
| `analysis.json` (the preregistered analysis output) | `6fa4d57d4eb8b12ef669…` |
| `seed_consumption.json` (per-unit seeds, cells, outcomes) | `160b6507ae3083b69132…` |
| `execution_log.txt` (the raw execution log) | `a780d9e7635886cb08b4…` |
| `EXECUTION_RECORD.json` (identity, environment, decision, hashes) | see the file itself |

Full hashes live in `EXECUTION_RECORD.json`, which also records the git HEAD and Python
version at execution. An off-repository preservation copy, with a git bundle and a
checksum manifest, is at `C:/Users/user/backups/sir-v6-execution-2026-11-22/`.

## 8. Where this leaves the programme

V5.1 remains closed and immutable. V6's twelfth package remains frozen and is now also
**executed**, with its result preserved. D7 is closed with its qualification attached;
D8 is granted and discharged by this run.

The next questions are scientific rather than procedural: what content-following under
this configuration implies for SiR's memory and substrate participation, and how it
transfers to external reasoning evaluations. Those are new work, not a reason to re-open
the validation that made this run interpretable.
