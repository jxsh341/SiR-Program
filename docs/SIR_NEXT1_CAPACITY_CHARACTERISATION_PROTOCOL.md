# NEXT-1 Real-Workload Capacity Characterisation Protocol — R8

**Status:** Successor to R7, prepared for approval — **not authorised to run.**
**Boundary:** Engineering performance characterisation only. This protocol does **not** authorise, consume, or execute any part of the 336-unit NEXT-1 experiment, and it does **not** test any preregistered experimental outcome. Protocol approval and issuance of the separate performance-characterisation authority remain two independent decisions.

**R8 supersedes R7** (`47d9417714a0e66fffb04121ebd4d83dec819e5d`). R8 is a
**NARROW ENFORCEMENT-CORRECTION REVISION**, NOT A NEW PROTOCOL DESIGN. An
independent inspection of the R7 implementation found **ONE REMAINING
ENFORCEMENT DEFECT**, AND R8 CORRECTS THE IMPLEMENTATION TO FIX IT:

**THE ANCHOR AND THE LEDGER SHARED THE SAME STORAGE LOCATION.** THE ANCHOR
LIVED AT `<ledger directory>/<ledger filename>.anchor.json`, SO **IF THE
ENTIRE LEDGER DIRECTORY WAS DELETED, BOTH THE LEDGER AND ITS ANCHOR
DISAPPEARED**, THE VERIFIER SAW AN EMPTY LEDGER WITH NO ANCHOR, AND IT
**ACCEPTED THAT AS A FIRST INVOCATION**. **THE PROTECTED CLAIM AGAINST
DELETING THE WHOLE LEDGER WAS THEREFORE INCOMPLETE.**

**R8 MOVES THE ANCHOR INTO A SEPARATELY PROVISIONED, PERMISSION-PROTECTED
TRUST STORE, OUTSIDE THE LEDGER DIRECTORY AND OUTSIDE THE REPOSITORY**, AND
**MAKES THE INITIALIZATION EXPLICIT** SO THAT **A MISSING STORE IS A REFUSAL,
NEVER A FRESH ALLOWANCE**. **§4.5 STATES BOTH.**

**R7's FOUR CORRECTIONS ARE CARRIED FORWARD UNCHANGED:**

1. **THE RSS FIELD CONTRACT WAS BROKEN.** THE RESOURCE SAMPLER EMITTED
   `rss_bytes` WHILE THE HARD-STOP MONITOR READ `the_rss_bytes`, SO THE
   LIVE 3.0 GiB AGGREGATE RSS HARD STOP RECEIVED ZERO AND **COULD NOT
   FIRE**. §4.5 NOW SPECIFIES THE FIELD CONTRACT EXPLICITLY, AND A
   MISSING MEASUREMENT IS AN ERROR RATHER THAN A SILENT ZERO.
2. **THE EXECUTION ACCOUNTING WAS NOT DURABLE BEFORE THE WORKLOAD
   STARTED.** THE HARNESS APPENDED EXECUTION ENTRIES ONLY AFTER **ALL**
   FUTURES IN A STAGE HAD FINISHED, SO A CRASH DURING A STAGE LOST THE
   ACCOUNTING FOR EXECUTIONS THAT HAD ALREADY LAUNCHED. §4.5 NOW
   SPECIFIES A **RESERVE / COMMIT** PROTOCOL.
3. **THE LEDGER HAD NO EXTERNAL TRUST ANCHOR AND NO CROSS-PROCESS
   SERIALISATION.** A HASH CHAIN ALONE **CANNOT DETECT VALID SUFFIX
   TRUNCATION** OR **THE DELETION OF THE ENTIRE LEDGER**. §4.5 NOW
   SPECIFIES AN INDEPENDENTLY PERSISTED ANCHOR AND AN EXCLUSIVE
   CROSS-PROCESS LOCK.
4. **THE ACCOUNTING SEMANTICS WERE WRONG.** THE REMAINING COUNT INCLUDED
   THE STAGE MARKERS AS WORKLOAD EXECUTIONS. §4.5 NOW SPECIFIES THAT ONLY
   RESERVED AND COMMITTED EXECUTION IDS COUNT.

**§8.1's HARD-PAGE-FAULT DEFINITION IS UNCHANGED IN ITS THRESHOLD AND ITS
FALLBACK CLAUSE, AND R7 MAKES THE FALLBACK EXPLICIT IN THE REPORT AND THE
CODE RATHER THAN LEAVING A DECLARED THRESHOLD SILENTLY UNENFORCED. THE
DECISION THIS REQUIRES IS RETURNED TO THE OWNER IN §8.1.**

**THE 1/2/4-WORKER PLAN, THE THREE REPETITIONS PER LEVEL, THE 21-EXECUTION
ALLOWANCE, THE SEVEN-DAY VALIDITY, EVERY SECTION 8 THRESHOLD VALUE, EVERY
INSTRUMENTATION REQUIREMENT, THE OUTPUT-ROOT BINDING, THE SUBSTRATE
IDENTITIES AND THE ENGINEERING-ONLY SCOPE ARE ALL CARRIED FORWARD FROM R6
UNCHANGED.**

---

## 1. Purpose

Establish, by direct measurement on the current Windows workstation, whether the real ALS–Icarus workload can sustain concurrent execution at one, two and four workers, and whether the projected 8.69-day four-worker duration is supported by real workload behaviour rather than test-double performance.

This protocol is explicitly **not**:

- a NEXT-1 experimental execution;
- a preregistered endpoint test;
- a substitute for experimental execution authority;
- a scientific-evidence claim.

Its only purpose is to establish safe, sustainable execution capacity.

## 2. Out of scope

The following are out of scope and must not occur under this protocol:

- consumption of any of the 336 NEXT-1 units;
- running the NEXT-1 runner, D3/D5 acquisition capture, or the independence gate;
- testing any preregistered experimental outcome;
- granting or implying any NEXT-1 experimental execution authority;
- producing scientific evidence about the ALS–Icarus hypotheses;
- interpreting any measured quantity as a NEXT-1 result.

