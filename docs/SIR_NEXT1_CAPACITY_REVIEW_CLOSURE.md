# NEXT-1 Capacity Characterisation — Closure of the C1–C12 Instrumentation and Authority-Gate Review

**Status:** **CLOSED.** The instrumentation and authority-gate review cycle is
complete. The C1–C12 corrections are accepted. **No further review layer will
be opened absent a concrete defect** in an identity, an authority check or a
safety condition.

This document closes the review. It does **not** issue, authorise or imply any
capacity execution authority.

---

## 1. What the review established

The review ran from C1 to C12 against one question: **can a capacity authority
reach the real ALS–Icarus workload unless every bound identity, revision and
safety condition holds?** Each correction closed a concrete route by which the
answer had been "yes" when it should have been "no".

| # | The defect class | Closed by | Status |
|---|---|---|---|
| C1 | The instrumentation did not establish the required measurement channels | The capacity harness's own sampler, GPU recorder, checkpoint observer and per-stage baseline | Accepted |
| C2 | No enforcement module existed; the boundary was described but not enforced | `scripts/sir_next1_capacity_authority.py` | Accepted |
| C3 | The authority gate accepted any qualifying ancestor with a matching digest | The revision binding now requires the **exact approved revision** | Accepted |
| C4 | The digest check was the final `else` of an `elif` chain, so it never ran when the revision matched | Every check now runs independently and the binding passes only if **all** pass | Accepted |
| C5 | The approved-binding record could approve itself | An Ed25519 signature by a key whose private half lives **outside** the repository, with the fingerprint signed and checked | Accepted |
| C6 | The trusted public key's **location** was documented but not enforced | The key must resolve **outside** the repository, whichever source named it | Accepted |
| C7 | Path-resolution failure fell back to `absolute()`; the signer read the key before checking its location; the junction test could skip | Fail-closed resolution, location check before the read, and a mandatory junction test | Accepted |
| C8 | The guard inspected the **wrong file**, so the C7 helper was never actually checked | The guard reads the module that defines the helper it protects | Accepted |
| C9 | A textual extractor took the **first** definition while Python binds the **last** | AST-based, exactly one top-level definition required | Accepted |
| C10 | A `pytest.fail` inside a nested `def` or class is not a call the helper makes | Nested function, async-function and class scopes excluded | Accepted |
| C11 | A `pytest.fail` inside a **lambda** body is deferred execution, not a call the helper makes | `ast.Lambda` excluded | Accepted |
| C12 | A `pytest.fail` under a **statically unreachable** branch is present in the source but never runs | Constant folding plus a reachability analysis; the guard requires a direct fail in the helper's own **reachable** body | Accepted |

**THE IMPLEMENTATION WAS NEVER THE PROBLEM.** At every step the enforcement
module and the junction helper were correct; what was wrong was the
**evidence** that established them. The C7–C12 corrections were all
**evidence-quality** corrections, and each was demonstrated by **reproducing
the bypass against the shipped guard before fixing it**.

---

## 2. The review's boundary

The review closed the following, and **only** the following:

1. the **instrumentation**: that the harness measures what the protocol's §7
   requires, and reports a quantity it cannot measure rather than omitting it;
2. the **authority gate**: that no authority reaches the real workload unless
   every bound identity, both exact revision identities, the output root, the
   plan bounds and the expiry all hold;
3. the **evidence guard** on the mandatory junction test.

**It did not** and does not establish:

- that the workload is *fast* — that is the characterisation's purpose, not a
  review question;
- that the workstation is *adequate* — that is the measurement's outcome;
- any **NEXT-1 experimental** claim, endpoint or authority;
- any scientific evidence about the ALS–Icarus hypotheses.

---

## 3. The state at closure

| Item | State |
|---|---|
| C1–C12 corrections | **Accepted** |
| Protocol R5 | Approved, unchanged |
| Successor protocol | **R6 — prepared under this closure** |
| Approved-binding record | **Updated and re-signed against R6** |
| Trusted approver public key | **Provisioned outside the repository and verified** |
| Capacity authority | **NOT ISSUED** — a separate decision |
| Capacity executions | **0** |
| NEXT-1 units consumed | **0** |
| Grants | **0** |

**A WORKING GATE IS NOT AN ISSUED AUTHORITY.** The gate's passing is a
precondition for issuing an authority, never a substitute for it.

---

## 4. The next step

The successor protocol and the re-signed binding record establish the
boundary. What remains is the **separate decision** on whether to issue the
performance-characterisation authority, and if so with what expiry.

**ISSUING THAT AUTHORITY IS NOT PART OF THIS CLOSURE, AND NOTHING HERE
IMPLIES IT.**
