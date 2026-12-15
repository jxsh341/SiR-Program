# NEXT-1 Capacity Characterisation — C3 Correction Summary

**Scope:** the three findings of the independent C2 review only. No redesign of
R5. No change to the Icarus or ALS inputs. No workload was executed.

**Status:** submitted for review. The harness identity has changed again, so
the protocol's pinned implementation (`c01d736`) is now further out of date
and needs its narrowly scoped protocol revision before any authority is issued.

| Artefact | Identity |
|---|---|
| Implementation commit | `54264fdd6b9139f60cd115e47dd16801eca6e42e` |
| Gate-probe evidence commit | `04dc5129860c432ed6560ea1eabdc3bbbcebb3b3` |
| Harness (`scripts/sir_next1_real_capacity_characterisation.py`) | SHA-256 `275a967d67e8e1e0b748156f8a34c923cbe6cfceb543a45dc65f96626de8e8d6` |
| Enforcement module (`scripts/sir_next1_capacity_authority.py`) | SHA-256 `da90661ab416ce1a23d9bdce8b530d91459100d5abd0b5603dbb99e05b6b92eb` |
| Live gate probe | `docs/SIR_NEXT1_CAPACITY_C3_GATE_PROBE.json` |

---

## 1. The identity-verification bypass is gone

### The defect

C2 introduced `--skip-identity-verification`. The help text called it
diagnostic-only, but the flag set `verify_identities=False` on the gate, and
the gate then returned a valid check that the harness used to reach the real
workload. A warning in the command-line help is not an enforcement mechanism.

### The correction

**The flag does not exist.** It was removed from the parser entirely — not
disabled, not hidden, not made to require a second flag. The harness's
`--help` now lists only `--performance-characterisation-authority`,
`--instrumentation-self-test`, `--workers`, `--runs-per-worker` and `--out`.

**The gate has no switch.** `the_check_authority` has no `verify_identities`
parameter. Identity verification is unconditional on the execution-capable
path.

**The test-only concession cannot reach the workload.** The schema, expiry and
plan rules can be exercised without a matching workstation through
`the_check_authority_schema_only`, which is a **separate function** that:

- never verifies identities, and
- always returns `the_execution_permit = None`.

**The workload requires an authentic execution permit.** `_the_real_capacity`
now takes `the_permit` and refuses unless the permit is authentic. The
permit is a frozen dataclass carrying a module-private token
(`_THE_PERMIT_TOKEN`) that only the gate can supply, so a permit cannot be
forged by constructing the dataclass with an arbitrary token. The permit also
**binds the plan and the output root**, so the caller cannot substitute a
different plan or a different output location after the gate has spoken.

**Every refusal mints no permit.** Any failed boundary check returns a check
with `the_execution_permit = None`.

---

## 2. The output root is enforced

### The defect

The authority schema required an absolute `the_output_root`, but the harness
accepted `--out` independently and used that path for execution. No equality
check existed between the bound root and the path actually used, so an
authority could bind one location while the workload wrote to another.

### The correction

**The requested root is passed to the gate.** `the_check_authority` takes
`the_output_root` and calls `the_output_root_is_bound`.

**Both paths are resolved before comparison.** A trailing separator, a
redundant `.` segment and a `..` segment all resolve to the same location and
are accepted; anything that resolves differently is refused. The comparison is
between resolved `Path` objects, never between raw strings.

**The mismatch is refused before any worker is created or any task
submitted.** It is one of the checks performed inside the gate, ahead of the
identity and revision checks, and it never yields a permit.

**The permit binds the root.** `_the_real_capacity` independently re-checks
that the output root it is about to write to equals the root the permit binds,
so the binding is enforced at the point of use as well as at the gate.

**The report records the binding** under `the_output_root_binding`, with the
bound root, the requested root and the explicit semantics.

---

## 3. The revision identities are verified

### The defect

The gate recomputed the protocol document digest and the harness file digest,
but only checked that the recorded protocol revision *looked like* a 40-
character hash and that the harness revision was non-empty. Those are
structural checks. A matching file digest could silently substitute for a
mismatched commit identity.

### The correction

`the_verify_revision_bindings` checks each bound revision against the
**repository**, not merely against a file digest. Each of the protocol
revision and the harness revision must:

1. be an exact 40-character hex commit hash;
2. name a commit that **exists** in this repository (`git cat-file -e`);
3. be an **ancestor of HEAD**, so it describes code in the current history;
4. contain the bound file with **exactly the recorded digest**.

**The digest is read AT the bound commit.** `the_git_blob_at_revision` runs
`git show <revision>:<path>` and hashes those bytes. This is what closes the
defect: if the recorded digest matches the working tree but the bound commit
carries different content, the authority is refused. A matching digest does
not substitute for a mismatched commit identity.

**`the_harness_digest` is now a required authority field.** The revision
binding needs the harness digest to bind against; it was previously
consumed but not required by the schema.