## 3. Host baseline

The following host facts were captured for this protocol revision:

| Quantity | Value |
|---|---:|
| Platform | Windows-10-10.0.26300-SP0, AMD64 |
| Physical CPUs | 8 |
| Logical CPUs | 12 |
| Total memory | 15.71 GiB |
| Available memory at capture | 2.91 GiB |
| Memory in use | 81.5% |
| Swap total | 24.26 GiB |
| Swap used | 1.12 GiB (4.6%) |
| GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU |
| GPU memory | 6144 MiB total, 0 MiB used at capture |
| Host identity digest | `186833a1e7bb9bedb92692b1a573ac7e50de8cb8aa7084b93b04f0a402777ea2` |

The host identity digest is the SHA-256 of the Windows machine product UUID. It is a machine-identity digest, not a personal machine identifier.

**THE HOST IDENTITY DIGEST IS UNCHANGED FROM R5.** IT IS THE BOUND IDENTITY,
AND IT IS WHAT THE AUTHORITY RECORDS AND THE GATE RECOMPUTES. THE OTHER
HOST FIGURES ARE THE PRE-CHARACTERISATION BASELINE ONLY; THEY DO NOT
SUBSTITUTE FOR MEASUREMENT UNDER THE STAGED PROTOCOL.

## 3.1 Output root

The resolved absolute output root is:

`C:\Users\user\SIR program\results\sir_next1_real_capacity_characterisation`

Every workload execution must write only inside this root, and each execution must have its own distinct subdirectory.

### 3.2 Substrate identity

The capacity workload depends on more than the harness commit. The following substrate identities are therefore bound as well.

| Component | Identity |
|---|---|
| Icarus source commit | `0b912b6bc064704f6132c94f321c7fff5d1f9b5d` |
| Icarus dataset | `run-007` snapshot directory digest `72da556ffa8a0e2ae9c4736813332a54fd187b8598279e8044f14704e85cfa50` |
| Icarus connectivity matrix | `48d01c780b07d3dd8d5bc6e8d86cc8bd224d82e74cd026ec42e286aef639dfc1` |
| Icarus connectivity nodes | `0728061da5c3f889ff1d40379b14652742b505af1269f872e55e0eca963f700e` |
| ALS source | not under git; pinned by source digest `76cab3cc64f7d20358fe201621d199c15d96f6dee8b1c287ad0d807ca39874a7` over `C:\Users\user\Artificial Learning System\artificial_cns\src` |
| ALS base checkpoint seed 0 | `results/sir_ice_als_base_checkpoints/seed_000.pt` — `8421acfcd7bdbcee79a2679dbbe6b61ca9f45ba820318d5ce78cbad84c8732d7` |
| ALS base checkpoint seed 1 | `results/sir_ice_als_base_checkpoints/seed_001.pt` — `f5caee24ed20b89ee1c94363f23f9a970379bc1de942fde91a13fef47b2e9e95` |
| ALS base checkpoint seed 2 | `results/sir_ice_als_base_checkpoints/seed_002.pt` — `3170af9bc9fa76fc96bc99b10995a6bc0105bbf1b684f72a127ea0fb02b03538` |
| ALS base checkpoint seed 3 | `results/sir_ice_als_base_checkpoints/seed_003.pt` — `aa317f32d67fe6db702248c7951fbea2943703b444381e240cdb330f527fbd02` |

The authority must record these identities. If any of them changes, the protocol must not proceed under the existing authority.

**EVERY SUBSTRATE IDENTITY ABOVE WAS RE-VERIFIED ON THE EXECUTION
WORKSTATION UNDER R6, BY RECOMPUTING EACH ONE WITH THE GATE's OWN
RECOMPUTATION FUNCTIONS. ALL FOURTEEN BOUND IDENTITIES MATCHED.**

## 4. Workload boundary

### 4.1 Pinned implementation

**THIS IS THE ONE SUBSTANTIVE CHANGE FROM R5.**

The capacity harness is pinned to the implementation present at commit `db113d96705560624b909db0071736231d43fe50`. That revision **contains the corrected enforcement** (`scripts/sir_next1_capacity_authority.py`, SHA-256 `0489b11d64ecd87c68549e51015f35a9009f335fcad0b1c781a1ab5308b58e0a`), the **corrected runtime enforcement module** (`scripts/sir_next1_capacity_enforcement.py`, SHA-256 `9c40ea9ab03b141154487952546f7ecca2b6746e511e659706f0d499bb4df966`) and the capacity harness (`scripts/sir_next1_real_capacity_characterisation.py`, SHA-256 `9aab2ef5f1c0198a18729cc04c29e98f663519ba2e7514084576ef893b1279e6`).

**THE PIN MOVES AGAIN (2026-12-24, DECISION B, HF-CARRY DISPOSITION RECORDED):**
from `1076af0d62a454875e41d6b60bb987e278a2ed37` to
`db113d96705560624b909db0071736231d43fe50` — the merge of the backend
hand-off correction (`1fee518`) approved as Decision A. **THE MODULE
DIGESTS ARE UNCHANGED** (the merge touches only the integration shim and
tests) **AND THE SCOPE TEXT IS UNCHANGED.** The declared
100-hard-faults-per-second threshold is recorded in this protocol as NOT
enforceable from psutil's combined per-process counter (it mixes soft and
hard faults); the disposition HF-CARRY carries the deviation visibly in
the enforcement module's reports and in every run report, and no run may
claim that threshold was enforced.

