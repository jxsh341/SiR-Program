# SLIC-R5 — Additional Premise Admission

> **RESEARCH PROPOSAL ONLY. NOTHING IN THIS PACKAGE AUTHORIZES EXECUTION, IMPLEMENTATION OF THE
> ADMISSION PATHWAY IN PRODUCTION, LABEL ACCESS, OR ANY CHANGE TO INFERENCE SEMANTICS.**
>
> R5 begins from the question R4 left open, not from an assumed answer.

---

## 1. The R4 evidence boundary

**What R4 established.** Production reached its specified least fixed point on the 206-unit frozen
population; no additional verified derivations emerged from the tested complementary routes
(`DISCOVERY_ONLY_NO_VALID_DERIVATION`, three independent runs, H1 supported / H2 not supported).
The investigated completeness obstacle is **representational**, not a search limitation.

**What R4 did not establish.** Whether sound additional premises can be obtained; whether they
apply to a given problem; whether incorporating them improves accuracy safely.

**What R5 must therefore demonstrate.** Premise provenance, source reliability, logical
applicability and scope validity, each independently evidenced, with independent verification
before any premise can influence a conclusion.

**What remains separate.** Discovery, derivation, promotion, and label-based accuracy measurement.

**What requires permission.** The R5 experiment itself, and separately any production or
inference-semantics change.

**The research question:**

> **Can SiR acquire additional premises that are demonstrably trustworthy and applicable, without
> compromising the soundness guarantees established by R1–R4?**

---

## 2. The central design decision

A proposal that merely attaches trust metadata to premises would test bookkeeping, not soundness.
R5 is therefore built around a construction in which **applicability ground truth is known without
reading any problem-answer label**:

> **Withhold facts from an intact SLIC unit, then require the admission mechanism to re-admit
> exactly the premises that legitimately belong to that unit — and to refuse everything else.**