**THE ENFORCEMENT MODULE ITSELF IS BOUND.** An authority that binds the
harness but not the module that *enforces* the boundary would leave the gate
unbound: tampering with the gate would go undetected while the harness it
guards remained unchanged. `the_authority_module_digest` is therefore a
required field, recomputed at runtime as an ordinary identity binding, and
the authority module is checked **at the bound harness revision** alongside
the harness file.

**The results are reported.** The gate returns `the_revision_results` and the
report records them under `the_revision_bindings` with the explicit
semantics.

### Git plumbing added

`the_git_executable` (already present in C2, resolving hosts where the `git`
on `PATH` cannot be executed by a child process), plus:

| Function | Purpose |
|---|---|
| `the_git_commit_exists` | Does the revision name a real commit? |
| `the_git_is_ancestor` | Is the revision in the current history? |
| `the_git_blob_at_revision` | The file content AT that commit |

Three bindings are now verified at the revision level: the protocol document
at the protocol revision, the harness file at the harness revision, and the
enforcement module at the harness revision.

---

## 4. Regression tests

`tests/test_sir_next1_capacity_c3_authority.py` — **30 new non-workload
tests**, covering:

- the CLI flag does not exist in the source;
- the gate has no `verify_identities` parameter;
- the schema-only helper never issues a permit;
- the real workload refuses with no permit, with a forged permit, with a
  permit for another output root, and with a plan that does not match the
  request;
- a different output root is refused; an equivalent one is accepted; the
  comparison is by resolution;
- a revision that is not a commit, not a commit hash, or outside the current
  history is refused;
- the enforcement-module digest is a required field and is re-verified like
  the harness digest;
- **a matching digest at the wrong revision is refused** — the direct test of
  the third finding;
- the real repository's own protocol and harness bindings resolve at a real
  commit;
- a gate refusal never issues a permit.

The C2 suite was updated for the new gate signature. Its `verify_identities=
False` calls became `the_check_authority_schema_only` calls; the five
identity-verification tests now call the real gate with the output root.

**Totals.** The three capacity suites (C2 62, C3 30, C1 instrumentation 28)
give **120 passing**. The full NEXT-1 set is **288 tests, all passing**, and
the three capacity suites pass again from a fresh clone of the exact pushed
revision.

---

## 4b. Live gate probe on this workstation

Seven cases against a complete, realistic authority built from this
workstation's own state. Recorded in `docs/SIR_NEXT1_CAPACITY_C3_GATE_PROBE.json`.

| Case | Result | Permit |
|---|---|---|
| A complete authority at the C3 commit, correct output root | ACCEPTED | issued |
| A different output root | REFUSED | none |
| A protocol revision that is not a commit | REFUSED | none |
| A harness revision that is not a commit | REFUSED | none |
| A branch name instead of a commit hash | REFUSED | none |
| **A matching working-tree digest at the WRONG commit** | **REFUSED** | none |
| A tampered enforcement-module digest | REFUSED | none |

The accepted case matched **13 of 13** bound identities and **3 of 3**
revision bindings, and the issued permit bound the output root and the
21-execution plan.

**The sixth row is the direct test of the third finding.** The recorded
harness digest was the C3 file's digest, which matches the working tree, but
the recorded harness revision was the C2 commit — whose harness file differs.
The working-tree identity check passes; the revision binding still refuses,
because the digest is read **at** the bound commit.

### End-to-end through the harness's own CLI

The workload function was replaced with a recorder, so nothing ran, and the
real CLI was invoked with the live authority:

| Invocation | Exit | Workload function reached |
|---|---|---|
| `--out` = the authority's bound root | reached | yes — with an authentic permit, the bound root and the 21-execution plan |
| `--out` = a different root | 2 | **no** |

The wrong-root invocation never reached the workload function at all: the
gate refused before any worker could be created.

---

## 5. What did not change

- The protocol R5 document is untouched.
- The Icarus and ALS inputs are untouched.
- The C2 measurement semantics (paging baseline, collision scope, timing
  names) are untouched.
- The Icarus and ALS identity digest methods are untouched and still
  reproduce the recorded values.

---

## 6. Governance state

| Item | State |
|---|---|
| Protocol R5 | APPROVED, unchanged |
| C1 | RETURNED |
| C2 | RETURNED FOR CORRECTION |
| C3 | Submitted for review |
| C3 harness binding | Not approved |
| Protocol revision binding to C3 | Not authorised |
| NEXT-1 units consumed | 0 |
| Capacity executions | 0 |
| Performance-characterisation authority | NOT ISSUED |

**A working gate is not an issued authority.** The gate now refuses every
invalid authority and accepts a valid one; it does not itself authorise
anything. The protocol's pinned implementation commit is now three
implementations behind, so the narrowly scoped protocol revision binding the
exact C3 harness revision must happen before an authority is considered.
