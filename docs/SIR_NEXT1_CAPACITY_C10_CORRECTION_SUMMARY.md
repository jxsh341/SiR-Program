# NEXT-1 Capacity Characterisation — C10 Correction Summary

**Scope:** one targeted correction. The C9 review found that the AST call
inspection descended into nested scopes, so a `pytest.fail` inside a nested
`def` satisfied the guard although the helper never failed. No path-resolution
design, no signer ordering, no fingerprint, no C5 signature architecture and no
protocol change.

**Status:** submitted for review. The guard now inspects the helper's **own
executable body** only.

| Artefact | Identity |
|---|---|
| The C7 test module (the only file C10 changes) | SHA-256 `5efb9a2f91bd486be48fd26009e4ae2cac7f340b0f02c92326b650e2b82b71e6` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `c5963acbcaf6fd15f2fc9c4fc497502ce1ebeaa4ca0dce6bc2663195365cdc9d` — **unchanged by C10** |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `ec98847b2110db5707ed95ced40f1e76dad516ea54a01dcaa2a9da8224d49116` — **unchanged by C10** |
| Live C10 probe | `docs/SIR_NEXT1_CAPACITY_C10_PROBE.json` |

---

## 0. The bypass — reproduced against the shipped C9 guard

The C9 guard collected calls with:

```python
for the_node in ast.walk(the_node):
```

**`ast.walk` RECURSIVELY DESCENDS INTO NESTED FUNCTION DEFINITIONS.** So
this helper satisfied the C9 guard:

```python
def _a_junction_into_the_repository(tmp_path):
    def unused():
        pytest.fail("This call is never reached")
    return tmp_path
```

The AST found `pytest.fail` inside `unused()`. It found no `pytest.skip`. The
guard therefore accepted a helper that **neither fails nor skips**.

### It was executed against the C9 guard before this correction

**THE C9 GUARD PASSED THE BYPASSED SOURCE**, and the bypassed helper was
**run**: calling it returned a path and neither failed nor skipped.

```
the guard PASSED the bypassed source  <-- THE BYPASS IS REAL
ast.walk finds these pytest calls: ['fail']
-> 'fail' is present, but it is inside unused(), which is NEVER CALLED.
```

**THE IMPLEMENTATION WAS NEVER THE PROBLEM.** The C7 helper already called
`pytest.fail` directly in its own body, and the C9 review confirmed that at
source level. **WHAT WAS WRONG WAS THE EVIDENCE, NOT THE BEHAVIOUR** — the
same distinction the C7, C8 and C9 reviews drew.

---

## 1. The guard inspects the helper's OWN body

`_the_helper_body_nodes()` yields the nodes of the helper's own executable
body and **excludes every node inside a nested function, async-function or
class scope**, including those scopes' own nested nodes.

`_the_helper_calls()` then reads the `pytest.<NAME>` calls **from that body
only**.

### What is now checked, by AST

1. **exactly one** top-level definition of the helper in the module;
2. a **direct `pytest.fail(...)` call in the helper's own body**; and
3. **no `pytest.skip(...)` call in the helper's own body**.

**A NESTED `pytest.fail` IS NOT A CALL THE HELPER MAKES.** The nested
function is never called, so the required security case would be reported as a
passing verification it did not establish.

---

## 2. The positive case is retained

**A RESTRICTION THAT REJECTS EVERYTHING ESTABLISHES NOTHING.** A helper with
a direct `pytest.fail` in its own body is still **accepted**, and that is
asserted by a test.

---

## 3. The guard rejects every defect class

Each source was run against the C10 guard:

| the source | the result |
|---|---|
| the C10 nested-scope `fail` | **rejected** |
| the C10 nested-scope `skip` | **rejected** |
| a nested **class** scope | **rejected** |
| the C9 duplicate definition | **rejected** |
| a direct `pytest.skip` | **rejected** |
| no `fail` at all | **rejected** |
| **a direct `pytest.fail` in the helper's own body** | **ACCEPTED** — the positive case |

