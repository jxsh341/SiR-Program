# NEXT-1 Capacity Characterisation — C4 Correction Summary

**Scope:** the three findings of the independent C3 review only. No redesign of
R5. No change to the Icarus or ALS inputs. No workload was executed.

**Status:** submitted for review. The C4 gate is now correct and **fails
closed**: under R5 as approved, it refuses every capacity authority, because
the approved implementation predates the enforcement module. That is the
correct state, and it is precisely what the reviewer's next step — the
narrowly scoped protocol revision — must resolve.

| Artefact | Identity |
|---|---|
| Implementation commit | `654ffd29fdda649418cb3cb48d724c7a063a787c` |
| Approved-binding record | `docs/SIR_NEXT1_CAPACITY_APPROVED_BINDING.json` |
| Harness (`scripts/sir_next1_real_capacity_characterisation.py`) | SHA-256 `41b22108fc23a8e5f533e41d15645a0149dc33476acab261bb66288c40df46ea` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `1c3b3683d943bd06f80e97eb6a5f7be9dac11302d0cb94923c1ec860f2e81f9c` |
| Live revision probe | `docs/SIR_NEXT1_CAPACITY_C4_REVISION_PROBE.json` |

---

## 1. The approved protocol revision is enforced exactly

### The defect

C3 verified that the authority's protocol revision was *self-consistent*: a
real commit, in the current history, whose protocol document carried the
recorded digest. **Any** qualifying ancestor satisfied that. The approved R5
commit is `759cdc09f6140bdcd3a05137ade1679327f9dfab`; C3 did not enforce that
value.

### The correction

**A new approved-binding record**,
`docs/SIR_NEXT1_CAPACITY_APPROVED_BINDING.json`, names the exact approved
protocol revision and its document digest. The gate requires the authority to
name **exactly** that revision.

**The record is bound, so it cannot be swapped.** The authority records
`the_approved_binding_digest`; the gate recomputes the record's file digest
and compares it. A different record is a different digest and is refused.

**The gate refuses before the digest check.** If the authority names a
different protocol revision, the gate refuses with the approved value in the
message — before the self-consistency checks are even reached.

---

## 2. The approved implementation revision is enforced exactly

### The defect

C3 accepted the harness revision if it was *any* qualifying ancestor whose
harness file happened to carry the recorded digest. It did not require the
harness revision to be the revision the approved protocol actually permits.

### The correction

**The approved implementation revision is named in the binding record**, and
**cross-checked against the approved protocol document itself**:

1. The gate reads the approved protocol document **at the approved protocol
   revision**.
2. It parses the commit the protocol names as its pinned implementation
   (`the_protocol_pinned_implementation`). **Exactly one pin must be present**;
   zero or several is an error, never a guess.
3. It resolves that pin to an exact 40-character commit.
4. **If the pin and the record disagree, the gate REFUSES.**

That makes the record and the approved protocol **one boundary**, not two
sources of truth that could drift. The protocol remains the single source of
truth for *which implementation is approved*; the record mirrors it.

**The authority must then name exactly that implementation revision.** A
different historical commit whose harness file carries the right digest is
refused, with the message: *"a matching digest at some other commit does not
substitute for the approved revision"*.

The enforcement module is checked at the same revision, so the enforcement
code itself is the approved code.

### The fail-closed proof

An authority was built against this workstation naming the **current HEAD** —
`654ffd29fdda649418cb3cb48d724c7a063a787c` — with digests that match the
working tree exactly. It was **REFUSED**, and **no output directory was
created**:

```
a bound revision identity does not match this repository, so the authority is INVALID:
  - the_harness_revision_binding: revision 654ffd29fdda649418cb3cb48d724c7a063a787c ...
valid = False | permit issued = False
output directory created: False
```

That is the whole point: the code that is running is not the code the
approved protocol permits, so it cannot authorise itself.

### The non-circularity

The binding record is **not** one of the bound files, so it can name a commit
that precedes it. Had the approved implementation revision been stored inside
the enforcement module, the module would have had to contain its own commit
hash — impossible. This is why the record exists and why it is separate.

---

## 3. The output directory is created only after the gate passes

### The defect

`main()` ran `out_root.mkdir(parents=True, exist_ok=True)` **before** the
authority was checked, so a wrong-root invocation created the requested
directory and then refused.

### The correction

The directory creation moved to **after** the gate has passed and issued a
permit. The instrumentation self-test path is explicitly separate and
non-workload, so it creates its own directory as before — it runs no workload
and consumes no unit.

