# NEXT-1 Capacity Harness — C2 Correction Summary

**Status:** Submitted for review against the C1 review findings. **No workload was executed. No authority is issued or implied.**

This document accompanies the C2 change, which corrects the six issues the independent C1 review raised. It states exactly what changed, what was validated, and what was found in the course of the work.

---

## 1. Governance

| Item | State |
|---|---|
| Protocol R5 | **APPROVED, unchanged** |
| C1 implementation | RETURNED FOR CORRECTION |
| C2 implementation | Submitted for review |
| Harness revision | **changes again** — see §2 |
| Protocol binding to C2 | **Not authorised** |
| NEXT-1 units consumed | **0** |
| Capacity executions | **0** |
| Performance-characterisation authority | **NOT ISSUED** |

**The protocol document was not modified.** R5 stands exactly as approved. Its `c01d736` harness binding was already stale after C1 and is staler still after C2; a narrowly scoped protocol revision binding the exact C2 revision remains the required next step after this review.

**No Icarus or ALS input was touched.** No source file, dataset, checkpoint, identity digest or expected value was modified.

## 2. New revisions

| Artefact | Identity |
|---|---|
| Harness | `scripts/sir_next1_real_capacity_characterisation.py` (modified) — SHA-256 `c99f9404ce4bae5216129d437e8cfd34ce7437aaa7fd800172b4bc8559d5b4f5` |
| Authority module (new) | `scripts/sir_next1_capacity_authority.py` — SHA-256 `5ee5e519f8cbeb8556aa74321d77d12d8c9ba29a6d987bdeeed884d844b43d50` |
| C2 test suite (new) | `tests/test_sir_next1_capacity_c2_authority.py` |
| C1 test suite (modified) | `tests/test_sir_next1_capacity_instrumentation.py` |
| Identity evidence (new) | `docs/SIR_NEXT1_CAPACITY_C2_IDENTITY_VERIFICATION.json` |

| Commit | Contents |
|---|---|
| `47748e902f3fc2c98894d3f00078191be80abe68` | The C2 implementation, tests and this summary |
| `de8961ad864cab10d41e4838fbafe8c8c49e2000` | The live identity-verification evidence artefact (head of the branch) |

The digests are verifiable with `sha256sum` and the commits with `git rev-parse HEAD`.

## 3. Finding 1 — the authority gate now enforces the complete boundary

**The defect.** `the_authority_is_valid()` checked four fields: kind, scope, real-substrate flag, and zero NEXT-1 units. It did not verify expiry, the execution ceiling, the permitted worker levels, the approved protocol commit and digest, the exact harness revision and digest, the host identity, or the bound Icarus and ALS identities. The C1 test suite demonstrated that a four-field JSON was accepted as a complete authority. `--workers` and `--runs-per-worker` were freely configurable and the approved ceiling of 21 was never enforced in code.

**The correction.** A new module, `scripts/sir_next1_capacity_authority.py`, implements the gate. The harness's four-field gate function has been **removed**; a test asserts its absence.

The gate now enforces, in this order:

1. **Complete schema.** Seventeen required fields must be present. The protocol revision must be an exact 40-character lowercase hex commit hash — a branch or tag is refused. The protocol digest must be an exact 64-character lowercase hex digest. The host must carry an identity digest; the substrate record must carry the Icarus source commit, the dataset, connectivity matrix and connectivity nodes digests, the ALS source digest, and all four ALS base checkpoint digests. The output root must be absolute. The maximum execution count may not exceed the approved 21, and the permitted worker counts may not include a level the protocol does not permit. Automatic retry must be prohibited; an additional repetition must require a renewed authority; the authority must record that no preregistered outcome is tested and that no NEXT-1 execution authority is granted.
2. **Expiry.** An explicit ISO-8601 expiry is required and must be in the future. A naive timestamp is treated as UTC. An expiry exactly equal to now is refused. **An expired decision window is not permission.**
3. **Execution plan.** The plan is computed before anything runs. Worker levels must be inside the authority's permitted set, and the total must be inside both the authority's ceiling and the protocol's approved maximum of 21.
4. **Identity re-verification.** Every bound identity is recomputed on this workstation and compared against the authority's recorded value.