### The live bypass is caught too

**THE C10 NESTED-SCOPE BYPASS WAS INJECTED INTO THE LIVE C7 MODULE**, and
**3 TESTS FAILED**:

- `test_the_junction_case_is_mandatory_and_was_exercised`
- `test_the_junction_case_refuses_the_trusted_key`
- `test_no_test_in_the_suite_skips`

The guard's own message was explicit: *"the junction helper does not fail
loudly, so a missing junction would not be reported at all."* All were then
restored.

### The C9 and earlier checks are retained

The **duplicate-definition** check, the **synthetic-skip** proof, the
**copied-source regression** and the **live C6/C7 uniqueness** assertion are
all retained, as the C9 review required.

---

## 4. The test counts

**THE C7 SUITE GREW BY THREE TESTS** (the nested-scope fail proof, the
nested-scope skip proof and the positive case), so the totals move from 369 to
**372 NEXT-1 tests**, and from 201 to **204 capacity tests** — C1 28, C2 62,
C3 30, C4 21, C5 23, C6 19, **C7 21**.

**THESE COUNTS WERE MADE STALE BY C11, WHICH ADDED TWO MORE TESTS TO THE
C7 SUITE (THE LAMBDA-SCOPE FAIL PROOF AND THE LAMBDA-SCOPE SKIP PROOF), AND
THEN BY C12, WHICH ADDED THREE MORE (THE UNREACHABLE-FAIL PROOF, THE
DEAD-CODE-AFTER-A-RETURN PROOF AND THE WHILE-FALSE PROOF).** **THE CURRENT
TOTALS ARE 377 NEXT-1 TESTS AND 209 CAPACITY TESTS — C7 26.** SEE THE C11
AND C12 SUMMARIES.

**THE C9 AND C8 SUMMARIES' COUNTS WERE CORRECTED IN PLACE**, because they
were made stale by this correction rather than being wrong when written.

---

## 5. What did not change

- The enforcement module (`sir_next1_capacity_authority.py`) — **untouched**.
- The signing utility — **untouched**.
- The C7 path-resolution design, the fail-closed semantics, the signer
  ordering, the fingerprint, the C5 signature architecture — **all untouched**.
- The C7 junction helper's implementation — it already called `pytest.fail`
  directly in its own body.
- The C7 junction-creation and resolved-target assertions — **mandatory**.
- **The C6 helper is still guarded** — the C8 and C9 coverage is retained.
- Protocol R5, Icarus and ALS — **untouched**.
- The approver keypair — **unchanged**; the record was **not** re-signed.

---

## 6. Governance state

| Item | State |
|---|---|
| Protocol R5 | APPROVED, unchanged |
| C7 path-resolution correction | PASS (review) — unchanged |
| C7 signer ordering and output-path checks | PASS (review) — unchanged |
| C7 junction implementation | PASS (review) — unchanged |
| C8 correct-module inspection | PASS (review) — unchanged |
| C8 guard can detect a simple skip | PASS (review) — unchanged |
| C8 duplicate-definition resistance | PASS (review) — unchanged |
| **C9 nested-scope resistance** | **Closed — the guard inspects the helper's own executable body and excludes nested scopes** |
| C10 overall | Submitted for review |
| Successor protocol approval | Not issued |
| Capacity authority | Not issued |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Grants | 0 |

**THE TRANSITION REMAINS BLOCKED.** R5 still pins
`c01d736a2388b55a015b6cf8cd952261bb45de41`, which predates the enforcement
module, so the gate refuses every capacity authority. Even after C10 is
cleared, a successor protocol and a corresponding signed approved-binding
record will be required before capacity authority can be considered.
**C10 DOES NOT RESOLVE THAT.**

**A WORKING GATE IS NOT AN ISSUED AUTHORITY.**
