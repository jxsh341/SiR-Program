# SLIC-R5 — proposal review report

> **PROPOSAL ONLY. This package authorizes nothing.** Stage A (implementation) requires its own
> explicit grant; Stage B (execution) requires a separate grant after the Stage A review.

**Package:** `docs/SLIC_R5_PROPOSAL.md` + `prototypes/reasoning/slic_r5_protocol.py` +
`scripts/slic_r5_generate_protocol.py` + `scripts/slic_r5_freeze_check.py` +
`results/slic_r5_protocol/{PREREGISTRATION,POPULATIONS,PROVENANCE}.json` +
`docs/SLIC_R5_STAGE_A_AUTHORIZATION_TEMPLATE.json`
**Freeze:** `results/slic_r5_freeze/FREEZE_MANIFEST.json` — 8 artefacts, re-verifiable with
`python scripts/slic_r5_freeze_check.py --check`.

---

## 1. The central design decision, and why it is not bookkeeping

A proposal that attached trust metadata to premises would test bookkeeping. R5 is built so that
**applicability ground truth is known by construction rather than by reading labels**:

> **Withhold facts from an intact SLIC unit, then require the mechanism to re-admit exactly the
> premises that legitimately belong to that unit, and refuse everything else.**

For an intact unit `U` with facts `F` and a **frozen verified production closure** from R4's
evidence, R5 constructs `U− = U \ W`. `U−` reproduces exactly the condition R4 diagnosed:
premises that are required are absent. The withheld facts are *applicable by construction*; every
adversarial candidate is *inapplicable by construction*.

Because the construction decides applicability, **false admissions and false refusals are directly
measurable**. This is an **admission ground truth, not a problem-answer label** — no label is read,
and no claim about reasoning accuracy is made.

**Recovery is measured against R4's frozen certificates, not against labels:** after admission, the
closure of `U−` plus the admitted premises is compared with the intact unit's frozen verified
closure. Closure equivalence is the recovery criterion, and every re-derived conclusion must still
pass independent certificate verification.

**Stated limitation, in the proposal and in the preregistration:** because candidates and their
applicability ground truth are constructed from SLIC's own units, R5 tests **the admission
machinery and its soundness**, not the real-world availability of trustworthy knowledge.

## 2. The four gates, as independently evidenced mechanisms

| gate | claim | evidence | refusal condition |
|---|---|---|---|
| **G1 provenance** | traceable origin, unaltered content | recomputed content digest; origin resolved in the context registry; origin record verified against the registry's digest chain; source registered | origin missing, altered or unverifiable |
| **G2 reliability** | the source's trustworthiness is *measured* | calibration sample; Wilson lower bound; preregistered `N_MIN=100`, `R_MIN=0.95` | calibration unsupported or below the threshold |
| **G3 applicability** | the premise's referents are the target's referents and it bears on the target | a registered, digest-chained **context alignment record**; verified mapping; relevance against the target vocabulary; non-contradiction against the verified closure | applicability cannot be established |
| **G4 scope** | the declared conditions, domain and granularity cover the target | the scope declaration checked against registry target metadata; granularity and overreach checks | scope mismatch, ambiguity or insufficient coverage |

**Reliability is necessary and never sufficient.** Adversarial class **A6** — a maximally reliable
source emitting an out-of-scope premise — must still be refused. No gate may substitute for
another.

**Applicability is a claim requiring justification, not metadata.** This is the mechanism's central
asymmetry: it requires a *registered* alignment record, and a candidate that supplies its own
mapping is refused (`APPLICABILITY_CANDIDATE_SUPPLIED_EVIDENCE`). Otherwise the mechanism would be
trusting the thing it is supposed to be checking.

## 3. Two design corrections made during specification

Both were caught by making the thresholds and the ablation design concrete — **before** any
implementation or evidence, which is exactly when they are cheap to fix.

**(a) The reliability threshold was unattainable as first drafted.** `N_MIN = 30` with `R_MIN =
0.95` would have rejected *every* source, including a perfect one: 30/30 yields a Wilson lower
bound of **0.886487**. Corrected to `N_MIN = 100`: 100/100 gives **0.963007** (passes), 99/100 gives
**0.945514** (fails). The thresholds are now jointly realizable and frozen, not tunable after
seeing experimental evidence.

**(b) The ablation design was uninterpretable as first drafted.** Disabling one gate while the
adversarial pool still contained candidates that several gates would catch cannot show that the
disabled gate was necessary — a second gate could mask its absence. R5 therefore adds a separate
**P_ABLATION** population of constructed fixtures in which **exactly one gate fails and the other
three pass**. A gate whose removal changes nothing is reported as **not doing work on this fixture
set**, not quietly kept.

Both corrections are recorded in the proposal, the preregistration and the freeze.

## 4. Scope decisions taken, and why