**A mismatch invalidates the authority. The expected value is never updated to match the observed value.** A test asserts that the authority file on disk is unchanged after a mismatch and that the reported expected value is still the original one.

### 3.1 The identity digest methods were recovered, not guessed

The protocol records nine identity digests. The C2 gate had to be able to recompute them, which required knowing the exact method behind each. The recorded preflight values were traced back through the session's own tool output to their origin.

Two of them use **different** methods, and confusing them would silently accept a changed tree:

| Identity | Method |
|---|---|
| Icarus run-007 dataset | `sha256sum * \| sha256sum` over the **root-level** files of the snapshot directory. Each line is `<sha256> *<bare-name>` — one space then an asterisk — in C byte order. |
| ALS source | `find . -type f -print0 \| sort -z \| xargs -0 sha256sum \| sha256sum`. Recursive; each line is `<sha256> *./<path>`. |
| Connectivity matrix, connectivity nodes, ALS checkpoints | The plain SHA-256 of the file content. |
| Host identity | SHA-256 of the Windows machine product UUID. |

Both tree methods are reimplemented in pure Python and are **verified against the recorded protocol digests on this workstation**. All eleven bound identities — the dataset digest, both connectivity digests, the ALS source digest, all four checkpoints, the Icarus source commit and the host identity digest — reproduce exactly.

### 3.2 A host defect found and fixed

The `git` on `PATH` on this host is the Hermes desktop app's bundled `git.EXE`, which shadows the system Git and **cannot be executed by a child process**. The gate would have concluded "the Icarus source commit could not be retrieved" and invalidated every authority for the wrong reason. The gate now probes the `PATH` git first and then the known system locations, using the first one that actually runs. The Icarus source commit now verifies as `0b912b6bc064704f6132c94f321c7fff5d1f9b5d`.

## 4. Finding 2 — execution bounds are enforced in code

**The correction.** The plan is computed and validated **before any worker process is created and before any task is submitted**. `_the_real_capacity()` now takes the validated plan and refuses to proceed if:

- the plan's worker levels do not match the request;
- the plan's repetitions per level do not match the request;
- the plan exceeds the approved maximum of 21;
- a stage would take the running total past the authorised budget.

The accounting distinction R5 requires is explicit in the plan: one repetition is one concurrent batch, and the individual workload executions inside it are counted separately. The approved plan is 9 batches and 21 executions.

**Verified against a realistic authority on this workstation:**

| Attempt | Result |
|---|---|
| Valid complete authority, 1/2/4 workers × 3 repetitions | **ACCEPTED** — plan 9 batches, 21 executions |
| Plan of 28 executions (4 repetitions) | **REFUSED** — exceeds the authority's maximum of 21 |
| Worker level 8 | **REFUSED** — not permitted by the authority |
| Authority permitting 50 executions | **REFUSED** — exceeds the approved maximum |
| Authority permitting worker count 8 | **REFUSED** — the protocol does not permit it |
| Authority granting NEXT-1 execution | **REFUSED** |
| Authority permitting automatic retry | **REFUSED** |
| Branch name instead of a commit hash | **REFUSED** |
| Short protocol digest | **REFUSED** |
| Missing expiry | **REFUSED** |
| Relative output root | **REFUSED** |
| The C1 four-field authority | **REFUSED** |
| Dataset digest mismatch | **REFUSED** — authority INVALID |
| Checkpoint digest mismatch | **REFUSED** — authority INVALID |
| Host digest mismatch | **REFUSED** — authority INVALID |
| Harness digest mismatch | **REFUSED** — authority INVALID |

A single-worker run at 3 repetitions is accepted, because it is 3 executions and inside the ceiling. The gate bounds the run; it does not require every run to use all three levels.

## 5. Finding 3 — the paging baseline comparison is complete

**The defect.** Paging recording started before the baseline, but the baseline captured no paging medians, the report carried only peaks, and nothing established how long elevated paging persisted. Background paging could not be distinguished from workload-associated paging.