**THE IMPLEMENTATION PIN WAS SUPERSEDED (2026-12-24) BY FINAL SIGN-OFF.**
The R8 pin `e3886487b9c52ecc90f13bfebf83f8b23585fb17` (enforcement module
SHA-256 `14231153adc68f3641f9a0bed2a53c186105665b3ba327ea6d1eb91f40ee96a4`)
is superseded by the implementation revision `1076af0d62a454875e41d6b60bb987e278a2ed37`,
whose enforcement module (SHA-256 `9c40ea9ab03b141154487952546f7ecca2b6746e511e659706f0d499bb4df966`)
carries the three R9 trust-boundary corrections, the R9.1 empty-parse
fail-closed correction, and the F1 platform-explicit test correction — all
reviewed PASS by an independent review. **THIS SUPERSESSION CHANGES NO
SCOPE TEXT OF THIS PROTOCOL:** every threshold, progression rule, the
21-execution allowance, the seven-day validity, the output-root binding
and every substrate identity remain byte-identical to R8's, and both the
authority module and the harness are unchanged from the R8 pin.

**THE PREVIOUS PIN'S ENFORCEMENT PLACED THE ANCHOR BESIDE THE LEDGER, SO A
DELETION OF THE WHOLE LEDGER DIRECTORY ERASED BOTH AND LOOKED LIKE A FIRST
INVOCATION. THE PINNED REVISION CORRECTS THAT.**

**R5 PINNED `c01d736a2388b55a015b6cf8cd952261bb45de41`, WHICH PREDATES THE
ENFORCEMENT MODULE.** THE APPROVED PROTOCOL THEREFORE NAMED AN IMPLEMENTATION
THAT **DID NOT CONTAIN THE CODE THAT DOES THE ENFORCING**, AND THE GATE
REFUSED EVERY CAPACITY AUTHORITY UNDER R5 AS APPROVED. **THAT WAS THE CORRECT
FAIL-CLOSED STATE**, AND IT IS WHY A SUCCESSOR PROTOCOL WAS REQUIRED.

**THE ENFORCEMENT MODULE IS NOW BOUND BY THE PROTOCOL ITSELF.** AN AUTHORITY
THAT BINDS THE HARNESS BUT NOT THE MODULE THAT ENFORCES THE BOUNDARY WOULD
LEAVE THE GATE ITSELF UNBOUND, SO A TAMPERED GATE WOULD GO UNDETECTED. THE
AUTHORITY RECORDS `the_authority_module_digest`, AND THE GATE VERIFIES THAT
THE FILE AT THE PINNED REVISION CARRIES THAT DIGEST.

**R6 BINDS THE RUNTIME ENFORCEMENT MODULE AS WELL, AND R7 BINDS THE CORRECTED ONE.** THE PINNED REVISION
CONTAINS `scripts/sir_next1_capacity_enforcement.py` (SHA-256
`aef906839f3cf712e705602c9ebac4b83976e678d7dbc7f748002363e6d7814b`), WHICH CARRIES THE AUTOMATIC HARD-STOP MONITOR,
THE STAGE PROGRESSION GATE AND THE PERSISTENT SINGLE-USE EXECUTION LEDGER. THE
AUTHORITY RECORDS `the_enforcement_module_digest`, AND THE GATE VERIFIES THAT
THE FILE AT THE PINNED REVISION CARRIES THAT DIGEST. **A TAMPERED
ENFORCEMENT MODULE WOULD MEAN THE LIMITS IN SECTION 8 ARE NOT ACTUALLY
ENFORCED, AND THE GATE WOULD NOT DETECT IT.**

**R7'S PINNED REVISION IS THE ONE THAT CORRECTS THE FOUR DEFECTS.** THE PREVIOUS
PIN (`cf7d7a83a33ee8e21c5742893412c020b0e93dd9`) CONTAINED AN ENFORCEMENT MODULE WHOSE LIVE AGGREGATE RSS HARD STOP
**COULD NOT FIRE**, WHOSE EXECUTION ACCOUNTING **WAS NOT DURABLE BEFORE THE WORKLOAD
STARTED**, WHOSE LEDGER HAD **NO EXTERNAL TRUST ANCHOR AND NO CROSS-PROCESS SERIALISATION**,
AND WHOSE REMAINING-EXECUTION COUNT **COUNTED THE STAGE MARKERS AS WORKLOAD EXECUTIONS**.
**AN AUTHORITY BOUND TO THAT REVISION WOULD HAVE BOUND A DISARMED ENFORCEMENT.**

The authority must record the exact commit hash of the approved revision of this protocol document, not a branch or tag.

### 4.2 Entry point and workload identity

The characterisation uses the **real ALS–Icarus substrate workload** through the existing capacity harness:

- script: `scripts/sir_next1_real_capacity_characterisation.py`;
- harness entry point: `Harness.run_cell_run()` in `prototypes/sir_ice_harness.py`;
- driver: `RealSubstrateDriver`;
- real substrate loaders:
  - `load_real_icarus(run="run-007", seed=0, trial_duration_ms=config.gap_trial_duration_ms)`;
  - `load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM, seed=<task seed>, base_checkpoint=als_base_checkpoint_path(<task seed>), use_base_architecture=True)`.
- cells: `C0`, `C1`, `C2`, `C3`;
- seed pattern: the execution index modulo 4;
- restart: `0`;
- successful completion status: `COMPLETE`, as returned by `Harness.run_cell_run()`;
- returned non-success: any other returned status, including the harness's explicit `STOPPED` path;
- execution exception: any exception raised by the future itself.

The workload is **not** the complete NEXT-1 execution path. It does **not** run the NEXT-1 runner, D3/D5 acquisition capture, or the independence gate.

### 4.3 Configuration

The harness uses `DEFAULT_CONFIG` from `prototypes.sir_ice_harness` with exactly these replacements:

| Field | Value |
|---|---:|
| `sequences_per_seed` | 10 |
| `split` | `{"train": 10, "validation": 0, "test": 0}` |
| `acquisition_episodes` | 1 |
| `probe_trials_per_sequence` | 1 |
| `retention_gap_trials` | 0 |

No other configuration change is permitted under this protocol.

### 4.5 How the limits in section 8 are enforced