**Verified:** a wrong-root invocation returns 2 and leaves no directory; a
refused invocation without an authority leaves no directory; the
instrumentation self-test still creates its own directory and still runs no
workload.

---

## 4. Regression tests

`tests/test_sir_next1_capacity_c4_authority.py` — **20 new non-workload
tests**, covering:

- **a different historical protocol commit is refused even if its document
  digest matches** — the synthetic repository has a later commit carrying the
  *identical* protocol bytes, so the digest matches exactly;
- **a different historical harness commit is refused even if its file digest
  matches** — the same construction on the harness;
- the exact approved protocol and implementation revisions **are accepted**
  when all other bindings match;
- the required revision is reported for every binding;
- the approved implementation is read from the protocol document; a protocol
  with no pin is refused; a protocol with two different pins is refused; a
  short pin resolves to the exact commit; an unresolvable pin is refused;
- the binding record must name a 40-character commit hash, not a branch; a
  missing record is refused; the real record is valid and names the approved
  R5 commit exactly;
- the binding record's digest is a required authority field and is
  recomputed like the harness digest;
- **a wrong-root invocation is refused without creating that directory**; a
  refused invocation without an authority creates nothing; the directory is
  created when the gate passes; the self-test path still creates its own
  directory and runs no workload.

The C2 and C3 suites were updated for the new required field, the new gate
signature and the approved-binding argument. Their findings are unchanged and
their assertions still hold.

**Totals.** The four capacity suites (C2 62, C3 30, C4 20, C1 instrumentation
28) give **140 passing**. The full NEXT-1 set is **308 tests, all passing**,
executed in three batches against the pushed revision, and the C4 suite passes
again from a fresh clone of the exact pushed head.

**One note on the C4 suite's live fixture.** It exercises the whole CLI path
with the workload function replaced by a recorder, so the gate passes and the
output directory is created. **No workload runs and no unit is consumed**, but
a `results/sir_next1_real_capacity_characterisation` directory is left behind
in whatever tree the suite runs in. It contains only the report the recorder
path writes. The main repository has no such directory.

---

## 4b. Live revision probe on this workstation

Recorded in `docs/SIR_NEXT1_CAPACITY_C4_REVISION_PROBE.json`.

The approved protocol document, read at the approved protocol revision, pins
`c01d736`, which resolves to
`c01d736a2388b55a015b6cf8cd952261bb45de41` — exactly what the binding record
names. **The cross-check agrees.**

| Case | Result |
|---|---|
| The approved protocol revision and the approved implementation revision | ACCEPTED |
| **A later commit whose protocol document is byte-identical** | **REFUSED** |
| A protocol revision that is not a commit | REFUSED |
| A branch name instead of a commit hash | REFUSED |

The second row is the direct test of the third finding. Every commit after
`759cdc09` that did not touch the protocol document carries the **identical**
bytes, so its protocol digest matches the approved digest exactly. C3 accepted
such a commit. **C4 refuses it**, with the message: *"a matching digest at some
other commit does not substitute for the approved revision"*.

---

## 5. What did not change

- The protocol R5 document is untouched.
- The Icarus and ALS inputs are untouched.
- The C2 measurement semantics (paging baseline, collision scope, timing
  names) are untouched.
- The Icarus and ALS identity digest methods are untouched and still
  reproduce the recorded values.
- The C3 bypass removal, output-root equality and revision-content checks are
  untouched — C4 adds exact-revision enforcement on top.

---

## 6. The state this correction produces

**R5 as approved pins implementation `c01d736a2388b55a015b6cf8cd952261bb45de41`,
which predates the C2 enforcement module.** The C4 gate therefore refuses every
capacity authority under R5 as approved, because the approved implementation
does not contain the enforcement code that does the enforcing. The binding
record mirrors R5 exactly, and the cross-check passes — the record and the
protocol agree.

This is the correct fail-closed outcome, and it is the honest consequence of
the reviewer's finding: **the C3/C4 harness is not approved.** The reviewer's
next step — the narrowly scoped protocol revision binding the exact C4
implementation commit — is what makes an authority possible. That revision
must (a) name an implementation commit that *contains* the enforcement module,
and (b) be mirrored in the binding record's two revision fields.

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
| C4 | Submitted for review |
| C4 harness binding | Not approved |
| Protocol revision binding to C4 | Not authorised |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Performance-characterisation authority | NOT ISSUED |

**A working gate is not an issued authority.** The gate now refuses every
invalid authority, accepts a valid one, and — under R5 as approved — refuses
*everything*, because the approved implementation does not contain the gate
itself. The protocol revision is the only thing that can change that, and it
is not the Hybrid Agent's to make.
