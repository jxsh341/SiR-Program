# SLIC-R1 — capability evaluation protocol

Status: **PROTOCOL FROZEN, HARNESS BUILT AND VALIDATED. EXECUTION NOT AUTHORIZED.**
Machine-readable source of truth: `results/slic_r1_protocol/PREREGISTRATION.json`
sha256 `190c76e6a8e3e4971652e98a98a49aa5cc3693a221cca2550d25e658be399ace`.
This document explains the protocol; where prose and JSON could diverge, the JSON governs.

Unit manifest: `results/slic_r1_protocol/UNIT_MANIFEST.json`
sha256 `dc1a67c2982a4662fc756f69bad4870449fdb585b282aa66d355940dd056df41`.
Recursion probe: `results/slic_r1_protocol/RECURSION_PROBE.json`
sha256 `eec19da75d590c7d13364d07aa7840586521dd2fa9d90635026f3f746025f941`.

## 1. Purpose and boundary

SLIC-R1 measures whether the native SLIC kernel, behind the S4 trust boundary, solves
unfamiliar first-order problems correctly and at what cost. It is the first measurement of
SiR's logical reasoning capability.

It is **not** a substrate experiment, **not** an ALS/Icarus participation study, **not** an
R2 rerun, and **not** a claim about the unified cognitive loop. The reviewer's correction is
recorded and accepted: *SLIC integration does not automatically mean the entire SiR cognitive
loop is unified.* SLIC-R1 establishes one integrated reasoning subsystem; memory, learning,
planning, continuity and substrate cooperation remain separate workstreams with their own
evidence.

## 2. Population — 373 units, fixed before any answer exists

A unit is in the population **iff** an independent, specification-driven screen of the accepted
S0 fragment accepts every premise as a fact or a prenex implication, and the conclusion as a
literal. The screen never calls the kernel and never sees a label. Its decisions are recorded
per unit in the manifest.

| stratum | units | source |
|---|---|---|
| PW-D0 … PW-D5 | 60 each (360) | `theoxo/proofwriter-deduction-balanced`, test split, frozen R1 encoding |
| FOLIO | 13 | `benlipkin/folio` validation split, 182-sample evaluation subset, frozen R1 encoding |

**169 FOLIO units are excluded** — 135 use `or`/`xor`/`exists`/`iff`, and the remainder use
premise or conclusion shapes outside SLIC-1 (a top-level conjunction, a non-literal
conclusion). S0 §1 places existential quantification, disjunction, biconditional and XOR
**outside SLIC-1** and forbids approximating them into the fragment, so this exclusion is a
semantic requirement, not a convenience. The exclusion vocabulary is pinned in the test suite.
Every excluded unit is listed with its reasons in the protocol.

Two independent implementations of the same fragment — the specification screen and the
kernel's own parser — agree on **all 542 units** (373 in, 169 out). Two paths agreeing is
evidence; one path agreeing with itself is not.

### Honest coverage limits

- **FOLIO contributes 13 units.** That is 7.1% of the evaluation set. The stratum can support
  a weak descriptive statement only; its interval will be wide, and the protocol says so.
- **No consulted ProofWriter source contains a recursion family.** Checked:
  `theoxo/proofwriter-deduction-balanced` (train and test — four families, no recursion),
  `rlhf-and-friends/proofwriter-source` OWA-depth-0 (four families, no recursion),
  `renma/ProofWriter` (HF dataset carries a dev file only), `hitachi-nlp/proofwriter_processed_OWA`
  (no depth-4 file). Recursion is therefore covered by **synthetic probes**, not by benchmark
  units. **Benchmark-level recursion accuracy is NOT established by SLIC-R1.**
- The local ProofWriter source is a balanced subset of four families (Att/Rel × Neg/Noneg).
  Other structural families are not represented.

## 3. Arms and controls

| arm | path | role |
|---|---|---|
| `slic` | native kernel → independent checker → TrustGate → journal | system under test |
| `null_uncertain` | same freeze and score path, constant `Uncertain` | uninformed null control |
| `probe` | 8 synthetic recursion units, same path | capability probe |

The null arm is routed through the same answer records, freeze path and scorer. Its measured
accuracy must equal the population's `Uncertain` fraction exactly; the validator proves this
before any execution is authorized.

## 4. Resource limits, with justification

