# NEXT-1 Capacity Harness — Instrumentation Change Summary (C1)

**Status:** Submitted for review. **No workload was executed. No authority is issued or implied.**

This document accompanies the controlled change that closes the six instrumentation gaps identified in the R5 preflight. It states exactly what changed, what was validated, and what the governance consequences are.

---

## 1. Why this change exists

The R5 preflight returned **PREFLIGHT INCOMPLETE**. Every identity check passed, but six required measurements were not implemented in the capacity harness:

| Gap | Status before this change |
|---|---|
| Hard faults and paging I/O | Not implemented |
| Baseline capture | Not implemented |
| Per-process RSS | Not implemented (aggregate only) |
| GPU utilisation and VRAM | Not implemented |
| Startup and shutdown overhead | Not implemented |
| Checkpoint recovery and collision detection | Not implemented |

None of these were reporting polish. Each one changes whether safe operating capacity can be established.

## 2. Governance consequence — read this first

The approved protocol R5 binds the capacity harness to revision **`c01d736`**. This change modifies that harness, so **the harness identity changes**.

| Item | Before | After |
|---|---|---|
| Harness file | `scripts/sir_next1_real_capacity_characterisation.py` | same file, new content |
| Harness file SHA-256 | `46b4cddd0f3bbfcc27d4caf56f47831f841dd623bcb422c5dc4de99cbfdc8d65` | `07fcc83ce697fec794bc49e64ed83bdd51ab6195a0ec13a77ee8db3348c45fb2` |
| New harness revision | — | `21be93e404a026945a20e6450ac296dc0e7037bd` |
| Bound revision in R5 | `c01d736` | **superseded by this change** |

The approved protocol therefore **no longer binds the harness that would actually run**. Under the agreed sequence, the correct next step after this review is a **narrowly scoped protocol revision** that binds the new exact harness revision, followed by re-running the affected identity and instrumentation checks. **That protocol revision has not been made.** R5 stands unchanged as the approved protocol, and its `c01d736` binding is now knowingly stale — it must be fixed before any authority is issued.

**Nothing in this change touches the protocol document.**

## 3. What was implemented

### 3.1 Hard faults and paging I/O

R5 defines active paging evidence as an independently measured indicator of actual paging activity — either process-attributed hard page faults or corresponding paging I/O — and explicitly rejects a process page-fault counter that includes soft faults as sufficient on its own.

The change implements both channels, with their semantics declared in the report itself:

- **Per-process page-fault counters** (`psutil` `num_page_faults`), recorded per process and in aggregate, with derived rates.
  Their semantics are stated in the report as: *cumulative, includes soft faults, NOT sufficient on their own to establish active paging*.
- **System-level paging I/O** from the Windows performance counters, sampled independently of the workload at 1 Hz:
  - `\Memory\Page Reads/sec` — pages moved from disk into RAM.
  - `\Memory\Page Writes/sec` — pages moved from RAM to disk.
  - `\Memory\Pages Input/sec`, `\Memory\Pages Output/sec`.
  - `\Memory\Page Faults/sec` — reported separately and explicitly labelled as soft-and-hard combined, so it can never be mistaken for the hard-paging signal.

`Page Reads/sec` and `Page Writes/sec` are the active-paging evidence: they count pages moved between RAM and disk.

**Limitation, stated plainly:** the paging I/O counters are **system-level, not process-attributed**. When the workstation is otherwise idle, activity in the workload window is attributable to it *by inference*, not by direct measurement. The report says exactly this. The per-process channel cannot close this gap because Windows exposes only the combined soft-and-hard counter per process.

A second limitation was found and fixed during implementation: `typeperf` writes its console progress messages to stdout, corrupting the CSV stream. The recorder therefore writes CSV to a file via `-o` and parses that file. An earlier revision of this change silently reported the paging channel as unavailable because of this; it was caught by the non-workload self-test.

### 3.2 Baseline capture

R5 requires ten samples over two seconds, with no workload running, immediately before each worker level, recording the median of each measured quantity.

Implemented as `_the_baseline()`, called at the start of every worker level, before any task is submitted. It records the medians of available memory, swap/pagefile utilisation and bytes, memory percent, page-fault totals, and storage I/O counters, plus the full sample list and the resource summary.

### 3.3 Per-process RSS

The sampler now records a per-process breakdown — PID, name, RSS, CPU percent, page faults, and I/O counters — alongside the aggregate. The report carries both the aggregate peak and the per-process peak table. The sum of the per-process RSS equals the aggregate, and a test asserts this.

### 3.4 GPU utilisation and VRAM

GPU utilisation, VRAM used and VRAM total are sampled once per second by `nvidia-smi`, independently of the workload's own sampling, and reported with peaks. On this workstation the channel resolves to the NVIDIA GeForce RTX 3050 6GB Laptop GPU. If `nvidia-smi` is unavailable, the channel reports `the_available: false` with the reason rather than silently omitting it.

### 3.5 Startup and shutdown overhead

Both levels are now measured:

- **Worker level:** substrate-load and harness-construction time (`the_startup_s`), the `run_cell_run` duration (`the_workload_s`), and post-run teardown (`the_shutdown_s`), reported per unit and in aggregate for the stage.
- **Executor level:** pool construction and task submission (`the_executor_setup_s`) and pool shutdown after the last future resolves (`the_executor_teardown_s`).

Throughput is calculated from successful completions over the elapsed window, and the overheads are now separable from it.

### 3.6 Checkpoint recovery and collision detection

