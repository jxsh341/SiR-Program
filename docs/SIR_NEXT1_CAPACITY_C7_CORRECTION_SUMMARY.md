# NEXT-1 Capacity Characterisation — C7 Correction Summary

**Scope:** the three gaps the independent C6 review left open. No protocol
redesign, no substrate change, no workload change. The C5 and C6 tests are
preserved.

**Status:** submitted for review. The C7 gate is correct and **fails closed**.

| Artefact | Identity |
|---|---|
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `c5963acbcaf6fd15f2fc9c4fc497502ce1ebeaa4ca0dce6bc2663195365cdc9d` |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `ec98847b2110db5707ed95ced40f1e76dad516ea54a01dcaa2a9da8224d49116` |
| Capacity harness (`scripts/sir_next1_real_capacity_characterisation.py`) | SHA-256 `c2b1c27370d8d923bf6e60a4a55aa984d59ddc181fde41e0d556d364297a2c76` |
| Signed approved-binding record | SHA-256 `a6822dcb8d6e292a53debba34a44c8b914f3bddc412105d4b4f734c4fa0063d0` — **unchanged** by C7 |
| The approver's trusted public key fingerprint | `1df5d77a7aa9e81f7dea30ebb960554264f8384856fd1a46cedf03a19844bc87` — SHA-256 over the key's **DER `SubjectPublicKeyInfo`**. The key lives **outside** the repository, at `~/.sir/approver/approved_binding_public_key.pem` |
| Live C7 probe | `docs/SIR_NEXT1_CAPACITY_C7_PROBE.json` |

---

## 0. A correction to my own C6 claim

**The C6 SUMMARY SAID THE JUNCTION TEST "FAILS LOUDLY IF A JUNCTION CANNOT BE
MADE RATHER THAN PASSING VACUOUSLY". IT DID NOT.** It called `pytest.skip()`.

This was not the reviewer's error to find and mine to deny: it was a **false
claim in my own evidence record**, and the skill's rule applies directly —
*record the correction in the record itself: name the earlier diagnosis, the
evidence that overturned it, and the corrected conclusion*. The C6 summary now
carries a **withdrawn-claim notice** beside the original text, naming the
evidence (the C7 review's finding 3, which read the helper's source) and the
corrected conclusion. The original claim is not silently deleted.

**WHAT WAS WRONG WAS THE TEST's FAILURE MODE, NOT THE CONTAINMENT LOGIC.**
The C7 review confirmed the C6 containment logic was correct in normal
resolution. What it could not establish was whether the required case had
actually been exercised.

---

## 1. Resolved-path failures now FAIL CLOSED

### The defect

C6 resolved the trusted key's path and the repository roots with:

```python
try:    the_resolved = Path(the_path).resolve()
except Exception:    the_resolved = Path(the_path).absolute()
```

**An absolute path is not a resolved path.** It does not follow a junction or a
symlink, so the containment comparison it fed **cannot establish** whether the
path resolves inside the repository. Substituting it and continuing is failing
open. There were **three** such fallbacks: in the containment check, in the
locator, and (in the reviewer's words) "the gate must not accept a key unless
it can establish the resolved location of both the key and the relevant
repository roots."

### The correction

**ONE HELPER, `the_resolved_location()`, RESOLVES OR REFUSES.** It returns the
resolved path, or `None` with an explicit reason. There is no absolute-path
fallback anywhere in the trust boundary.

| The rule | Where |
|---|---|
| the candidate's location must be establishable | `the_trusted_approver_public_key` refuses with **"COULD NOT BE RESOLVED"** |
| every repository root's location must be establishable | `the_path_is_inside_repository` refuses |
| an unestablishable boundary is a refusal, not an acceptance | the containment check answers **"inside"** — a refusal — with the reason distinguishing it from a genuine containment |

**THE BOUNDARY CANNOT BE PROVEN ABSENT WHEN IT CANNOT BE ESTABLISHED AT ALL.**
That is the principle the C6 fallback broke.

---

## 2. The signing utility checks the location BEFORE it reads the key

### The defect

The C6 order was **exists → read → load → derive → location check**. The
utility read and processed the private key *before* enforcing the constraint
it had documented.

### The correction

**THE LOCATION CHECK IS NOW THE FIRST THING THE UTILITY DOES.**

```
location check (fail closed)  ->  exists  ->  read  ->  load  ->  derive
```

**THE KEY IS NOT TOUCHED UNTIL ITS LOCATION IS ESTABLISHED**, and the refusal
says so explicitly: **"THE KEY WAS NOT READ."**

**`--public-key-out` IS ALSO REFUSED WHEN IT RESOLVES INSIDE THE REPOSITORY.**
Writing a trusted key there produces a key the gate refuses, which is a key
that cannot be used and misleads the operator. Nothing is written.

Both checks call the gate module's **own** functions, so there is one
implementation of each rule and the two cannot drift.

---

## 3. The junction test is MANDATORY, not skippable

**`pytest.skip()` IS NOW `pytest.fail()`.** A missing junction is a missing
verification of a required security case, and a suite that counts it as a pass
reports success it did not establish.

Two further assertions close the loop:

- the junction test asserts the junction **really resolves inside the
  repository**, so a junction that was created but does not actually resolve
  cannot pass either;
- a test asserts **by source** that the helper contains `pytest.fail` and
  **not** `pytest.skip`, so the skip cannot be reintroduced silently.

> **WITHDRAWN 2026-12-16 BY THE C8 REVIEW. THE CLAIM ABOVE WAS MISLEADING.**
>
> IT DID NOT SAY **WHICH** HELPER. IT WAS TRUE OF THE **C6** HELPER AND
> **FALSE OF THE C7 ONE** -- THE HELPER THE C7 JUNCTION TESTS ACTUALLY CALL.
> THE C7 REVIEW FOUND THAT THE GUARD READ
> `test_sir_next1_capacity_c6_authority.py` WHILE THE C7 HELPER IS DEFINED IN
> `test_sir_next1_capacity_c7_authority.py`.
>
> **THE EVIDENCE THAT OVERTURNED THE CLAIM IS THE C8 REVIEW's FINDING 3,
> WHICH READ THE GUARD's SOURCE AND THE HELPER's LOCATION.**
>
> **THE CORRECTED CONCLUSION: THE GUARD MUST READ THE MODULE THAT DEFINES
> THE HELPER IT PROTECTS.** THE C8 CORRECTION MAKES IT READ **THIS** MODULE
> AND PROVES THE GUARD ITSELF CAN FAIL.
>
> **THE IMPLEMENTATION WAS NEVER THE PROBLEM.** THE C7 HELPER ALREADY CALLED
> `pytest.fail`, AND THE C7 REVIEW CONFIRMED THAT AT SOURCE LEVEL. WHAT WAS
> WRONG WAS THE EVIDENCE, NOT THE BEHAVIOUR.

---

## 4. Regression tests

`tests/test_sir_next1_capacity_c7_authority.py` — **new non-workload tests**
**18 in the C7 suite after C8 added two and C9 added two more; 369 NEXT-1
tests in all, including 201 capacity tests — C1 28, C2 62, C3 30, C4 21, C5 23,
C6 19, **C7 18** — all passing in two batches against the pushed revision, and
the C6 and C7 suites pass again from a fresh clone of the exact pushed head):