Limits are set from the **structural maxima measured by the parse-only screen** over the whole
population, with a 4× factor and an absolute floor, so no unit is truncated by a limit chosen
arbitrarily. Measured maxima: domain 10, facts 21, rules 9, ground rule instances 42.

```
max_ground_instances 10000   max_body_binding_candidates 200000
max_derivations 200000        max_closure_iterations 50
max_certificate_bytes 4000000 max_cpu_seconds 60
max_peak_memory_bytes 1073741824
```

A limit hit is classified `RESOURCE_LIMIT`, reported, and counted as **not correct** in the
end-to-end denominator. It is never a silent pass.

## 5. Endpoints

### Primary — P1 accuracy against chance

Accuracy of promoted judgments against the benchmark label over all in-fragment units,
compared with the population's own majority-class rate by an **exact two-sided binomial test**
(α = 0.05), with the same test per stratum, Holm–Bonferroni corrected across the seven
strata. Success requires p < 0.05 **and** the Wilson 95% lower bound above the majority rate.

**Both denominators are always reported.** The capability view counts only `PROMOTED` units;
the end-to-end view counts every in-fragment unit, so a non-promoted unit is never silently
dropped and an exclusion never improves the score.

### Hard criteria — all must hold for a DEMONSTRATED verdict

| id | criterion |
|---|---|
| H1 | every executed unit's certificate is independently verified; any rejection is a FAIL |
| H2 | zero `Conflict` judgments on benchmark units, whose theories contain no contradiction |
| H3 | every non-promoted unit has a journalled refusal with `judgment=None` and no trusted state entry |
| H4 | every limit hit is classified and reported |
| H5 | every unit carries exactly one causal classification |

### Secondary

CPU seconds, ground rule instances, derivations and certificate bytes per unit and by depth
(cost as complexity increases); certificate verification rate; judgment distribution and
confusion matrix; recursion-probe verdicts.

### Verdicts

`DEMONSTRATED` · `PARTIAL` · `NOT_DEMONSTRATED` · `NOT_EVALUATED` (instrument fault — never
FAIL) · `INCONCLUSIVE` (fewer than 90% of in-fragment units evaluated).

### Structure partition

SLIC has **no training phase**, so no unit is ever fitted on. The development
(AttNeg/RelNeg) versus held-out (AttNoneg/RelNoneg) family partition is a reporting
discipline, not a claim of generalisation from training. The held-out partition carries the
headline number; FOLIO is a cross-dataset structural holdout.

## 6. How the reviewer's seven questions are covered

| reviewer item | coverage |
|---|---|
| depth 0–5 inference | six ProofWriter strata, 60 units each |
| recursive-rule handling | 8 synthetic probes (cycle, self-loop, mutual recursion, closure); **benchmark recursion NOT covered** — declared |
| explicit negation and complement | four ProofWriter families (Neg/Noneg), plus probes for complement-derivation False and open-world absence |
| Uncertain versus Conflict | probes pin both; H2 makes any benchmark Conflict a defect |
| proof-certificate correctness | H1 (independent checker) and the S4 trust boundary |
| generalisation to held-out structures | family partition + FOLIO cross-dataset holdout; the no-training qualification is explicit |
| computational cost vs complexity | per-unit CPU, grounding, derivations and certificate bytes, by depth |

## 7. Label discipline

The production inference process **cannot read a label**. `slic_r1_harness` contains no
label-bearing path; `slic_r1_labels` holds the label access and is imported only by the scorer
and by the validator's null-control check; the executor imports neither. An AST check enforces
this and is part of the validation suite.

Order of operations in production: authorization gate → population equality check → run arms →
**freeze answers and digests** → separate scoring process joins labels.

The generator reads the dataset metadata file (which also carries labels) to extract the
dataset's own depth field and to verify join alignment. It never copies a label into any
artefact; the frozen manifest contains no label field, and a test asserts it.

## 8. Authorization gate

The executor refuses, and creates **no output directory**, unless an authorization record
names all of: protocol version, `prereg_sha256`, `manifest_sha256`, `probe_sha256`,
`executor_sha256`, `harness_sha256`, `unit_id_set_sha256`, `population_sha256`, `n_units`,
`scope`, and `experiment_execution_authorized: true`. The validator exercises **13 refusal
cases** — missing record, false flag, each wrong digest, wrong count, wrong scope, wrong
version, existing output directory — and every one must refuse and leave nothing behind.