**The correction.** The paging recorder now reports a **baseline comparison** as well as peaks. The recorder runs across both windows; the baseline occupies the leading samples and the workload period is the rest. The report states:

- the baseline medians for page reads/sec, page writes/sec and page faults/sec;
- the workload-period peaks for reads and writes;
- the **elevation** of the workload period over the baseline median, for reads and for writes;
- the **elevated sample count** and the **elevated duration**, plus the longest continuous elevated run.

**Elevated is defined as the actual disk-paging signal exceeding the baseline median.** The threshold is the baseline itself, not an invented constant. The duration is resolved to the 1-second sampling interval, and the report says so.

If no paging sample was captured during the baseline, the report states that no comparison is possible rather than silently reporting a peak as if it were a comparison.

## 6. Finding 4 — filesystem isolation is stated within its real scope

**The defect.** The collision detector checks the inventories of the workers' output directories. It cannot observe writes to arbitrary locations elsewhere on the filesystem, but the report did not say so.

**The correction.** The report now carries `the_observed_scope`, which states that this is an **inventory-based detector** over the workers' own output directories. It establishes that no two workers claimed the same absolute artefact path, and that no inventory entry resolved outside its own worker's output directory. It explicitly does **not** observe writes to arbitrary locations elsewhere on the filesystem and is **not a comprehensive write-isolation verification**. It also does not prove that no other process wrote to the output root between the inventory and the comparison.

The detector's behaviour is unchanged and still correct: it finds a shared path, and it finds an escaping relative path.

## 7. Finding 5 — the timing semantics are corrected

**The defect.** C1 named the interval after the workload finished `the_shutdown_s`. That interval is the worker's own checkpoint inventory and telemetry observation. It does not measure worker-process termination.

**The correction.** Five distinct quantities are now measured and named separately:

| Quantity | What it measures |
|---|---|
| `the_worker_startup_s` | Substrate load and harness construction. |
| `the_workload_s` | The `run_cell_run` duration. |
| `the_worker_post_run_processing_s` | The worker's own inventory and telemetry work. |
| `the_worker_termination` | **Actual worker-process termination**, observed by the parent watching the worker processes leave the process table. Poll interval 50 ms, 60 s timeout. |
| `the_executor_setup_s` / `the_executor_teardown_s` | The parent's pool bookkeeping. |

The termination observer runs **before** the pool is shut down, so the measurement is the worker's termination and not the executor's teardown accounting. The report carries `the_timing_semantics` stating that these are five distinct quantities and are not interchangeable.

## 8. Finding 6 — non-workload regression tests

`tests/test_sir_next1_capacity_c2_authority.py` — **62 tests**, no workload, no substrate, no real checkpoint:

- **Schema:** a complete authority has no errors; the four-field authority is refused; each of thirteen required fields is removed in turn and refused; a branch name, a short digest, an over-large execution ceiling, an unapproved worker count, a NEXT-1 grant, permitted automatic retry and a relative output root are each refused.
- **Expiry:** an expired authority is refused; an expiry exactly at now is refused; a future expiry is accepted; a naive timestamp is treated as UTC; an unparseable expiry is refused.
- **Identity:** matching identities are accepted; a mismatched protocol digest, a mismatched checkpoint digest, a mismatched dataset digest and a missing identity file each invalidate the authority; the expected value is never updated to the observed value.
- **Plan:** the approved plan is 9 batches and 21 executions; a plan of 28 is refused; an unpermitted worker level is refused; zero repetitions and an empty level list are refused; the gate refuses a run whose plan exceeds the authority; the gate refuses an unpermitted worker level; **the harness itself** refuses a plan mismatched against the request and a repetition-count mismatch.
- **Digest methods:** the glob method and the find method each match their shell equivalents on synthetic trees; the two methods are proven distinct; the glob method is order-independent and content-sensitive.
- **Paging:** the baseline and workload periods are split; elevation, elevated count, elevated duration and longest run are reported; a quiet workload reports no elevation; a missing baseline is declared rather than assumed; the peak and the baseline are distinct quantities.
- **Isolation:** the report states what the detector cannot establish; the detector still finds a shared path.
- **Timing:** the source no longer contains `the_shutdown_s`; the five distinct quantities are present; the termination observer reports what it watched and handles the empty case.
- **End-to-end:** the harness refuses without an authority, refuses a malformed authority, **refuses the C1 four-field authority**, and the self-test still needs no authority and still runs no workload.