> **COUNTS UPDATED BY C10, C11 AND C12.** THE C7 SUITE GREW BY THREE MORE
> TESTS (THE NESTED-SCOPE FAIL PROOF, THE NESTED-SCOPE SKIP PROOF AND THE
> POSITIVE CASE), THEN BY TWO MORE (THE LAMBDA-SCOPE FAIL PROOF AND THE
> LAMBDA-SCOPE SKIP PROOF), THEN BY THREE MORE (THE UNREACHABLE-FAIL PROOF,
> THE DEAD-CODE-AFTER-A-RETURN PROOF AND THE WHILE-FALSE PROOF), SO **THE
> CURRENT TOTALS ARE 377 NEXT-1 TESTS AND 209 CAPACITY TESTS — C7 26.** SEE
> THE C10, C11 AND C12 SUMMARIES.

- an unresolvable trusted key is refused, and the refusal says the boundary
  could not be established;
- an unresolvable **repository root** is refused;
- the location check answers "inside" — a refusal — when it cannot establish
  the location;
- the resolution helper refuses rather than falling back, and still resolves
  a good path;
- the signing utility refuses an in-repository private key **without reading
  it** — proven by giving the key **garbage content**, so a read or load would
  produce a *different* error — and the refusal says **THE KEY WAS NOT READ**;
- the signing utility refuses an unresolvable private key without reading it;
- the signing utility refuses an in-repository `--public-key-out` and writes
  nothing;
- the signing utility still works, and still writes an outside output;
- the junction case is mandatory, and the junction **really** resolves inside;
- the junction case refuses the trusted key;
- the helper **cannot skip**, proven by source;
- the repository is clean of key material afterwards.

### The tests can see their defects

Each C6 defect was reintroduced in turn and the C7 suite re-run:

| the reintroduced defect | C7 tests that failed |
|---|---|
| the absolute-path fallback in the containment check | 1 |
| the absolute-path fallback in the locator | 1 |
| the signer checking the location after reading the key | 2 |
| the public-key-output destination check removed | 1 |
| the junction test skipping again | 1 |

**Every defect was caught by its own test.** All were then restored.

---

## 5. What did not change

- The protocol R5 document is untouched.
- The Icarus and ALS inputs are untouched.
- The C5 signature design is unchanged.
- The C6 **containment logic** is unchanged: the review confirmed it was
  correct in normal resolution, and C7 changed only the failure handling.
- The C6 fingerprint correction is unchanged.
- The approver keypair is unchanged, and the record was **not** re-signed: the
  C7 changes touch neither the signed fields nor the signature.

---

## 6. The state this correction produces

**R5 as approved pins implementation `c01d736a2388b55a015b6cf8cd952261bb45de41`,
which predates the enforcement module.** The gate therefore refuses every
capacity authority under R5 as approved. That is the correct fail-closed
state, and it is true in the code.

The successor protocol revision must name an implementation commit that
**contains** the enforcement module. That is a separate protocol-versioning
requirement and **C7 does not resolve it**; the transition remains blocked.

Until then: 0 units consumed, 0 grants, 0 capacity executions, no authority
issued.

---

## 7. Governance state

| Item | State |
|---|---|
| Protocol R5 | APPROVED, unchanged |
| C1–C4 | Previous review findings remain |
| C5 signature design | Accepted in principle |
| C5 digest-at-revision correction | PASS |
| C5 exact-one-pin correction | PASS |
| C6 environment-variable bypass | PASS |
| C6 repository and module-root checks | PASS in normal resolution |
| C6 fingerprint signing and verification | PASS |
| **C6 resolution-error handling** | **Closed — resolution failure is an explicit refusal** |
| **C6 private-key check ordering** | **Closed — location check precedes every read** |
| **C6 public-key output destination** | **Closed — an in-repository destination is refused** |
| **C6 junction test enforcement** | **Closed — it fails, and cannot skip** (the C7 *helper's* guard was itself wrong — see the withdrawn claim above; corrected in C8) |
| C7 overall | Submitted for review |
| Successor protocol approval | Not issued |
| Capacity authority | Not issued |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Grants | 0 |

**A working gate is not an issued authority.**