**THE THRESHOLDS, THE PROGRESSION RULES AND THE EXECUTION ALLOWANCE ARE
ENFORCED BY CODE, WHILE THE RUN HAPPENS. THEY ARE NOT REVIEW ITEMS.**

| Limit | Enforced by | Where |
|---|---|---|
| The hard-stop thresholds of section 8.2 | **The automatic hard-stop monitor.** The resource sampling loop checks every snapshot against the frozen thresholds and **terminates the workload** when one fires. The running futures are cancelled and the pool is torn down before the stop propagates. | `sir_next1_capacity_enforcement.py` — `the_StopMonitor` |
| The progression rules of section 8.3 | **The stage progression gate.** Each completed stage is evaluated against the frozen rules, and **the next worker level is not started unless the stage passed**. | `sir_next1_capacity_enforcement.py` — `the_evaluate_stage_progression` |
| The 21-execution allowance | **The persistent single-use execution ledger.** One line per **reserved** workload execution, appended atomically under an exclusive cross-process lock, chained by digest, **verified against the protected trust store**, and **counted across every invocation**. | `sir_next1_capacity_enforcement.py` — `the_ledger_append` |

**THE SAMPLE FIELD CONTRACT IS EXPLICIT.** THE RESOURCE SAMPLER EMITS
`rss_bytes`, `the_available_memory_bytes` AND `the_swap_percent`, AND **THE
MONITOR READS EXACTLY THOSE NAMES.** A SAMPLE MISSING ANY OF THEM IS
**REFUSED** WITH AN ERROR RATHER THAN READ AS ZERO, **BECAUSE A MISSING
MEASUREMENT THAT READS AS ZERO IS INDISTINGUISHABLE FROM A GENUINE ZERO, AND
A HARD STOP THAT READS ZERO CANNOT FIRE.** THE AGGREGATE RSS HARD STOP OF
SECTION 8.2 IS THEREFORE ARMED AGAINST THE LIVE MEASUREMENT.

**THE EXECUTION LEDGER IS THE AUTHORITY's SPENDING RECORD.** It lives beside
the output root rather than inside it, so deleting the output does not reset
the allowance, and it is named by the authority's own digest, so a renewed
authority gets its own allowance. A second invocation of an already-spent
authority is refused before any worker is created. **A NEW INVOCATION
REQUIRES A RENEWED AUTHORITY.**

**THE ANCHOR IS NOT BESIDE THE LEDGER.** A LEDGER DIRECTORY IS DELETABLE
ENGINEERING OUTPUT, AND **AN ANCHOR BESIDE IT DIES WITH IT**: DELETING THE
WHOLE LEDGER DIRECTORY WOULD DELETE BOTH, AND AN EMPTY LEDGER WITH NO ANCHOR
IS INDISTINGUISHABLE FROM A FIRST INVOCATION. **THE ANCHOR IS THEREFORE AN
APPEND-ONLY, HASH-CHAINED JOURNAL IN A SEPARATELY PROVISIONED,
PERMISSION-PROTECTED TRUST STORE, OUTSIDE THE LEDGER DIRECTORY AND OUTSIDE
THE REPOSITORY.** **DELETING THE WHOLE LEDGER DIRECTORY THEREFORE LEAVES THE
ACCOUNTING EVIDENCE INTACT, AND THE VERIFIER REFUSES.**

**THE PROTECTED STORE HAS THREE PARTS, AND ALL THREE ARE REQUIRED:**

| Part | What it holds | What it detects |
|---|---|---|
| **The root record** | The store's **identity** — the digest of its immutable creation fields. | A store that is **deleted and re-provisioned** gets a **different identity**, and the authority names the identity it was approved against. |
| **The anchor journal** | An **append-only, hash-chained** record of every anchor write. | An **altered** or **interiorly deleted** journal line. |
| **The state record** | The journal's **exact length and head digest**, plus the **protection actually applied**. | A **valid suffix truncation** of the journal, which a hash chain alone cannot detect. |

**THE INITIALIZATION IS EXPLICIT, AND THAT IS WHAT MAKES THE FIRST-USE PATH
DISTINGUISHABLE FROM THE DELETION OF PREVIOUSLY ESTABLISHED ACCOUNTING
STATE.** The store is created **only** by an explicit provisioning act, and
**the runtime never creates it** — neither the anchor write nor the lock.
**A MISSING STORE IS THEREFORE A REFUSAL, NEVER A FRESH ALLOWANCE**, and a
run against an unprovisioned store is refused before any worker exists.
**Re-provisioning over an existing store is refused**, so a re-provision is
always deliberate and always **changes the store's identity**, invalidating
every authority that named the old one.

**THE ALLOWANCE IS COUNTED FROM THE PROTECTED ANCHOR, NOT FROM THE
DELETABLE LEDGER.** The ledger is the deletable side and the anchor is the
protected side, so **deleting the ledger directory cannot reset the spend to
zero**. **THE CROSS-PROCESS LOCK LIVES IN THE PROTECTED STORE**, because a
lock beside a deletable ledger is a lock that a deletion releases.

**THE ANCHOR IS NOT BESIDE THE LEDGER.** A LEDGER DIRECTORY IS DELETABLE
ENGINEERING OUTPUT, AND **AN ANCHOR BESIDE IT DIES WITH IT**: DELETING THE
WHOLE LEDGER DIRECTORY WOULD DELETE BOTH, AND AN EMPTY LEDGER WITH NO ANCHOR
IS INDISTINGUISHABLE FROM A FIRST INVOCATION. **THE ANCHOR IS THEREFORE AN
APPEND-ONLY, HASH-CHAINED JOURNAL IN A SEPARATELY PROVISIONED,
PERMISSION-PROTECTED TRUST STORE, OUTSIDE THE LEDGER DIRECTORY AND OUTSIDE
THE REPOSITORY.** **DELETING THE WHOLE LEDGER DIRECTORY THEREFORE LEAVES THE
ACCOUNTING EVIDENCE INTACT, AND THE VERIFIER REFUSES.**

