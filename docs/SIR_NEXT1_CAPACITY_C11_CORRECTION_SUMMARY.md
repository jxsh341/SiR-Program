# NEXT-1 Capacity Characterisation — C11 Correction Summary

**Scope:** one targeted correction. The C10 review found that the AST scope
filter excluded nested function, async-function and class definitions but not
**lambda expressions**, so a `pytest.fail` inside a lambda body satisfied the
guard although the helper never failed. No path-resolution design, no signer
ordering, no fingerprint, no C5 signature architecture and no protocol change.

**Status:** submitted for review. The guard now inspects the helper's **own
executable body** only, and a lambda's body is not that.

| Artefact | Identity |
|---|---|
| The C7 test module (the only file C11 changes) | SHA-256 `cef5be89e2f76a4498562c97d79dad8803bd67176058e1e3bb0c5c9721227dc0` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `c5963acbcaf6fd15f2fc9c4fc497502ce1ebeaa4ca0dce6bc2663195365cdc9d` — **unchanged by C11** |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `ec98847b2110db5707ed95ced40f1e76dad516ea54a01dcaa2a9da8224d49116` — **unchanged by C11** |
| Live C11 probe | `docs/SIR_NEXT1_CAPACITY_C11_PROBE.json` |

---

## 0. The bypass — reproduced against the shipped C10 guard

The C10 filter's exclusion tuple was:

```python
(ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
```

**`ast.Lambda` WAS NOT IN IT.** So this helper satisfied the C10 guard:

```python
def _a_junction_into_the_repository(tmp_path):
    unused = lambda: pytest.fail("This call is never reached")
    return tmp_path
```

The AST found `pytest.fail` inside the lambda's body. It found no
`pytest.skip`. The guard therefore accepted a helper that **neither fails nor
skips**.

### It was executed against the C10 guard before this correction

**THE C10 GUARD PASSED THE BYPASSED SOURCE**, and the bypassed helper was
**run**: calling it returned a path and neither failed nor skipped.

```
the guard PASSED the bypassed source  <-- THE BYPASS IS REAL
the calls the guard sees in the helper's own body: ['fail']
-> 'fail' is present, but it is inside a LAMBDA BODY, which is
   never invoked by the helper.
calling it returns: some_path
-> it NEVER fails and NEVER skips
```

**THE IMPLEMENTATION WAS NEVER THE PROBLEM.** The C7 helper already called
`pytest.fail` directly in its own body, and the C10 review confirmed that at
source level. **WHAT WAS WRONG WAS THE EVIDENCE, NOT THE BEHAVIOUR** — the
same distinction the C7, C8, C9 and C10 reviews drew.

### Why a lambda is deferred execution

**A `lambda:` IS AN EXPRESSION THAT PRODUCES A FUNCTION OBJECT; ITS BODY RUNS
ONLY WHEN THAT OBJECT IS CALLED.** A helper that **assigns** a lambda and
never calls it makes no `pytest.fail` call at all. It is the same category of
defect as the nested `def` the C10 review found.

---

## 1. The correction

`ast.Lambda` is now in the exclusion tuple of `_the_helper_body_nodes()`:

```python
if isinstance(the_inner, (ast.FunctionDef, ast.AsyncFunctionDef,
                          ast.ClassDef, ast.Lambda)):
```

Every node inside a lambda's body is excluded, including its own nested nodes.

### What is now checked, by AST

1. **exactly one** top-level definition of the helper in the module;
2. a **direct `pytest.fail(...)` call in the helper's own body**; and
3. **no `pytest.skip(...)` call in the helper's own body**.

**A NESTED `pytest.fail` AND A LAMBDA-BODY `pytest.fail` ARE BOTH NOT CALLS
THE HELPER MAKES.**

---

## 2. The positive case is retained

**A RESTRICTION THAT REJECTS EVERYTHING ESTABLISHES NOTHING.** A helper with
a direct `pytest.fail` in its own body is still **accepted**, and that is
asserted by a test.

