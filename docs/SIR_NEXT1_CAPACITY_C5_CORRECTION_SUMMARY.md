# NEXT-1 Capacity Characterisation — C5 Correction Summary

**Scope:** the open finding of the independent C4 review, plus a defect this
agent found in its own C4 work. No redesign of R5. No change to the Icarus or
ALS inputs. No workload was executed.

**Status:** submitted for review. The C5 gate is correct and **fails closed**.

| Artefact | Identity |
|---|---|
| Implementation commit | `3bc68614d3d6013296600a126e79893ec0e563ea` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `8fd6126e3171fd7fe31a45652f6d5b424f405d5c3cd7bd8ad7a9494aefdab3b0` |
| Capacity harness (`scripts/sir_next1_real_capacity_characterisation.py`) | SHA-256 `c2b1c27370d8d923bf6e60a4a55aa984d59ddc181fde41e0d556d364297a2c76` |
| Approver signing tool (`scripts/sir_next1_capacity_sign_approved_binding.py`) | SHA-256 `5ad32ebb037fd3de08e0535ff065852e6ee627db109d7ecbc876b70eef7bfd95` |
| Signed approved-binding record | SHA-256 `048a862266b6b5ff57b505dd191c8eade4cdebcfa1409a3cb4d42adb1aab1b5c` |
| The approver's trusted public key fingerprint | `b111cd55d0be8e888eed1a037740d1e15433f852dae1fee49e602615e72a8090` — the key lives **outside** the repository, at `~/.sir/approver/approved_binding_public_key.pem` |
| Live C5 probe | `docs/SIR_NEXT1_CAPACITY_C5_PROBE.json` |

---

## 1. The approved-binding record no longer approves itself

### The defect

C4 bound the approved-binding record to the authority by digest. The gate
recomputed the record's digest and compared it with
`the_approved_binding_digest` supplied in the authority. **Both the record and
the authority were attacker-writable**, so an attacker who could replace the
record and construct the authority could make them agree. The record was bound
to the authority but not independently anchored as an approved record.

### The correction

**THE RECORD IS NOW SIGNED.** It carries an Ed25519 signature over its
approval fields, made by an approver key whose private half lives **outside
the repository**, and the gate verifies that signature against a trusted public
key that is **also provisioned outside the repository**.

| Element | Where it lives | Why |
|---|---|---|
| the approver private key | `~/.sir/approver/approved_binding_private_key.pem` — **outside the repository** | an attacker who can edit the record and the authority cannot re-sign it |
| the trusted public key | `~/.sir/approver/approved_binding_public_key.pem` — **outside the repository**, or `$SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY` | a key inside the repository could be replaced alongside the record it anchors |
| the signed record | `docs/SIR_NEXT1_CAPACITY_APPROVED_BINDING.json` | the reviewable artefact |
| the signing tool | `scripts/sir_next1_capacity_sign_approved_binding.py` | the approver's tool; it runs no workload |

**THE SIGNATURE COVERS THE RECORD'S MEANING, NOT ITS FORMATTING.** The
canonical signed bytes are the approval fields serialised with sorted keys and
compact separators, so reformatting the record does not invalidate it and
changing any signed field does.

**NO KEY MEANS REFUSED, NEVER "TRUST EVERYTHING".** The gate looks for the
trusted key in the environment variable first and the identity path second.
If neither is present or readable, the gate refuses with an explicit message.
An unanchored approval is not an approval.

### Why a signature and not a fixed digest compiled into the module

A fixed digest of the record compiled into the enforcement module creates a
**freeze cycle**: the record names the implementation revision, and the module
at that revision would contain the record's digest, so changing either moves
the other. A signature breaks the cycle, because the signature is over content
that does not depend on its own commit hash.

### The reviewer's required negative test

**Modify the approved-binding record, update the authority's recorded digest to
match, and the gate still refuses.** Implemented in
`test_a_modified_record_is_refused_even_with_a_matching_authority_digest` and
proven live in `docs/SIR_NEXT1_CAPACITY_C5_PROBE.json`: the attacker's digest
and the record now agree, and the gate still refuses because the signature
does not verify.

---

## 2. A dead check in C4 — found by this agent, not by the reviewer

### The defect

C3's revision checks were an `elif` chain whose final branch checked the
bound file's digest at the recorded revision. **That was correct.**

**C4 inserted the new "is this the approved revision?" test into that chain.**
When the authority's revision **equalled** the approved revision, the chain
stopped there and **the digest-at-revision check never ran**. An authority
could therefore name the exact approved implementation revision and record
**any** digest at all for the harness and the enforcement module — including
the digest of tampered bytes. The binding C3 had established was dead in
exactly the case that was supposed to pass.