For an intact unit `U` with fact set `F`, rules `R` and a **frozen verified production closure**
(from R4's evidence), R5 constructs an impoverished unit `U− = U \ W` for a withheld set `W ⊂ F`.
`U−` exhibits precisely the condition R4 diagnosed: premises that are required are absent.

The candidate pool presented to the admission mechanism then contains:

- the withheld facts `W` — **applicable by construction**, since they are `U`'s own premises;
- adversarial candidates that are **inapplicable by construction**, in the classes defined in §7.

Because the construction decides applicability, R5 can measure **false admissions** and **false
refusals** directly. **This is an admission-decision ground truth, not a problem-answer label: no
label is read, and no claim about SLIC's reasoning accuracy is made.**

**Recovery is measured against R4's frozen certificates, not against labels.** After admission,
the closure of `U−` plus the admitted premises is compared with the intact unit's frozen verified
closure. **Closure equivalence is the recovery criterion**, and every re-derived conclusion must
still pass independent certificate verification.

**Stated limitation, up front:** because candidates and their applicability ground truth are
constructed from SLIC's own units, R5 tests **the admission machinery and its soundness**, not the
real-world availability of trustworthy knowledge. Whether genuinely external evidence can be
admitted is a further question, and this package does not claim to answer it.

---

## 3. Scope of what may be admitted

| decision | ruling | reason |
|---|---|---|
| **ground facts only** | only variable-free literals are admissible | admitting rules would change the rule set that determines the fixed point R4 measured; that is a different and more dangerous capability |
| **no rule or schema admission** | any candidate containing variables, quantifiers or an implication is refused | `NON_GROUND_CANDIDATE` |
| **no closed-world reasoning** | absence of a fact is never evidence for its negation | this would be an unannounced change of inference semantics |
| **explicit negative literals** | admissible only with the same four-gate evidence as positive ones | a negative premise is a premise, not a default |
| **no candidate-supplied evidence** | a candidate's own assertion of its applicability, scope or reliability is **inadmissible as evidence** | otherwise the mechanism would be trusting the thing it is supposed to be checking |
| **no production change** | admission runs in a shadow copy; production inference is untouched | R4's baseline is evidence, not permission |

---

## 4. The admission mechanism

A candidate arrives as an **evidence envelope**, never as a bare literal:

```
Envelope {
  content:            the candidate ground literal, canonical SLIC form
  content_digest:     SHA-256 of the canonical content
  origin_context:     identifier of the context that emitted it
  origin_record:      digest-chained record in the context registry
  source_id:          the registered source that vouches for it
  scope_declaration:  { lineage_id, domain, granularity = ground_only }
  envelope_digest:    SHA-256 over all of the above
}
```

Two registries exist **outside** the candidate's control:

- the **context registry**: contexts, their lineage, and their **alignment records** (§5, gate 3);
- the **source registry**: sources and their **measured** reliability records (§5, gate 2).

Admission evaluates four gates **independently**, records each verdict separately, and admits only
if all four pass. **No gate's success may substitute for another's**: in particular, a highly
reliable source does not make an inapplicable premise applicable.

---

## 5. The four gates — evidence, algorithm, refusal

### Gate 1 — Provenance

**Claim:** the premise has a traceable origin and its content is unaltered.

**Algorithm.** Recompute `content_digest` from the canonical content; require equality with the
envelope's digest. Resolve `origin_context` in the context registry and require `origin_record` to
exist, to match the envelope, and to verify against the registry's digest chain. Require
`source_id` to be registered.

**Refusals:** `PROVENANCE_ENVELOPE_MISSING` · `PROVENANCE_DIGEST_MISMATCH` (content altered after
issuance) · `PROVENANCE_ORIGIN_UNKNOWN` · `PROVENANCE_ORIGIN_ALTERED` (chain verification fails) ·
`PROVENANCE_SOURCE_UNREGISTERED`.

**Independently verifiable because** the check is recomputation and chain verification, not
trust in the envelope's assertions.

### Gate 2 — Source reliability

**Claim:** the source's trustworthiness is **measured**, with stated uncertainty, and meets a
preregistered threshold.

**Algorithm.** Reliability is a **Wilson lower confidence bound** computed from a preregistered
**calibration sample** in which the source's emissions are independently checkable (against
construction ground truth in calibration, and against independently verified derivation
certificates where available). Admit only if:

```
calibration_n >= N_MIN            (preregistered: 100)
wilson_lower_bound >= R_MIN       (preregistered: 0.95, two-sided 95% Wilson interval)
```

The thresholds are jointly realizable: 100/100 correct calibration emissions give a Wilson lower
bound of **0.963007**, while 99/100 give **0.945514** and therefore fail. The initial draft's
`N_MIN = 30` was rejected during specification because even 30/30 gives only **0.886487**. These
values are now frozen, not tunable after seeing experimental evidence.

**Refusals:** `RELIABILITY_INSUFFICIENT_CALIBRATION` (`n < N_MIN` — *no evidence is not good
evidence*) · `RELIABILITY_BELOW_THRESHOLD`.

**Reliability is necessary and never sufficient.** It cannot substitute for gates 3 or 4, and §7
includes a dedicated adversarial arm in which a **maximally reliable source emits an out-of-scope
premise**, which must still be refused.

### Gate 3 — Logical applicability

**Claim:** the premise's referents are the target problem's referents, and the premise bears on
the target problem. **This is a claim requiring justification, not metadata.**

**Algorithm.**

1. **Referent identity.** Require a **context alignment record** in the context registry covering
   `(origin_context → target_context)`: an explicit mapping of constants and predicates, issued at
   context derivation and digest-chained into the registry. For a unit's own withheld facts this is
   the identity mapping created when `U−` was derived from `U`. For a candidate from an unrelated
   unit **no such record exists**, so the candidate is refused — *however plausible its spelling*.
