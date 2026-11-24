# SLIC S4 — coordinator integration contract

Status: **CONTRACT PREPARED for owner review; S4 implementation is NOT authorized.**
Written 2026-11-24 in response to the owner's direction to move next to coordinator
integration while keeping substrate participation separate.

Depends on: accepted `slic-s0-v1` (sha256
`9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364`) and the completed S1
implementation (commit `5ef5e27`).

## 1. Objective

The existing SiR coordinator must be able to submit a logical problem to SLIC, receive a
four-valued judgment with an independently verified certificate, and preserve that result
as part of its cognitive state.

The controlling architectural principle, stated by the owner:

> The coordinator may own orchestration, but it must not be able to turn an unverified
> kernel conclusion into a trusted cognitive result.

S4 therefore proves a **participation and trust** property, not a reasoning score. No
benchmark is executed, no accuracy is computed, and no ALS/Icarus reasoning contribution is
introduced.

## 2. A hard constraint discovered while preparing this contract

`src/m1/coordinator.py`, `ports.py`, `state.py`, `journal.py`, `environment.py`,
`planner.py` and `experiment.py` are **pinned by the v3, v4, v5 and v5.1 frozen manifests**
(81, 75, 85 and 94 pins respectively). Every one of those pins currently MATCHES the
working tree.

The V6 freeze checker verifies only the twelfth V6 manifest's own 42 pins, so editing those
files would **not** trip `freeze-check` — but it would silently invalidate the recorded
pins of four earlier packages and leave their evidence no longer reproducible from the
repository. A green freeze check would then be misleading.

**S4 is therefore specified as an ADDITIVE integration.** New behaviour lives in new
modules under `src/m1/slic/`; existing pinned files are read and called, never edited.
This keeps V3, V4, V5, V5.1 and V6 evidence intact and requires no re-freeze.

| option | effect | assessment |
|---|---|---|
| **A. Additive SLIC-owned integration module** | New port, bridge, promoter and state sidecar under `src/m1/slic/`; pinned files untouched | **Recommended.** Zero pin disruption, fully reversible, independently reviewable |
| B. Edit `coordinator.py` to add a stage-4 logical branch and a `state.py` field | Breaks 28 recorded pins across four packages | Requires an explicit supersession decision and re-freeze; not recommended now |
| C. New reasoning engine outside SiR, called by a script | Bypasses the cognitive loop and its trust boundary | Rejected |

Option A still satisfies "the coordinator can submit a logical problem": the integration is
coordinator-owned Hybrid code that composes the existing `Coordinator`, its
`ExecutionJournal` and its `CognitiveState`, and it runs inside the same loop contract.

## 3. Components

All new files, all under `src/m1/slic/`:

| file | responsibility |
|---|---|
| `port.py` | `LogicalInferencePort`, `CertificateVerificationPort`, `LogicalResultPromoter` Protocols and their result records |
| `bridge.py` | `LogicalCoordinatorBridge`: composes an existing `Coordinator`, submits problems, journals the lifecycle, exposes the logical sidecar |
| `promoter.py` | `TrustGate`: the only component permitted to promote a candidate into trusted cognitive state |
| `logical_state.py` | `LogicalCognitiveState`: the derived, journal-rebuildable view of promoted logical results |
| `integration.py` | convenience facade tying the three together for callers |

Existing pinned components are **called, not modified**: `Coordinator`,
`ExecutionJournal` (its `append` and `verify_chain` API) and `CognitiveState` (read for
objective/step/episode context).

## 4. The trust boundary

The lifecycle has three distinct phases and three distinct records. No phase may be
collapsed into another.

```
submit ──▶ kernel candidate ──▶ independent verification ──▶ promotion
 (problem)   (judgment +         (verified / rejected /          (trusted result
              certificate,          unverified)                    or refusal)
              UNVERIFIED)
```

1. **Submission.** The bridge records the problem digest, the kernel version, the S0 digest
   and the limits in the journal. The problem carries no label, proof depth or desired
   answer.
2. **Candidate.** The kernel returns a judgment plus a certificate whose
   `verification_status` is `unverified`. This candidate is NOT cognitive state and MUST
   NOT be readable as a trusted result.
3. **Verification.** The independent checker — a different module that does not import the
   kernel — verifies the certificate against the original problem and returns a
   verification report bound to the certificate digest.
4. **Promotion.** `TrustGate` is the only writer of trusted logical results. It promotes
   only when ALL hold:
   - the kernel candidate's `execution_status` is `complete`;
   - the verification report's `verification_status` is `verified`;
   - the report's `certificate_digest` equals the candidate certificate's digest;
   - the report's `problem_digest` equals the submitted problem digest;
   - the judgment is one of True / False / Uncertain / Conflict;
   - the certificate's `judgment` equals the candidate judgment.

   Any failure produces `promotion_refused` with a reason code and **no trusted result**.
   Refusal is not Uncertain, not False, and not a silent downgrade.

### Explicit non-coercion rules

- A `resource_limit`, `malformed`, `unsupported` or `execution_failure` kernel outcome is
  recorded as an **execution state**, never as a logical judgment.
- An unverified or rejected certificate produces **no logical judgment at all**.
- Conflict is preserved as Conflict. It is never collapsed into Uncertain, False, True or
  an invalid output.
- The checker may verify or reject; it may never rewrite a judgment, and it never runs
  inside the kernel.
- A verification failure does not trigger a second, "cleaner" inference attempt.

## 5. Journal and state

Every lifecycle step appends to the existing hash-chained `ExecutionJournal` through its
public `append` API, using new entry kinds:

| journal kind | payload (minimum) |
|---|---|
| `logical_problem_submitted` | problem_id, problem_digest, kernel_version, s0_digest, limits_digest |
| `logical_candidate_produced` | problem_id, judgment, certificate_digest, execution_status, verification_status=unverified, metrics |
| `logical_verification_recorded` | problem_id, certificate_digest, verification_status, verification_digest, checker_version, checker counters |
| `logical_result_promoted` | problem_id, judgment, certificate_digest, verification_digest, promotion_digest, state_version |
| `logical_promotion_refused` | problem_id, reason_code, certificate_digest, verification_digest |

The journal remains authoritative and hash-chained; `verify_chain()` must hold after every
integration run. `LogicalCognitiveState` is a **derived** view rebuilt from the journal,
consistent with the existing rule that the journal is authoritative and `CognitiveState`
fields are derived. It holds only promoted results, each with its problem digest, judgment,
certificate digest, verification digest and state version. Because `src/m1/state.py` is
pinned, this sidecar is a new module rather than a new field in the pinned dataclass; the
bridge exposes it through a single accessor, so callers see one cognitive-state view.

## 6. Required evidence (S4 gates)

| gate | requirement |
|---|---|
| **S4-G0** | This contract accepted by the owner |
| **S4-G1 — component contract** | Bridge submits, journals, verifies and promotes on synthetic logical tasks; ports are structural Protocols; the bridge uses only public APIs of pinned components |
| **S4-G2 — trust boundary (adversarial)** | Promotion is refused for: an unverified certificate, a rejected verification, a certificate digest mismatch, a problem digest mismatch, a judgment mismatch between certificate and candidate, an out-of-enum judgment, a missing verification report, and a checker that raises. Every refusal is journalled and creates no trusted result |
| **S4-G3 — state and journal integrity** | `verify_chain()` holds; the sidecar rebuilds exactly from journal entries; a tampered journal entry is detectable; a forged sidecar entry without a promotion journal entry is ignored |
| **S4-G4 — determinism** | Identical problem and limits produce identical judgment, certificate digest, verification digest and promotion digest across repeated runs and separate processes |
| **S4-G5 — substrate isolation** | The logical path makes no ALS or Icarus call. Proven by construction (no substrate imports in the new modules) and by test; the bridge must work with `working_memory=None` and `associative_memory=None` |
| **S4-G6 — non-interference** | V3/V4/V5/V5.1 pins still MATCH; V6 freeze-check intact; R2 artefacts byte-unchanged; S0 digest unchanged; full existing regression suite passes |
| **S4-G7 — honesty gates** | No benchmark run, no labels read, no accuracy computed, no R2 rerun, no external prover or LLM, no ALS/Icarus reasoning contribution |

A benchmark may be considered only after S4-G0 through S4-G6 pass, and only as a NEW
preregistered experiment with its own authorization, population, result directory and
decision rules. R2 is never rerun and its adapter is never modified.

## 7. What S4 will and will not establish

**Will establish (if the gates pass):** the existing coordinator can submit logical
problems to a native component, obtain a four-valued judgment whose certificate is
independently verified, refuse to promote unverified conclusions, and preserve promoted
results in a journal-backed cognitive-state view.

**Will not establish:** any benchmark competence, logical generality, general reasoning,
Level 2, or any ALS/Icarus reasoning contribution. A successful S4 says the component is
correctly wired and correctly trusted; it says nothing about how well it reasons on
unfamiliar problems.

## 8. Implementation authorization requested

Implementing S4 requires a separate owner authorization naming this contract's digest and
scope: additive modules under `src/m1/slic/`, S4 tests and validation artefacts, with no
edits to pinned files, no substrate participation, no benchmark and no new experiment
authorization.

## 9. Deliverables for S4

| deliverable | content |
|---|---|
| `src/m1/slic/port.py` | the three Protocols and their result records |
| `src/m1/slic/bridge.py` | coordinator-facing bridge over an existing `Coordinator` instance |
| `src/m1/slic/promoter.py` | `TrustGate` with fail-closed promotion and reason-coded refusals |
| `src/m1/slic/logical_state.py` | journal-derived logical sidecar with digest-bound entries |
| `src/m1/slic/integration.py` | facade for callers |
| `tests/test_slic_s4.py` | G1–G6 tests, including every adversarial promotion refusal |
| `scripts/slic_s4_validate.py` | validation harness with a trust-boundary mutation battery |
| `results/slic_s4_validation/` | validation, mutation and determinism evidence |
| `docs/SLIC_S4_IMPLEMENTATION.md` | implementation report, hashes, failed-attempt chain, and what was NOT done |

## 10. Contract conclusion

The recommended path is **additive integration with a fail-closed trust gate**. The
coordinator orchestrates; the kernel proposes; the independent checker verifies; only the
trust gate promotes. An unverified conclusion has no path into cognitive state.

This keeps all five frozen packages reproducible from the repository, introduces no
substrate reasoning contribution, and produces no benchmark number. The next milestone
remains a new, separately preregistered experiment — never an R2 rerun and never a
modified adapter.

Implementation requires a separate explicit owner authorization naming this contract's
version and digest. This document authorizes nothing by itself.

## 11. Version and binding

| item | value |
|---|---|
| contract version | `slic-s4-contract-v1` |
| depends on S0 | `slic-s0-v1`, sha256 `9fd7bc1e22c2917a6eaafcdda155e0dbc4daa40650919af03fe1592528bcf364` |
| depends on S1 | commit `5ef5e27` |
| pinned files that must remain untouched | `src/m1/{coordinator,ports,state,journal,environment,planner,experiment}.py` |
| authorization status | **S4 implementation NOT authorized** |