- **Checkpoint I/O:** every artefact each worker wrote is inventoried — relative path, byte count and SHA-256 — with checkpoint-specific totals separated from other output.
- **Recovery path that actually ran:** the harness's own engineering telemetry (`telemetry.json`) is read for the `checkpoint_serialise` and `checkpoint_restore` stages: call count, wall time, CPU time and bytes written, plus a boolean for whether the restore path ran at all. This reads engineering evidence only; no scientific endpoint is read.
- **Collision detection:** artefact paths are resolved to absolute paths and checked for two workers claiming the same path. Files that resolve outside their own worker's output directory are counted separately as out-of-bound writes, using a path-containment test rather than a name-substring heuristic.

## 4. Non-workload validation

### 4.1 The self-test mode

A new `--instrumentation-self-test` mode exercises **every** instrumentation channel against the workstation **without launching a single workload**. It:

- samples the resource tree, confirming CPU, per-process and aggregate RSS, available memory, page faults and I/O;
- captures a baseline with no workload running;
- samples GPU utilisation and VRAM;
- samples the system paging I/O counters;
- inventories a **synthetic** artefact tree and confirms the collision detector reports no collision for distinct workers and **does** report a collision when one path is claimed twice;
- reports `the_workload_executions: 0` and `the_next1_units_consumed: 0`.

The synthetic artefact tree contains only bytes written by the test itself. No substrate, no checkpoint from a real run, no scientific artefact is involved.

**Result on this workstation: all ten channels pass.**

### 4.2 The regression suite

`tests/test_sir_next1_capacity_instrumentation.py` — **28 tests**, no workload, no substrate, no real checkpoint:

- authority gate: accepts a complete authority; refuses a wrong kind, wrong scope, an unauthorised substrate workload, a nonzero unit count, a missing file, and a missing authority entirely;
- status classifier: only `COMPLETE` counts as success; `STOPPED`, a null status and an execution exception never do;
- sampler: per-process entries present, per-process RSS sums to the aggregate, I/O counters are non-decreasing;
- resource summary: sampling interval recorded, per-process peak present, semantics strings present;
- baseline: sample count, medians, and the ten-over-two-seconds default;
- GPU recorder: parses `nvidia-smi` rows, ignores malformed rows;
- paging recorder: parses `typeperf` rows, ignores blank and malformed rows, and its summary separates hard paging from the combined page-fault counter;
- checkpoint inventory: file count, byte count, digest length, relative paths;
- collision detector: no collision for distinct workers, collision found for a shared path, out-of-bound write found for an escaping relative path;
- checkpoint recovery observation: missing telemetry reported as unavailable; a synthetic telemetry file yields the restore stage call count, timings and the engineering-evidence label;
- tree digest: stable, order-independent, and sensitive to a content change;
- self-test: monkeypatched so that any workload call raises, proving the self-test runs none; self-test mode needs no authority; the measurement mode refuses without one and refuses a malformed one.

## 5. Test results

| Suite | Result |
|---|---|
| `test_sir_next1_capacity_instrumentation.py` (new) | **28 passed** |
| NEXT-1 suites (independence, runner and ledger, harness integration, capacity instrumentation) | **124 passed** |
| SIR-ICE double/protocol suites (harness, readiness, telemetry, stateless control) | **51 passed, 6 skipped** |
| Instrumentation self-test on this workstation | **10 of 10 channels pass**, 0 workload executions |

**An environment note, for honesty:** the FIRST combined run of the NEXT-1 suites failed with 21 errors — all `PermissionError: [WinError 5] Access is denied` when spawning `git`. This is not a code defect and not caused by this change. The Hermes desktop app ships a bundled `git.EXE` that shadows the system Git and is not executable by child processes on this host. Prepending `C:\Program Files\Git\cmd` to `PATH` resolves it, and the same suites then pass in full. The suites were **not** passing in that environment before the fix — they were passing earlier in the session because the earlier invocations happened to resolve a different `git`. This is recorded so the result is not misread as a clean run.

## 6. What was deliberately NOT done

- **No workload execution.** Zero of the 21 planned executions ran. The self-test's `_the_real_workload_unit` is monkeypatched to raise, and the self-test passed.
- **No protocol change.** R5 stands as approved. Its `c01d736` binding is knowingly stale and requires a narrowly scoped revision.
- **No Icarus or ALS input was touched.** No source file, dataset, checkpoint or identity digest was modified.
- **No authority issued**, and nothing here is an execution authorisation.
- **No scientific endpoint** was read, produced or interpreted. The checkpoint-recovery observation reads engineering telemetry only.

## 7. Residual limitations to disclose

1. **Paging I/O is system-level, not process-attributed.** This is a platform limitation of the Windows counters available here, not an implementation choice. The report labels it.
2. **Per-process hard faults are not separately available.** Windows exposes only the combined soft-and-hard counter per process. The report labels this and does not treat it as paging evidence.
3. **The GPU and paging recorders sample at 1 Hz, not at the 200 ms resource interval.** Short spikes between samples can be missed. The sampling intervals are recorded in the report.
4. **The collision detector observes artefacts written inside the workers' own output directories.** It cannot detect a write to an arbitrary location elsewhere on the filesystem; it detects shared paths between workers and paths that escape the worker's own output directory.
5. **Checkpoint recovery is observed from the telemetry of the run that actually happened.** It reports whether the restore path ran, and its timing and I/O. It does not itself perform a restore, so it does not test recovery correctness — that would require a workload execution.

## 8. Requested decisions

1. Review this change against R5's measurement requirements.
2. Approve or return the instrumentation implementation.
3. If approved, authorise a **narrowly scoped protocol revision** binding this exact new harness revision and digest.
4. Re-run the affected identity and instrumentation checks against that revision.
5. Only then consider issuing the separate performance-characterisation authority.