The C1 test file was updated: it no longer tests the removed weak gate. It now asserts the weak gate function is **gone**, and that the harness refuses the four-field authority through `main()`.

## 9. Test results

| Suite | Result |
|---|---|
| `test_sir_next1_capacity_c2_authority.py` (new) | **62 passed** |
| `test_sir_next1_capacity_instrumentation.py` (C1, updated) | **28 passed** |
| NEXT-1 suites (independence, runner and ledger, harness integration) | **96 passed** |
| **NEXT-1 total** | **186 passed** |
| SIR-ICE double/protocol suites (harness, readiness, telemetry, stateless control) | **51 passed, 6 skipped** |
| Instrumentation self-test on this workstation | **10 of 10 channels pass**, 0 workload executions |
| Live gate probe against a realistic authority | **12 of 12 real identities match** (recorded in `docs/SIR_NEXT1_CAPACITY_C2_IDENTITY_VERIFICATION.json`) |

The self-test still records `the_workload_executions: 0` and `the_next1_units_consumed: 0`. The results directory `results/sir_next1_real_capacity_characterisation` **does not exist** — no workload has ever run.

**Environment note, as in C1:** the Hermes app's bundled `git.EXE` shadows the system Git and cannot be executed by child processes. The NEXT-1 suites that spawn `git` need `C:\Program Files\Git\cmd` on `PATH`. The C2 gate itself no longer needs this — it resolves a working git itself (§3.2).

## 10. What was deliberately NOT done

- **No workload execution.** Zero of the 21 planned executions ran. The self-test's `_the_real_workload_unit` is monkeypatched to raise, and the self-test passed.
- **No protocol change.** R5 stands as approved.
- **No Icarus or ALS input was touched.** No source file, dataset, checkpoint or identity digest was modified.
- **No expected digest was updated.** Every recorded value in the protocol and in the preflight report stands exactly as it was.
- **No authority issued**, and nothing here is an execution authorisation.
- **No scientific endpoint** was read, produced or interpreted.

## 11. One disclosure about the earlier preflight report

While recovering the identity digest methods, a discrepancy surfaced in the preflight report of 15 December. That report stated the run-007 directory digest was independently calculated and matched `72da556f…`. The underlying terminal output from that preflight shows the command that produced it returned `33fa5942…` — and the recorded value `72da556f…` is the digest of the **root-level `sha256sum *` glob**, which is a different command from the `find`-based one that was actually run at that moment.

The recorded value is correct for the root-level glob method, and the C2 gate reproduces it exactly. But the preflight report's method description and its "independently calculated" claim did not correspond to the command whose output it cited. **This is disclosed because it bears directly on the reviewer's own caveat that "the reported 28, 124 and 51 test results remain agent-reported."**

Two points follow:

1. **The identity values themselves are correct.** All eleven bound identities have now been independently recomputed by the C2 gate and match the protocol exactly. The C2 verification is reproducible from the source, not agent-reported.
2. **The gate is now the authority on this question, not a report.** A future authority cannot rely on a written preflight claim, because the gate recomputes every digest from the files themselves at run time and refuses on any mismatch.

The preflight report has been left on disk unchanged. Its "independently calculated" wording for that one row is not accurate, and that is stated here rather than quietly corrected in place.

## 12. Requested decisions

1. Review the C2 change against the six C1 findings.
2. Approve or return the C2 implementation.
3. If approved, authorise a **narrowly scoped protocol revision** binding this exact new harness revision and digest.
4. Re-run the affected identity and instrumentation checks against that revision.
5. Only then consider issuing the separate performance-characterisation authority.

**The gate is now capable of accepting a valid authority and refusing every invalid one.** That does not mean an authority should be issued: issuing one is a separate decision, and the protocol binding still needs its narrowly scoped revision.
