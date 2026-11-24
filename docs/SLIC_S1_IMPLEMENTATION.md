# SLIC S1 — native proof kernel and independent certificate checker

Status: **S1 IMPLEMENTATION COMPLETE (2026-11-24) under D16.** Implementation-only:
no benchmark was executed, no benchmark score was computed, no ALS/Icarus integration was
attempted, and R2, R1, S0 and V6 evidence are unchanged.

Accepted contract: `docs/SLIC_S0_FORMAL_SEMANTICS.md`, `slic-s0-v1`, commit `9612986`,
sha256 `9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364`.
Implementation grant: `authorization/slic_s1_implementation_2026-11-24.json`
(`execution_authorized = false`, `experiment_execution_authorized = false`).

## 1. What was built

| component | file | role |
|---|---|---|
| native kernel | `src/m1/slic/kernel.py` | strict S0 input validation, finite grounding, synchronous least fixed point, rank-ordered certificates, resource accounting |
| independent checker | `src/m1/slic/checker.py` | separate parser, grounder, substitution, closure recomputation and certificate validation |
| public API | `src/m1/slic/__init__.py` | `NativeProofKernel`, `IndependentCertificateChecker` |
| test suite | `tests/test_slic_s1.py` | 36 tests: normative semantics, adversarial certificates, resources, determinism, coverage |
| validation harness | `scripts/slic_s1_validate.py` | runs the suite, source-level mutation battery, label-free structural coverage |
| evidence | `results/slic_s1_validation/` | `validation.json`, `mutation_checks.json`, `pytest_output.txt` |

Standard library only. The kernel never imports or calls the checker; the checker never
imports or calls the kernel. A dedicated test asserts both directions, so "independent"
is a checked property rather than a claim in a docstring.

## 2. Implemented semantics

- Supported language: ground positive/negative facts, unary/binary atoms, conjunction,
  implication, prenex universal rules (including ground implications), ground literal
  queries. Function terms, existentials, disjunction, biconditional, XOR, double negation
  and compound queries are explicitly rejected, never approximated.
- Rule safety is enforced (`malformed/unsafe_rule`); vacuous binders are rejected; free
  variables, arity conflicts and non-ground facts are reason-coded.
- Domain is every constant in premises **or** the query; no constant is invented.
- Semantics is the least fixed point of a monotone operator over explicit positive and
  negative literals. Negation is never negation-as-failure.
- True / False / Uncertain / Conflict follow the S0 complement table. Conflict is local and
  non-explosive. False requires derivation of the complement, not absence of a proof.
- Proof steps are rank-ordered (rank = 1 + max body rank), so certificate links are acyclic
  even under recursive rules.
- Every certified result carries a decision proof plus saturated-closure evidence that
  excludes the other side. Uncertain requires a verified saturated closure.
- `unsupported`, `malformed`, `resource_limit` and `execution_failure` are execution states,
  never logical judgments. A resource limit can never become Uncertain.
- Certificates are canonical JSON with content-addressed facts, rules, proof steps,
  groundings, closure and digests. Labels, proof depth and desired answers are forbidden in
  the semantic payload and the checker rejects them.

## 3. Validation results (real execution)

| check | result |
|---|---|
| S1 test suite | **36/36 passed**, 0 failures, 0 errors, 0 skipped |
| existing M1 regression subset | **129/129 passed**, 0 failures, 0 errors, 0 skipped (loop, scaffold, coordination arrangement, verifier contract, V6 contract) |
| source-level mutation battery | **6/6 applied, 6/6 detected** |
| label-free ProofWriter structural coverage | **360/360 parse-complete**, 0 rejections; 10,539 summed ground instances (structural count only, no query evaluated) |
| benchmark labels read | **no** |
| benchmark scores computed | **no** |
| R2/R3 executed | **no** |
| ALS/Icarus integrated | **no** |
| external prover or LLM used | **no** |

### Mutation battery (guard liveness)

Each mutation is applied to a **copy** of `kernel.py`, imported in isolation, and run
against a detector. All were detected, so the guards are not vacuous.

| mutation | detected by | observed |
|---|---|---|
| complement identity removed | False/True semantics | Uncertain instead of False |
| substitution propagation removed | rule application | Uncertain instead of True |
| unsafe-rule check removed | input contract | complete instead of malformed |
| derivation rank collapsed | independent checker | certificate rejected |
| negation polarity ignored | negation semantics | True instead of False |
| grounding limit ignored | resource accounting | complete instead of resource_limit |

### Adversarial certificate checks (all rejected)