**THE PROTECTED STORE HAS THREE PARTS, AND ALL THREE ARE REQUIRED:**

| Part | What it holds | What it detects |
|---|---|---|
| **The root record** | The store's **identity** — the digest of its immutable creation fields. | A store that is **deleted and re-provisioned** gets a **different identity**, and the authority names the identity it was approved against. |
| **The anchor journal** | An **append-only, hash-chained** record of every anchor write. | An **altered** or **interiorly deleted** journal line. |
| **The state record** | The journal's **exact length and head digest**, plus the **protection actually applied**. | A **valid suffix truncation** of the journal, which a hash chain alone cannot detect. |

**THE INITIALIZATION IS EXPLICIT, AND THAT IS WHAT MAKES THE FIRST-USE PATH
DISTINGUISHABLE FROM THE DELETION OF PREVIOUSLY ESTABLISHED ACCOUNTING
STATE.** The store is created **only** by an explicit provisioning act, and
**the runtime never creates it** — neither the anchor write nor the lock.
**A MISSING STORE IS THEREFORE A REFUSAL, NEVER A FRESH ALLOWANCE**, and a
run against an unprovisioned store is refused before any worker exists.
**Re-provisioning over an existing store is refused**, so a re-provision is
always deliberate and always **changes the store's identity**, invalidating
every authority that named the old one.

**THE ALLOWANCE IS COUNTED FROM THE PROTECTED ANCHOR, NOT FROM THE
DELETABLE LEDGER.** The ledger is the deletable side and the anchor is the
protected side, so **deleting the ledger directory cannot reset the spend to
zero**. **THE CROSS-PROCESS LOCK LIVES IN THE PROTECTED STORE**, because a
lock beside a deletable ledger is a lock that a deletion releases.

**THE LEDGER USES A RESERVE / COMMIT PROTOCOL.** EVERY WORKLOAD EXECUTION IS
**RESERVED IN THE LEDGER IMMEDIATELY BEFORE IT IS SUBMITTED**, AND COMMITTED
WHEN IT FINISHES. **THE RESERVATION IS THE SPEND.** A CRASH DURING A STAGE
THEREFORE CANNOT UNDERCOUNT THE ALLOWANCE, BECAUSE THE LEDGER ALREADY
RECORDS EVERY EXECUTION THAT WAS LAUNCHED.

**ONLY RESERVED AND COMMITTED EXECUTION IDS COUNT AGAINST THE ALLOWANCE.**
THE STAGE MARKERS (`the_stage_started`, `the_stage_failed_progression`,
`the_stage_completed`, `the_stage_stopped_at_hard_stop`) ARE **NOT** SPENDS.
A RESERVATION AND ITS COMMIT COUNT **ONCE**, NOT TWICE. THE EXACT
21-EXECUTION CEILING IS THE SUM OF THE 3 + 6 + 12 EXECUTION IDS OF THE
THREE STAGES.

**THE LEDGER IS VERIFIED AGAINST AN INDEPENDENT ANCHOR FILE.** A HASH CHAIN
ALONE **CANNOT DETECT A VALID SUFFIX TRUNCATION** — A PREFIX OF A VALID
CHAIN IS A VALID CHAIN — **OR THE DELETION OF THE ENTIRE LEDGER.** THE
ANCHOR FILE RECORDS THE MONOTONIC HEAD, THE ENTRY COUNT AND THE SPEND COUNT,
SO **A TRUNCATED, DELETED OR ALTERED LEDGER IS DETECTED AGAINST IT.** A
**MISSING, ALTERED, TRUNCATED OR UNVERIFIABLE LEDGER IS REFUSED, NEVER
TREATED AS A FRESH ALLOWANCE.** LEDGER UPDATES ARE **SERIALISED ACROSS
PROCESSES** BY AN EXCLUSIVE LOCK, SO TWO SIMULTANEOUS INVOCATIONS CANNOT
OVERWRITE ONE ANOTHER'S SPEND.

**THE FIRST STAGE HAS NO PREVIOUS LEVEL**, SO THE THROUGHPUT RULE OF SECTION
8.3 IS REPORTED FOR IT AS NOT APPLICABLE RATHER THAN AS PASSED. IT IS
ENFORCED FROM THE SECOND STAGE ONWARD.

### 4.4 Data and state boundary

The following must hold:

- canonical experimental inputs, checkpoints and programme state are read-only;
- the harness may write only inside the designated output root;
- each workload execution has a distinct output directory;
- no experimental outcome is collected or interpreted;
- no canonical experimental artefact is overwritten or reused.

## 5. Repetition accounting

The protocol uses **three repetitions per worker level**. Each repetition is one concurrent batch. The individual workload executions inside that batch are counted separately.

| Stage | Concurrent workers | Repetitions per stage | Workload executions per repetition | Workload executions per stage |
|---|---:|---:|---:|---:|
| 1 | 1 | 3 | 1 | 3 |
| 2 | 2 | 3 | 2 | 6 |
| 3 | 4 | 3 | 4 | 12 |
| **Total** | | **9** | | **21** |

The total is **21 individual workload executions**, not 21 independent repetitions.

## 6. Staged assessment

The measurement proceeds in stages. Each stage must complete and be reviewed before the next stage starts.

| Stage | Worker count | Primary question | Required before proceeding |
|---|---:|---|---|
| 1 | 1 | What is the real-workload baseline? | Stable single-worker runtime and resource profile |
| 2 | 2 | Does two-worker concurrency preserve isolation? | Measured contention, memory headroom and no cross-contamination |
| 3 | 4 | Does four-worker concurrency improve wall-clock time safely? | Measured throughput, resource peaks and no unsafe paging |

If a stage fails a stop condition, execution stops and the next stage is not attempted.

## 7. Required measurements

At each stage, capture:

- wall-clock time per run and total;
- CPU utilisation and process-level CPU time;
- RSS and peak concurrent memory, both per process and aggregated over the process tree;
- available system memory;
- page faults, including hard page faults where the platform reports them;
- swap or paging pressure;
- GPU utilisation and VRAM usage where the platform reports them;
- storage I/O, including read and write totals and derived rates;
- checkpoint behaviour, checkpoint I/O and any checkpoint recovery path exercised;
- startup and shutdown overhead for the parent and each worker;
- runtime variability across repeated runs;
- completed units, returned failures and execution exceptions, separately;
- worker process isolation and output identity.

Resource sampling must record its sampling interval and distinguish cumulative I/O counters from derived rates. If the platform cannot report a quantity, the report must say so explicitly rather than omit it silently.

**THE HARNESS RECORDS EVERY QUANTITY LISTED ABOVE, AND SECTION 8's
THRESHOLDS ARE ENFORCED AGAINST THOSE SAMPLES WHILE THE RUN HAPPENS. SEE
SECTION 4.5.** RSS, page faults, I/O
counters, available memory, swap utilisation and GPU/VRAM are sampled
directly; system-level paging I/O is captured as an independent indicator of
actual disk-backed paging activity; and the checkpoint inventory and the
checkpoint recovery path that actually ran are both observed. **A QUANTITY THE
PLATFORM CANNOT REPORT IS SAID SO EXPLICITLY, NOT OMITTED SILENTLY.** NO
HARNESS EXTENSION IS REQUIRED BEFORE THE AUTHORITY IS ISSUED.

### Baseline capture

Immediately before each worker level, with no workload running, the harness must capture a baseline of **ten samples over two seconds**. That baseline must record the median of each of the following:

- available system memory;
- swap or pagefile utilisation;
- page-fault rate;
- GPU utilisation and VRAM usage;
- storage I/O counters.

The baseline is used to distinguish ordinary pagefile allocation from active paging pressure. It is not a substitute for the frozen stop thresholds.

## 8. Frozen stop and progression thresholds

The following thresholds are frozen before the first run and must not be relaxed after results are seen.

### 8.1 Definitions

