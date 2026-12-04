# THE PERFORMANCE-CORE PLACEMENT: AN EXECUTION-ENVIRONMENT CHANGE, DISCLOSED

**Date:** 2026-12-04
**The kind of evidence this is:** ENGINEERING EVIDENCE. Nothing here is a finding about cognition.
**Why this document exists:** the continuation driver records **its own SHA-256** in the run's summary, so a reader comparing that hash against the file must be able to find out what changed and why.

---

## 1. WHAT CHANGED

| | |
|---|---|
| **the file changed** | `sir_ice_execute_the_remaining_experimental_arm_v2.py` (the continuation driver) |
| **the file added** | `sir_ice_core_placement.py` (the placement module) |
| **where they live** | the Hermes scratch directory — **neither is tracked by git** |
| **the driver's SHA-256 after the change** | `c13dbe9ab2fca98ba0a3cdc6bf31aaef56eebd5380ab34ae10698e655221aeb4` |
| **the driver's SHA-256 before the change** | ``15e6574c56820059f177bed51e738383d4223ee181a75f535dfc96e91121dbf8` (the milestone's recorded hash — the driver had already been revised since the milestone) |
| **the placement module's SHA-256** | `1c5c570eca71ddedc16536ed24bb458af1d1f0cb34eae21740913041c7e0f1ce` |
| **the backup of the pre-change driver** | `sir_ice_execute_the_remaining_experimental_arm_v2.py.pre_core_placement_backup` |

**THE CHANGE, IN ONE LINE:** the driver sets **its own CPU affinity** to the host's performance cores before it dispatches any unit, so that every worker it spawns inherits that mask.

---

## 2. WHY IT WAS NEEDED — THE MEASUREMENT

**THE HOST IS A HYBRID CPU.** A 12th Gen Intel Core i5-12450HX: **4 performance cores + 4 efficiency cores**, presented as **12 logical processors**. The efficiency cores are logical processors **8–11**.

**THE CORE-CLASS PENALTY, MEASURED PINNED ONE PROCESSOR AT A TIME**, on the substrate's own whole reference trial with the learning armed, on the real snapshot:

| the core class | the logical processors | the whole reference trial | the SpMV alone |
|---|---|---|---|
| the performance cores | 0–7 | **0.507 s** | **0.472 ms** |
| the efficiency cores | 8–11 | **2.004 s** | **1.457 ms** |
| **the ratio** | | **3.95×** | **3.08×** |

**DIRECTLY OBSERVED ON THE LIVE RUN.** Windows exposes no per-thread processor counter on this host (`ID Processor` is absent from the counter sets and `ProcessThread.ProcessorNumber` returns empty), so the placement was measured with the **per-logical-processor `% Processor Time`** — the ground truth for where work executes. With the experiment running:

| the core class | the load while the run executes |
|---|---|
| **the performance cores** | **2.0 – 17.0%** each |
| **the efficiency cores** | **56.5 – 84.6%** each |

**The efficiency cores carried 5–8× the load of the performance cores, across 10 samples over 60 seconds.** **The experiment was running almost entirely on the efficiency cores while the performance cores sat idle.**

**THE MECHANISM, MEASURED.** The SpMV's time against the host's concurrent load, unpinned against pinned:

| the concurrent load threads | the UNPINNED time | the PINNED time | the ratio |
|---|---|---|---|
| 0 | 0.520 ms | 0.470 ms | 1.11× |
| 2 | **4.806 ms** | **0.642 ms** | **7.49×** |
| 4 | **2.800 ms** | **0.685 ms** | **4.09×** |
| 6 | **3.508 ms** | **0.706 ms** | **4.97×** |

**An unpinned process degrades up to 7.5× when the host is busy; a pinned one stays flat.** The workers run at **Normal** priority with one thread each, so nothing demotes them: the cause is Windows' heterogeneous scheduler, which places **background-class** work on the efficiency cores, and **a compute-bound thread that is not the interactive foreground thread is exactly what it classifies as background.**

---

## 3. WHY IT IS OUTPUT-NEUTRAL — THE EQUIVALENCE PROOF

**Pinning changes WHERE the arithmetic happens, not WHAT it computes.** The same seeds, on a performance core and on an efficiency core, for both code paths:

| the path | what was compared | the result |
|---|---|---|
| **the substrate's whole trial** (the reference) | the final voltage's SHA-256, the spike count, the weight hash | **IDENTICAL**, per trial, over 4 trials |
| **the substrate's whole trial** (the compiled backend) | the same three | **IDENTICAL**, per trial, over 4 trials |
| **the ALS's backward pass** (torch 2.15.0+cpu, the real 1-node graph, the ALS's own `Trainer`) | the parameter hash after an optimiser step, and the loss | **IDENTICAL** / **BITWISE IDENTICAL** |

