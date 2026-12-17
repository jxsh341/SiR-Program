# NEXT-1 Capacity Characterisation — C9 Correction Summary

**Scope:** one targeted correction. The C8 review found that the source guard
extracted the junction helper **textually**, and so could be defeated by a
duplicate definition. No path-resolution design, no signer ordering, no
fingerprint, no C5 signature architecture and no protocol change.

**Status:** submitted for review. The guard is now AST-based and requires
exactly one definition of the function Python actually binds.

| Artefact | Identity |
|---|---|
| The C7 test module (the only file C9 changes) | SHA-256 `0d63418ceb2dfa8950237b30442ac555ae0041a661aaabb02a2d7555301dbfbb` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `c5963acbcaf6fd15f2fc9c4fc497502ce1ebeaa4ca0dce6bc2663195365cdc9d` — **unchanged by C9** |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `ec98847b2110db5707ed95ced40f1e76dad516ea54a01dcaa2a9da8224d49116` — **unchanged by C9** |
| Live C9 probe | `docs/SIR_NEXT1_CAPACITY_C9_PROBE.json` |

---

## 0. The bypass — reproduced, not merely reasoned about

The C8 guard extracted the helper textually:

```python
the_marker = "def _a_junction_into_the_repository"
the_rest = the_source.split(the_marker)[1]
```

**IT TAKES THE FIRST MATCHING DEFINITION. PYTHON BINDS THE LAST.**

So a source containing a safe first definition and a skipping second
definition would pass the guard while the function the junction tests
actually call **skips**.

### It was executed against the C8 guard before this correction

**THE C8 GUARD PASSED THE BYPASSED SOURCE.** The probe in
`docs/SIR_NEXT1_CAPACITY_C9_PROBE.json` records it:

```
the C8 guard PASSED the bypassed source  <-- THE BYPASS IS REAL
top-level definitions found by AST: 2
the definition Python BINDS contains pytest.skip: True
```

**THE IMPLEMENTATION WAS NEVER THE PROBLEM.** The C7 helper already called
`pytest.fail`, and the C8 review confirmed that at source level. **WHAT WAS
WRONG WAS THE EVIDENCE, NOT THE BEHAVIOUR** — the same distinction the C7 and
C8 reviews drew, and the same one this correction draws.

---

## 1. The guard is now AST-based

### Exactly one top-level definition

```python
the_defs = _the_top_level_helper_definitions(the_source)
assert len(the_defs) == 1, (...)
```

**EVERY TOP-LEVEL DEFINITION** of the helper is found by `ast`, and the guard
requires **exactly one**. **WITH EXACTLY ONE, THE BINDING IS UNAMBIGUOUS** —
the definition the guard inspects is the definition Python binds.

### The calls are read from the AST, not the text

```python
if (isinstance(the_func, ast.Attribute)
        and isinstance(the_func.value, ast.Name)
        and the_func.value.id == "pytest"):
    the_called.add(the_func.attr)
```

**A TEXTUAL SEARCH FOR "pytest.skip" ALSO MATCHES THE WORD INSIDE A COMMENT
OR A DOCSTRING, WHICH IS NOT A CALL.** The AST sees the calls, and only the
calls. The guard requires `pytest.fail` among them and `pytest.skip` absent.

### What is now checked, by AST

1. **exactly one** top-level definition of the helper in the module;
2. that single definition **calls `pytest.fail`**; and
3. that single definition **does not call `pytest.skip`**.

---

## 2. The live uniqueness is asserted directly

`test_the_helper_has_exactly_one_definition_in_each_live_module()` asserts
the condition for **each** live module — the C7 module and the C6 module —
**directly**, rather than only indirectly through the guard.

**BECAUSE THE BINDING IS THE WHOLE POINT, THE PRECONDITION IS ASSERTED, NOT
MERELY ASSUMED.**

---

## 3. The guards can see their defects

| the reintroduced defect | the tests that failed |
|---|---|
| **the C9 bypass injected into the live C7 module** (a safe first definition and a skipping second one) | **3** — `test_no_test_in_the_suite_skips`, `test_the_skip_guard_would_catch_a_reintroduced_skip_in_this_file`, `test_the_helper_has_exactly_one_definition_in_each_live_module` |
| the **C7** helper skips again | 1 — `test_no_test_in_the_suite_skips` |
| the **C6** helper skips again | 1 — `test_no_test_in_the_suite_skips` |

**THE BYPASS IS NOW REJECTED, WHERE THE C8 GUARD ACCEPTED IT.** All were then
restored.

### The existing tests are retained

The **synthetic-skip proof** and the **copied-source regression** both remain,
as the C8 review required. The copied-source regression was rewritten for the
AST guard: it now takes the single definition **by AST**, mutates **that
definition's source**, and requires the guard to reject the result.

### The synthetic duplicate-definition proof

`test_the_skip_guard_would_catch_a_duplicate_definition()` feeds the guard a
**safe first definition followed by a skipping second one** and requires it to
be **rejected** — the reviewer's bypass, executed against the guard as a
test.

---

## 4. The test counts

**THE C7 SUITE GREW BY THREE TESTS** (the synthetic duplicate-definition proof
and the live uniqueness assertion), so the totals move from 367 to **369
NEXT-1 tests**, and from 199 to **201 capacity tests** — C1 28, C2 62, C3 30,
C4 21, C5 23, C6 19, **C7 18**.

**THESE COUNTS WERE MADE STALE BY C10, WHICH ADDED THREE MORE TESTS TO THE
C7 SUITE (THE NESTED-SCOPE FAIL PROOF, THE NESTED-SCOPE SKIP PROOF AND THE
POSITIVE CASE), THEN BY C11, WHICH ADDED TWO MORE (THE LAMBDA-SCOPE FAIL
PROOF AND THE LAMBDA-SCOPE SKIP PROOF), AND THEN BY C12, WHICH ADDED THREE
MORE (THE UNREACHABLE-FAIL PROOF, THE DEAD-CODE-AFTER-A-RETURN PROOF AND THE
WHILE-FALSE PROOF).** **THE CURRENT TOTALS ARE 377 NEXT-1 TESTS AND 209
CAPACITY TESTS — C7 26.** SEE THE C10, C11 AND C12 SUMMARIES.

**THE C8 AND C7 SUMMARIES' COUNTS WERE CORRECTED IN PLACE**, because they
were made stale by this correction rather than being wrong when written.

---

## 5. What did not change

- The enforcement module (`sir_next1_capacity_authority.py`) — **untouched**.
- The signing utility — **untouched**.
- The C7 path-resolution design, the fail-closed semantics, the signer
  ordering, the fingerprint, the C5 signature architecture — **all untouched**.
- The C7 junction helper's implementation — it already called `pytest.fail`.
- The C7 junction-creation and resolved-target assertions — **mandatory**.
- **The C6 helper is still guarded** — the C8 correction's coverage is
  retained, not lost.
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
| **C8 duplicate-definition resistance** | **Closed — the guard is AST-based, requires exactly one definition, and inspects the definition Python binds** |
| C9 overall | Submitted for review |
| Successor protocol approval | Not issued |
| Capacity authority | Not issued |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Grants | 0 |

**THE TRANSITION REMAINS BLOCKED.** R5 still pins
`c01d736a2388b55a015b6cf8cd952261bb45de41`, which predates the enforcement
module, so the gate refuses every capacity authority. Even after C9 is
cleared, a successor protocol and a corresponding signed approved-binding
record will be required before capacity authority can be considered.
**C9 DOES NOT RESOLVE THAT.**

**A WORKING GATE IS NOT AN ISSUED AUTHORITY.**
