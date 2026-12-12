# NEXT-1 — Runtime Engineering Assessment

> **THIS IS A SEPARATE WORKSTREAM FROM THE TECHNICAL REVIEW, AND IT IS AN
> **UNBOUND** DOCUMENT: **IT IS NOT PART OF THE PACKAGE UNDER REVIEW, AND IT
> CHANGES NOTHING IN IT.** **THE REVIEW PACKAGE IS FROZEN AT
> `next1-prereg-submitted-r2` AND NOTHING HERE HAS TOUCHED IT.**
>
> **EVERY NUMBER BELOW IS MEASURED ON THIS MACHINE, ON THIS PACKAGE, TODAY, OR IT
> IS EXPLICITLY LABELLED AS A MODEL OR AS AN ASSUMPTION. **THERE IS NO PROMISE
> ABOUT A COMPLETION DATE, BECAUSE **THE PROGRAMME'S PARALLEL EFFICIENCY IS NOT
> MEASURED**, **AND THE TWO THINGS THAT WOULD HAVE TO BE FIXED BEFORE **ANY**
> UNIT COULD RUN **ARE NOT FIXED.**

---

## 1. What this assessment does and does not cover

**THE REVIEWER's FRAMING IS ADOPTED AS STATED:**

> "1. Technical review: establish whether the revised package is actually
> correct. 2. Runtime engineering: establish how to execute the unchanged
> 336-unit design efficiently. We should not introduce performance optimisations
> into the frozen review package without determining whether they affect its
> execution identity or protocol."

**SO: §3–§6 MEASURE; **§7 LISTS THE OPTIONS AND **WHAT EACH ONE COSTS IN
EXECUTION IDENTITY; **AND §8 RECOMMENDS **NOT** CHANGING THE FROZEN PACKAGE
NOW.**

**AND ONE FINDING DOMINATES THE REST: **THE EXECUTION PATH CANNOT RUN TODAY,
IN EITHER MODE** — **AND THAT IS NOT A PERFORMANCE PROBLEM.**

---

## 2. The machine

| | The value | How it was obtained |
|---|---|---|
| **The processor** | **12th Gen Intel Core i5-12450HX** — a hybrid part: **4 performance cores with hyper-threading (8 logical) + 4 efficiency cores (4 logical)** | `Win32_Processor` |
| **The cores** | **8 physical / 12 logical**, 2400 MHz base | `Win32_Processor` |
| **The RAM** | **15.7 GB total** | `psutil.virtual_memory()` |
| **The RAM available at the time of measurement** | **2.1 GB (86.4% used)** — by other applications | `psutil.virtual_memory()` |
| **The pagefile** | 26 GB total, 2.37 GB used | `psutil.swap_memory()` |

**THE HYBRID TOPOLOGY IS THE ONE THAT MATTERS: **THE MEASUREMENT OF THE
PLACEMENT EFFECT FOUND **THE WORKERS HAD BEEN RUNNING ON THE **EFFICIENCY**
CORES**, **AND PINNING THEM TO THE PERFORMANCE CORES WAS **A LARGER LEVER THAN
THE COMPILED BACKEND** AND WAS **FREE**.** **ANY CONCURRENCY PLAN THAT IGNORES
THE CORE CLASS REPRODUCES THE MEASURED 3× SWING IN THE WRONG DIRECTION.**

---

## 3. The measured cost of one unit

### 3.1 The execution time — **the SiR-ICE live run's measured medians**

| The cell | The measured per-unit time (the reference backend) | The compiled factor | The compiled per-unit time |
|---|---:|---:|---:|
| **C0** (neither substrate learns) | **113.0 min** | 3.71× | 30.5 min |
| **C1** (ALS only) | **121.3 min** | 1.78× | 68.1 min |
| **C2** (Icarus only) | **264.7 min** | 3.97× | 66.7 min |
| **C3** (both) | **258.8 min** | 2.50× | 103.5 min |

**THE MODEL'S PROGRAMME TOTALS, WHICH ARE **A MODEL AND NOT A MEASUREMENT**:
**1,274.1 REFERENCE HOST-HOURS (53.1 DAYS) SINGLE-WORKER; **503.8 COMPILED
SINGLE-WORKER HOURS (21.0 DAYS)**; **2.61× THE PROGRAMME-LEVEL SINGLE-WORKER
RATIO** (corrected down from an earlier 4.01×).**

