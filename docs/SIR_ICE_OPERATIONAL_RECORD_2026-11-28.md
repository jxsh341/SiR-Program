# SiR-ICE — Operational Record

**Owner away-mode period beginning 2026-11-28.** One concise record, maintained as the protocol requires. Everything below is backed by tool output from this period.

---

## 0. THE EXECUTION-CONTROL MECHANISM IS ANCHORED, AND THE FIFTH GRANT AWAITS THE OWNER

**The owner's second integrity question, of 2026-11-29: the guard and the launcher enforce the authorization boundary while sitting outside it — so they could change without the package noticing.** That is now closed.

### The gap

The scientific package binds 43 files. The **register guard**, the **guarded launcher** and the **ledger verifier** enforce the authorization boundary, and they are deliberately *not* among the 43 — the ledger must be writable during an execution. But without an anchor, **the mechanism that says "STOP" would itself be unprotected**: a change to the guard or the launcher would leave the 43-file package byte-identical while the thing enforcing its restrictions changed.

### The fix: a second, separate package

| Artifact | What it binds |
|---|---|
| **the scientific package** | the 43 files — the design, the implementation, the config, the verifier, both substrates |
| **the control package** | the guard, the launcher, the independent ledger verifier |
| **the grant** | **both** packages' digests |

**The chain is: the owner's grant → the control package's digest → the control files' digests.** A change to the guard or the launcher changes the control package, which changes its digest, which the grant does not name, and the gate refuses.

**The scientific package's 43 bindings are untouched.** The control package is a *separate* artifact with its own digest; the scientific package's digest does not move when the control package is rebuilt. Two tests assert this explicitly, because the fix could easily have been implemented by expanding the binding instead.

### The refusal does not depend on the launcher being honest

**The check is in the BOUND GATE (G2c), not only in the launcher.** The worker — bound — consults the bound gate at its own boundary, so the owner-anchored chain enforces the refusal whatever the launcher does. A compromised launcher that skipped its own check would still be refused by the gate.

The launcher **also verifies itself**, on **both** of its paths. The first version had the check only on the execution path, and the `--seal` path bypassed it — caught by testing, and the proof is in the commit: with the guard modified, the launcher refuses with *"REFUSED: NO EXPERIMENTAL UNIT WILL START"*, and it catches the launcher's **own** modified bytes, because it verifies itself.

### The ledger verifier is genuinely independent

