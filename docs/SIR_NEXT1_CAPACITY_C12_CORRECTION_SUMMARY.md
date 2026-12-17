# NEXT-1 Capacity Characterisation — C12 Correction Summary

**Scope:** one targeted correction. The C11 review found that the guard
established **syntactic presence** of a `pytest.fail` in the helper's own
body, but not **reachability**: a `pytest.fail` under `if False:` is present
in the source and never executes. No path-resolution design, no signer
ordering, no fingerprint, no C5 signature architecture and no protocol change.

**Status:** submitted for review. The guard now inspects the helper's **own
reachable** body only.

| Artefact | Identity |
|---|---|
| The C7 test module (the only file C12 changes) | SHA-256 `288940d3ec5f6e698d9edcd84d5b966c03260c13628083e874b259fe72ddc905` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `c5963acbcaf6fd15f2fc9c4fc497502ce1ebeaa4ca0dce6bc2663195365cdc9d` — **unchanged by C12** |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `ec98847b2110db5707ed95ced40f1e76dad516ea54a01dcaa2a9da8224d49116` — **unchanged by C12** |
| Live C12 probe | `docs/SIR_NEXT1_CAPACITY_C12_PROBE.json` |

---

## 0. The bypass — reproduced against the shipped C11 guard

The C11 guard asked whether the AST contains a direct `pytest.fail` call in
the helper's own body. It did not ask whether that call can ever execute.

So this helper satisfied the C11 guard:

```python
def _a_junction_into_the_repository(tmp_path):
    if False:
        pytest.fail("This call is never reached")
    return tmp_path
```

The AST saw a direct `pytest.fail` in the helper's own body. It saw no
`pytest.skip`. The guard therefore accepted a helper that **neither fails nor
skips**.

### It was executed against the C11 guard before this correction

**THE C11 GUARD PASSED THE BYPASSED SOURCE**, and the bypassed helper was
**run**: calling it returned a path and neither failed nor skipped.

```
the guard PASSED the bypassed source  <-- THE BYPASS IS REAL
the calls the guard sees in the helper's own body: ['fail']
-> 'fail' IS present, DIRECTLY, IN THE HELPER's OWN BODY.
   The guard establishes SYNTACTIC PRESENCE, NOT REACHABILITY.
calling it returns: some_path
-> it NEVER fails and NEVER skips
```

### Why the C11 scope filter could not see it

**THIS IS A CONTROL-FLOW PROBLEM, NOT A SCOPE PROBLEM.** The `pytest.fail`
**is** a direct call in the helper's own body, so the nested-scope filter
**kept** it. The branch condition is a **constant that is always false**, so
the body is **never executed**. The AST filter had no notion of that.

**THE IMPLEMENTATION WAS NEVER THE PROBLEM.** The C7 helper already called
`pytest.fail` directly in its own body, and the C11 review confirmed that at
source level. **WHAT WAS WRONG WAS THE EVIDENCE, NOT THE BEHAVIOUR** — the
same distinction the C7, C8, C9, C10 and C11 reviews drew.

---

## 1. The correction

### 1a — Constant folding

`_the_constant_value()` folds an expression built **only from constants**:
`False`, `0`, `""`, `None`, `not True`, `False and True`, `1 == 2`,
`-1`, and a conditional expression whose test folds.

**A NAME OR A CALL IS RUNTIME STATE, SO IT IS `_THE_NOT_CONSTANT`.** A
condition like `if tmp_path.exists():` is therefore **not** treated as
unreachable — it might hold, so the branch might run. **THE GUARD REJECTS
ONLY WHAT IT CAN PROVE UNREACHABLE.**

### 1b — Reachability analysis

`_the_unreachable_nodes()` walks the helper's body and marks every node that
**can never execute**:

1. a branch whose condition is a constant that is always false (`if False:`,
   `if 0:`, `while False:`), and everything inside it;
2. any statement after a `return`, `raise`, `continue` or `break` **in the
   same block**; and
3. the `else` of a `try` whose body cannot complete normally.

It follows `if`/`elif`/`else`, `while`, `for`, `try`/`except`/`else`/
`finally`, `with` and `match`.

### 1c — Dead code excluded from the helper's own body

`_the_helper_body_nodes()` now excludes those unreachable nodes, so a
`pytest.fail` in dead code **is not counted as a call the helper makes**.

### What is now checked, by AST

1. **exactly one** top-level definition of the helper in the module;
2. a **direct `pytest.fail(...)` call in the helper's own reachable body**;
   and
3. **no `pytest.skip(...)` call in the helper's own reachable body**.

---

## 2. The positive case is retained