### The evidence

Against the real repository, with the real approved implementation:

| | C4 | C5 |
|---|---|---|
| the harness binding MATCHED | **True** | **False** |
| the observed digest at the revision | **empty — the check never ran** | `46b4cddd…` |
| the recorded (tampered) digest | `6c39dcad…` | `6c39dcad…` |

The C4 live test that asserted acceptance was **passing because of this
defect**. It has been corrected: the live authority under R5 as approved is
now correctly REFUSED, and the acceptance proof moved to a synthetic
repository whose approved implementation contains the harness and the
enforcement module.

### The correction

Every check now runs independently and records its own outcome. A binding
matches only if **all** of them passed:

1. the revision is an exact 40-character commit hash;
2. the revision is **exactly** the approved revision;
3. the revision is a commit in this repository;
4. the revision is in the current history;
5. **the bound file at that revision hashes to the recorded digest.**

Check 5 runs even when check 2 passes. The results now report the observed
digest, so a check that records nothing cannot be mistaken for a check that
passed.

---

## 3. The pin parser requires exactly one occurrence

C4's parser rejected multiple **distinct** pins but accepted a **repeated
identical** pin. The rule is now **one occurrence**, not one distinct value.
The real approved protocol names exactly one pin, verified by a test.

---

## 4. Regression tests

`tests/test_sir_next1_capacity_c5_authority.py` — **23 new non-workload tests**:

- the digest-at-the-revision check runs **even when the revision is the
  approved one**, and the observed digest is populated (the test that would
  have caught the C4 defect);
- every check is reported, not just the first;
- the exact approved revisions with correct digests are still accepted;
- a different historical commit is refused even with a matching digest;
- a validly signed record is accepted; a modified record is refused even with
  a matching authority digest; a record altered after signing is refused; an
  unsigned record is refused; a record signed by a different key is refused;
- the signature covers the approval fields, not the formatting;
- the loader refuses an unsigned record and accepts a signed one;
- no trusted key is refused, not assumed; an empty key is refused; the key is
  read from the environment and preferred over the paths;
- the trusted key is not inside the repository;
- the real record in this repository carries a valid signature;
- one pin is accepted; a repeated identical pin is refused; two different pins
  are refused; no pin is refused; the real approved protocol names exactly one.

The C2, C3 and C4 suites were updated for the new signature requirement and
the new gate signature. Their findings are unchanged and their assertions
still hold.

**Totals.** The capacity suites are C1 instrumentation 28, C2 62, C3 30, C4 21,
C5 23 — **164 passing**. The full NEXT-1 set is **332 tests, all passing**, executed in two batches against the pushed revision, and
the C5 suite passes again from a fresh clone of the exact pushed head.

---

## 5. What did not change

- The protocol R5 document is untouched.
- The Icarus and ALS inputs are untouched.
- The C2 measurement semantics are untouched.
- The C3 bypass removal and output-root equality are untouched.
- The C4 exact-revision enforcement is untouched, and is now **stronger**,
  because the check C4 accidentally disabled runs again.

---

## 6. The state this correction produces

**R5 as approved pins implementation `c01d736a2388b55a015b6cf8cd952261bb45de41`,
which predates the enforcement module.** The gate therefore refuses every
capacity authority under R5 as approved. That is the correct fail-closed
state, and it is now true **in the code**, not only in the summary.

The successor protocol revision must name an implementation commit that
**contains** the enforcement module, and the approved-binding record must be
updated to match and **re-signed** by the approver key.

Until then: 0 units consumed, 0 grants, 0 capacity executions, no authority
issued.

---

## 7. Governance state

| Item | State |
|---|---|
| Protocol R5 | APPROVED, unchanged |
| C1 | RETURNED |
| C2 | RETURNED FOR CORRECTION |
| C3 | RETURNED FOR CORRECTION |
| C4 | RETURNED FOR CORRECTION |
| C5 | Submitted for review |
| C4 exact revision enforcement | Pass, with the trust-anchor defect now closed |
| Approved-binding authenticity | **Closed** — signed, anchored outside the repository |
| C4 dead digest-at-revision check | **Closed** — found by this agent, not the reviewer |
| C5 implementation binding | Not approved |
| Protocol revision binding to C5 | Not authorised |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Performance-characterisation authority | NOT ISSUED |

**A working gate is not an issued authority.**