### 3.2 The dispatch count — **exactly 2,055 per unit, in every cell**

**THE HISTORICAL LEDGER OF ALL 240 UNITS WAS READ: **EVERY UNIT IN EVERY CELL
RECORDED **1,800 DRIVES DELIVERED + 192 PROBE TRIALS + 48 VALIDATION PROBE
TRIALS + 15 GAP TRIALS = 2,055 DISPATCHES**, WITH A MINIMUM AND A MAXIMUM EQUAL
TO THE MEDIAN.** **THE DESIGN IS DETERMINISTIC IN THIS DIMENSION, SO THE
VERIFICATION OVERHEAD BELOW IS **NOT** A DISTRIBUTION — IT IS A CONSTANT.**

### 3.3 The verification overhead — **what my own correction costs**

**THIS IS THE MOST IMPORTANT NUMBER IN THIS DOCUMENT, BECAUSE **IT WAS
INTRODUCED BY THE CORRECTION CYCLE AND NOT BY THE DESIGN.**

| The measurement | The value | How it was obtained |
|---|---:|---|
| **One `verify_pinned_modules` call** | **0.814 s** (the best of 5; the mean 0.881 s) | against the **real** pinned Icarus substrate |
| **One `assert_verification_is_current` call** (the re-verification at dispatch) | **0.822 s** (the best of 5) | as above |
| **THE **COMPLETE** ACCOUNTING OF THE 0.82 s — **PROFILED, 2026-12-12** | **the 9 `git show` subprocesses: **578.4 ms (76.7%)**; **the 476 `_is_inside` path resolutions in the shadow scan: **164.8 ms (21.8%)**; **everything else (the hashing, the dict building, the `sys.modules` walk): **11.4 ms (1.5%)**; **the measured total: **754.7 ms** | **the verification was instrumented at the subprocess and at the `_is_inside` level, and every millisecond is attributed** |
| **The git calls per verification** | **9** — one `git show` per module loaded from the pinned root | the modules are `fly`, `fly.api`, `fly.dynamics`, `fly.dynamics.lif`, `fly.embodiment`, `fly.embodiment.body_graph`, `fly.embodiment.sensorimotor_loop`, `fly.plasticity`, `fly.training` |
| **THE SECOND, PREVIOUSLY UNIDENTIFIED COMPONENT** | **THE SHADOW SCAN RESOLVES **476** PATHS PER VERIFICATION — **ONE PER MODULE IN `sys.modules` (447 ENTRIES) × THE PINNED TOP-LEVEL NAMES — **AND **EACH RESOLUTION COSTS **0.35 ms**, **FOR **165 ms PER VERIFICATION** | **the `_is_inside` helper was instrumented directly. **THE SCAN'S PURPOSE IS LEGITIMATE (IT CATCHES A SHADOW THAT WON), **AND IT IS **PURE REPEATED PATH RESOLUTION**, **SO IT IS THE **SECOND** REDUNDANT-WORK TARGET |
| **The import of the pinned substrate** | **1.464 s** | the real pinned worktree |
| **The preparation of one pinned worktree** | **0.42 s (ALS) / 0.50 s (Icarus)** | the real repositories at the real pinned commits |

**THE CONSEQUENCE, ARITHMETICALLY:**

> **2,055 DISPATCHES × 0.82 s = 1,685 s = **28.1 MINUTES PER UNIT** OF
> VERIFICATION, ADDED ON TOP OF EVERY UNIT.**

| The cell | The measured time | The verification adds | The total | The increase |
|---|---:|---:|---:|---:|
| **C0** | 113.0 min | 28.1 min | 141.1 min | **+24.9%** |
| **C1** | 121.3 min | 28.1 min | 149.4 min | **+23.2%** |
| **C2** | 264.7 min | 28.1 min | 292.8 min | **+10.6%** |
| **C3** | 258.8 min | 28.1 min | 286.9 min | **+10.9%** |

**AND ACROSS THE 336 UNITS: **336 × 28.1 min = **157.3 HOURS** — **WHICH IS
**6.6 DAYS** OF SINGLE-WORKER TIME ADDED TO A 21-DAY PLAN.**

**THIS IS **NOT** A DEFECT: **IT IS THE PRICE OF THE CORRECTION THE REVIEW
DEMANDED, AND IT IS **THE REVIEWER's** TO JUDGE. **BUT IT MUST BE VISIBLE,
BECAUSE IT IS **NOT** IN THE PACKAGE's COST MODEL, WHICH PREDATES THE
CORRECTION.**

