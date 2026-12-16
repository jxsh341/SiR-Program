# NEXT-1 Capacity Characterisation — C6 Correction Summary

**Scope:** the one gap the independent C5 review left open. No protocol
redesign, no substrate change, no workload change. The C5 signature-tampering,
digest-at-revision and pin-parser tests are preserved.

**Status:** submitted for review. The C6 gate is correct and **fails closed**.

| Artefact | Identity |
|---|---|
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `daef2bd8163ddc31a7968ec6a01609c3d500b3552b0fc8c710f804467634b0f6` |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `b3c41aeb6de64c8d3b657a1dd385569bde91178221e46b93d10b50040ac93b28` |
| Capacity harness (`scripts/sir_next1_real_capacity_characterisation.py`) | SHA-256 `c2b1c27370d8d923bf6e60a4a55aa984d59ddc181fde41e0d556d364297a2c76` |
| Signed approved-binding record | SHA-256 `a6822dcb8d6e292a53debba34a44c8b914f3bddc412105d4b4f734c4fa0063d0` |
| The approver's trusted public key fingerprint | `1df5d77a7aa9e81f7dea30ebb960554264f8384856fd1a46cedf03a19844bc87` — SHA-256 over the key's **DER `SubjectPublicKeyInfo`**, the key's canonical bytes. The key lives **outside** the repository, at `~/.sir/approver/approved_binding_public_key.pem` |
| Live C6 probe | `docs/SIR_NEXT1_CAPACITY_C6_PROBE.json` |

---

## 1. The trust anchor's location is now ENFORCED, not documented

### The defect

C5 made the approved-binding record cryptographically verifiable and put the
approver's private key outside the repository. **But the code never checked
that the trusted *public* key resolved outside the repository.** The locator
accepted any path, from either source:

- the environment variable `SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY`, which
  took precedence over the configured identity path;
- the identity path `approved_binding_public_key`.

**The signing utility documented the same constraint and did not enforce it
either.** So the implementation could accept a public key stored inside the
repository — and an attacker able to replace that key and the signed record
together could recreate the original self-approval problem.

### The correction

**THE RESOLVED LOCATION IS CHECKED BEFORE THE KEY IS READ.** Resolving first
is essential: on Windows a directory junction or a symlink can point *into*
the repository while the path itself sits outside it.

| The rule | Where it is enforced |
|---|---|
| the trusted public key's **resolved** path must be outside the repository | `the_trusted_approver_public_key` |
| the same for the repository **the gate is enforcing**, not only the module's own | `the_path_is_inside_repository` checks both roots |
| the signing utility's private key must resolve outside the repository | `sir_next1_capacity_sign_approved_binding.py` |

**A KEY INSIDE THE REPOSITORY IS NEVER ACCEPTED, WHICHEVER SOURCE NAMED IT.**
The locator does **not** fall through to the next candidate for this reason:
a configured, legitimate key must not silently paper over an in-repository one
that an operator has put in the environment variable. The refusal **names the
resolved path and the reason**.

**THE SIGNING UTILITY CALLS THE GATE MODULE's OWN CHECK**, so there is **one**
implementation of the rule and the two cannot drift.

### The symlink case, and why a junction stands in for it

Windows symlinks need elevation on this machine, so a symlink test would
**skip** — and a skipped test is weak evidence. **Directory junctions do not
need elevation, and `Path.resolve()` follows them.** A junction pointing into
the repository is the same attack as a symlink: the path sits outside the
repository while the bytes it reaches are inside it. The C6 suite exercises
exactly that case, and the test **fails loudly** if a junction cannot be made
rather than passing vacuously.

> **WITHDRAWN 2026-12-16 BY THE C7 REVIEW. THE CLAIM ABOVE WAS WRONG.**
>
> THE C6 IMPLEMENTATION OF THAT TEST CALLED `pytest.skip()` WHEN A JUNCTION
> COULD NOT BE CREATED. IT DID **NOT** FAIL LOUDLY. **THE SUITE COULD THEREFORE
> REPORT SUCCESS WITHOUT HAVING EXERCISED THE REQUIRED SECURITY CASE**, AND
> THIS DOCUMENT CLAIMED THE OPPOSITE.
>
> THE EVIDENCE THAT OVERTURNED THE CLAIM IS THE C7 REVIEW'S FINDING 3, WHICH
> READ THE HELPER's SOURCE AND FOUND THE `pytest.skip()` CALL. THE C7
> CORRECTION REPLACES IT WITH `pytest.fail()` AND ADDS A TEST THAT ASSERTS THE
> HELPER CANNOT SKIP.
>
> **THE CORRECTED CONCLUSION: THE JUNCTION CASE IS NOW MANDATORY.** A MISSING
> JUNCTION IS A MISSING VERIFICATION OF A REQUIRED SECURITY CASE, AND A SUITE
> THAT COUNTS IT AS A PASS REPORTS SUCCESS IT DID NOT ESTABLISH.
>
> **THIS IS A CORRECTION TO THE EVIDENCE, NOT TO THE IMPLEMENTATION.** THE C6
> *CONTAINMENT LOGIC* WAS CORRECT IN NORMAL RESOLUTION, AND THE C7 REVIEW
> CONFIRMED IT. WHAT WAS WRONG WAS THE TEST's FAILURE MODE, AND MY CLAIM
> ABOUT IT.