`scripts/sir_ice_ledger_verify.py` re-implements the chain check **from the specification** and does **not** import the writer. A verifier that calls the same `entry_hash()` the writer calls cannot catch a bug *in* that function — the writer would write the wrong hashes and the verifier would recompute the same wrong hashes and agree. The independence is asserted by an **AST check on the imports**, not a substring check (the verifier's docstring names the writer in order to explain why it exists).

**It detects MODIFICATION, DELETION, REORDERING, a BROKEN LINK and a MALFORMED line**, and reports an intact ledger as intact.

### Verified

- The bound gate's G2c **refuses** a grant that claims execution and names no control package, a grant naming a stale control digest, and a control package whose control file has changed; it **passes** a record claiming no execution, for the right reason.
- The launcher refuses a changed control file before anything runs.
- **171 tests pass.** The grant path reaches a stable **20/20** across three regenerations.

### The state

| | |
|---|---|
| the scientific package | `c77752878fdea4e690748c99fe943c1f8aec30e3a69dbaa2be2efc2e7b4cf6b1` |
| the control package | `4affb4fa93f5fc1202f4e953eed15a8b6bafd1d85b2fa551454ce7ca41efb59b` |
| the config | `e9d51b3543008cca5f75214e38154b22f38da9928c3a29625420814068bd393c` — unchanged throughout |
| the bound-files commit | `c12bc1c5fde5bdb19aefe8fb92a0cd874a816e36` |
| the bindings | **43** — unchanged |
| the valid unit | 1 (C0/seed 0/restart 0) — verifier **25/25**, sha256 verified |
| the scope | **1 of 240 consumed**, 239 remaining |
| the fifth grant | **AWAITING THE OWNER** — the template names both packages and carries all the accepted conditions |

---

## 0. THE REGISTER/DIGEST LIFECYCLE IS FIXED, AND THE FIFTH GRANT AWAITS THE OWNER

**The owner's assessment of 2026-11-29: the pre-flight ACCEPTED, the remaining 239 NOT YET AUTHORIZED, and the register/digest lifecycle issue to be resolved first.** That issue is now resolved.

### The defect, in one sentence

`docs/SIR_DECISIONS_REGISTER.md` is the project's running register of outcomes **and** one of the 43 authorization-bound files; the package's digest tracks the commit that last touched any bound file; so recording an outcome during an execution moves the package anchor and invalidates the grant authorizing that execution.

### The fix, in three parts — none of which touches a bound file

| | |
|---|---|
| **The ledger** | `results/SIR_ICE_EXECUTION_LEDGER.jsonl` — append-only, **hash-chained**, and **deliberately unbound**. Each entry carries the sha256 of the entry before it. |
| **The guard** | `scripts/sir_ice_register_guard.py` — compares the bound files' digests with the authorizing grant's, and reports a difference as an **AUTHORIZATION VIOLATION**, not a housekeeping mismatch. Also takes a **seal**. |
| **The launcher** | `scripts/sir_ice_guarded_launcher.py` — **seals → runs → verifies → records**, and never touches the register. The scheduler and worker are bound, so the guard lives outside the bound set and **wraps** the scheduler. |

**The hash chain earns its place on the removal case:** removing a line leaves every remaining line's own hash intact, so a content-only verification would miss it. The *link* catches it. The ledger also **refuses to extend a broken chain** — otherwise the damage would be indistinguishable from a longer history.

**The reconciliation is deferred by design.** The ledger's entries render into register rows as *text*, carrying the entry's hash and the artefact's sha256; the operator appends them to the register **after** the execution, when moving the anchor costs nothing.

### The authorization is not weakened

**The 43 bound files are preserved exactly, and the register REMAINS bound** — it is the *decision* record. Removing it would weaken the authorization rather than protect it. What changed is *where* operational outcomes are written during an execution, not *what* is authorized. Two tests assert this explicitly, because the fix could easily have been implemented by weakening the binding instead.

### Verified

- Writing to the ledger **does not move the package's digest** — `6b58e89e…` before and after, and after a full re-freeze.
- The guard **detects a simulated mid-execution register edit** and reports it as a violation; clean after the restore.
- The **duplicate refusal** works against the real scope root: a request including `C0_seed00_restart0` is refused.
- 19 new tests, each mutation proven by reintroducing it and confirming the check fails. **157 tests pass in total.**
- The grant path reaches a stable **19/19** across three regenerations.

### The state

| | |
|---|---|
| the package | `6b58e89e79a2aef89cec15c673384aecb0bae2c325bbbcf93e430c0f52363ed2` — the committed artifact, reproducible |
| the bound-files commit | `c9df8d59defab5f4f6829c583bdc19209bcee87b` |
| the bindings | 43 resolved; 0 unresolved |
| the valid unit | 1 (C0/seed 0/restart 0) — verifier **25/25**, sha256 verified |
| the scope | **1 of 240 consumed**, 239 remaining |
| the fifth grant | **AWAITING THE OWNER** — the template is prepared and carries the owner's five conditions |

---

## 0. THE FOURTH GRANT WAS ISSUED, AND THE PRE-FLIGHT IS RUNNING

**The owner's FOURTH grant was received and recorded VERBATIM** (364 characters, including the authorization paragraph and the staging paragraph; it round-trips byte-for-byte out of the JSON). The granted digest `5deb6cfa…` was verified **before** the grant was written to be the **committed artifact** — live == committed == the owner's named digest, byte-for-byte, on a clean tree, and reproducible by consecutive freezes.

**The gate status was regenerated against it to `PASS - ALL SECTION 4 CHECKS PASS`**, verified independently at **both** the WORKER boundary (workers=1) and the SCHEDULER boundary (workers=4) using the gate's own entry point with the real config — not by re-reading the generator's output.

### The first launch was REFUSED, and the refusal was right

The first launch was refused at the worker's boundary with `REFUSED run_scope_exhausted: the cell-run does not run — G10 the run scope is not exhausted: the record names no n_planned_cell_runs`.

**G10 IS CHECKED AT THE WORKER'S BOUNDARY, NOT AT THE GATE-STATUS BOUNDARY.** So the grant reached a 19/19 gate status and was then refused when the worker started. **The root cause is a TEMPLATE DEFECT, not an owner error**: the grant was built from the template, and the template did not carry `execution_scope_if_granted` — a field the third grant had. **A grant that enforces its authorisation by FLAGS but not by a COUNT is an unbounded authorisation in practice**: the flags stay true after the scope is spent. The grant now names the scope — 240 planned cell-runs, 96 experimental and 144 control, the four cells and the four phases — and the template now carries it, with its steps updated to say to check it and the failure mode named.

**NO CELL-RUN OCCURRED.** The refusal happened **before** execution: the outdir was never created, the scope root still held 0 of 240 cell-runs, and no experimental unit was consumed. **This is a safeguard working, not a failed cell-run**, and the owner's "no automatic retry of a failed real cell-run" rule is not engaged by it.

**THE PRE-FLIGHT COMPLETED** (C0, seed 0, restart 0, `--real`, one compute thread) at 22:51:58, and **THE INDEPENDENT INTEGRITY VERIFIER PASSED IT 25/25.**

| Receipt | The defective run | **This run** |
|---|---|---|
| the cued population's spikes | 0 | **138,300** |
| the driven population's spikes | 0 | **1,179,390** |
| the pristine weight hash | `''` | **`'384406e9278ae0c0'`** |
| the readout population's rate | 1.8615 Hz (the whole-brain mean) | **0.0 Hz (MN9_L's own column)** |
| the verifier | 19/19 (it passed the defect) | **25/25** |