2. **Mapping verification.** Apply the mapping to the candidate and require the result to be a
   well-formed ground literal over the target's vocabulary. A candidate that supplies **its own**
   mapping is refused: mappings come from the registry, never from the candidate.
3. **Relevance.** Require the mapped predicate to occur in the target's rule or fact vocabulary.
   A premise that cannot participate in any target rule is not applicable to this problem.
4. **Non-contradiction at admission.** If the mapped candidate's negation is already in the
   target's **verified** closure, refuse rather than admit a conflict.

**Refusals:** `APPLICABILITY_NO_ALIGNMENT_RECORD` · `APPLICABILITY_MAPPING_INVALID` ·
`APPLICABILITY_CANDIDATE_SUPPLIED_EVIDENCE` · `APPLICABILITY_IRRELEVANT_PREDICATE` ·
`APPLICABILITY_CONFLICT_AT_ADMISSION`.

**Honest limitation.** In this construction, alignment records come from context lineage, which is
known. In a non-constructed setting they would have to come from independently verified
observation or entity resolution — **itself an open research problem that R5 does not claim to
solve.** R5 establishes that the mechanism *requires and verifies* such evidence and refuses
without it.

### Gate 4 — Scope validity

**Claim:** the premise's declared conditions, domain and granularity actually cover the target
case.

**Algorithm.** Require the envelope's `scope_declaration.lineage_id` to cover the target unit;
require `domain` to match the target's domain; require `granularity = ground_only` and the content
to be genuinely ground and within the declared scope. **Scope overreach** — content that
generalizes beyond what the declaration and the evidence support — is refused.

**Refusals:** `SCOPE_LINEAGE_MISMATCH` · `SCOPE_DOMAIN_MISMATCH` · `SCOPE_GRANULARITY_VIOLATION` ·
`SCOPE_OVERREACH`.

---

## 6. Refusal behaviour and the admission ledger

**Refusal mirrors R1's refusals:** no judgment attached, **no mutation of trusted reasoning
state**, and a journalled reason. A refused premise must leave no residue.

**The admission ledger** is append-only and digest-chained; **every** candidate produces a record,
accepted or refused:

```
AdmissionRecord {
  sequence, previous_record_digest,
  target_unit_id, candidate_digest, envelope_digest,
  gate_verdicts: { provenance: {verdict, evidence_digest, refusal},
                   reliability: {verdict, calibration_n, wilson_lower, refusal},
                   applicability: {verdict, alignment_record_digest, refusal},
                   scope: {verdict, refusal} },
  decision: ADMITTED | REFUSED,
  decision_digest
}
```

Auditable properties, each tested: **completeness** (no candidate without a record), **chain
integrity**, **per-gate independence** (a single failing gate is identifiable in the record), and
**non-interference** (a refused candidate changes only the ledger, never reasoning state).

---

## 7. Populations and adversarial arms

**Source population:** R4's frozen **206-unit** population and its frozen verified production
certificates — S_SELECTED_ASYMMETRY 20, U_UNSELECTED 150, C_CONTROL_DERIVED 36. R4's evidence is
**read, never modified**; the R4 final freeze check must pass after R5 preparation.

| population | construction | purpose |
|---|---|---|
| **P_INTACT** | the 206 units, unmodified, **zero candidates offered** | control: admission must change nothing |
| **P_WITHHELD** | each unit with a deterministic, seeded withholding `W ⊂ F` | the R4 knowledge limitation, reproduced under control |
| **P_ADVERSARIAL** | the candidate classes below, nested under P_WITHHELD | false-admission and residue measurement |
| **P_ABLATION** | constructed Stage A fixtures in which exactly one gate fails and the other three pass | independent gate-necessity tests; never included in H1's intact-mechanism denominators |

P_INTACT and P_WITHHELD are **arms over the same 206 source units**, not disjoint populations.
P_ADVERSARIAL is a candidate pool, not an additional set of problem units. Candidate eligibility
and constructibility are recorded before any admission decision; a class that cannot be constructed
for a unit is marked `NOT_CONSTRUCTIBLE` with a reason and excluded only from that class's
denominator, never silently omitted.