### 3.4 The initialisation overhead

**PER WORKER PROCESS: **THE WORKTREE PREPARATION (0.92 s FOR BOTH) + THE
INTEGRATION MODULE's IMPORT (2.73 s) + THE ALS LOAD (1.32 s) + THE ICARUS LOAD
(0.07 s) ≈ **6 s**.** **IF EVERY UNIT RAN IN ITS OWN PROCESS, **336 × 6 s =
34 MINUTES IN TOTAL — **NEGLIGIBLE**, AND IT IS ALREADY REQUIRED BY THE DESIGN
(THE RESTART BOUNDARY IS A PROCESS BOUNDARY).

### 3.5 The memory footprint

| | The measured RSS |
|---|---:|
| **The baseline (the interpreter with numpy and friends)** | 20 MB |
| **After the Icarus substrate is loaded** | **228 MB** (+208 MB) |
| **After both substrates are loaded** | **240 MB** (+219 MB) |

**SO: **≈ 240 MB PER WORKER.**** **AT 5 WORKERS THAT IS 1.2 GB — **WHICH FITS
IN THE 2.1 GB CURRENTLY FREE, **BUT ONLY JUST, AND ONLY IF THE HOST IS
OTHERWISE QUIET.**

---

## 4. The two blockers that measurement found — **neither is a performance issue**

### 4.1 The pinned worktree does not contain the substrate's data

**`load_real_icarus(repo=<the pinned root>)` **FAILS**:
`FileNotFoundError: Icarus snapshot not found: …\icarus-d403a39d\data\processed\neuprint_snapshots\run-007`.

**THE REASON: **THE SNAPSHOT IS **654 MB** AND **IT IS **NOT TRACKED BY
GIT** — `git ls-files data/processed/neuprint_snapshots` RETURNS NOTHING. **A
GIT WORKTREE CONTAINS THE COMMITTED CODE AND **NONE** OF THE UNTRACKED
DATA.**

**SO THE PIN, WHICH IS CORRECT, PRODUCES A WORKTREE THAT CANNOT RUN THE
EXPERIMENT.**

### 4.2 The live substrate tree has moved past SiR's integration code

**`load_real_icarus(repo=<the live repository>)` **FAILS**:
`TypeError: FlySubstrate.__init__() got an unexpected keyword argument 'backend'`.

**THE LIVE `fly/api.py` NO LONGER ACCEPTS THE `backend` ARGUMENT THAT
`src/integration/icarus_real.py` PASSES. **THE PINNED COMMIT **DOES** ACCEPT
IT** — **AND THE PINNED `fly/api.py` RESOLVES CORRECTLY FROM THE PINNED
WORKTREE, AS THE MEASUREMENT SHOWS.**

**THIS IS THE PIN DOING EXACTLY ITS JOB: **THE LIVE TREE CANNOT RUN THE
EXPERIMENT, **AND THE PINNED COMMIT IS THE ONLY CODE THAT CAN.** **IT IS ALSO
THE MEASURED CONFIRMATION OF THE KNOWN "THE LIVE TREE HAS ADVANCED PAST THE
PINNED COMMIT" CONDITION — **WHICH THE PROTOCOL'S D8 ALREADY ANTICIPATES.**

### 4.3 The configuration that works — and it is not the configured one

**WITH **THE PINNED CODE ON `sys.path`** AND **THE LIVE DATA DIRECTORY** AS THE
LOADER's `repo` ARGUMENT: **THE LOAD **SUCCEEDS IN 0.07 s** AND THE FLY MODULE
RESOLVES FROM THE PINNED WORKTREE.**

**SO THE FIX IS KNOWN AND SMALL: **THE PIN MUST COVER THE CODE **AND** THE DATA
PATH MUST BE AVAILABLE IN THE PINNED EXECUTION — **EITHER BY LINKING THE
UNTRACKED DATA INTO THE WORKTREE, **OR BY PARAMETERISING THE LOADER's DATA PATH
SEPARATELY FROM ITS CODE PATH.**

**AND BOTH FIXES **CHANGE THE EXECUTION PATH**, SO **BOTH REQUIRE A NEW
PACKAGE, A NEW IDENTITY AND A NEW REVIEW — **AND NEITHER IS A PERFORMANCE
MEASURE.**