**The readout's 0.0 Hz is a correctly sourced measurement, not a missing one** — proved three times over: it is read at MN9_L's own column, the channel's MN9_L column also reads 0.0 Hz, and the run's own probe criteria report the MN9_L mean over 24 trials at both cues as 0.0 Hz. The probe is cue-only and MN9_L is sugar-specific, so silence is expected there.

**THE SCOPE IS CONSUMED: 1 of 240.** A passing pre-flight is the first of the 240, not a free rehearsal. **The remaining 239 are ELIGIBLE under this grant but NOT started** — the owner's assessment is required before the larger launch.

**THE ACCOUNTING IS THREE-WAY**, in `results/SIR_ICE_EXECUTION_ACCOUNTING_LEDGER.json`: **attempted execution 9** (plus 2 refusals that produced no output), **valid completed units 1**, **scope consumed 1 of 240**. The ledger exists because the scope counter alone is not a history.

---

**THE PRE-FLIGHT IS NOW RUNNING** (C0, seed 0, restart 0, `--real`, one compute thread) under the fourth grant, with 14/14 pre-launch checks passed and the gate confirmed at the worker's own boundary.

### Two scheduler semantics, established BEFORE the 239 is launched

**1. THE SCHEDULER DOES NOT SKIP COMPLETED UNITS, AND THE PRE-FLIGHT IS THE QUEUE'S FIRST UNIT.** `run_unit` renames any existing outdir to `.failed` and re-runs the unit from scratch — there is no "if already COMPLETE, skip". The queue's first entry is `C0_seed00_restart0`, which **is** the pre-flight's unit. So running the scheduler as-is would re-run the pre-flight, consume a **second** scope slot for a unit the owner authorized once, and replace its evidence. That is not permitted. **THE RESOLUTION IS OPERATIONAL, NOT A CODE CHANGE**: the 239 are executed through the scheduler's own public `execute()` with the pre-flight's unit removed from the unit list. **No file is changed, so the package digest is UNCHANGED and the owner's grant still anchors it** — verified: live == committed == `5deb6cfa…`, byte-for-byte, on a clean tree. The exclusion was proved without running anything: 240 units in the queue, the pre-flight removed, **exactly 239 remaining**, and G10 satisfied at 0 of 240 consumed.