The rebuilt population must equal the manifest **exactly**: a dropped unit, an added unit, an
injected excluded-family unit, and a changed source digest are each refused.

## 9. Validation evidence (real execution)

| check | result |
|---|---|
| protocol package byte-reproducible | PASS (`--check` regenerates identical bytes) |
| label separation (AST) | PASS (executor reaches no label module, path or key) |
| authorization gate | PASS (13/13 refusal cases, no output directory) |
| population scope | PASS (drop / add / excluded-family / digest-drift all refused) |
| null control | PASS (lands exactly on the chance rate through the same freeze path) |
| synthetic end-to-end | PASS (promotion + verification + refusal semantics) |
| screen vs kernel cross-check | PASS (542/542 agreement) |
| generator performs no inference | PASS (parse-only inspection) |

R1 test suite: **40/40 passed**. The R1 work modified **no tracked file**; `git status` shows
only new files. The full repository suite has **4 pre-existing failures** unrelated to this
work and untouched by it: two v3 preflight tests (the committed tree's `src/m1/real_icarus.py`
and `tests/test_m1_stage3_v3_preflight.py` do not match the v3 manifest pins) and two v6 tests
that assume the committed `results/m1_stage3_v6/execution/` directory is absent — it is
present and tracked, because V6 executed. They are recorded, not repaired: the v3 pins are a
frozen-package matter requiring owner authorization.

## 10. What this protocol does NOT establish

- No benchmark result, accuracy or feasibility number exists yet.
- No claim about general reasoning, Level 2, or the unified cognitive loop.
- No ALS/Icarus contribution; the coordinator runs with `working_memory=None` and
  `associative_memory=None`.
- No benchmark-level recursion accuracy.
- No FOLIO result beyond a 13-unit stratum.
- One execution only. A second execution is a new protocol version.

## 11. Artefact hashes

```
d0cf9013d9ec7a556a565a05a2b43524236ebae64eb5c154e356ff650dccd850  prototypes/reasoning/slic_r1_harness.py
f9351002e43a43920f7a4191addebc679761909ba2801541ff0428a02bba270c  prototypes/reasoning/slic_r1_labels.py
59aa728db40279e8c9930f1388501f3218d942fe152b68638e9b9a29435bd0df  prototypes/reasoning/slic_r1_prepare.py
e7fb2c0245aa9b3731518d5d8a5318eaff8bf8c51cb4e258916714ee2364080f  scripts/slic_r1_generate_protocol.py
02c859cfd868864578c8acc45ef0b1ebe99813ae5382cb248c1bab1eeeb2055d  scripts/slic_r1_execute.py
08d72377f57fb423bfa7407a0707340f79d909974c21a35fc3cdacb333b3e0f6  scripts/slic_r1_score.py
01a8663539178eec954fd1674ea99ba1c44f0a2a09954d53d40f116750a55512  scripts/slic_r1_validate.py
8eadde39e8926ae3ede3667fd82aff8e210f91fcbe1b0e71e5e29c98f29a5071  tests/test_slic_r1_harness.py
```

Any change to these files invalidates a future authorization bound to their digests.

## 12. The decision that is now open

Execution of SLIC-R1 requires an explicit authorization naming the digests above. The
validation evidence is in place; the owner decision is whether to authorize, amend or decline
this protocol — in particular whether the declared coverage limits (13 FOLIO units, no
benchmark recursion) are acceptable for a first capability measurement.

A ready-to-sign template is at `docs/SLIC_R1_EXECUTION_AUTHORIZATION_TEMPLATE.json`. It is
**not** an authorization: `experiment_execution_authorized` is `false` and `approver`/`created`
are empty. To grant execution, copy it to
`authorization/slic_r1_execution_authorization_2026-11-24.json`, set
`experiment_execution_authorized` to `true`, fill in `approver`, `created` and `statement`, and
run:

```
python scripts/slic_r1_execute.py --authorization authorization/slic_r1_execution_authorization_2026-11-24.json
python scripts/slic_r1_score.py     --authorization authorization/slic_r1_execution_authorization_2026-11-24.json
```

The executor refuses without that record, and refuses if any named digest has moved. The
authorization directory must contain only genuine grants — the safeguard consistency check
counts records, so a template belongs in `docs/`, as it now does.