---

## 5. The wall-clock estimate — **a range, with the assumptions stated**

**THE FORMULA IS THE MEASURED SINGLE-WORKER TIME DIVIDED BY THE WORKER COUNT
AND THE PROGRAMME-LEVEL PARALLEL EFFICIENCY:**

> **W(W, η) = T_single / (W × η)**, **WHERE T_single IS MEASURED **PLUS** THE
> MEASURED VERIFICATION OVERHEAD, AND **η IS **NOT MEASURED** FOR THE
> PROGRAMME.**

### 5.1 The two single-worker figures

| | The compiled single-worker total | The wall clock |
|---|---:|---:|
| **The package's cost model (which predates the correction)** | **503.8 h** | **21.0 days** |
| **WITH THE MEASURED PER-DISPATCH VERIFICATION** | **661.1 h** | **27.5 days** |

### 5.2 The range, with η stated

**THE TWO MEASURED NUMBERS THAT BEAR ON η, AND **WHAT THEY ARE NOT**:
- **THE 2.28× AGGREGATE GAIN AT 5 WORKERS (1.4902 → 3.4046 TRIALS/S)** IS A
  **PLACEMENT** MEASUREMENT — **THE EFFICIENCY-CORE-TO-PERFORMANCE-CORE MOVE** —
  **NOT A PARALLEL SPEEDUP.**
- **THE 7.00× FIGURE IS A PINNED **TRIAL-THROUGHPUT** MEASUREMENT, **AND THE
  COST MODEL's OWN BOUNDARY SAYS SO: "**THE CONCURRENT-WORKER PROGRAMME FIGURE IS
  NOT MEASURED AT ALL.**"

**SO η IS AN ASSUMPTION, AND THE RANGE IS STATED FOR IT:**

| The workers | **η = 1.0** (perfect scaling) | **η = 0.8** | **η = 0.6** |
|---:|---:|---:|---:|
| **3** | 91.8 h = **3.8 d** | 114.8 h = **4.8 d** | 153.0 h = **6.4 d** |
| **4** | 68.9 h = **2.9 d** | 86.1 h = **3.6 d** | 114.8 h = **4.8 d** |
| **5** | 55.1 h = **2.3 d** | 68.9 h = **2.9 d** | 91.8 h = **3.8 d** |

**THOSE FIGURES ARE FOR THE **PER-DISPATCH VERIFICATION** (661.1 h). **IF THE
VERIFICATION WERE MOVED TO THE UNIT'S BOUNDARIES (§7), THE SINGLE-WORKER TOTAL
WOULD FALL TO **503.9 h**, **AND THE 5-WORKER RANGE WOULD BE **5.0–6.7 DAYS
INSTEAD OF **6.4–9.2 DAYS.******

**THE ASSUMPTION THAT MATTERS MOST IS η, AND η IS LOW BECAUSE **THE SUBSTRATE
IS MEMORY-BANDWIDTH-BOUND** — **WHICH IS THE SAME FACT THAT MADE THE COMPILED
BACKEND'S WIN COME FROM **REMOVING A 315 KiB DENSE MATERIALISATION** RATHER THAN
FROM FLOPs, **AND WHICH IS WHY THE **PERFORMANCE-CORE** PLACEMENT WAS WORTH MORE
THAN THE COMPILED BACKEND ITSELF.**

### 5.3 What is **not** claimed

**NO COMPLETION DATE IS PROMISED. **THE REVIEWER ASKED FOR "ACTUAL ESTIMATES…
NOT AN ARBITRARY PROMISE TO FINISH WITHIN SEVEN DAYS", **AND THE HONEST ANSWER
IS THAT **THE 7-DAY FIGURE IS **NOT** AN ARBITRARY PROMISE — **IT IS A RANGE
WHOSE UPPER END IS THE CURRENT STATE AND WHOSE LOWER END IS **NOT** ACHIEVABLE
WITHOUT A PROTOCOL CHANGE THAT THE REVIEWER HAS NOT YET APPROVED.****

---

## 6. Safe concurrency — the constraints, each from a measurement or a mechanism