- **Safe headroom:** available system memory is at least **0.75 GiB** at every sample.
- **Pagefile or swap utilisation:** the recorded percentage of the pagefile or swap area in use. This is recorded at every sample, but it is **not**, on its own, evidence of instability.
- **Hard page faults and their rate:** hard page faults per second, where the platform reports them separately. A sustained rate above **100 hard faults per second for 30 seconds** is a stop trigger. If the platform cannot report hard faults separately, the report must say so explicitly and the stop decision must rest on sustained memory-pressure evidence instead. **ON THIS WORKSTATION THE PER-PROCESS COUNTER (`psutil`'s `num_page_faults`) COUNTS SOFT AND HARD FAULTS TOGETHER, SO THE PLATFORM **CANNOT** REPORT HARD FAULTS SEPARATELY FOR A PROCESS. THE FALLBACK CLAUSE THEREFORE APPLIES, AND THE REPORT **MUST** STATE IT EXPLICITLY. **THIS IS A FORMAL PROTOCOL INCONSISTENCY THAT IS RETURNED TO THE OWNER FOR DECISION: EITHER THE DECLARED 100-HARD-FAULTS-PER-SECOND STOP IS DROPPED FROM THIS PROTOCOL, OR A RELIABLE HARD-FAULT MEASUREMENT IS NAMED AND IMPLEMENTED. UNTIL THAT DECISION IS MADE, THE THRESHOLD IS **DECLARED BUT NOT ENFORCED AS A PROCESS COUNTER**, AND THE ENFORCEMENT MODULE AND THE RUN REPORT BOTH SAY SO EXPLICITLY RATHER THAN LEAVING IT SILENTLY ABSENT.**
- **Sustained memory-pressure evidence:** available system memory below **0.75 GiB for 30 seconds**, or below **0.5 GiB** at any sample.
- **Unsafe paging:** sustained swap-percent rise above **5 percentage points** over the pre-run baseline for **30 seconds**, **only when accompanied by** sustained memory-pressure evidence or active paging evidence. A swap-percent value above **20%** is likewise a stop trigger **only when accompanied by** sustained memory-pressure evidence or active paging evidence; it is not a stop trigger on its own.
- **Active paging evidence:** an independently measured indicator of actual paging activity, either process-attributed hard page faults or corresponding paging I/O. A process page-fault counter that includes soft faults is **not** sufficient on its own. If the platform cannot report either indicator reliably, the report must say so explicitly and the stop decision must rest on sustained memory-pressure evidence and the independently measurable hard-fault threshold.
- **Instability:** any execution exception, returned failure, or hard-stop condition.
- **Measurably improves:** throughput at the next worker level is at least **10%** higher than at the previous level.

### 8.2 Hard-stop conditions

Execution must stop immediately if any of the following occurs:

- available system memory falls below **0.5 GiB**;
- swap percent exceeds **20%** **and** there is independent evidence of sustained memory pressure or active paging;
- aggregated process-tree RSS exceeds **3.0 GiB**;
- GPU VRAM usage exceeds **5.5 GiB**;
- worker isolation fails;
- checkpoint output collides between workers;
- the harness returns an unexpected fatal error.

### 8.3 Progression rules

The next worker level may start only if all of the following hold:

- no hard-stop condition occurred;
- no execution exception occurred;
- no returned failure occurred;
- safe headroom was maintained throughout the stage;
- unsafe paging did not occur;
- worker isolation held;
- throughput at the current level was at least **10%** higher than the previous level.

If any of these fail, the protocol stops and no further stage is attempted.

## 9. Duration recalculation

After the staged measurement, recalculate the projected execution duration using:

1. measured single-worker runtime;
2. measured two-worker throughput and efficiency;
3. measured four-worker throughput and efficiency, if that stage is reached;
4. observed resource contention and paging pressure;
5. observed failure and recovery behaviour;
6. measured checkpoint overhead;
7. measured startup and shutdown overhead.

The revised duration must distinguish:

- serial wall time;
- measured parallel wall time at each tested worker count;
- measured parallel efficiency;
- projected time for the full 336-unit workload;
- confidence in that projection.

The 8.69-day estimate remains provisional until this recalculation exists.

## 10. Required authority

A run under this protocol requires a separate performance-characterisation authority. The authority must be explicit, bounded, immutable and must record the exact approved protocol revision, the protocol document digest, and at least the following fields:

```json
{
  "the_kind": "sir-next1-performance-characterisation-authority-v1",
  "the_scope": "performance-characterisation",
  "the_real_substrate_workload": true,
  "the_next1_units_consumed": 0,
  "the_protocol_revision": "<exact commit hash of the approved protocol revision>",
  "the_protocol_digest": "<sha256 of the approved protocol document at that revision>",
  "the_harness_revision": "e3886487b9c52ecc90f13bfebf83f8b23585fb17",
  "the_harness_digest": "c2b1c27370d8d923bf6e60a4a55aa984d59ddc181fde41e0d556d364297a2c76",
  "the_authority_module_digest": "c5963acbcaf6fd15f2fc9c4fc497502ce1ebeaa4ca0dce6bc2663195365cdc9d",
  "the_enforcement_module_digest": "cad5bd85e2547c9cfbc014d31bb1ecb2cec97a9e56aa5227b33f855fabce4ec4",
  "the_approved_binding_digest": "<sha256 of the approved-binding record>",
  "the_workload_identity": {
    "the_entry_point": "scripts/sir_next1_real_capacity_characterisation.py",
    "the_harness_entry_point": "prototypes.sir_ice_harness.Harness.run_cell_run",
    "the_driver": "RealSubstrateDriver",
    "the_cells": ["C0", "C1", "C2", "C3"],
    "the_seed_pattern": "execution_index % 4",
    "the_restart": 0,
    "the_config": {
      "sequences_per_seed": 10,
      "split": {"train": 10, "validation": 0, "test": 0},
      "acquisition_episodes": 1,
      "probe_trials_per_sequence": 1,
      "retention_gap_trials": 0
    },
    "the_successful_status": "COMPLETE"
  },
  "the_host": {
    "the_identity_digest": "186833a1e7bb9bedb92692b1a573ac7e50de8cb8aa7084b93b04f0a402777ea2",
    "the_platform": "Windows-10-10.0.26300-SP0 AMD64",
    "the_cpu_physical": 8,
    "the_cpu_logical": 12,
    "the_gpu": "NVIDIA GeForce RTX 3050 6GB Laptop GPU"
  },
  "the_substrate_identity": {
    "the_icarus_source_commit": "0b912b6bc064704f6132c94f321c7fff5d1f9b5d",
    "the_icarus_dataset_digest": "72da556ffa8a0e2ae9c4736813332a54fd187b8598279e8044f14704e85cfa50",
    "the_icarus_connectivity_matrix_digest": "48d01c780b07d3dd8d5bc6e8d86cc8bd224d82e74cd026ec42e286aef639dfc1",
    "the_icarus_connectivity_nodes_digest": "0728061da5c3f889ff1d40379b14652742b505af1269f872e55e0eca963f700e",
    "the_als_source_digest": "76cab3cc64f7d20358fe201621d199c15d96f6dee8b1c287ad0d807ca39874a7",
    "the_als_base_checkpoint_digests": {
      "seed_000": "8421acfcd7bdbcee79a2679dbbe6b61ca9f45ba820318d5ce78cbad84c8732d7",
      "seed_001": "f5caee24ed20b89ee1c94363f23f9a970379bc1de942fde91a13fef47b2e9e95",
      "seed_002": "3170af9bc9fa76fc96bc99b10995a6bc0105bbf1b684f72a127ea0fb02b03538",
      "seed_003": "aa317f32d67fe6db702248c7951fbea2943703b444381e240cdb330f527fbd02"
    }
  },
  "the_permitted_worker_counts": [1, 2, 4],
  "the_maximum_workload_executions": 21,
  "the_output_root": "C:\\Users\\user\\SIR program\\results\\sir_next1_real_capacity_characterisation",
  "the_expiry": "<explicit expiry recorded by the authority>",
  "the_automatic_retry_prohibited": true,
  "the_additional_repetition_requires_renewed_authority": true,
  "the_preregistered_outcomes_tested": false,
  "the_next1_execution_authority_granted": false
}
```

The authority must state an explicit expiry. This protocol proposes **7 days after issuance** as a default, but the authority itself must record the actual value. Any extension or additional repetition requires a new authority.

The protocol digest is the SHA-256 of the approved protocol document at the recorded revision, computed over the exact document content. It must match the document at the recorded commit.

**THE AUTHORITY BINDS THREE REVISION-SENSITIVE ARTEFACTS: THE PROTOCOL
DOCUMENT, THE HARNESS, AND THE ENFORCEMENT MODULE.** THE LAST OF THESE IS
NEW IN R6. **AN AUTHORITY THAT BINDS THE HARNESS BUT NOT THE MODULE THAT
ENFORCES THE BOUNDARY WOULD LEAVE THE GATE ITSELF UNBOUND.**

### 10.1 Identity verification

Before execution, the workstation must verify every bound identity recorded in the authority. A mismatch must invalidate the authority rather than silently update the workload. The verification must cover at least:

- the approved protocol revision and protocol digest;
- the harness revision and harness digest;
- the enforcement-module digest;
- the runtime enforcement-module digest;
- the approved-binding record digest;
- the host identity digest;
- the Icarus source commit;
- the Icarus dataset, connectivity matrix and connectivity nodes digests;
- the ALS source digest;
- each bound ALS base checkpoint digest.

**THE EXECUTION WORKSTATION MUST HAVE THE REPOSITORY's FULL GIT HISTORY.**
THE GATE READS THE PROTOCOL DOCUMENT AND THE BOUND FILES **AT THE BOUND
REVISIONS**, NOT FROM THE WORKING TREE, SO A **SHALLOW CLONE** (`--depth 1`)
DOES NOT CONTAIN THE APPROVED PROTOCOL REVISION AND **THE GATE CORRECTLY
REFUSES**. THIS WAS OBSERVED DURING THE R6 PREFLIGHT: A `--depth 1` CLONE OF
THE PUSHED HEAD FAILED THE REVISION READ, AND A FULL CLONE OF THE SAME HEAD
PASSED **14/14 IDENTITIES AND 3/3 REVISION BINDINGS**. **THIS IS THE
FAIL-CLOSED PROPERTY WORKING, NOT A DEFECT**, AND IT IS RECORDED HERE SO THE
OPERATOR DOES NOT DISCOVER IT AS A SURPRISE.

**THE TRUSTED APPROVER PUBLIC KEY MUST BE PROVISIONED OUTSIDE THE
REPOSITORY**, at `$SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY` or at the identity
path `approved_binding_public_key` pointing outside it. **IF NO TRUSTED KEY IS
PROVISIONED, THE GATE REFUSES.** THERE IS NO "NO KEY MEANS TRUST EVERYTHING"
PATH: AN UNANCHORED APPROVAL IS NOT AN APPROVAL.

No NEXT-1 experimental authority is implied by this protocol.

## 11. Decision rules

The workstation is considered suitable for four-worker execution only if all of the following hold:

- four-worker throughput measurably improves wall-clock time over two-worker execution;
- concurrent peak memory remains within safe headroom;
- paging or swap pressure does not become a limiting factor;
- checkpoint I/O does not become a bottleneck;
- worker isolation is preserved;
- failure and recovery behaviour is understood;
- no cross-contamination between workers is observed.

If any of these fail, the protocol must recommend either a lower worker count, an alternative host, or a revised execution strategy.

## 12. Acceptance criteria

This protocol is complete when:

1. the staged measurements have been recorded in machine-readable form;
2. the measured resource peaks and failure modes are documented;
3. a revised duration forecast has been produced from measured data;
4. a recommendation has been made on sustainable worker count;
5. a decision has been made on whether the current workstation is sufficient or alternative compute is necessary.

## 13. What changed from R7, and what did not

**R8 IS A NARROW ENFORCEMENT-CORRECTION REVISION.** IT CHANGES THE PINNED
IMPLEMENTATION AND §4.5's STATEMENT OF HOW THE ALLOWANCE IS ENFORCED. **IT
DOES NOT CHANGE ANY LIMIT.** THE CHANGES FROM R7
(`47d9417714a0e66fffb04121ebd4d83dec819e5d`) ARE:

1. **§4.1's PIN MOVED** TO THE IMPLEMENTATION REVISION
   `e3886487b9c52ecc90f13bfebf83f8b23585fb17`, WHICH CONTAINS THE
   **CORRECTED** ENFORCEMENT.
2. **§4.5 NOW STATES THAT THE ANCHOR IS NOT BESIDE THE LEDGER.** THE ANCHOR
   IS AN **APPEND-ONLY, HASH-CHAINED JOURNAL IN A SEPARATELY PROVISIONED,
   PERMISSION-PROTECTED TRUST STORE, OUTSIDE THE LEDGER DIRECTORY AND OUTSIDE
   THE REPOSITORY**, BECAUSE **A LEDGER DIRECTORY IS DELETABLE ENGINEERING
   OUTPUT AND AN ANCHOR BESIDE IT DIES WITH IT.** THE WHOLE-LEDGER-DIRECTORY
   DELETION CASE IS NOW DETECTED.
3. **§4.5 NOW STATES THE STORE's THREE PARTS** — THE ROOT RECORD (THE
   IDENTITY), THE ANCHOR JOURNAL (THE HASH-CHAINED HISTORY) AND THE STATE
   RECORD (THE INDEPENDENT WITNESS OF THE JOURNAL's LENGTH AND HEAD, PLUS THE
   PROTECTION ACTUALLY APPLIED).