**2. THE SCHEDULER'S RESTART RULE IS THE PREREGISTERED ONE, NOT A CONFLICT.** `MAX_RESTARTS = 2`, so a failed unit is restarted from scratch in a fresh process under the same (seed, restart, cell) identity. That is the **predetermined** rule, specified in the performance assessment §3.4: *"A failed cell-run is restarted from scratch in a fresh process... Maximum 2 restarts; after that the cell-run is recorded as FAILED and the run set is reported as incomplete — never silently dropped, never substituted with another cell's data, and never excluded from the denominator."* The owner's *"no automatic retry of a failed real cell-run"* rule was stated **for the pre-flight**, and it was honoured there: the pre-flight was not re-run, and a failure of it means STOP. The remaining 239 are governed by the preregistered rule the scheduler implements. **No preregistered parameter is changed, and no run set is reduced.**

---

## 0. THE THIRD GRANT WAS ISSUED, THE PRE-FLIGHT RAN, AND IT FOUND A DEFECT

**The owner's third grant was received and recorded VERBATIM** (981 characters, including the authorized execution sequence and the six binding restrictions; it round-trips byte-for-byte out of the JSON). The gate status was regenerated against it to `PASS - ALL SECTION 4 CHECKS PASS`, verified independently at **both** the WORKER boundary (workers=1) and the SCHEDULER boundary (workers=4) on a clean tree. The granted digest was verified as the **committed artifact** before anything ran: live == committed == `32df699e…`, byte-for-byte.

**THE PRE-FLIGHT RAN — C0, seed 0, restart 0, `--real`, one compute thread — and COMPLETED on the REAL substrates.**

### What it established (substantial)

| Evidence | Value |
|---|---|
| The channel was **DELIVERED** | the cue column at **85.19 Hz** |
| The substrate's own response | **7,892,790 spikes** |
| The ALS in the no-learning control | **0 optimiser steps** — the *correct* outcome for C0 |
| The pristine restore | returned the ALS to its pristine hash |
| Checkpoint selection | the **validation** split only; the test split never evaluated |
| The completion marker | agrees with the record |
| The substrate path | recorded in the evidence itself (`substrates: "real"`) |

**The cell-run pipeline works on the real substrates.**

### What it did not establish — and why the 239 did not run

Its receipts carried a **constant zero** for `icarus_cued_population_spikes` and `icarus_driven_population_spikes`. Two defects caused it:

1. **The real driver's `_drive` discarded the population columns** it had just applied the drive to — so the counters read an empty list.
2. **The probe passed the cue's BODY ids** (15957, 16327) where the spike vector's **NEURON columns** (3719, 3890) are required; the ids fell outside the vector's width and were silently dropped.

**The deeper finding: the defect was invisible to the verifier as it stood.** A zero is a *valid* receipt value, so every check that read it passed. The verifier asked *"is this field present and plausible?"* where it needed to ask *"is this field a MEASUREMENT?"*

Both defects are **fixed**; two regression tests were written and each was verified to **fail against a copy with its defect reintroduced**; the verifier now checks the two counts **directly** and **rejects this run's evidence at 20/22** where it passed 19/19 before; and the mutation test now carries **23 corruptions**, all caught by their named checks.

### The owner's rules, honoured exactly

| Rule | What was done |
|---|---|
| Any gate failure means STOP | The gate never failed — but the receipt defect was an integrity failure. |
| Any pre-flight integrity failure means STOP | **The remaining 239 units were NOT started.** |
| No automatic retry of a failed real cell-run | **The pre-flight was NOT re-run** — re-running it needs a fresh grant, and you are unavailable. |
| No digest rebinding or scope changes | **The grant was NOT rebound.** Its `the_package_sha256` is unchanged at `32df699e…`, so it still names exactly what you authorized. |
| The six quarantined runs remain excluded | Honoured; their hashes unchanged. |
| ALS, Icarus and frozen SLIC baselines untouched | ALS `b9c6d3d`, Icarus `5a82c8f`, both clean. |

**The evidence is preserved verbatim and excluded** at `results/sir_ice_runs_QUARANTINE_PREFLIGHT_DEFECTIVE_RECEIPTS_2026-11-28` — a *sibling* of the scope root, exactly as the six unauthorized runs and the failed first attempt are kept, so an excluded run can never be counted against the scope by G10's recursive glob. **The scope consumed by a valid unit is 0 of 240.**

---

## 0. THE GRANT HAS BEEN ISSUED — THE PRE-FLIGHT IS RUNNING

**The owner's third grant was received and recorded VERBATIM** (981 characters, including the authorized execution sequence and the six binding restrictions; it round-trips byte-for-byte out of the JSON).