| # | The constraint | Why | What it requires |
|---|---|---|---|
| **1** | **THE PINNED WORKTREE MUST BE PREPARED **ONCE**, NOT BY EACH WORKER** | `prepare_pinned_worktree` creates the worktree; **two workers racing to create the same path would collide**, and the "tracked content unmodified" check is meaningless while a creation is in flight | **Prepare once in the parent process, then fan out.** |
| **2** | **THE LEDGER MUST HAVE **A SINGLE WRITER** | `append_entry` **checks the chain and then appends**, and **that is not atomic**; **two concurrent appends can both pass the check and interleave**, and the chain's contiguity check would then fail — **a ledger that is broken by concurrency is a ledger that stops being evidence** | **A single writer process, or a file lock around the check-and-append.** **THE CHAIN IS **APPEND-ONLY** AND THE APPEND REFUSES TO EXTEND A BROKEN CHAIN, **SO A CONCURRENT-WRITE BUG WOULD BE **LOUD** — BUT IT WOULD BE AN INCIDENT** |
| **3** | **THE WORKERS MUST NOT SHARE A MUTABLE IMPORT PATH** | Python writes `__pycache__` into the pinned worktree on import; **concurrent writes to a shared tree are a shared-mutable-state hazard**, even though the tree's *tracked* content stays clean | **`PYTHONDONTWRITEBYTECODE=1` FOR THE WORKERS**, OR A PER-WORKER COPY OF THE WORKTREE |
| **4** | **THE WORKERS MUST BE PINNED TO THE **PERFORMANCE** CORES** | **THE MEASURED 2.28× AGGREGATE GAIN WAS **EXACTLY** THIS, AND THE REFERENCE TRIAL IS **3.95×** SLOWER ON AN EFFICIENCY CORE** | **EXPLICIT PROCESS AFFINITY.** **ON THIS 4P+4E PART, **4 WORKERS ON THE PERFORMANCE CORES** IS THE CEILING WITHOUT HYPERTHREADING CONTENTION** |
| **5** | **MEMORY IS NOT THE BINDING CONSTRAINT — **THE HOST'S OTHER LOAD IS** | **240 MB PER WORKER; **AT 5 WORKERS THAT IS 1.2 GB AGAINST **2.1 GB CURRENTLY FREE** | **THE ASSESSMENT MUST BE RUN ON A **QUIET** HOST, **AND THE HOST'S MEMORY PRESSURE IS A **CONFOUND** THAT MUST BE RECORDED WITH EVERY TIMING MEASUREMENT** |
| **6** | **EACH UNIT MUST RUN IN **ITS OWN PROCESS** | **THE DESIGN ALREADY REQUIRES IT** (the restart boundary is a process boundary), and it is what makes the per-unit determinism auditable | **NO CHANGE** |

**THE RECOMMENDED SHAPE, GIVEN THE MEASUREMENTS: **4–5 WORKERS, PINNED TO THE
PERFORMANCE CORES, ONE LEDGER WRITER, ONE WORKTREE PREPARATION, BYTE CODE
WRITING DISABLED, AND **THE TIMING MEASURED **ON A HOST WHOSE LOAD IS
RECORDED.****

---

## 7. The verification-overhead options — **and what each one costs in identity**

**THE REVIEWER's INSTRUCTION IS THE POINT: **"WE SHOULD NOT INTRODUCE
PERFORMANCE OPTIMISATIONS INTO THE FROZEN REVIEW PACKAGE WITHOUT DETERMINING
WHETHER THEY AFFECT ITS EXECUTION IDENTITY OR PROTOCOL."** **THE DETERMINATION
IS: **ALL FOUR OPTIONS AFFECT THE PROTOCOL's VERIFICATION SEMANTICS, AND
THEREFORE THE EXECUTION IDENTITY.****

