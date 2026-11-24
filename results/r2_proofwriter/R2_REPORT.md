# R2 execution report — ProofWriter depth 0–1

**Preregistered verdict: FEASIBILITY NOT DEMONSTRATED.** end-to-end completion 0.000000 < 0.50.

The frozen protocol, population and harness were not changed. The production loop was
constructed through the repository's normal integrated-loop constructors; no reasoning
component, external prover, LLM or architecture modification was introduced.

| view | units | valid answers | correct | accuracy | completion | majority | adapter failures | invalid outputs | execution failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| depth_0 | 60 | 0 | 0 | 0.000000 | 0.000000 | 0.333333 | 60 | 0 | 0 |
| depth_1 | 60 | 0 | 0 | 0.000000 | 0.000000 | 0.333333 | 60 | 0 | 0 |
| aggregate | 120 | 0 | 0 | 0.000000 | 0.000000 | 0.333333 | 120 | 0 | 0 |

## Failure attribution

Encoding exclusions: 0. Encoding coverage was 60/60 at each depth.

Adapter failures represent the absence of a native presentation within §4.3, not
incorrect SiR answers. No well-formed ternary production answers were coerced or
manufactured. SiR inference failures are well-formed but incorrect answers; they are
distinct from expressiveness failures.

**The 0.000000 accuracy value is a formal population metric, not a measured reasoning
score of 0%.** SiR returned no answers to score. The substantive result is 120/120
expressiveness failures: neither the production `Coordinator` nor its
`NativeALSWorkingMemory` exposes a native logical-problem interface. There were zero
well-formed but incorrect SiR answers and zero per-unit execution failures.

## Controls and provenance

The full 120-unit null control passed before production, scoring exactly majority at
each depth and in aggregate. Production labels remained sequestered until all answers
and their digests were frozen. Evaluation then joined labels by the original sample IDs.

The unsupported-construction inventory for this population is empty, as fixed by R1.

## Scientific interpretation

This result concerns the existing loop on the preregistered 120-unit population. It
does not establish general reasoning, compare SiR with GPT models, or establish Level 2.
A new logical-inference mechanism would be new research, not a repair of this run.

The initial D11 attempt stopped before any unit because the wrong interpreter lacked
torch. D12 authorized the environment-only resumption with the existing pinned Python
3.11.15 / torch 2.15.0+cpu stack. After production completed, the wrapper's final console
summary raised a `WindowsPath` JSON-serialization error; all unit artefacts were already
written, production was not rerun, and separate evaluation completed normally. See
`EXECUTION_ANOMALY.md`.
