# SLIC-R5 — Stage B1 implementation specification

> **THIS IS A SPECIFICATION, NOT AN AUTHORIZATION. Stage B1 implementation is NOT authorized and
> Stage B execution is NOT authorized.** This document specifies what a Stage B1 implementation
> grant would have to cover, so that the grant can be reviewed against a concrete target rather
> than against a description.

**Built on:** the accepted Stage A baseline at `d75833c` — the frozen admission library, the
2,992-candidate construction with independently reproducible ground truth, and the consolidated
acceptance review (`STAGE A ACCEPTED`, 16/16 declared refusal codes exercised).

**The scientific question Stage B must answer:**

> Can the four-gate admission mechanism selectively recover legitimate withheld premises while
> refusing illegitimate ones, without compromising soundness or production non-interference?

---

## 1. Why Stage B is split into two boundaries

Stage B1 **builds** the executor and analyser against the accepted library, validates them, and
freezes them. Stage B2 **reviews** that frozen package and, on a fresh explicit grant, **runs**
the three independent experiments.

The split is not procedural caution for its own sake. The executor and analyser **do not exist**,
so an execution grant issued today could not bind their digests — it would be a grant over an
instrument nobody has inspected. The two placeholders in the umbrella request can only be resolved
by the implementation existing, frozen and reviewed.

**Stage B1 authorizes no measurement.** The executor must **refuse** the experimental population
under a B1 authorization, exactly as R4's executor refused it under Stage A.

## 2. Stage B1 scope

**In scope:**

- `prototypes/reasoning/slic_r5_executor.py` — the population runner;
- `prototypes/reasoning/slic_r5_analyser.py` — the endpoint and verdict analyser;
- the B1 validation, refusal and residue tests;
- the B1 implementation freeze manifest and its checker;
- the B1 documentation (this specification, the run/evidence schema).

**Out of scope, and refused by the B1 checker:** any experimental run, any experimental evidence
directory, any label access, any production inference or semantics change, any promotion, any
accuracy measurement.

## 3. Executor obligations — per run, in its own process

### 3.1 Binding verification before any work
Verify, against the live files, every digest in the Stage B2 grant: the accepted Stage A library
and construction artefacts, the R4 final freeze manifest, the R4 experimental manifest, the R4
final report, and **the executor's and analyser's own digests**. Any mismatch → **STOP**, no
rebinding, no regeneration.

### 3.2 Construction reproducibility
Rebuild the contexts, alignments, sources and the candidate pool from the frozen construction
inputs, and verify the rebuilt pool reproduces the Stage A construction digest exactly. **If the
construction does not reproduce, the run stops before any measurement.**

### 3.3 The P_INTACT arm — 206 units, zero candidates
Run the **unchanged** production runner on each intact unit. For every unit, the semantic
certificate digest must equal **R4's frozen value**. Zero candidates are offered, so the arm must
produce zero admission decisions and zero state changes — and the arm's purpose is to demonstrate
that the machinery does not perturb the frozen baseline.

### 3.4 The P_WITHHELD arm — 203 units
For each unit with at least one withheld fact:

1. construct `U−` (the unit's facts minus the frozen withheld set `W`);
2. compute `U−`'s verified closure with the **unchanged** production runner — this is the first
   point at which a closure is computed in the whole R5 programme;
3. record, per withheld fact, the **empirical** load-bearing flag: whether `U−`'s closure is
   strictly smaller than the intact unit's;
4. evaluate the admission decision for **every** candidate — T1 and A1–A13 — against the target
   context, **supplying the actual verified closure to the conflict check** (the branch Stage A
   could only exercise against a fixture);
5. append **every** decision to the run's ledger, admitted or refused.

**The three rule-only units** (`folio-line-50`, `folio-line-51`, `folio-line-97`) are excluded from
this arm, remain in P_INTACT, and **must be listed explicitly in the Stage B report**.

### 3.5 Recovery measurement — in a shadow copy only
For each load-bearing withheld unit, take the **admitted** T1 premises, add them to a **shadow
copy** of `U−`, and compute that copy's closure with the unchanged production runner. Compare it
with the intact unit's verified closure.

**Closure equivalence** is the recovery criterion: the shadow closure must equal the intact
closure. Every recovered conclusion must pass the **unchanged independent certificate verifier**.
**No admitted premise may enter production state, the production journal or the promotion path** —
the shadow copy is a separate process with its own output directory.

### 3.6 Non-interference
Per unit: byte-compare the production certificate digest, the journal and the promotion ledger
before and after the admission arm. Assert zero change. Assert that **no refused candidate**
appears in any derivation, closure or trusted store. Record the comparison, not just the verdict.

### 3.7 Resource limits
Record every production execution whose `execution_status` is not `complete`, with any recovery
attempt and its independent verification.

### 3.8 Evidence
Each run writes to its **own** directory. Runs refuse to overwrite an existing directory. No
evidence set is merged. Every run's log records `labels_read: false`.

## 4. Analyser obligations — one analysis per run

The analyser reads **one run's own evidence** and recomputes everything from it. It never reads
another run's evidence.

**H1 — selective admission.** False admissions across A1–A13 = **0**. True-admission rate ≥ 0.95
with Wilson 95% lower bound ≥ 0.90 on T1. Per-class decision matrices with explicit denominators.
Every `NOT_CONSTRUCTIBLE` entry reported, with its reason.

**H2 — sound recovery.** Closure equivalence = **100%** on empirically load-bearing withheld units.
Zero unsupported assertions, zero spurious conflicts, zero refusals carrying a judgment, and every
recovered conclusion independently verified.

**H3 — non-interference.** Agreement **1.0**: production certificate digests, journals and
promotion ledgers unchanged for every unit; P_INTACT closures byte-identical to R4's frozen
values; rejected-premise residue **0**.

**H4 — gate necessity.** Ablation on the **experimental per-class candidates**, with each class's
isolation verified *in the population* (Stage A could only verify isolation in the constructed
fixtures), plus the constructed P_ABLATION fixtures. Disabling a gate must produce **≥ 1 false
admission** in its class; a gate that does not must be reported as **not doing work**, never
quietly kept.

**Also reported:**

- the **empirical load-bearing split** against the Stage A static split (403 / 237), and the
  disagreement between them if any;
- the P_WITHHELD denominator (**203**) with the three rule-only units listed;
- the A9 and A11 population coverage figures, with the Stage A limitation restated;
- reproducibility: the three runs must agree on **every per-candidate decision** and on every
  closure-equivalence result, with raw-versus-semantic digests distinguished and telemetry
  differences attributed exactly as in R4.

**Verdict precedence, unchanged:** `ADMISSION_UNSAFE` > `EVIDENCE_INVALID` >
`ADMISSION_SOUND_AND_SELECTIVE` > `ADMISSION_INCOMPLETE`, with `GATE_REDUNDANCY_OBSERVED` as an
annotation rather than a verdict. Reproducibility is reported separately from endpoint satisfaction
and never used to satisfy an endpoint.

## 5. Stage B1 validation obligations — before the implementation freeze

1. The executor **refuses** to run without a valid execution authorization, and refuses the experimental population under a B1 implementation-only authorization.
2. The analyser refuses to run without the frozen implementation binding, and refuses on digest drift.
3. Each run refuses to overwrite an existing evidence directory.
4. A static scan finds no label path, no production mutation path and no promotion path in the executor or analyser.
5. The Stage A refusal semantics are unchanged: **no gate code, threshold, hypothesis, verdict rule or denominator may change**, verified by diffing the frozen library against the B1 implementation's imports.
6. The ledger remains append-only and digest-chained, with one record per candidate.

## 6. Stage B1 freeze requirements

The B1 implementation freeze manifest binds: the executor, the analyser, this specification, the
B1 validation scripts and tests, and the Stage A library it imports. Its checker asserts:

- every artefact byte-identical;
- **no experimental evidence directory exists** and the executor refuses to run under a B1 grant;
- the frozen Stage A library and the R4/R3 baselines, the safeguards and the V6 freeze still pass;
- the acceptance review still reports `STAGE A ACCEPTED`;
- the thresholds, hypotheses, verdict precedence and denominators are unchanged.

## 7. What Stage B1 must NOT do

Run the population. Compute any closure. Read or join a label. Modify the admission library, the
construction, the thresholds, the hypotheses, the verdict rules or the denominators. Admit any
premise into trusted state. Promote anything. Claim accuracy. Touch R1–R4 or their evidence.

**Stage B1 completion does not authorize Stage B2 execution.**