4. **§4.5 NOW STATES THAT THE INITIALIZATION IS EXPLICIT.** THE STORE IS
   CREATED ONLY BY AN EXPLICIT PROVISIONING ACT AND **THE RUNTIME NEVER
   CREATES IT**, SO **A MISSING STORE IS A REFUSAL, NEVER A FRESH ALLOWANCE**
   AND **THE FIRST-USE PATH IS NOT INDISTINGUISHABLE FROM THE DELETION OF
   PREVIOUSLY ESTABLISHED ACCOUNTING STATE.** RE-PROVISIONING OVER AN
   EXISTING STORE IS REFUSED, SO A RE-PROVISION IS ALWAYS DELIBERATE AND
   ALWAYS CHANGES THE STORE's IDENTITY.
5. **§4.5 NOW STATES THAT THE ALLOWANCE IS COUNTED FROM THE PROTECTED
   ANCHOR** RATHER THAN FROM THE DELETABLE LEDGER, AND **THAT THE
   CROSS-PROCESS LOCK LIVES IN THE PROTECTED STORE.**
6. **THE AUTHORITY BINDS THE PROTECTED STORE's IDENTITY** AS A REQUIRED FIELD
   AND A LIVE-RECOMPUTED BOUND IDENTITY, SO **A STORE THAT IS DELETED AND
   RE-PROVISIONED INVALIDATES THE AUTHORITY** RATHER THAN SILENTLY RESTORING
   A FRESH ALLOWANCE.

**THE LIMITS THEMSELVES ARE UNCHANGED.** THE THRESHOLDS, THE PROGRESSION
RULES, THE 21-EXECUTION PLAN, THE MEASUREMENT REQUIREMENTS, THE OUTPUT-ROOT
BINDING, THE SUBSTRATE IDENTITIES, THE SEVEN-DAY VALIDITY AND THE
ENGINEERING-ONLY SCOPE ARE CARRIED FORWARD UNCHANGED. R7's FOUR CORRECTIONS
ARE CARRIED FORWARD UNCHANGED.