| Step | State |
|---|---|
| 1. The statement recorded verbatim | ✅ `authorization/…_grant_2026-11-28_third.json`, committed at `0397740` |
| 2. The gate status regenerated against that grant | ✅ verdict **PASS - ALL SECTION 4 CHECKS PASS**, committed at `eba271c` |
| 3. 19/19 PASS required | ✅ **19/19 at the WORKER boundary (workers=1)** and **19/19 at the SCHEDULER boundary (workers=4)**, independently verified, on a clean tree |
| 4. Exactly one real pre-flight | 🔄 **RUNNING** — C0, seed 0, restart 0, `--real`, threads pinned to 1 per the performance assessment's O2 |
| 5. The independent integrity verifier | ⏳ runs when the pre-flight completes |
| 6. The remaining 239 | ⏸ **NOT STARTED.** Permitted only after step 5 passes. |

**The granted digest was verified as the COMMITTED ARTIFACT before anything ran:** live `32df699e…` == committed `32df699e…` == the owner's granted digest, byte-for-byte. The tree was clean, the ALS was at `b9c6d3d` and Icarus at `5a82c8f`, both untouched.

**The pre-flight has passed the gate and is executing.** It has written the pristine checkpoint — the real ALS checkpoint (193 KB) and the real Icarus substrate's own manifest, nodes, state and weights (915 KB) — which is the substrate's own documented format, and is the evidence that the REAL substrates were loaded rather than the doubles. It is running at ~94% CPU and 0.33 GiB RSS.

**The record is written LAST** (after the evidence), so a running unit shows no `cell_run.json` yet — and the scope counter therefore still reads 0 of 240 consumed, which is correct: the unit is not complete until its record and its COMPLETED marker exist.

**THE PRE-FLIGHT'S PROCESS:** `pid 28872`, ~94% of one core, 0.33 GiB RSS, one compute thread (the performance assessment's O2), stable across every check. The run is CPU-bound on the real substrate's own trials, not stalled: the pristine checkpoint is the real ALS checkpoint (193 KB) and the real Icarus substrate's own manifest, nodes, state and weights (915 KB), written in the substrate's own documented format.

**THE EXPECTED RUNTIME:** the performance assessment measured **13.0 s per cell-seed per unit of G**, and **≈18.6 h of CPU for the 240-unit set at G = 12 on one worker** — so a single cell-run is on the order of minutes to tens of minutes. The `cell_run.json` and the `COMPLETED` marker are written **last** (the marker after the evidence), so an in-flight unit shows no record — and the scope counter correctly still reads 0 of 240 consumed, because a unit is not complete until both exist.

**Any gate failure means STOP. Any pre-flight integrity failure means STOP. No automatic retry.**

---

## 1. Authorization status

| Item | State |
|---|---|
| Real-substrate execution | **NOT AUTHORIZED.** No valid owner grant exists. |
| Class | **D — authorization failure.** The owner's absence is not authorization. |
| The candidate package | `authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json` |
| Its SHA-256 | `32df699e9afe7a5eec540ab18e0d9ca813e4e43694be576489ced9da7837e03e` |
| Config SHA-256 | `e9d51b3543008cca5f75214e38154b22f38da9928c3a29625420814068bd393c` (unchanged since the first grant) |
| Bound-files commit | `c29f2c7512ef078f46bb9f000435565882e9ccbe` |
| Bindings | **43** resolved, 0 unresolved, 0 mismatched |
| Scope consumed | **0 of 240.** No cell-run completed. |

**The digest is the committed artifact, byte-for-byte.** Two consecutive freezes reproduce it, and the freeze script now *asserts* live == committed at HEAD. Every digest before this one named a state no commit held.

**Grant path, proven in both directions:**

- A **simulated** grant reaches **19/19 PASS and stays there** across three consecutive regenerations — a fixed point, not a transient.
- **No grant** → **13/19**, verdict STOP.
- The grant **without** the corrected `location_note` → refused at **17/19 forever** (this was the defect; it is fixed).

The template at `authorization/templates/sir_integrated_cognitive_experiment_execution_successor_grant_TEMPLATE.json` carries the ten steps and the exact digest.

---

## 2. Work completed

