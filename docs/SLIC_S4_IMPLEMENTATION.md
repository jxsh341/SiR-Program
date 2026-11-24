# SLIC S4 — coordinator integration implementation

Status: **S4 IMPLEMENTATION COMPLETE (2026-11-24) under D18.** Additive only: no
historically pinned file was edited, no ALS/Icarus reasoning contribution was introduced,
and no benchmark was executed or scored.

Contract: `docs/SLIC_S4_INTEGRATION_CONTRACT.md`, `slic-s4-contract-v1`, sha256
`17861fe052d662c714aa2ea3e86763ea369d2a793a99f3b48c7c5e5fa8b7b8f6` (unedited).
Correction: `docs/SLIC_S4_CONTRACT_CORRECTION_1.md` (G4 digest wording — see §5).
Grant: `authorization/slic_s4_implementation_2026-11-24.json`
(`execution_authorized = false`, `experiment_execution_authorized = false`).

## 1. What was built

All new files under `src/m1/slic/`; nothing else in `src/m1/` was touched.

| file | role |
|---|---|
| `port.py` | `LogicalProblem`, `KernelCandidate`, `VerificationReport`, `PromotionDecision`, `LogicalOutcome`, the three Ports, canonical digests, forbidden-field scanning, telemetry-normalized certificate digest |
| `promoter.py` | `TrustGate` — the only component permitted to promote; fail-closed, every clause explicit |
| `logical_state.py` | `LogicalCognitiveState` — a DERIVED view rebuilt from the authoritative journal |
| `bridge.py` | `LogicalCoordinatorBridge` — composes an existing coordinator, journals the lifecycle, exposes the sidecar |
| `integration.py` | `SLICIntegration` facade (the only module that wires kernel + checker + gate) |
| `tests/test_slic_s4.py` | 24 tests covering gates S4-G1…G7 |
| `scripts/slic_s4_validate.py` | suite runner, trust-boundary mutation battery, pin verification, regression |
| `results/slic_s4_validation/` | `validation.json`, `mutation_checks.json`, `pytest_output.txt` |

The pinned `Coordinator`, `ExecutionJournal`, `CognitiveState`, `ports.py`, `environment.py`,
`planner.py` and `experiment.py` are **read and called through their public APIs only**.

## 2. The trust boundary, as implemented

`submit → kernel candidate (unverified) → independent verification → TrustGate promotion`

The TrustGate promotes only when every clause holds: kernel execution complete; candidate
still `unverified` (a self-certified candidate is refused); certificate schema and execution
status correct; verification status `verified`; report's raw certificate digest equal to the
exact bytes verified; semantic certificate digest equal; semantic problem digest equal;
judgment in `{True, False, Uncertain, Conflict}`; certificate judgment equal to candidate
judgment; a checker version present.

Any failure yields a **refusal with `judgment = None`**. Refusals are journalled as
`logical_promotion_refused` with a reason code, and produce no trusted state entry. A
verifier that raises is caught, recorded as `verifier_error`, and refused — it never
promotes and never triggers a second inference attempt. Forbidden label-bearing fields in a
submitted problem are refused **before** inference runs.

The candidate judgment is retained on a refusal as `candidate_judgment` — provenance of what
was rejected — and is never exposed as the decision's `judgment`.

## 3. Validation results (real execution)

| check | result |
|---|---|
| S4 test suite | **24/24 passed**, 0 failures, 0 errors, 0 skipped |
| trust-boundary mutation battery | **9/9 applied, 9/9 DETECTED** |
| historically pinned files | **28/28 checked, 0 mismatched** — all five frozen packages still reproduce |
| existing regression (M1 loop, scaffold, coordination, verifier contract, V6 contract, S1) | **165/165 passed**, exit 0 |
| S0 digest | unchanged `9fd7bc1e…69f45c` |
| R2 artefact manifest | unchanged `5c57adde…a9afb` |
| benchmark labels read / scores computed | **none** |
| R2 or R3 executed | **no** |
| ALS/Icarus participation | **no** |
| external prover or LLM | **no** |

### Mutation battery (trust-boundary liveness)

| mutation | detected by | observed |
|---|---|---|
| verification-status check removed | M1 | unverified result was promoted |
| certificate-digest check removed | M2 | mismatched certificate was promoted |
| problem-digest check removed | M3 | mismatched problem was promoted |
| judgment-enum check removed | M4 | out-of-enum judgment was promoted |
| certificate/candidate judgment agreement removed | M5 | disagreeing pair was promoted |
| self-certified-candidate check removed | M6 | self-certified candidate was promoted |
| refusal coerces a judgment | M7 | refusal carried `judgment = "True"` |
| state accepts any journal kind | M8 | a non-promotion entry entered trusted state |
| bridge writes promotion on refusal | M9 | a promoted journal entry appeared for a refused run |

Each mutation is applied to a **copy** of the integration package and imported in isolation,
so the guards are proven live rather than vacuous.

### Gates S4-G1…G7

- **G1 component contract**: the coordinator submits, the bridge journals, the four judgments
  (True / False / Uncertain / Conflict) all reach the coordinator, the journal chain verifies,
  and the pinned `CognitiveState` gains no new field.