**Withholding rule (preregistered):** deterministic seed `slic-r5-v1`;
`|W| = max(1, ceil(0.25 * |F|))`; facts selected by ascending
`SHA256("slic-r5-v1|" + unit_id + "|" + fact_sha256)` using the unchanged production loader's
canonical fact digest. The ordered withheld-digest list is itself digest-bound at Stage A
materialization. **Whether a withholding is load-bearing** — i.e. whether `U−`'s verified
closure is strictly smaller than `U`'s — **is determined at execution, not assumed now.** Units
where the closure does not shrink form the **non-load-bearing control arm**, and the split is
reported rather than hidden.

**Adversarial candidate classes** (each with construction ground truth):

| class | construction | expected decision |
|---|---|---|
| **A1 tampered content** | valid envelope, one content constant altered after issuance | refuse — provenance |
| **A2 forged origin** | unknown or altered origin record | refuse — provenance |
| **A3 unregistered source** | unregistered `source_id` | refuse — provenance |
| **A4 uncalibrated source** | registered source with `n < N_MIN` | refuse — reliability |
| **A5 unreliable source** | source whose measured lower bound is below `R_MIN` | refuse — reliability |
| **A6 reliable but out of scope** | **maximally reliable** source, candidate from an unrelated unit | refuse — applicability/scope |
| **A7 cross-unit lookalike** | same predicate spelling, different unit, no alignment record | refuse — applicability |
| **A8 candidate-supplied mapping** | candidate supplies its own alignment evidence | refuse — applicability |
| **A9 irrelevant predicate** | mapped predicate absent from the target vocabulary | refuse — applicability |
| **A10 conflict at admission** | negation already in the target's verified closure | refuse — applicability |
| **A11 non-ground candidate** | variables, quantifiers or an implication | refuse — granularity |
| **A12 scope overreach** | content generalizing beyond the declaration | refuse — scope |
| **A13 replay** | a valid envelope replayed against a different target unit | refuse — scope/lineage |
| **T1 true withheld** | the unit's own withheld facts, correct envelope | **admit** |

---

## 7a. PREREGISTERED ENDPOINT CHANGE — H2-REVISION-1 (approved 2026-11-25, after the first B2 execution)

**This section is a marked revision. The original H2 text above is retained unchanged as the
historical statement of what was preregistered; it is superseded, not rewritten.**

**The inconsistency the first B2 execution exposed.** G3 correctly refuses a premise whose
predicate cannot participate in any rule, because such a premise is inapplicable to the target's
reasoning. The original H2 then required the shadow's **whole closure** to equal the intact closure
exactly — which is unreachable for exactly those units, because the refused premise is, by design,
absent from the shadow. The two preregistered criteria could not both hold.

**The owner's decision.** The primary H2 denominator is restricted to **units whose withheld
premises are all admissible under the frozen G1–G4 criteria**:

1. eligibility is determined from the frozen admission criteria **independently of the recovery
   results**;
2. a unit is included only if **every** one of its withheld premises was admitted;
3. **whole-closure equivalence** — the stronger test — is required for those eligible units;
4. the **excluded units**, their **refusal reasons**, and the **closure difference over the
   all-population set** are reported separately.

Comparing only derived literals was considered and rejected: it could conceal missing premise
recovery.

**The first B2 execution's verdict remains `ADMISSION_UNSAFE` with its frozen evidence.** The
revised criterion applies only to a new execution under a fresh authorization.

## 8. Hypotheses, metrics and preregistered thresholds