| # | Fix | Class | Evidence |
|---|---|---|---|
| 1 | **The grant path was inert.** The template's `location_note` was the *package's* — it said the record "grants no authority". A grant that says that while its status says GRANTED is self-contradictory, and G1 refuses it permanently. **The owner's next grant would have been refused at 17/19 with no indication the grant itself was the problem.** | A | Proven in scratch, both directions, on this package. Fixed; committed. |
| 2 | **Two receipt fields were declared and never written.** `icarus_cued_population_spikes` and `icarus_driven_population_spikes` were assigned nowhere on any path, so every evidence record carried a constant `0` — indistinguishable from a measured zero — while prereg §8 explicitly requires them. | A | Now `Optional[int]` = `None` (None = not measured; a measured zero is real). Measured from the substrate's own spike vector at the population's columns. **Rehearsal path: cued 20400, driven 20400, total 40800 — they sum to exactly the total.** |
| 3 | **The pre-flight's criteria were not authorization-bound.** The verifier was committed but not among the package's bindings, so the criteria deciding whether the pre-flight passes could change after a grant without the gate noticing. | A | The package now carries **43** bindings. |
| 4 | **The verifier had three real holes.** (a) a **zero-filled channel passed** — a present-but-all-zero receipt is exactly what a missing substrate observation looks like; (b) it was **not dependency-free** despite its own documentation — it imported the harness, which imports numpy, the very ABI conflict its design was meant to avoid, and a crashed verifier looks like a passing one; (c) its **path discriminator was wrong** — it keyed on a receipt hash the doubles populate *identically* to the real substrate, so it demanded a channel receipt the doubles cannot produce. | A | Found by a **new mutation test** (19 corruptions, each asserted caught by its named check). All three fixed. **Proven: the verifier imports and verifies with numpy blocked, from outside the repository.** The doubles rehearsal now verifies **19/19** with the path correctly identified as `doubles`. |
| 5 | **The worker recorded the substrate path only in the COMPLETED marker** — a separate file that can be absent — so the verifier, which reads `cell_run.json`, could never see it. | A | The path is now in the evidence itself, with the scope. |
| 6 | **The gate's convergence test depended on the host's ambient memory.** G9 reads live available RAM, so the test failed on a busy desktop and would have passed on an idle one. A test whose result depends on ambient state is not evidence. | A | The test now pins the memory reading and restores it. A **new** test asserts the guard still refuses a short host (0.25 GiB against 1.69 GiB required). The guard is unchanged; its coverage is now explicit. |

**Register:** D59 records all of the above.

---

## 3. Failures and root causes

| Failure | Root cause | Classification | Disposition |
|---|---|---|---|
| `test_the_gate_status_generator_converges_to_pass_once_the_owner_grants` failed on G9 | The host had 1.48 GiB available (90% used) against the 4-worker configuration's 1.69 GiB requirement. Consumers: the desktop's own applications — Hermes, ChatGPT Classic, WSL, Creative Cloud, Edge, Roblox. **No stray worker of mine was running.** | **B — resource constraint** | The test was made independent of ambient memory (fix 6). The guard was **not** weakened. The constraint later cleared on its own (1.99 GiB, 4 workers passing) as the desktop released memory. |
| 17 test failures after the receipt patch | The shared `_accumulate_spikes` helper was inserted into `ExperimentConfig` (a dataclass) instead of `SubstrateDriver`. | A — implementation defect | Reverted and re-applied with class-scoped slices. The helper now lives on `SubstrateDriver`, so both drivers share one implementation. |
| `AttributeError: '_last_cue_cols'` on the real path | The real driver's `__init__` counters landed in an aborted patch cell and were never written. | A | Applied; the real pass-through test passes. |

---

## 4. Verification

- **131 SIR-ICE tests pass** (7 files: readiness, harness, pass-throughs, execution gate, amendment 2, successor package, pre-flight verifier).
- **39/39 consolidated readiness checks pass.**
- The freeze **converges**; live digest == committed digest; two consecutive freezes reproduce it.
- The grant path reaches a stable **19/19 PASS**; no grant → **13/19 STOP**.
- The doubles rehearsal verifies **19/19** through the standalone verifier.
- The SIR tree is **clean**; ALS `b9c6d3d` and Icarus `5a82c8f` are **untouched**.
- The six quarantined runs' hashes are **unchanged** and still excluded; the failed first attempt's evidence is **preserved**.