---

## 3. The guard rejects every defect class

Each source was run against the C11 guard:

| the source | the result |
|---|---|
| **the C11 lambda-scope `fail`** | **rejected** |
| **the C11 lambda-scope `skip`** | **rejected** |
| **a lambda as a call argument** | **rejected** |
| the C10 nested-scope `fail` | **rejected** |
| a nested **class** scope | **rejected** |
| the C9 duplicate definition | **rejected** |
| a direct `pytest.skip` | **rejected** |
| no `fail` at all | **rejected** |
| **a direct `pytest.fail` in the helper's own body** | **ACCEPTED** — the positive case |
| an immediately-invoked lambda | **rejected** — correct, a **direct** call is required |

### The live bypass is caught too

**THE C11 LAMBDA BYPASS WAS INJECTED INTO THE LIVE C7 MODULE**, replacing
the direct `pytest.fail` with the lambda, so the helper's own body had no
direct fail at all. **A TEST FAILED**:

- `test_no_test_in_the_suite_skips`

The guard's own message was explicit: *"the junction helper does not fail
loudly, so a missing junction would not be reported at all."* It was then
restored, and the diff confirms **the live junction helper is byte-identical
to the pushed C10** — C11 changed only the filter and the new tests.

### The C9 and C10 checks are retained

The **duplicate-definition** check, the **nested-function** and
**nested-class** proofs, the **synthetic-skip** proof, the **copied-source
regression**, the **live C6/C7 uniqueness** assertion and the **positive
control** are all retained, as the C10 review required.

---

## 4. The test counts

**THE C7 SUITE GREW BY TWO TESTS** (the synthetic lambda-only `pytest.fail`
proof and the lambda-only `pytest.skip` proof), so the totals move from 372 to
**374 NEXT-1 tests**, and from 204 to **206 capacity tests** — C1 28, C2 62,
C3 30, C4 21, C5 23, C6 19, **C7 23**.

**THESE COUNTS WERE MADE STALE BY C12**, WHICH ADDED THREE MORE TESTS TO THE
C7 SUITE (THE UNREACHABLE-FAIL PROOF, THE DEAD-CODE-AFTER-A-RETURN PROOF AND
THE WHILE-FALSE PROOF). **THE CURRENT TOTALS ARE 377 NEXT-1 TESTS AND 209
CAPACITY TESTS — C7 26.** SEE THE C12 SUMMARY.

**THE C10, C9 AND C8 SUMMARIES' COUNTS WERE CORRECTED IN PLACE**, because
they were made stale by this correction rather than being wrong when written.

---

## 5. What did not change

- The enforcement module (`sir_next1_capacity_authority.py`) — **untouched**.
- The signing utility — **untouched**.
- **The live C7 junction helper** — **untouched**; it already called
  `pytest.fail` directly in its own body.
- The C7 path-resolution design, the fail-closed semantics, the signer
  ordering, the fingerprint, the C5 signature architecture — **all untouched**.
- The C7 junction-creation and resolved-target assertions — **mandatory**.
- **The C6 helper is still guarded** — the C8, C9 and C10 coverage is
  retained.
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
| C9 nested-scope resistance | PASS (review) — unchanged |
| **C10 lambda-scope resistance** | **Closed — the guard inspects the helper's own executable body and excludes nested scopes and lambda bodies** |
| C11 overall | Submitted for review |
| Successor protocol approval | Not issued |
| Capacity authority | Not issued |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Grants | 0 |

**THE TRANSITION REMAINS BLOCKED.** R5 still pins
`c01d736a2388b55a015b6cf8cd952261bb45de41`, which predates the enforcement
module, so the gate refuses every capacity authority. Even after C11 is
cleared, a successor protocol and a corresponding signed approved-binding
record will be required before capacity authority can be considered.
**C11 DOES NOT RESOLVE THAT.**

**A WORKING GATE IS NOT AN ISSUED AUTHORITY.**