**A RESTRICTION THAT REJECTS EVERYTHING ESTABLISHES NOTHING.** A helper with
a direct `pytest.fail` in its own body is still **accepted**, and that is
asserted by a test.

**A RUNTIME CONDITION IS STILL ACCEPTED.** A `pytest.fail` under
`if tmp_path.exists():` is **not** statically unreachable, so it still
counts — and that is verified too, so the guard does not over-reject.

---

## 3. The guard rejects every defect class

Each source was run against the C12 guard:

| the source | the result |
|---|---|
| **the C12 unreachable fail (`if False:`)** | **rejected** |
| **the C12 unreachable fail (after a `return`)** | **rejected** |
| **the C12 unreachable fail (`while False:`)** | **rejected** |
| an unreachable fail (`if 0:`) | **rejected** |
| an unreachable fail (`if not True:`) | **rejected** |
| an unreachable fail (`if False and True:`) | **rejected** |
| an unreachable fail (`if 1 == 2:`) | **rejected** |
| an unreachable **skip** (`if False:`) | **rejected** |
| the C11 lambda-scope `fail` | **rejected** |
| the C10 nested-scope `fail` | **rejected** |
| a nested **class** scope | **rejected** |
| the C9 duplicate definition | **rejected** |
| a direct `pytest.skip` | **rejected** |
| no `fail` at all | **rejected** |
| **a direct `pytest.fail` in the helper's own body** | **ACCEPTED** — the positive case |
| **a fail under a runtime condition** | **ACCEPTED** — correct, the branch may run |

### The live bypass is caught too

**THE C12 UNREACHABLE-FAIL BYPASS WAS INJECTED INTO THE LIVE C7 MODULE**,
*replacing* the direct `pytest.fail` with the `if False:` one, so the
helper's own reachable body had no direct fail at all. **A TEST FAILED**:

- `test_no_test_in_the_suite_skips`

The guard's own message was explicit: *"the junction helper does not fail
loudly, so a missing junction would not be reported at all."* The assertion
was `assert 'fail' in set()` — **the guard saw no reachable fail.** It was
then restored.

**THE LIVE JUNCTION HELPER IS BYTE-IDENTICAL TO THE PUSHED C11.** The
extracted helper body hashes to
`5df5ac64221af99b2a0ede9252116c2705b1716a62fc9b6c8d00d2de7abcc503` in both
revisions. C12 changed only the analysis and the new tests.

### The C9, C10 and C11 checks are retained

The **duplicate-definition** check, the **nested-function** and
**nested-class** proofs, the **lambda** proofs, the **synthetic-skip**
proof, the **copied-source regression**, the **live C6/C7 uniqueness**
assertion and the **positive control** are all retained, as the C11 review
required.

---

## 4. The test counts

**THE C7 SUITE GREW BY THREE TESTS** (the synthetic unreachable-fail proof,
the dead-code-after-a-return proof and the `while False:` proof), so the
totals move from 374 to **377 NEXT-1 tests**, and from 206 to **209 capacity
tests** — C1 28, C2 62, C3 30, C4 21, C5 23, C6 19, **C7 26**.

**THE C11, C10, C9 AND C8 SUMMARIES' COUNTS WERE CORRECTED IN PLACE**,
because they were made stale by this correction rather than being wrong when
written.

---

## 5. What did not change

- The enforcement module (`sir_next1_capacity_authority.py`) — **untouched**.
- The signing utility — **untouched**.
- **The live C7 junction helper** — **untouched**; it already called
  `pytest.fail` directly in its own body.
- **The C6 test module** — **untouched**.
- The C7 path-resolution design, the fail-closed semantics, the signer
  ordering, the fingerprint, the C5 signature architecture — **all untouched**.
- The C7 junction-creation and resolved-target assertions — **mandatory**.
- **The C6 helper is still guarded** — the C8, C9, C10 and C11 coverage is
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
| C10 lambda-scope resistance | PASS (review) — unchanged |
| **C11 reachability resistance** | **Closed — the guard requires a direct pytest.fail in the helper's own REACHABLE body** |
| C12 overall | Submitted for review |
| Successor protocol approval | Not issued |
| Capacity authority | Not issued |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Grants | 0 |

**THE TRANSITION REMAINS BLOCKED.** R5 still pins
`c01d736a2388b55a015b6cf8cd952261bb45de41`, which predates the enforcement
module, so the gate refuses every capacity authority. Even after C12 is
cleared, a successor protocol and a corresponding signed approved-binding
record will be required before capacity authority can be considered.
**C12 DOES NOT RESOLVE THAT.**

**A WORKING GATE IS NOT AN ISSUED AUTHORITY.**