**The protocol, the drive, the seed, the trial count and every scientific parameter are untouched.**

---

## 4. WHY IT NEEDS NO RE-ISSUE — THE BINDING ANALYSIS

| what | what it names | does it name the driver? |
|---|---|---|
| **the grant** | 47 bound files (the scientific package) + the control package's digest | **no** |
| **the control package** | `sir_ice_guarded_launcher.py`, `sir_ice_ledger_verify.py`, `sir_ice_register_guard.py` | **no** |
| **git** | the driver is **not tracked at all** | **no** |

**THE MECHANISM NEEDS NO BOUND FILE TOUCHED EITHER.** The bound scheduler's `run_unit()` calls `subprocess.run(command, env=worker_environment())`, and **a child process inherits its parent's affinity mask** — verified directly: a parent pinned to `[0,1,2,3]` produced a child with affinity `[0,1,2,3]`. **So setting the driver's own affinity is sufficient; the bound scheduler and the bound worker are untouched, no digest moves, and the grant remains valid.**

**VERIFIED AFTER THE CHANGE: 47 of 47 bound digests verify, zero moved, and the git tree is clean.**

---

## 5. WHAT IT IS WORTH

**THE MEASURED AGGREGATE GAIN AT FIVE WORKERS: 2.28×** (1.4902 → 3.4046 trials/s).

**THE PROJECTION ON THE REMAINING SCOPE** (165 units, the run's own recent-window per-cell costs C0 141.1 / C1 146.2 / C2 346.0 / C3 352.9 min, a greedy dispatch simulation):

| the configuration | the makespan | vs today |
|---|---|---|
| the reference, 5 workers, unpinned (**today**) | **190.5 h** | 1.00× |
| **the reference, 5 workers, PINNED** | **83.4 h** | **2.28×** |
| the reference, 4 workers, pinned | 103.6 h | 1.84× |
| the reference, 3 workers, pinned | 138.0 h | 1.38× |
| the compiled backend, 5 workers, pinned | 32.8 h | 5.81× |

**~107 hours on the remaining scope, from the pinning alone.**

**THE WORKER COUNT IS UNCHANGED AND REMAINS CORRECT.** The concurrency effect is **1.035× per worker** and the reference path's aggregate saturates at three workers (the fourth and fifth buy 8% and 3%), so **five remains the right configuration** — the pinning is what makes the extra workers useful.

---

## 6. WHAT IT DOES NOT DO

- **It does not fix the ALS's backward pass** — 37% of the C1 cell, 19% of C3, and 48.7 s per optimiser step on a 1-node, 0-edge graph. That is a separate research problem, not a placement problem.
- **It does not integrate the compiled backend.** That is a bound change and waits for the execution to finish (§7.1 of the acceleration document).
- **It does not change the worker count, the protocol, the drive, the seed or any scientific parameter.**
- **It does not remove the interruptions**, which are an infrastructure and hosting failure.

---

## 7. THE PATCH'S OWN SELF-CHECK

**THE DETECTION IS BY MEASUREMENT, NOT BY A HARD-CODED MODEL LIST.** Each logical processor is benchmarked with the substrate's own hot primitive — a sparse matvec over a matrix of the real shape (40,290 nodes, 336,245 nonzeros, 4.00 MiB) — and the processors within 25% of the fastest are the performance cores. **The measured separation on this host is 2.78× between the worst performance core and the best efficiency core**, so the margin is wide. **On a host with no measurable hybrid layout the patch is a NO-OP and changes nothing.**

**THE DETECTION TAKES THE MEDIAN OF THREE REPETITIONS**, because one spoiled sample must not be able to exclude a performance core. (The first version, taking a single sample, excluded CPU 0 on a busy host; the three-repetition version detects all eight consistently.)

**THE MUTATION PROOF — THE PATCH CAN FAIL:**
- **the mutant: no hybrid layout** → the patch **declines to apply** and **the affinity is unchanged** — confirmed;
- **the mutant: the affinity setter raises** → the patch **survives the failure** and reports it, and the run proceeds exactly as it would have — confirmed.

**THE FAILURE PATH IS CONSERVATIVE: if the placement cannot be applied, the run proceeds unchanged.** A failed placement is never a reason to refuse.

---

## 8. WHEN IT TAKES EFFECT

**The running driver has already loaded its source, so the patch takes effect on the driver's next start** — which the watchdog performs when the driver is gone. **The units already in flight are unaffected**; the workers they spawned carry the affinity they inherited when they started.

**THE UPSTREAM DOCUMENTATION:** `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` §5.7 carries the per-core measurements, the placement observation and the byte-identity safety test; §4.9 carries the aggregate-throughput and bandwidth-relief results.