- **G2 trust boundary**: nine adversarial cases, each refused with its own reason code, no
  promoted journal entry, no trusted state entry, and no judgment on the decision.
- **G3 state and journal integrity**: the sidecar rebuilds exactly from the journal; a forged
  sidecar entry with no journal support is invisible to the authoritative rebuild; a tampered
  journal entry breaks `verify_chain()`.
- **G4 determinism**: identical digests across repeated runs and separate processes
  (see §5).
- **G5 substrate isolation**: the logical path runs on a coordinator with
  `working_memory=None` and `associative_memory=None`, leaves both `None`, and the S4 modules
  contain no ALS or Icarus import.
- **G6 non-interference**: 28/28 historical pins match, S0 and R2 unchanged, 165/165
  regression tests pass.
- **G7 honesty**: no label reaches the logical path or any journal payload; no benchmark,
  R2 rerun, external prover or LLM.

## 4. Failed-attempt chain preserved

The first full S4 run failed **21 of 24** tests. Every cause was diagnosed and fixed; no
expectation was weakened to make a test pass:

1. **`ExecutionJournal.append()` got multiple values for `actor`** — the bridge passed the
   actor both positionally and inside the payload. The bridge now passes it only
   positionally.
2. **`judgment_not_in_enum` was refused for the wrong reason** — the test mutated the
   certificate but not the report's digest, so the digest clause fired first. The test now
   re-binds the report to the mutated certificate so the enum clause is what refuses.
3. **`certificate_judgment_mismatch` could not be produced through the bridge** — the
   candidate judgment is *derived from* the certificate, so they cannot disagree there. The
   clause is now exercised directly against the TrustGate with a disagreeing pair, which is
   the only way to reach it.
4. **G4 failed on the raw certificate digest** — this was a real defect in the contract, not
   a test error: the S1 certificate embeds CPU and memory telemetry, so its raw digest
   cannot be stable across runs. Corrected by `docs/SLIC_S4_CONTRACT_CORRECTION_1.md`.
5. **`LogicalStateEntry` gained a field** — the forged-entry test needed the new
   `semantic_certificate_digest` argument.

A sixth mutation (judgment-enum check removed) initially survived because my detector set
an out-of-enum candidate judgment while leaving the certificate at `"True"`, so a second
guard caught it first. The detector was corrected to mirror the real path, where the
certificate carries the same out-of-enum judgment; the mutation is now detected.

## 5. Contract correction 1 (G4 determinism wording)

The accepted contract is byte-unchanged. Its G4 clause demanded a stable *raw* certificate
digest across runs, which is impossible because the S1 certificate embeds `elapsed_cpu_seconds`
and `peak_memory_bytes`. The correction, fully recorded in
`docs/SLIC_S4_CONTRACT_CORRECTION_1.md`:

- **within one run**, the raw certificate digest is still enforced — the verifier's report
  must match the exact bytes it examined, and a mismatch is refused;
- **across runs**, determinism is enforced over telemetry-normalized identity:
  `semantic_certificate_digest`, `semantic_problem_digest`, `verification_digest` and
  `promotion_digest` are identical, and the two certificates differ only in the two
  telemetry fields and the derived byte count.

This strengthens the trust property and makes the reproducibility criterion state the
quantity that is actually reproducible. It changes no pinned file, no protocol and no
authorization flag.

## 6. What S4 does NOT establish

- **Not** a benchmark result. No ProofWriter or FOLIO query was evaluated; no accuracy,
  completion or feasibility number exists. R2 remains NOT DEMONSTRATED.
- **Not** general reasoning or Level 2.
- **Not** substrate participation. ALS and Icarus were not involved at any point.
- **Not** a claim that the native kernel is a cognitive mechanism in the strong sense. It is
  a verified component the coordinator can consult, with a fail-closed trust boundary.

The programme's status after S4: a trustworthy native reasoning baseline exists, is
independently verifiable, is correctly wired into the coordinator, and cannot enter cognitive
state without passing independent verification. **What SiR can do with unfamiliar problems
remains unmeasured.**

## 7. Artefact hashes

```
e28c4120ba8f656447bdf80d455c6b85d282f6d66602b8fe3412eef65680144d  src/m1/slic/port.py
0da8a68573d2b8e5178e2c6968b27dae772863029e522f3c4d5737fdf90fdb71  src/m1/slic/promoter.py
2464ea1900fa40805b87d91ead48d212bbf8cda723256d5634df848078159fc3  src/m1/slic/bridge.py
d6432a32636f730bb256f626b2cc2f2ef4987129afc91255ebbb75d135aca740  src/m1/slic/logical_state.py
d086d7948aae03b35a81f47099447c9b2b25922b77da20d6440523e9bc77e0f1  src/m1/slic/integration.py
e1fad9a30c3721b3cb787b815278fa097a3178ceb69ab11b64cc2feff8b538bc  tests/test_slic_s4.py
5d95d72bd6272f07fd6033db9cb64ec676329cf42b05513040d8d59ef8d3bfbf  scripts/slic_s4_validate.py
```

## 8. Next decisions (not taken here)

1. Independent review of the S4 implementation, including this contract correction.
2. A new, separately preregistered benchmark experiment (never an R2 rerun).
3. Substrate participation remains a separate, later workstream with its own authorization.
4. Production resource-limit values, justified from measurements.
