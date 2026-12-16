# NEXT-1 Capacity Characterisation — C8 Correction Summary

**Scope:** one targeted correction. The C7 review found that the C7 regression
test guarding the junction helper read the **wrong file**. No path-resolution
design, no signer ordering, no fingerprint, no C5 signature architecture and no
protocol change.

**Status:** submitted for review. The guard now reads the module that defines
the helper it protects, and the guard itself is proven able to fail.

| Artefact | Identity |
|---|---|
| The C7 test module (the only file C8 changes) | SHA-256 `66cfad8a3465867e6e80a4ab025093dd54c81292f9cc0441d85100c1570b3e55` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `c5963acbcaf6fd15f2fc9c4fc497502ce1ebeaa4ca0dce6bc2663195365cdc9d` — **unchanged by C8** |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `ec98847b2110db5707ed95ced40f1e76dad516ea54a01dcaa2a9da8224d49116` — **unchanged by C8** |
| Live C8 probe | `docs/SIR_NEXT1_CAPACITY_C8_PROBE.json` |

---

## 0. The defect, in the reviewer's terms

`test_no_test_in_the_suite_skips()` read:

```python
tests/test_sir_next1_capacity_c6_authority.py
```

It inspected the **C6** helper. The helper the C7 junction tests actually call
is defined in:

```python
tests/test_sir_next1_capacity_c7_authority.py
```

**A GUARD THAT READS A DIFFERENT FILE PROVES NOTHING ABOUT THE HELPER THE
TESTS RELY ON.** The C7 helper could have been changed back to `pytest.skip`
and the evidence would still have reported success.

**THE IMPLEMENTATION WAS NEVER THE PROBLEM.** The C7 helper already called
`pytest.fail` (line 114) and the C7 junction test already asserted that the
junction really resolves into the repository. The C7 review confirmed both at
source level. **WHAT WAS WRONG WAS THE EVIDENCE, NOT THE BEHAVIOUR** — which
is the same distinction the C7 review drew, and the same one this correction
draws.

### A correction to my own C7 claim

**MY C7 SUMMARY SAID "a TEST ASSERTS **BY SOURCE** THAT THE HELPER CANNOT
SKIP", WITHOUT SAYING WHICH HELPER.** It was true of the **C6** helper and
false of the **C7** one. The claim as written was misleading, and it is
withdrawn and corrected in place below.

---

## 1. The guard now reads **its own module's** helper

The extraction is by **name**, from **this file**:

```python
def _the_junction_helper_source(the_source):
    the_marker = "def _a_junction_into_the_repository"
    assert the_marker in the_source, (
        "the junction helper is not defined in this module")
    ...
```

**IF THE HELPER IS NOT IN THE MODULE BEING READ, THE GUARD SAYS SO.** A guard
that silently finds nothing would pass vacuously — the very failure mode this
whole correction exists to eliminate.

### The C6 helper is **still** guarded

The C6 suite has its own live junction helper. The old guard read that file,
so **removing that read would have lost coverage**. The C8 guard reads
**both**:

| The live helper | Guarded by reading |
|---|---|
| the C7 helper, in `test_sir_next1_capacity_c7_authority.py` | **its own module** |
| the C6 helper, in `test_sir_next1_capacity_c6_authority.py` | that module |

**COVERAGE WAS WIDENED, NOT NARROWED.** The C6 read was never the point; it
was the *only* thing being read.

---

## 2. The guard is proven able to FAIL

**A GUARD THAT CANNOT DETECT THE DEFECT IT EXISTS TO DETECT ESTABLISHES
NOTHING.** The assertions are now a function, `_the_helper_cannot_skip()`, so
two tests can drive it:

### The synthetic proof

`test_the_skip_guard_would_catch_a_reintroduced_skip()` feeds the guard a
**synthetic** helper that skips and requires the guard to **reject** it.

**THE SYNTHETIC SOURCE IS USED DELIBERATELY.** An earlier version of this test
mutated the live file, and that version was **wrong**: it failed for the wrong
reason when the live helper was already broken, because there was no
`pytest.fail` left to mutate. **A TEST THAT PROVES A POINT BY MUTATING THE
THING IT IS TESTING PROVES NOTHING WHEN THAT THING IS ALREADY BROKEN.** The
synthetic source is independent of how this file happens to look right now.