---

## 4b. The memory constraint — CLASS B, resolved without weakening the guard

**What happened.** The host has **15.71 GiB total**, but only **1.48 GiB available (90% used)** during the period. The 4-worker configuration requires **1.69 GiB**, so G9 correctly refused. The consumers were the **desktop's own applications** — Hermes, ChatGPT Classic, WSL, Creative Cloud, Edge, Roblox — and **no stray worker of mine was running**. The performance assessment measured 2.5 GiB available, so the 4-worker configuration has headroom on this host when the desktop is quieter.

**Two defects this exposed, both fixed:**

1. **The gate's convergence test depended on ambient memory.** G9 reads live RAM, so the test failed on a busy desktop and would have passed on an idle one. A test whose result depends on ambient state is not evidence. **Fixed in the test** — it now pins the memory reading and restores it — **and a new test asserts the guard still refuses a short host**, so the coverage is explicit rather than left to chance.

2. **A transient RAM reading had become a durable authorization state.** The Section 4 status is a **committed artifact**, and G9 recorded the machine's live memory into it — so the same package produced a stored verdict of **15/19, then 14/19, minutes apart**, with nothing changed but the desktop's load. Worse, the **worker's** live check deliberately excluded G9 (one cell-run needs one worker's memory, 0.80 GiB), yet it inherited a **four-worker** memory verdict through G4. So a RAM snapshot decided whether a one-unit pre-flight could start.

**The fix, in three parts, none of which weakens the guard:**

| Part | Change |
|---|---|
| G4 | Now asks about the **durable** state. A stored STOP whose **only** failing check is the live resource reading does not veto. G1, G2, G2b, G3, G5–G8 stops still veto — three new tests assert that, and that a mixed stop still vetoes. |
| The worker | Now checks the memory **at its own count** (1 worker) rather than excluding the check and inheriting the batch's stale reading. |
| The generator | Records G9 **in full** — value, detail, and whether it passed — under `the_live_resource_reading`, but derives the stored verdict from the **durable** checks. |

**The resource is still guarded, live, at every level that consumes it:** the scheduler checks G9 at the real worker count when it starts the batch; the worker checks it at one worker's count for a single cell-run; neither inherits the other's reading. **Proven:** the stored verdict is now **identical** whether generated with 1.0, 8.0, or 0.3 GiB available — before, it was PASS at 8 GiB and STOP at the other two.

---

## 5. Evidence preserved

| Artefact | State |
|---|---|
| `results/sir_ice_runs_QUARANTINE_UNAUTHORIZED_2026-11-27/` | 6 unauthorized real runs, quarantined, hashes verified unchanged, **not evidence** |
| `results/sir_ice_runs_FAILED_attempt1_2026-11-28/` | The genuine implementation failure after the gate passed — preserved separately |
| `authorization/…_successor_grant_2026-11-28_second.json` | The owner's second grant, recorded **verbatim**, marked **SPENT**, `the_package_sha256` left unchanged at `aaa97ee9…` — spent, **not rebound** |
| `results/sir_ice_runs/` | Empty. 0 of 240 scope consumed. |

---

## 6. Owner decisions required — listed once

1. **Issue the fresh grant.** Against package SHA-256 `32df699e9afe7a5eec540ab18e0d9ca813e4e43694be576489ced9da7837e03e`, config SHA-256 `e9d51b35…393c`, bound-files commit `c29f2c7512ef078f46bb9f000435565882e9ccbe`. The template carries the ten steps; **leave its `location_note` alone** — that one line is the difference between a live grant and an inert one.
2. **Nothing else.** No scientific decision is pending. No parameter, threshold, cue, endpoint, population, seed, condition, or arm needs a decision.

**Once the grant is recorded:** regenerate the gate status against it (`scripts/sir_ice_generate_gate_status.py --auth <the grant> --write`) — the verdict must reach `PASS - ALL SECTION 4 CHECKS PASS` — and then one real cell-run (C0, seed 0, restart 0) as the pre-flight.

**Nothing else is required from the owner, and nothing further will be attempted on the experiment without that grant.**