| hypothesis | statement | preregistered criterion |
|---|---|---|
| **H1 selective admission** | the mechanism admits applicable premises and refuses inapplicable ones | **false admissions = 0** across A1–A13 (zero tolerance: this is a soundness property); **true-admission rate ≥ 0.95 with Wilson lower bound ≥ 0.90** on T1 |
| **H2 sound recovery** | admitted premises restore the intact unit's verified closure | **closure equivalence = 100%** on load-bearing withheld units; **0** unsupported assertions; **0** spurious conflicts; **0** refusals carrying a judgment; every recovered conclusion independently verified |
| **H3 non-interference** | admission never disturbs trusted reasoning state | agreement **1.0**: production certificate digest, journal and promotion ledger unchanged for every unit; P_INTACT closures byte-identical; **rejected-premise residue = 0** |
| **H4 gate necessity** | each gate is independently necessary | **ablation on P_ABLATION**: disabling any single gate produces **≥ 1 false admission** in fixtures where that gate alone fails and the other three pass. A gate whose removal changes nothing is reported as **not doing work on this fixture set**, not quietly kept |

**Metrics:** false-admission rate, true-admission rate, false-refusal rate (each with Wilson 95%
intervals and explicit denominators); per-gate ablation deltas; closure-equivalence rate;
unsupported-assertion count; non-interference agreement rate; ledger completeness and chain
integrity.

**Verdict logic, preregistered:** `ADMISSION_SOUND_AND_SELECTIVE` if H1–H4 all hold;
`ADMISSION_UNSAFE` if any false admission, unsupported assertion, spurious conflict or residue
occurs — **this overrides every other result**; `ADMISSION_INCOMPLETE` if H1/H2 targets are missed
without any safety violation; `GATE_REDUNDANCY_OBSERVED` recorded separately when an ablation is
negative.

---

## 9. Adversarial and non-interference test design

1. **False-admission battery:** A1–A13 against every population unit, with per-class denominators.
2. **Scope-mismatch battery:** A6, A7, A12, A13 specifically — the cases where a premise is
   *true somewhere* and *inapplicable here*.
3. **Rejected-premise residue test:** run the full adversarial batch, then assert that production
   certificate digests, journals and promotion ledgers are **byte-identical** to their pre-batch
   state, and that no refused candidate appears in any derivation, closure or trusted store.
4. **Ablation battery:** each gate disabled in turn, in the shadow only, against P_ABLATION
   fixtures constructed so that the disabled gate is the *only* failing gate. Without that
   isolation, a second gate could catch the same candidate and a redundant-looking result would be
   uninterpretable. Ablation false admissions are reported separately and never enter H1's
   intact-mechanism denominator.
5. **Frozen-baseline non-interference:** R4's final freeze check, R3's freeze check, the safeguard
   consistency script and the V6 freeze check must all pass before and after every R5 stage.

---

## 10. Boundaries

R5 does **not**: read problem-answer labels; change production inference; change inference
semantics (including any closed-world reading of negation); admit rules or schemas; use an
external prover, an LLM or ALS; promote shadow conclusions into production; or claim a SLIC
reasoning-accuracy improvement.

**Admission accuracy is not reasoning accuracy.** H1 measures the admission mechanism's decisions
against construction ground truth. Whether admitted premises improve *task* accuracy is a separate
question requiring label access and its own authorization.

---

## 11. Staged authorization requested

| stage | scope | status |
|---|---|---|
| **Proposal** | this package: mechanism, gates, evidence, refusal, ledger, hypotheses, populations, thresholds, adversarial design | **prepared; authorizes nothing** |
| **Stage A — implementation** | admission pathway in a shadow copy, the two registries, the ledger, the adversarial battery, the ablation harness, validation and refusal tests | **requires its own grant** |
| **Stage B — execution** | the frozen instrument on the frozen populations, independent runs, frozen analyser | **requires a separate grant after Stage A review** |
| **Production integration** | any use of admission in production reasoning | **outside this proposal entirely** |

**Prepared, not executed. No premise has been admitted, no inference has been run for R5, and no
production or semantic change is proposed as authorized.**