### The in-file regression

`test_the_skip_guard_would_catch_a_reintroduced_skip_in_this_file()` replaces
the helper's `pytest.fail` with `pytest.skip` **in a copy of this file** and
requires the guard to reject that copy.

**THIS IS THE REGRESSION CHECK FOR THE C7 DEFECT: IF THE C7 HELPER WERE
CHANGED BACK TO SKIPPING, THIS TEST FAILS.**

---

## 3. The guards can see their defects

Each live helper was changed back to `pytest.skip` in turn and the suite
re-run:

| the reintroduced defect | the test that failed |
|---|---|
| the **C7** helper skips again | `test_no_test_in_the_suite_skips` |
| the **C6** helper skips again | `test_no_test_in_the_suite_skips` |

**BOTH LIVE HELPERS ARE NOW GUARDED.** Under C7 the C7 helper was not guarded
at all, and the C6 helper was guarded only as a side effect of reading the
wrong file. Both were then restored.

### The junction tests themselves did **not** skip

With the C7 helper skipping, the junction tests were run with `-rs`. **They
did not skip on this machine, because a junction *can* be created here, so the
skip branch is unreachable.**

**THAT IS EXACTLY WHY THE GUARD MUST BE BY SOURCE.** A test that depends on
the environment cannot certify the helper on every machine — the very machine
where a junction cannot be made is the one where the skip would fire. The
guard test **failed**, so the suite reported a failure rather than a passing
verification it did not establish.

---

## 4. The test counts

**THE C7 SUITE GREW BY TWO TESTS** (the synthetic guard proof and the in-file
regression check), so the totals move from 365 to **367 NEXT-1 tests**, and
from 197 to **199 capacity tests** — C1 28, C2 62, C3 30, C4 21, C5 23, C6 19,
C7 16.

**THESE COUNTS WERE MADE STALE BY C9**, WHICH ADDED TWO MORE TESTS TO THE C7
SUITE (THE SYNTHETIC DUPLICATE-DEFINITION PROOF AND THE LIVE UNIQUENESS
ASSERTION). **THE CURRENT TOTALS ARE 369 NEXT-1 TESTS AND 201 CAPACITY TESTS
— C7 18.** SEE THE C9 SUMMARY.

**THE C7 SUMMARY's COUNTS WERE CORRECTED IN PLACE**, because they were made
stale by this correction rather than being wrong when written.

---

## 5. What did not change

- The enforcement module (`sir_next1_capacity_authority.py`) — **untouched**.
- The signing utility — **untouched**.
- The C7 path-resolution design, the fail-closed semantics, the signer
  ordering, the fingerprint, the C5 signature architecture — **all untouched**.
- The C7 junction helper's implementation — it already called `pytest.fail`.
- The C7 junction-creation and resolved-target assertions — **mandatory, as
  they were**.
- Protocol R5, Icarus and ALS — **untouched**.
- The approver keypair — **unchanged**; the record was **not** re-signed.

---

## 6. Governance state

| Item | State |
|---|---|
| Protocol R5 | APPROVED, unchanged |
| C7 path-resolution correction | PASS (review) — unchanged |
| C7 signer ordering and output-path checks | PASS (review) — unchanged |
| C7 mandatory junction implementation | Source-level PASS (review) — unchanged |
| **C7 test proving its own helper cannot skip** | **Closed — the guard reads its own module, and the guard is proven able to fail** |
| C8 overall | Submitted for review |
| Successor protocol approval | Not issued |
| Capacity authority | Not issued |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Grants | 0 |

**THE TRANSITION REMAINS BLOCKED.** R5 still pins
`c01d736a2388b55a015b6cf8cd952261bb45de41`, which predates the enforcement
module, so the gate refuses every capacity authority. Even after C8 is
cleared, a successor protocol and a corresponding signed approved-binding
record will be required before capacity authority can be considered.
**C8 does not resolve that.**

**A WORKING GATE IS NOT AN ISSUED AUTHORITY.**