---

## 2. The published fingerprint is now CHECKED

The review was right that an unchecked fingerprint is misleading. C5 published
`the_approval_key_fingerprint`, recorded it in the record, and never checked
it, so it was documentation that looked like evidence.

**The fingerprint is now:**

- **SIGNED.** It is part of `THE_APPROVED_BINDING_SIGNED_FIELDS`, so it
  cannot be swapped without invalidating the signature. The test proves this
  by computing a signature over a *different* fingerprint and then correcting
  the fingerprint: the signature check is then the only thing left, and it
  refuses.
- **CHECKED.** The provisioned key's fingerprint must equal the one the record
  names. The refusal names **both** fingerprints. So the published fingerprint
  is the provenance of the approval, not an annotation.

**THE FINGERPRINT IS OF THE KEY's DER `SubjectPublicKeyInfo` ENCODING**, not
of the PEM text. The DER form is the key's canonical bytes, so the
fingerprint does not depend on the PEM wrapping and two different PEM
renderings of the same key agree.

**A RECORD WITH NO FINGERPRINT IS REFUSED**: a fingerprint that cannot be
checked cannot be trusted.

---

## 3. Regression tests

`tests/test_sir_next1_capacity_c6_authority.py` — **19 new non-workload tests**
(351 NEXT-1 tests in all now, including 183 capacity tests — C1 28, C2 62,
C3 30, C4 21, C5 23, C6 19 — all passing; the C6 suite passes again from a
fresh clone of the exact pushed head):

- a key inside the repository is refused, and the refusal names the resolved
  path and the reason;
- a key inside the repository **the gate is enforcing** is refused, even when
  it is outside the module's own repository;
- **a junction resolving into the repository is refused**;
- **the environment variable cannot smuggle an in-repository key**, and the
  locator does not fall through for that reason;
- the repository root itself is refused;
- the location check answers about a resolved path in its own right;
- a missing key and an empty key are still refused;
- the fingerprint is the DER's canonical form and is stable across PEM
  re-encodings;
- a record whose fingerprint names a different key is refused, and both
  fingerprints are named;
- a record with no fingerprint is refused;
- the fingerprint is covered by the signature;
- a correctly signed and fingerprinted record is still accepted;
- the real record in this repository verifies, including its fingerprint;
- the signing utility refuses a private key inside the repository, refuses one
  resolving into it through a junction, and still works for a legitimate key;
- the real approver private key is outside the repository.

**THE PRIVATE KEY IS NEVER LEFT IN THE REPOSITORY.** The one test that must
place a key inside the repository to exercise the refusal removes it in a
`finally` block and asserts the repository is clean afterwards.

### The tests can see their defect

Reintroducing the C5 defect — removing the location check — makes **five**
C6 tests fail, including the junction case. Reintroducing the fingerprint
defect makes its test fail. Both were then restored. **A test that passes
against the reintroduced defect guards nothing.**

### Preserved

The C5 signature-tampering tests, the digest-at-revision tests and the
pin-parser tests are unchanged in substance. Two C5/C4 fixtures were updated
mechanically: a synthetic record must now carry a fingerprint like every other
approved record, and the "signed by a different key" test now proves **both**
refusals — the fingerprint check and the signature check — rather than one.

---

## 4. What did not change

- The protocol R5 document is untouched.
- The Icarus and ALS inputs are untouched.
- The C5 signature design is unchanged: the record is still signed with Ed25519
  and the private key is still outside the repository.
- The C5 digest-at-revision correction is unchanged.
- The C5 exactly-one-pin correction is unchanged.
- The approver keypair is unchanged. The record was **re-signed** because the
  fingerprint became a signed field.

---

## 5. The state this correction produces

**R5 as approved pins implementation `c01d736a2388b55a015b6cf8cd952261bb45de41`,
which predates the enforcement module.** The gate therefore refuses every
capacity authority under R5 as approved. That is the correct fail-closed
state, and it is true in the code.

The successor protocol revision must name an implementation commit that
**contains** the enforcement module, and the approved-binding record must be
updated to match and **re-signed** by the approver key.

Until then: 0 units consumed, 0 grants, 0 capacity executions, no authority
issued.

---

## 6. Governance state

| Item | State |
|---|---|
| Protocol R5 | APPROVED, unchanged |
| C1–C4 | Previous review findings remain |
| C5 signature design | Accepted in principle |
| C5 digest-at-revision correction | PASS |
| C5 exact-one-pin correction | PASS |
| **External-key location enforcement** | **Closed — resolved location enforced; junction case exercised, but the test COULD SKIP — see the withdrawn claim above** |
| **Published fingerprint** | **Closed — signed and checked against the provisioned key** |
| C6 overall | Submitted for review |
| Successor protocol approval | Not issued |
| Capacity authority | Not issued |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |

**A working gate is not an issued authority.**