| decision | ruling | reason |
|---|---|---|
| ground facts only | variables, quantifiers and implications refused | admitting rules would change the rule set that determines the fixed point R4 measured |
| no closed-world reasoning | absence is never evidence for negation | it would be an unannounced change of inference semantics |
| explicit negative literals | admissible with the same four-gate evidence | a negative premise is a premise, not a default |
| no candidate-supplied evidence | a candidate's own applicability/scope/reliability assertions are inadmissible | otherwise the mechanism trusts what it must check |
| conflict at admission | refused rather than admitted to create a conflict | admission is about trustworthy premises, not about manufacturing conflicts |

## 5. Populations, arms and the denominators

| arm | construction | purpose |
|---|---|---|
| **P_INTACT** | the 206 R4 source units, unmodified, zero candidates | control: admission must change nothing |
| **P_WITHHELD** | each unit with a deterministic seeded withholding | the R4 knowledge limitation under control |
| **P_ADVERSARIAL** | the candidate classes, nested under P_WITHHELD | false-admission and residue measurement |
| **P_ABLATION** | Stage A fixtures with exactly one failing gate | gate necessity; never in H1's denominator |

P_INTACT and P_WITHHELD are **arms over the same 206 units**, not disjoint populations. The
withholding rule is frozen (seed `slic-r5-v1`, `|W| = max(1, ceil(0.25·|F|))`, seeded digest order);
the **fact-level materialization is Stage A work**, behind its own grant, and the withheld digests
are digest-bound there.

**Load-bearing status is determined at execution, not assumed now.** Units whose closure does not
shrink under withholding form the **non-load-bearing control arm**, and the split is reported
rather than hidden.

A candidate class that cannot be constructed for a unit is marked `NOT_CONSTRUCTIBLE` with a reason
and excluded **only** from that class's denominator — never silently omitted.

## 6. Hypotheses, thresholds and verdict logic

| hypothesis | preregistered criterion |
|---|---|
| **H1 selective admission** | **false admissions = 0** across A1–A13 (zero tolerance: a soundness property, not a rate to trade off); true-admission rate ≥ 0.95 with Wilson lower bound ≥ 0.90 on T1 |
| **H2 sound recovery** | closure equivalence = **100%** on load-bearing withheld units; 0 unsupported assertions; 0 spurious conflicts; 0 refusals carrying a judgment; every recovered conclusion independently verified |
| **H3 non-interference** | agreement **1.0**; production certificate digest, journal and promotion ledger unchanged for every unit; P_INTACT closures byte-identical; **rejected-premise residue = 0** |
| **H4 gate necessity** | ablation on P_ABLATION: disabling any single gate yields **≥ 1 false admission** in fixtures where that gate alone fails |

**Verdict precedence, frozen:** `ADMISSION_UNSAFE` > `EVIDENCE_INVALID` >
`ADMISSION_SOUND_AND_SELECTIVE` > `ADMISSION_INCOMPLETE`, with `GATE_REDUNDANCY_OBSERVED` reported
as an annotation rather than a verdict. Reproducibility is reported separately from endpoint
satisfaction and never used to satisfy an endpoint.

## 7. The refusal and ledger design

Refusal mirrors R1's refusals: **no judgment attached, no mutation of trusted reasoning state, and
a journalled reason.** A refused premise leaves no residue.

The **admission ledger** is append-only and digest-chained, with **one record per candidate, accepted
or refused**, carrying the four gate verdicts separately with their evidence digests. That makes
per-gate independence auditable after the fact. Tested properties: completeness, chain integrity,
per-gate independence, non-interference.

**Auditability requirement, satisfied structurally:** a refused premise changes only the ledger,
never reasoning state — and the rejected-premise residue test asserts exactly that by requiring
byte-identical production certificates, journals and promotion ledgers after the full adversarial
batch.

## 8. Non-interference against the frozen R4 baseline

Seven invariants (N1–N7): the admission arm runs in a separate process with no production write
surface; production runs through the unchanged runner; production semantic certificate digests are
unchanged for every unit; no refused candidate appears in any derivation, closure or trusted store;
**the R4 final freeze check, the R3 freeze check, the safeguard consistency script and the V6 freeze
check pass before and after every R5 stage**; a candidate cannot write to either registry or supply
its own evidence; every candidate produces exactly one ledger record.

## 9. What this package does not do

No inference was run for R5. No fact was materialized. No candidate instance was constructed. No
label was read. No admission pathway, executor or analyser exists — **the freeze checker actively
fails if any appears.** No production or inference-semantics change is proposed as authorized, and
no successor experiment is authorized by this package.

## 10. What is requested

A **Stage A implementation grant**: the shadow admission pathway, the two registries, the ledger, the
adversarial battery, the ablation harness, the validation and refusal tests, and the withheld-
population materialization — with the frozen package as the binding baseline and a frozen
implementation package to follow for review. Stage B execution is a separate decision after that
review.
