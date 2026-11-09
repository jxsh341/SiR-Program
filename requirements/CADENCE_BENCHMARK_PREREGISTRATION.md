# PREREGISTRATION — Cadence independent benchmark and the ALS–Cadence comparison

**Status:** registered **before** any benchmark suite was run and before any
Cadence outcome was inspected. Written after reconnaissance only (version,
API, suite inventory); **no suite result was read before this document existed.**

**Pinned upstream:** `cadence-net` **0.95.0**, commit
`d4a2cd09513daf0e49364d5bfee4a56bdab84f31`, clone at `third_party/cadence/`,
`core.autocrlf=false` (see Gate 0 — a Windows checkout otherwise breaks the
upstream digests).

**Authorisation being exercised:** Cadence as an **independently executing
research system**; separate process, own runtime, no combined distributable;
communication, if needed, through a documented implementation-neutral IPC
interface; no Cadence source copied into the ALS or the Hybrid prototype.

---

## 0. The chain of gates. Nothing downstream runs until the gate above it passes.

| gate | what it establishes | status at registration |
|---|---|---|
| **G0** | upstream integrity: the pinned clone is byte-exact and the published benchmark copies verify | **PASSED** — `verify_publication.py`: *"Verified 151 published benchmark copies and their receipt digests."* (It FAILED before `core.autocrlf=false`: the Windows checkout had rewritten LF→CRLF, changing published file sizes 3030→3082 bytes.) |
| **G1** | **reproduction**: Cadence, run here, reproduces its own published results on the selected suites | pending |
| **G2** | **independent competence**: on each selected suite, Cadence beats that suite's own declared baseline | pending |
| **G3** | the ALS–Cadence comparison may begin | pending |

**A suite that fails G1 is reported as failed and excluded from the comparison.
It is never quietly repaired, re-tuned or dropped from the write-up.**

---

## 1. Suite selection — decided by criteria, not by results

### 1.1 Inclusion criteria (all must hold)

- **C-A** The suite exercises one of the three preregistered candidate properties:
  - **P-1 learned retrieval** — a query- and position-conditioned read over
    stored slots, with the maps learned online.
  - **P-2 online learning without backpropagation** — learning during life from
    local rules, with no training phase and no backward pass.
  - **P-3 equilibrium and refusal** — the answer is a fixed point, and the brain
    can refuse an answer it cannot settle.
- **C-B** The suite ships a machine-readable protocol **and** a published result
  set, so reproduction is a like-for-like comparison against upstream's own
  numbers rather than against our reading of them.
- **C-C** The suite runs on CPU, in the existing interpreter, without CUDA.
- **C-D** The suite is deterministic under a fixed seed, so a reproduction is
  exact or a bounded deviation with a declared cause.

### 1.2 Exclusion criteria

- Any suite selected or retained **because of how well Cadence performs in it**.
  Selection was made from the suite inventory and the property map only. The
  inventory (32 suite directories, 370 Python files) was read from the clone;
  **no published result file was opened before this document was written.**
- Any suite requiring GPU/CUDA (`system1_cuda`, `torch_gpu`).
- Any suite whose protocol is not machine-readable.

### 1.3 The selected suites

**PRIMARY (one per candidate property; these carry the comparison):**

| suite | property | why it is here |
|---|---|---|
| `recall` | **P-1** | The recall heads, the learned position term and the address lesson — the mechanism that maps onto the ALS's fixed-position buffer limitation |
| `reversal` | **P-2** | Rule reversal during life; the paper reports it fails 30/30 lives when the arousal shortfall term is removed, so it tests the learning machinery rather than a task score |
| `local_equilibrium` | **P-3** | The settlement certificate itself: qualification, residual, refusal |

**SECONDARY (confirmatory; reported, and they may not overturn a primary
finding, but a secondary failure is reported as a failure):**