Forged proof head, wrong substitution, missing evidence, self-referential cyclic evidence,
wrong derivation rank, unsorted proof steps, removed closure literal, extra underived
closure literal, forged grounding digest, forged closure/saturation digest, tampered
judgment, missing conflict proof, label injected into the semantic payload, and tampered
cost metrics.

### Determinism

Two independent processes produce byte-identical **normalized semantic certificates** for
the recursive-cycle program. Environment telemetry (`elapsed_cpu_seconds`,
`peak_memory_bytes`) and the self-referential byte count are normalized; premise order,
body-literal order and conjunction association do not change the semantic certificate.

### Measured cost example (direct rule)

`round(c)` plus `∀x. round(x) → big(x)`, query `big(c)`:

`domain_size=1`, `ground_rule_instances=1`, `body_binding_candidates=2`,
`body_matches=1`, `duplicate_derivations=1`, `derived_literals=1`,
`closure_iterations=2`, `closure_size=2`, `proof_steps=1`, and the independent checker
examined 2 ground rules. `body_matches` counts bindings that produced a **new** literal;
satisfied bodies that produced nothing new are counted as duplicate derivations.

### Resource-limit behaviour

All seven declared limits (`max_ground_instances`, `max_body_binding_candidates`,
`max_derivations`, `max_closure_iterations`, `max_certificate_bytes`, `max_cpu_seconds`,
`max_peak_memory_bytes`) produce `execution_status = resource_limit`, `judgment = None`,
`verification_status = unverified`. The checker reports `resource_limit` rather than
`verified` when its own limits are exceeded.

## 4. Failed-attempt chain preserved

The first full run failed **5 of 35** tests. Each cause was diagnosed and fixed; no
expectation was weakened to make a test pass:

1. Duplicate rule applications were counted as successful derivations — corrected so
   `body_matches` counts only bindings that produce a new literal.
2. The checker required both sides of a Conflict to be *derived*, so a conflict between two
   input facts was wrongly rejected — corrected to require both sides to be validly
   justified, whether facts or derivations.
3. `max_cpu_seconds=0` was not triggered when elapsed CPU rounded to zero — the limit is
   now reached-or-exceeded.
4. A test called a rule with a body-only binder "vacuous" — that contradicted S0, which
   requires a binder to occur in body **or** head. The test was corrected to use a binder
   occurring nowhere, and the implementation kept the S0 rule.
5. A test expected an empty domain from an empty premise list with a ground query — that
   contradicts S0, which includes query constants in the domain. The impossible case was
   removed rather than weakening the domain rule.

A sixth mutation (collapsed derivation rank) initially survived because its detector used
a one-step derivation where the correct rank is already 1. The detector was changed to a
two-step derivation, and the mutation is now detected. The suite is 36/36.

## 5. What S1 does NOT establish

- **Not** a benchmark result. No ProofWriter or FOLIO query was evaluated, no accuracy or
  feasibility number exists, and R2 remains NOT DEMONSTRATED.
- **Not** coordinator integration. `LogicalReasoningPort`, the GridFetch path and the
  execution journal are untouched; that is S4 work.
- **Not** substrate participation. ALS and Icarus were not involved at any point.
- **Not** general reasoning or Level 2. The kernel implements one finite, explicit-negation
  derivation fragment and nothing else.
- **Not** a scalability claim. 10,539 summed ground instances is a structural count over
  the corpus; no production resource limits were selected or benchmarked.

## 6. Artefact hashes

```
38cf9f0f3bb983cac5e8850066ce3141188e49c72090ba5b11c6f8a751ef3a3c  src/m1/slic/kernel.py
fc4ab6b4a6dc27db5cf3202658adf4f5647c2d3380f43952dbc3391f7518e2e2  src/m1/slic/checker.py
7b6a8672d6d0d2cc3d01e07b159c62e125171abd2c0963ef287377ab2a6f8574  src/m1/slic/__init__.py
cc86344e9cbbf9e462f686f790f1a2af23136233b878605ca6b185eceb2d85ee  tests/test_slic_s1.py
87a4e3f80aa18f2d1f7a21a49c7a5428f4ce5ea72108d06b9c1dcb28d2db7c70  scripts/slic_s1_validate.py
```

Validation artefacts: `results/slic_s1_validation/validation.json`,
`mutation_checks.json`, `pytest_output.txt`.

## 7. Next decisions (not taken here)

1. Independent review of the implementation, including the checker's independence claim.
2. Production resource-limit values, justified from measurements rather than chosen after
   a benchmark outcome.
3. S4 coordinator integration through a versioned `LogicalReasoningPort` and the
   hash-chained execution journal.
4. Only after S4: a NEW preregistered benchmark experiment (never an R2 rerun).
5. Substrate participation remains a separate, later workstream.