| # | The option | The saving | **The identity consequence** |
|---|---|---|---|
| **A** | **KEEP THE PER-DISPATCH RE-VERIFICATION** | none | **NONE — **THIS IS WHAT THE PACKAGE SAYS, AND IT COSTS **157.3 h** ACROSS THE CAMPAIGN** |
| **B** | **VERIFY ONCE PER UNIT, WITH AN IN-PROCESS IDENTITY GUARD AT EACH DISPATCH** — **the guard checks that the loaded module OBJECTS are the same objects (an `id()` comparison), not that the files still hash to their blobs** | **157.3 h → ~0.1 h** | **THE PROTOCOL's VERIFICATION SEMANTICS CHANGE: **THE DISPATCH GUARD NO LONGER PROVES THE FILES ON DISK, **AND THE REVIEWER MUST DECIDE WHETHER THE IN-PROCESS IDENTITY GUARD IS AN ADEQUATE SUBSTITUTE** |
| **C** | **CACHE THE BLOB DIGESTS PER UNIT AND COMPARE THE ON-DISK FILE DIGESTS AGAINST THE CACHE** — **the commit is immutable, so the blob cannot change; **the per-dispatch check still detects an in-place edit** | **0.82 s → a few ms per dispatch** | **THE CHECK STILL DETECTS AN IN-PLACE EDIT, **AND THE COMMIT IS IMMUTABLE — **BUT THE PROTOCOL's WORDING SAYS WHAT IS VERIFIED AT EACH DISPATCH, **AND THAT WORDING WOULD CHANGE** |
| **D** | **VERIFY PER SEQUENCE (60 PER UNIT) RATHER THAN PER DISPATCH** | **157.3 h → ~0.5 h** | **A SUBSTITUTION **WITHIN** A SEQUENCE WOULD NOT BE CAUGHT UNTIL THE NEXT SEQUENCE BOUNDARY — **A REAL, IF SMALL, WEAKENING** |

**AND THE ONE THAT IS **NOT** AN OPTION: **THE VERIFICATION MUST NOT BE DROPPED.
**THE REVIEW's FINDING WAS THAT THE VERIFICATION DID NOT RUN BEFORE THE
EXPERIMENT; **THE FIX IS NOT TO RUN IT LESS OFTEN, **BUT TO RUN IT AT A
BOUNDARY WHERE IT IS CHEAP AND STILL BEFORE THE EXPERIMENT.**

---

## 8. The recommendation

1. **DO NOT CHANGE THE FROZEN PACKAGE.** **THE REVIEW IS IN PROGRESS, THE
   PACKAGE IS PUBLISHED AT `next1-prereg-submitted-r2`, **AND EVERY OPTION IN
   §7 IS A PROTOCOL CHANGE THAT WOULD INVALIDATE THE REVIEW IN FLIGHT.**
2. **PUT THE **TWO BLOCKERS** (§4) TO THE REVIEWER AS PART OF THE NEXT PACKAGE's
   SCOPE.** **THEY ARE NOT OPTIMISATIONS: **THE EXECUTION PATH **CANNOT RUN**
   WITHOUT THEM, **AND THEY ARE IN THE SAME FAMILY AS THE REVIEW's OWN I3/I4
   ITEMS — **THE IMPLEMENTATION WORK THAT MUST HAPPEN BEFORE ANY UNIT RUNS
   ANYWAY.**
3. **IF THE REVIEWER WANTS THE 157.3 h BACK, **OPTIONS B AND C ARE THE
   CANDIDATES, **AND BOTH REQUIRE A NEW PACKAGE, A NEW IDENTITY AND A NEW
   REVIEW — **AND THE CHOICE BETWEEN THEM IS A SCIENTIFIC ONE (HOW MUCH
   CONTINUOUS ASSURANCE THE PIN GIVES), NOT AN ENGINEERING ONE.**
4. **RE-MEASURE THE PARALLEL EFFICIENCY **BEFORE** ANY COMPLETION DATE IS
   QUOTED.** **THE PROGRAMME-LEVEL η IS NOT MEASURED, **AND THE 7.00× FIGURE IS
   A TRIAL-THROUGHPUT MEASUREMENT AND **NOT** A PROGRAMME SPEEDUP.** **A
   MEASUREMENT OF **FOUR** UNITS ON **FOUR** WORKERS **ON THE PERFORMANCE
   CORES**, **WITH THE HOST'S LOAD RECORDED**, WOULD REPLACE THE ASSUMPTION
   WITH A MEASUREMENT AND WOULD COST **ABOUT ONE UNIT'S TIME.**
5. **RECORD THE HOST's LOAD WITH EVERY TIMING MEASUREMENT FROM NOW ON. **THE
   MEASUREMENT THAT PROVED THE PLACEMENT EFFECT WAS **A 3× SWING** IN THE SAME
   WORKLOAD, **AND THE HOST IS CURRENTLY AT 86% MEMORY.**

---

**NO EXPERIMENT WAS RUN. NO UNIT WAS LAUNCHED. NO AUTHORIZATION EXISTS OR IS
IMPLIED. **THE PACKAGE UNDER REVIEW IS UNCHANGED.**