| suite | property |
|---|---|
| `attention` | P-1 / P-2 |
| `retention` | P-1 (the memory-horizon analogue of our delayed-match work) |
| `keydoor` | P-1 (compound retrieval) |
| `depth` | P-2 (the apical compartment's credit assignment) |

### 1.4 The ALS-side counterpart suites

The ALS is evaluated on the same task instances with the same seeds, using the
ALS's own established protocol: validation-selected checkpoint, test evaluated
once, majority-class baseline computed from that arm's exact test split.

---

## 2. G1 — reproduction tolerance, fixed in advance

For each selected suite, the rerun here is compared against the suite's
published result set:

1. **Exact match on the primary metric** where the suite is deterministic
   (seeded, no wall-clock or hardware dependence). This is the expected case
   under C-D.
2. If upstream publishes a run-to-run spread for that metric, the rerun must
   lie inside it.
3. If neither holds, the rerun must lie within **5% relative** of the published
   value, and the deviation and its cause are reported explicitly.

**Pre-registered failure definition:** a suite fails G1 if it errors, if it
exceeds the tolerance, or if its published metric cannot be located. A failure
is reported as a failure.

**Pre-registered non-selection rule:** if a suite cannot be run at all in this
environment (dependency, hardware, protocol assumptions), that is reported as an
**environment limitation**, the suite is marked `NOT RUN`, and it is not
replaced by a substitute suite chosen after the fact. Any replacement must
satisfy C-A…C-D and must be declared as a deviation from this preregistration.

---

## 3. G2 — independent competence

For each suite that passes G1, Cadence must beat that suite's **own declared
baseline** (its chance level, its untrained control, or its declared trivial
policy — whichever the suite defines). A suite where Cadence does not beat its
declared baseline is reported as such and **may not** be cited as evidence that
Cadence contributes anything.

---

## 4. The ALS–Cadence comparison (G3)

### 4.1 Protocol

| element | rule |
|---|---|
| arms | ALS; Cadence; ALS+Icarus (E2-R reference); ALS+Cadence |
| data | one task, one instance set, identical for every arm |
| seeds | **≥ 8** for a Holm-corrected family of 4 (the two-sided sign test's floor is `2/2^n`; at 5 seeds it is 0.0625 and can never reject at α=0.05) — the rule that caught the E2-R 5-seed underpowering |
| statistics | exact Wilcoxon signed-rank as primary; sign test as the assumption-light cross-check; Holm–Bonferroni across the comparison family; 95% CIs; per-seed differences reported |
| baselines | majority-class baseline from **each arm's own** exact test split; never a hard-coded 0.5 |
| identifiability | the identifiability gate is run **per arm, on that arm's own split**. A gate hard-coded to one variant's channels is a bug — this is exactly the bug that was found and fixed in E2-B/E2-A. |
| classes | the two history classes (sugar / bitter) reported **independently** throughout, never only in aggregate |
| process | Cadence runs in its **own process**; communication through the documented IPC interface; **no Cadence source copied into the ALS or the Hybrid prototype**; no combined distributable produced |

### 4.2 What counts as evidence that Cadence contributes something

Cadence must clear **all** of:

- **E1** it passes G1 (reproduces its own published result on that suite);
- **E2** it beats the suite's declared baseline (G2);
- **E3** in the head-to-head with the ALS, the paired difference's CI excludes
  the majority baseline of the comparison, after Holm correction;
- **E4** the effect is not explained by the ALS's own contribution alone —
  i.e. the ALS+Cadence arm exceeds both single-system arms.

**A negative result is a publishable outcome.** "Cadence did not add anything
measurable here" is a legitimate conclusion of this preregistration and will be
reported in the same form as a positive one.

### 4.3 Pre-registered hypotheses and their falsifiers

| # | hypothesis | falsified if |
|---|---|---|
| **H1** | Cadence's learned recall preserves history across a delay better than the ALS's fixed-position buffer | the paired difference favours the ALS-only arm, or the CI includes zero after Holm |
| **H2** | Cadence's online learning reaches a given task performance without backpropagation and without a training phase | on G1/G2 suites its performance is below its own declared baseline |
| **H3** | Cadence's settlement certificate identifies when an answer is not sufficiently determined, a capability neither ALS nor Icarus has | the certificate fails to predict answer correctness on a held-out set (calibration curve no better than chance) |
| **H4** | Cadence's learned retrieval preserves useful information **under interference**, where the current Icarus representation cannot | on the preregistered interference task, Cadence's held-out accuracy is at or below its majority baseline |

---

## 5. The interference comparison — and the baseline that must not be a strawman

The review raised this: *can learned retrieval or online learning preserve
useful information under interference where the current Icarus representation
cannot?* and *we must not design the experiment to assume Cadence will succeed.*

**The design must not pit Cadence against a system that was already shown to
fail.** Run C established that Icarus's representation **cannot** carry the
history under interference (separability 1.000 → 0.600; retraining did not
help; 0/5 seeds above baseline). So the honest question is not "Cadence vs
Icarus under interference" but:

> **Does ANY component in the programme retain the history under interference?**

with **three preregistered retainers** and one shared task:

| retainer | mechanism | status |
|---|---|---|
| **Icarus** | physical persistent state in the spiking substrate | **known to fail** under a carrier-population distractor (Run C) |
| **the ALS's own discrete buffer** | fixed-position slot buffer (Stage 11-B) | **UNTESTED under interference** — and it is the obvious baseline |
| **Cadence** | learned recall heads with a learned position term | untested |

**The ALS's buffer is the control that matters most.** If the ALS's own
fixed-position buffer carries the history under the same distractor, then the
ALS+buffer arm — not Cadence — is the reference, and Cadence must beat it.
Comparing Cadence only against a broken Icarus would manufacture a result.

**Pre-registered outcomes for H4 (three-way, all publishable):**

1. Cadence retains the history and the ALS's buffer does not → learned
   retrieval is the mechanism that matters here.
2. The ALS's buffer retains it and Cadence does not → the fixed-position buffer
   suffices for this horizon; Cadence's extra machinery is not needed here.
3. **Neither** retains it → the interference destroys the information for every
   available mechanism, and the finding is about the task/architecture class,
   not about Cadence.
4. Both retain it → the interference is survivable in principle, and the
   comparison becomes about efficiency, horizon and learning cost.

The interference condition is preregistered to be **the carrier population**
(the same one that broke Icarus), because that is the condition under which the
question is sharp.

---

## 6. IPC interface requirements (implementation-neutral)

For the ALS+Cadence arm, the only permitted coupling is a documented,
implementation-neutral interface between two separate processes:

- **Transport:** line-delimited JSON over a local socket or the two processes'
  standard streams. No shared memory, no shared address space, no in-process
  import of Cadence.
- **Schema:** versioned, with an explicit `schema_version` field; every message
  carries a request id. Specification to be written in
  `docs/CADENCE_IPC_PROTOCOL.md` **before** the ALS+Cadence arm is built.
- **Data permitted to cross:** task observations, the requested answer, the
  settlement record (residual, steps, qualification), and the episode boundary.
  **Weights, internals and source code do not cross.**
- **Determinism:** the interface must not change the order or timing of what
  either side computes, so that an arm's result is reproducible from its seed
  alone.
- **Licence hygiene:** the interface is written against the *observable
  behaviour* of the two systems. No Cadence source is copied, adapted or
  translated into the ALS or the Hybrid prototype. **Licensing advice is to be
  obtained before any integrated product is distributed** — separate processes
  do not by themselves settle the question.

---

## 7. Deviations from this preregistration

Any departure is recorded in `prototypes/results/cadence_prereg_deviations.json`
with: what changed, why, when it was noticed (before or after seeing the
relevant result), and whether the result was seen before the change. **A
deviation noticed after seeing a result is labelled as such and the result is
reported as exploratory.**

---

## 8. Status

| item | state |
|---|---|
| G0 upstream integrity | **PASSED** (151 published copies verified, byte-exact) |
| provenance record | **PASSED** (`provenance/CADENCE_PROVENANCE.md` + `prototypes/results/cadence_provenance.json`: repo URL, commit, version, licence text preserved and digested, 32 protocol digests, 149 published receipts, protocol→receipt mapping by digest) |
| G1 reproduction | **RUNNING** (`recall`, protocol-finite-2.json, seeds 304/305/306, 2 repeated executions) |
| G2 independent competence | pending, blocked on G1 |
| G3 ALS–Cadence comparison | pending, blocked on G1–G2 |
| IPC protocol specification | pending, to be written before the ALS+Cadence arm |
| E2-R run D (the other population as distractor) | substrate done; arms running |
| E2-R retrained A300 / A100 / B600 / C600 arms | **DONE** |

---

## 9. G1's six requirements (added after the review)

G1 asks one question: **does the implementation reproduce its own published
behaviour?** It does not ask whether that behaviour is good. G2 asks the second
question ("can Cadence independently demonstrate the capability under our
conditions?"), and G3 the third ("does combining it with ALS produce a
measurable advantage?"). **A system can pass G1 and fail G2, and that is still
a useful research outcome.**

For every selected suite, G1 requires all six of the following, each recorded
as evidence in `prototypes/results/cadence_bench_<suite>.json`:

| # | requirement | how it is established |
|---|---|---|
| 1 | **exact upstream version and commit** | recorded from the clone: `cadence-net 0.95.0`, commit `d4a2cd09513daf0e49364d5bfee4a56bdab84f31` |
| 2 | **verified benchmark input and result digests** | the sha256 of the protocol file being run is matched against the published receipt's `protocol_sha256`; the published copies are digest-verified by the upstream's own `verify_publication.py`; both are recorded |
| 3 | **identical or documented execution protocol** | the protocol file whose digest matches the published receipt is the one that is run; any override is recorded as a deviation |
| 4 | **reproduction within the preregistered tolerance** | section 2's rule, applied path-by-path over every metric-bearing field |
| 5 | **repeated execution sufficient to identify nondeterminism** | the suite is run N times (default 2) and the runs are compared metric-wise and gate-wise |
| 6 | **explicit reporting of failures, with no silent change to the implementation** | a failed suite is reported as failed and excluded; the upstream clone is never edited to make a suite pass |

### 9.1 Two facts about the upstream's published results that G1 must handle

**A. The published results include FAILURES, and reproducing a failure is a
G1 pass.** The upstream's own `finite-*` receipts for this suite show intact
accuracies of 0.458–0.500 against a gate of `intact >= 0.8`, with
`passed: false` on several conditions. The upstream's README is explicit that
the instrument "tests one declared neural-graph/trace recipe; it does not
establish general recall". G1 therefore compares **gate vectors and per-condition
scores**, not "did it look good". If our rerun reproduces the upstream's
failures exactly, G1 has passed and G2 has failed — and both are reported.

**B. The protocol-to-receipt mapping is by digest, never by filename.** Six
protocol files ship for this suite, and the published receipts reference
different ones. The harness matches on `protocol_sha256`; a filename
assumption would have compared a rerun against the wrong published result.

### 9.2 A standing rule for every external research dependency

**Verify the bytes being evaluated, not merely the repository's reported
version.** On this host a default clone of Cadence had `core.autocrlf=true`,
which rewrote LF→CRLF and changed published files from 3030 bytes (in git) to
3082 bytes (on disk). The upstream's own digest verifier failed on that
checkout. Had the version number been trusted instead of the bytes, every
published artefact would have looked corrupted and the upstream would have been
wrongly suspected. This is now recorded in the provenance artefact and in the
project's integration skill.

---

## 9.3 A capped run is an incomplete run (added after the first G1 attempt)

The first G1 attempt on `recall` **FAILED** (513 of 923 metric paths exact,
36 of 39 gate pairs agreeing, and the two repetitions disagreeing with each
other on 137 of 468 common paths). The cause was identified, and it was not
behaviour:

- the protocol caps each founder at **900 seconds of wall clock**;
- upstream's own founders took **60.4 / 73.1 / 51.0 seconds** and report
  `capped: false`; every one of our six rerun founders reported `capped: true`;
- at each disagreeing condition our side had `attempted = 0/192` in the
  `default` arm and a truncated accuracy in the `vanished` arm - the
  evaluation was **cut off**, not completed differently;
- 169 published metric paths had no counterpart in the rerun, every one of
  them an `accuracy_attempted` field - bookkeeping for rows never reached;
- run 0 and run 1 (identical command, identical seeds) differed on 137 of 468
  common paths, and the differences had the form `0.4375 -> 0.0`: a path
  evaluated in one run and **not evaluated** in the other.

The machine was running three heavy jobs at once (the `reversal` runner alone
uses 11 worker processes) on a 12-core host, so each founder ran ~15x slower
than upstream's reference environment.

**The rules this adds, fixed before the rerun:**

1. **A capped run is an incomplete run and is not comparable to an uncapped
   published result.** The receipt's `capped` flag is checked **before** any
   metric comparison, and a capped rerun is reported as `NOT COMPARABLE
   (CAPPED)`, never as a reproduction FAIL and never as a pass.
2. **The wall-clock budget is part of the protocol.** Where the protocol
   declares a cap, a reproduction must fit inside it, or the comparison is
   void. The environment difference (here: numpy 2.4.3 + scipy-openblas on
   Windows, against numpy 2.5.3 + Apple Accelerate on macOS) is recorded.
3. **Nothing heavy may share the machine with a benchmark run.** A wall-clock
   cutoff makes *which* conditions complete depend on machine load, so the
   nondeterminism probe then measures the cap rather than the implementation.
   The nondeterminism verdict is only meaningful on runs that were not capped.
4. A failed attempt is preserved as evidence, not overwritten: the verdict and
   its diagnosis are kept beside the later attempt
   (`cadence_bench_recall_RUN1_CONTENTED.json` and
   `cadence_bench_recall_RUN1_CONTENTED_diagnosis.json`).

**This is the honest reading of the first attempt: the implementation was not
shown to behave differently from upstream, and it was not shown to behave the
same. The attempt was invalid, and the cause is recorded.**

---

## 9.4 Three separate verdicts, not one (added after the review)

A single "G1 pass/fail" conflates three different questions that can have
different answers. The harness now reports them separately, and the primary
`G1` field keeps the strict reading (a capped run is `NOT COMPARABLE`, never a
pass).

| verdict | what it establishes |
|---|---|
| **local reproducibility** | independent local runs produce consistent results |
| **protocol conformance** | the same protocol, conditions, metrics and gate definitions are applied |
| **historical reproduction** | the evaluated code reproduces the published receipt **from the receipt's original code state** |

The first two can pass while the third is **UNVERIFIABLE**. That is not a
failed experiment; it is a more precise statement of what the available
evidence can establish. The harness reports the reason for an UNVERIFIABLE
verdict, and the metric comparison it would have rested on, rather than
quietly substituting one question for another.

The environment is also recorded with every run - CPU count, memory, BLAS
implementation and version, thread configuration, the upstream's own declared
values, and the actual execution time against the upstream's budget - because
a speed difference is an experimental variable here, not an incidental detail.

---

## 9.5 The reference state IS recoverable, and the cap does not need to move

**A correction to an earlier conclusion in this file.** An intermediate scan
reported that the receipt's producing code state was absent from the released
history. That was wrong: the scan had checked only the commits that touched
`src/cadence/brain.py` and compared truncated digest prefixes. A full scan of
all 632 commits against all 55 library files named by the receipt's own source
manifest finds the producing state exactly:

| | |
|---|---|
| **producing commit** | **`3aa93ad39ddd1cdba546d6fbadc21eedbb905b37`** |
| commit date | 2026-10-08 (the receipt's own date) |
| commit subject | *Finite recall chamber for issue 84, row 02: the reviewed protocol's worker, its first freeze on fresh founders 301-303* |
| source manifest | **57 / 57 files match** the receipt's digests |
| released in | `v0.78.0` and later (it is an ancestor of every tag from v0.78.0 onward) |
| library version there | `0.77.0` - the receipt's own declaration |

The reproduction therefore uses the receipt's **own** code state, the
protocol file whose sha256 equals the receipt's `protocol_sha256`
(`a91ddb67...`, byte-identical to the shipped `protocol-finite-2.json`), and
the upstream's declared thread configuration (all four thread variables = 1).
No benchmark file is modified.

**The decisive measurement.** One founder, full protocol, the receipt's own
code, on this host:

| code | per-founder time | capped? |
|---|---|---|
| upstream's receipt (macOS arm64) | 60.4 s | false |
| **cadence 0.77.0 = commit 3aa93ad3 (our host)** | **100.0 s** | **false** |
| cadence 0.95.0 = commit d4a2cd0 (our host) | ~915 s | **true** |

So the 900-second cap **does not need to move**: the receipt's own code
completes it here in 100 s, with 9x headroom, and our hardware is only 1.66x
slower than the upstream's Mac - a normal cross-platform gap. The 9x
difference between 0.77.0 and 0.95.0 on identical hardware was introduced by
the library, not by this machine, and it is the whole reason the earlier
attempts were capped.

**Consequences, fixed now:**

1. **No alternative budget is used.** The `G1-AB` route is therefore not
   required, and no budget deviation is recorded. If a future suite cannot
   complete under its own cap, the alternative-budget route must be
   preregistered before it is run, and its result reported separately from the
   original `G1` verdict.
2. **A receipt must be reproduced with the code state that produced it.** A
   0.77.0 receipt is not a like-for-like target for a 0.95.0 checkout, and
   the harness now says so explicitly instead of reporting a spurious
   difference as a behavioural finding.
3. The upstream's published results **are** independently verifiable - by
   digest, from the released history. The provenance artefact records the
   producing commit.

---

## 9.6 The three claims, in increasing strength (added after the review)

Three questions are asked of Cadence, and they are not interchangeable. Each
is strictly stronger than the one before it, and each is answered by a
different gate:

| # | claim | gate | what a pass would mean |
|---|---|---|---|
| 1 | **Does Cadence reproduce its own published results?** | **G1** | the published benchmark is independently verified here, and is usable as a reference |
| 2 | **Does Cadence demonstrate the capability its benchmark claims to measure?** | **G2** | Cadence can do the thing, measured against its own upstream protocol |
| 3 | **Does adding Cadence improve ALS on a task where ALS alone is insufficient?** | **G3** | Cadence earns its place in the architecture |

**A G1 pass does not imply a G2 pass, and a G2 pass does not imply a G3
result.** The `recall` suite has already shown why: it reproduces exactly
(G1, 624/624 metric paths), and it demonstrates poor competence at the tested
horizons (G2: 3 of 39 gate pairs pass, intact accuracy 0.458-0.500 against a
gate of 0.8). Its learned retrieval must therefore be treated as a hypothesis
to test against ALS's fixed-position buffer, not as an architectural
advantage to presume.

The same discipline applies across suites: **each suite gets its own verdict
for each gate.** A successful `recall` reproduction qualifies nothing about
`reversal` or `local_equilibrium`, and a successful G2 on one suite qualifies
nothing about the other two candidate properties.

---

## 9.7 Controlled diagnosis of the `reversal` trajectory divergence (preregistered)

### 9.7.1 The observation

`reversal` reproduces its **decision** exactly (46/46 gate paths equal, worst
deviation 0.0, the suite's own published `passed: true` matched) but its
**trajectories** only partially (17 525/17 749 row metrics exactly equal;
224 differ, 162 by more than 1%). The evaluated code is the receipt's own
state - 56/56 source-manifest digests match - so the divergence is NOT
explained by evaluating the wrong release.

**The cause is not established.** A difference in execution environment is the
leading hypothesis, not a proven cause, and this section is the experiment that
can settle it. It is written before the experiment runs.

### 9.7.2 What is known about the divergence

| | |
|---|---|
| rows that diverge | 37 of 500 |
| **arms involved** | **only `defaults`** - no other arm diverges at all |
| exposures involved | all five (100, 300, 1000, 3000, 10000) |
| seeds involved | 500, 502-509 (501 never diverges) |
| published row-time for the divergent set | 552.2 s |

`defaults` is the arm that uses the library's released default operating
point rather than the protocol's tuned point, so it is the arm most exposed to
a difference in numerical behaviour. That is consistent with the
threshold-sensitivity hypothesis, and it also makes the divergent set cheap to
re-run: it is 11% of the published row-time.

### 9.7.3 The environment difference

| | upstream | ours |
|---|---|---|
| python | 3.13.0 | 3.11.15 |
| numpy | 2.5.3 | 2.4.3 |
| platform | macOS 15.3 arm64 | Windows x86-64 |
| BLAS | not recorded | scipy-openblas 0.3.31 |

numpy 2.5.3 **requires Python >= 3.12**, so the upstream's environment cannot
even be constructed on our Python 3.11. The two versions are therefore
coupled, and this experiment varies them together as one factor.

### 9.7.4 The experiment

**Slice (fixed in advance):** arm `defaults`; seeds 500-509; exposures 100 and
3000. 20 lives, 137 s of published row-time. Every divergent row at both
exposures is inside this slice (rows 100-109 and 130-139).

**Factors:**

| factor | levels |
|---|---|
| **environment** | **A** = python 3.11.15 + numpy 2.4.3 (ours) · **B** = python 3.13 + numpy 2.5.3 (the upstream's pair) |
| **parallelism** | workers 1 · workers 11 (the upstream's default on a 12-core machine) |

**Decision rules (fixed in advance):**

| observation | conclusion |
|---|---|
| B matches the published trajectories exactly | the tested **software-version** component of the environment difference **explains** the divergence |
| A and B differ from each other, and both differ from the published | the trajectory is **environment-sensitive**, and the published configuration is not reproducible here |
| A and B are identical to each other, and both differ from the published | the software-version pair is **not** the cause; the cause is still open |
| workers 1 and workers 11 differ within one environment | **parallelism affects the result**, and the worker count is part of the protocol although the receipt does not record it - a protocol gap to report |

**The four-way reading, fixed in advance:**

| result | what it would establish |
|---|---|
| environment changes trajectories; parallelism does not | evidence that the **tested software environment** explains the divergence |
| parallelism changes trajectories; environment does not | evidence of sensitivity to **execution scheduling** |
| both matter | multiple contributing factors |
| neither matters | the leading hypotheses are **insufficient**; other sources of variation must be investigated |

**The bound on the interpretation.** Configuration B reproduces the upstream's
*software versions* (python 3.13, numpy 2.5.3) but not its *platform* (macOS
15.3 arm64 against our Windows x86-64), and the prebuilt numpy wheel bundles
its own OpenBLAS build (0.3.34 there against 0.3.31 here), so the environment
factor cannot be fully separated into python and numpy. A positive result
would support the environment hypothesis for the **software-version**
component; it would NOT establish that the entire platform difference is
responsible, and it would not establish that the whole 500-life receipt
reproduces under B.

**Cost.** A and B at 11 workers: about 7 min each. A at 1 worker, exposure 100
only (10 lives): about 9 min. Total about 25 minutes, against 77 minutes for
one full 500-life repetition.

**What is NOT being claimed.** A positive result for B would establish that
the environment explains THIS divergence; it would not establish that the
whole 500-life receipt reproduces under B, which would require the full
repetition again (another 77 min) and is a separate, later question.

---

## 9.8 The criteria for authorising the ALS+Cadence arm (fixed in advance)

**G3 is not authorised.** This section fixes what would have to be true for
that decision to be made, so that the decision follows from criteria rather
than from the result it would be based on.

### 9.8.1 The arm that would be authorised

Cadence would be added to the ALS through the IPC protocol, in a separate
process, with no combined distributable. Its candidate contribution is the
one property it has demonstrated: **learned, query-conditioned retrieval**
(reversal: suite-level competence PASS). Recall and local equilibrium do not
currently support an arm, and no arm would be built on them.

### 9.8.2 The criteria

| # | criterion | why |
|---|---|---|
| C1 | the arm is compared against **ALS alone** and **ALS+Icarus** on the same task, splits and seeds | ALS+Icarus is the existing integration baseline; a gain over ALS alone is not enough |
| C2 | the metric is the **majority-class baseline of that split**, never a hard-coded 0.5, and the CI must exclude it | the discipline already used throughout this project |
| C3 | the task passes the **identifiability gate per arm, on that arm's own split** | otherwise a gain can be leakage rather than capability; the gate is implemented and tested in `prototypes/cadence_ipc/mock_host.py` |
| C4 | the host's **teacher discipline** holds: the evaluated answer never crosses to the agent, and a teacher is sent only on training steps | the protocol's central fairness property; tested in the conformance suite |
| C5 | **refusals are carried through as refusals** and reported as a separate count | a refusal converted to a guess would fabricate competence |
| C6 | **separate processes, no combined distributable** | the GPL position authorised in the earlier decision |
| C7 | the incremental value survives the **delay and intensity axes** on the same protocol, not one operating point | the E2-R lesson: a capability claim must be a capability, not a lucky configuration |
| C8 | the result is reported **with the trajectory-robustness caveat** if the divergence probe implicates the software environment | an environment-sensitive contribution must not be presented as environment-independent |

### 9.8.3 The decision rule

- **Authorise** iff C1-C8 are all met and the paired per-seed test against both
  baselines excludes the majority baseline.
- **Refuse** if the arm's advantage does not exceed ALS+Icarus, or if it rests
  on an arm that fails the identifiability gate, or if the trajectory
  divergence turns out to be caused by the agent's own non-determinism rather
  than by the environment.
- **Revisit** if the probe shows that the upstream's software configuration
  reproduces the published trajectories exactly: in that case the arm should be
  built in that configuration, and the arm's own numbers must be reported in
  it.

### 9.8.4 What G3 would NOT be allowed to claim

G3 establishes **incremental value over the existing baselines on a specific
task**. It does not establish that Cadence is a generally capable cognitive
subsystem: two of the three candidate properties fail their own competence
criteria, and the third carries a trajectory-robustness limitation. The
programme's position remains that there is no justification for treating
Cadence as a uniformly capable subsystem.

---

## 9.9 The standing provenance rule for every external result

Every result obtained from an external system - a benchmark receipt, a
published number, a component's behaviour - must be identified by the full
tuple:

> **version + producing commit + source-manifest digests + protocol digest +
> execution environment**

**The version is the weakest element of the tuple.** In this project two
receipts carry the same `cadence: 0.74.0` while pinning different source
states (4 of 56 files differ) *and* different protocol digests
(`0a5f2b4e...` against `2f60a496...`). A version string therefore does not
establish experimental provenance.

The working rules that follow from it:

1. **Resolve the producing commit by digest**, with a scan over every commit
   that touched any pinned file, comparing FULL sha256 digests. Never a
   one-directory scan, never truncated prefixes, never the library files alone.
2. **Record the protocol digest** and treat a protocol difference as a
   different experiment, not a variant of the same one.
3. **Record the execution environment** - platform, python, numpy, the BLAS
   implementation and version, the thread configuration and the actual
   runtime - and compare it with the receipt's own recorded environment.
4. **If the producing state cannot be resolved**, say so and report the
   historical dimension as UNVERIFIABLE, rather than substituting a nearby
   version and calling the result a reproduction.
5. **Distinguish deterministic local behaviour from an unexplained historical
   divergence.** A stable difference is a finding about the difference; it is
   not evidence of instability, and it is not evidence of inherent
   non-portability unless it is demonstrated across more than one environment.

---

## 9.10 The scoped 2026-10-05 reproduction (preregistered scope reduction)

### 9.10.1 Why the scope is reduced, and why it is not a shortcut

The 2026-10-05 receipt is to be reproduced to answer one question: **does the
trajectory divergence that we found against the 2026-10-06 receipt also occur
against a receipt produced by a different source state?** The full 500-life
reproduction would answer it, at a cost of about 48 minutes per repetition on
this host (our per-life cost is 10.7x the upstream's) - roughly 95 minutes for
the two repetitions that local reproducibility requires.

The scope is reduced to the two arms that carry the question, on the evidence
already in hand:

| arm | why it is in scope | published row-time (10-05) |
|---|---|---:|
| **`defaults`** | the ONLY arm that diverged against the 2026-10-06 receipt - 37 of its 50 lives differed, and no other arm diverged at all | 438.5 s |
| **`live`** | the arm the suite's **gates** are computed over, so the decision itself can be compared, not only the trajectories | 338.4 s |

The other eight arms reproduced **exactly** against the 2026-10-06 receipt, so
they carry no information about the divergence question.

**Scope:** arm `defaults` and arm `live`; seeds 300-309 (the 2026-10-05
receipt's own seeds); all five exposures; two repetitions.

**Cost:** 100 lives instead of 500 - about **12.6 minutes per repetition**,
roughly 25 minutes for both, a **3.8x** reduction - with the two decisive
arms and all five exposures intact.

### 9.10.2 What it is and is not

This is a **scope reduction, recorded as one**: the receipt's other eight arms
are not reproduced here, and this result is therefore **not** a reproduction of
the whole 2026-10-05 receipt. It is a scoped test of the divergence question,
and the scope is declared in advance so that the result cannot be read as more
than it is.

The comparison is by **(arm, exposure, seed) key**, not by row index, so a
scoped run is compared with the corresponding lives of the published receipt
rather than with misaligned positions.

### 9.10.3 Decision rules, fixed in advance

| observation | conclusion |
|---|---|
| the `defaults` arm **reproduces exactly** against the 2026-10-05 receipt | the divergence is associated with the difference between the two published **source states**, not with the platform |
| the `defaults` arm **diverges** against the 2026-10-05 receipt as it did against the 2026-10-06 one | the divergence is **not** specific to the 2026-10-06 source state, and the platform-level explanation becomes the leading remaining hypothesis |
| the `live` arm and the gate decision reproduce exactly in either case | the suite's published **decision** is reproducible across both receipts, while its trajectories are not - and the decision/trajectory split is confirmed on a second receipt |

Both outcomes are useful, and neither is excluded in advance.

### 9.10.4 Result (filled in after the runs)

| observation | result |
|---|---|
| `defaults` arm against the 2026-10-05 receipt | **diverges** - 22 of 50 lives differ (12 differing lives of 50 in the per-arm count, 22 differing lives overall across both scoped arms) |
| `live` arm against the 2026-10-05 receipt | **reproduces exactly** - 50 of 50 |
| gate vectors and the decision | **identical on every exposure; `passed: true` reproduced** |
| local reproducibility of the scoped runs | **yes** - two repetitions bit-identical per arm, overall, and gates |

Per the rule fixed above: the divergence is **not specific to the 2026-10-06
source state**, so the platform-level explanation is the leading remaining
hypothesis. The published *decision* reproduces on a second receipt while the
`defaults` trajectories do not - the decision/trajectory split, confirmed
twice. Artefacts: `prototypes/results/cadence_divergence_1005_s{1,2}_w11.{json,verdict.json}`
and `prototypes/results/cadence_scoped_comparison.json`.

---

## 10. Better memory or better retrieval? (added after the review)

When Cadence reaches G3, its contribution must be decomposed. Two different
capabilities would look similar in an accuracy comparison but imply completely
different architecture:

| contribution | what it means | how the interference experiment separates them |
|---|---|---|
| **A. Better memory** | Cadence **retains** information that the other system loses | the other system's channel is empty or uninformative under interference |
| **B. Better retrieval** | both systems **retain** the information, but Cadence **selects** the relevant item when queried | the other system's buffer holds the history but the query selects it poorly |

This is preregistered as a **decomposition rule for the interference
experiment**, and it changes what the ALS's own buffer arm is for. The
ALS's fixed-position buffer is tested under the same distractor for two
reasons at once: as the **control** (Cadence must beat it to matter) and as
the **diagnostic** (if the buffer still holds the history but the hybrid cannot
use it, the contribution is retrieval; if the buffer's contents are destroyed
too, the contribution is memory).

**Pre-registered decision rule:**

| observation under interference | conclusion |
|---|---|
| Cadence retains, ALS buffer does not | **A. better memory** |
| ALS buffer retains but is poorly selected; Cadence retrieves correctly | **B. better retrieval** |
| both retain and both select | no contribution on this task; the difference is efficiency, horizon or learning cost |
| neither retains | the interference destroys the information for every available mechanism; the finding is about the task and architecture class |

The rule is fixed before the data exists, and it is reported whichever way it
falls — including the last row, which would be a negative result about the
whole architecture class rather than about Cadence.
