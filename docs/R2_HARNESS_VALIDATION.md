# R2 harness validation — inference-free adapter, frozen answers, null control

Status: **harness built and locally validated, 2026-11-23. R2 is NOT executed and no
execution authorization is granted or implied.** The official `results/r2_proofwriter`
directory does not exist. The production SiR loop was inspected for its interface but never
instantiated or called.

Protocol: `docs/R2_PREREGISTRATION.md`, sha256
`8e996fecf4b7e7977e7eb013ab731b688129698956be452c1b91c17eafc093b1` — unchanged.

## 1. Implementation

| component | file |
|---|---|
| inference-free adapter, null loop, population preparation, label guard, answer freezer, evaluator, execution gate | `prototypes/reasoning/r2_harness.py` |
| local validation suite | `prototypes/reasoning/validate_r2_harness.py` |
| validation artefacts (outside the repository) | `C:/Users/user/recon/r2_harness_checks/` |

The inference population contains 120 units, 60 at each depth, with no label, answer or
proof-depth-label fields. The 120 evaluation labels are preserved in a separate file for
post-freeze scoring. A file-access guard raises `LabelAccessViolation` if anything tries to
open that label file during inference.

The adapter maps symbols bijectively and checks for a native `answer_logical_problem`
entry point. If it is absent, the adapter records `no_native_premise_interface`; it does not
invent a symbolic reasoning pathway. Its AST self-test covers only the adapter, not the
separate population-preparation and evaluation functions that are allowed to handle labels
at their respective times.

`run_inference` has two explicit modes:

- `validation`: local controls only, and refuses the official R2 result directory;
- `experiment`: requires an external record with `authorized` and `execution_authorized`
  true, plus matching preregistration, population and harness hashes and an authorized scope
  of exactly 120 units. Missing, false or mismatched grants are refused before any loop is
  called, and no output directory is created.

## 2. Local test result

**26/26 checks pass.** Groups:

1. population size, depth balance, label preservation and label-free inference input;
2. adapter AST self-test, premise-independent failure without an interface, and read-only
   confirmation that the real native classes expose no logical-problem entry point;
3. the full 120-unit null control, run twice with labels blocked;
4. adversarial tests: a label-reading loop aborts with no artefact, tampered frozen answers
   are refused, and the null-control verdict is shown to be able to FAIL;
5. the execution gate: validation cannot write the official directory, a missing grant is
   refused, `authorized=false` is refused, and a wrong preregistration digest is refused;
6. synthetic evaluation math, including an imbalanced label population and non-ternary
   outputs that must count as invalid rather than answers.

## 3. Null-control result

The null loop uses the **same adapter, answer records, freeze path and evaluator** as the
production path. It accepts the encoded problem and always answers Uncertain, doing no
reasoning. This makes the control exercise the complete answer path rather than merely
repeating an interface failure.

| view | units | valid answers | correct | accuracy | majority | above majority? |
|---|---|---|---|---|---|---|
| depth 0 | 60 | 60 | 20 | 0.333333 | 0.333333 | no |
| depth 1 | 60 | 60 | 20 | 0.333333 | 0.333333 | no |
| aggregate | 120 | 120 | 40 | 0.333333 | 0.333333 | no |

- End-to-end completion: 120/120. Invalid outputs: 0. Adapter failures: 0. Execution
  failures: 0.
- Two independent runs produced identical frozen answers: internal answers digest
  `506d9e3e4ad2c74c74c1a23a169d94a72fa7121f6a1cbd9ca5631f1683a2322e`.
- `answers_frozen.json` file sha256:
  `f9efd9135d097392af7b4ca293dc7521d3a2f99910514c5ede98e29f4f6c33c6`.
- Aggregate Wilson 95% interval: [0.2553, 0.4217]. The result is exactly chance, as required;
  it is not evidence of any reasoning capability.

**Null control: PASS. No harness diagnosis is required.**

## 4. What this does and does not establish

It establishes that the harness cannot produce above-chance performance without a system
supplying answers, that labels cannot be read before answers are frozen, that frozen answers
are tamper-evident, and that an experiment cannot be started accidentally by the validation
path.

It does **not** establish that SiR can encode or answer these problems. Read-only inspection
confirms that `NativeALSWorkingMemory` and `Coordinator` expose no logical-problem entry
point, so the preregistered expressiveness question remains entirely open. No feasibility
label has been issued and no R2 result exists.

Execution remains a separate owner decision bound to the preregistration digest and to the
population and harness hashes.

## 5. Evidence hashes

```
cb988d7e6e8baf5207b686de05422e936586ca074fea868549e0e252c28dba53  prototypes/reasoning/r2_harness.py
c79e6631155a775e930b2912075301edfd09046062b4dda02cc0b9aad978d5df  prototypes/reasoning/validate_r2_harness.py
f9efd9135d097392af7b4ca293dc7521d3a2f99910514c5ede98e29f4f6c33c6  recon/r2_harness_checks/null_run_a/answers_frozen.json
2ba3507ae7c8b33676ad0d23afc7f272f8b2981efe42f7ce5f0c4736d5ba63d8  recon/r2_harness_checks/null_run_a/null_control_summary.json
1e6440dfd9cebef1bbf6b2e0b58430c61d76b6db4fcaceb7809eb4e201c78f8a  recon/r2_harness_checks/local_validation.json
```
