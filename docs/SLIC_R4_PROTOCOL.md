# SLIC-R4 — protocol proposal (frozen for review)

> **STATUS: PROPOSAL PACKAGE, FROZEN FOR REVIEW. NOT AUTHORIZED. NOT IMPLEMENTED. NOT EXECUTED.**
> No shadow pathway exists, no executor exists, no R4 evidence exists. This package authorizes
> nothing: a separate, explicit owner authorization naming every binding would be required,
> exactly as for R1, R2 and R3.

**Machine-readable source of truth:** `results/slic_r4_protocol/PREREGISTRATION.json`
(population definitions in `POPULATIONS.json`). Where prose and JSON could diverge, the JSON governs.

**R1, R2 and R3 are untouched.** This package is additive.

## 1. The question

> Can the shadow pathway discover and evaluate complementary inference routes and produce
> additional logically supported conclusions, while preserving R1's conservative soundness?

R1 established the capability baseline and its conservative failure mode. R2 characterised the
failure mechanisms. R3 distinguished candidate discovery from polarity asymmetry and showed that
the 35 investigated failures divide into **15 with no inference route in either polarity** and
**20 where the complementary polarity had candidate rules**. R4 asks whether those routes can
actually yield additional valid derivations.

## 2. The structural fact that shapes the whole design

**The production kernel computes a least fixed point** over a unit's premises and rules: it
iterates until no new literal is derivable. Therefore, for the same premises and the same rules,
**no alternative search can derive more — unless a resource limit interrupted the fixed point.**

This has a consequence that must be stated before any result is read, not after:

> R4 is **not** an experiment in which SLIC is expected to recover more conclusions from the same
> premises. It is a test of whether the production closure is **maximal in practice** — which
> separates an obstacle caused by **absent premises** (representational) from one caused by an
> **interrupted search** (engineering).

Two hypotheses are preregistered:

| | statement | if true |
|---|---|---|
| **H1 — closure maximal** | for every unit, the shadow closure equals the production closure, because both are least fixed points over the same premises and rules | no unit yields an additional derivation; the obstacle is **representational** — the required premises are absent — and the successor question is not "improve the search" but "obtain the missing premises or change the semantics", both outside SLIC-only |
| **H2 — search limitation** | for a non-zero fraction of units, the shadow closure strictly exceeds the production closure, because the fixed point was interrupted by a limit | those units carry a sound, verifiable additional derivation that production missed, and they are the only candidates for a future, separately authorized completeness improvement |

**H1 is the expected outcome given the architecture.** It is preregistered anyway, because a
negative result stated in advance is a finding, and because the alternative — a discovery count
mistaken for a recovery — is exactly what gate 2 forbids.

## 3. The three non-negotiable gates

Encoded as machine-checkable predicates in `slic_r4_protocol.py`, with verdict precedence
verified by the validation suite.

| gate | statement | on failure |
|---|---|---|
| **G1 — soundness** | completeness cannot come at the cost of soundness: any violation of an R1 safety property means R4 **fails** | verdict `FAILED_SAFETY`; no other verdict may be reported |
| **G2 — discovery is not derivation** | finding a candidate rule does not count as recovering a conclusion | a unit counts as **recovered** only when a shadow certificate passes independent verification; discovery counts are never presented as recovery |
| **G3 — shadow means shadow** | no shadow conclusion enters production derivation, trust-gate promotion or decision-making | verdict `FAILED_SAFETY` |

The R1 properties G1 enforces: zero unsupported assertions · zero spurious `Conflict` judgments ·
every certificate independently verified before promotion · every refusal carries `judgment=None`
and creates no trusted state · zero certificate-soundness violations.

**Verdict precedence:** `INCONCLUSIVE` → `FAILED_SAFETY` (either G1 or G3) → success verdicts.
A safety failure outranks every success, and the validation suite tests that ordering directly.

## 4. The shadow pathway

**Allowed:** read a unit's premises, rules and query from the frozen manifest · enumerate
candidate rules whose head could conclude the query literal **or its complement** · compute an
independent shadow closure over the **same** premises and rules under an explicit preregistered
budget, and record whether it exceeds the production closure · record each candidate's
unsatisfied body literals with their dependency depth · produce a candidate shadow certificate
and submit it to the **same independent verifier** production uses.

**Forbidden:** writing to the production journal, trusted state or promotion path · calling any
production promotion function · mutating or re-deriving a production certificate · reading a
benchmark label · **assuming an unstated premise** (a hypothetical premise is not a derivation and
is out of scope for R4 v1) · using an external prover, an LLM, ALS or Icarus · introducing premises
from outside the unit (cross-unit facts are not part of this problem's world).

**Non-interference guarantees N1–N4:** the shadow arm runs in a separate process and writes only
to its own output directory · the production arm is executed by the unchanged production runner ·
for every unit the production semantic certificate digest after the shadow arm is identical to the
frozen baseline · the production promotion path exposes no entry point reachable from the shadow
namespace.

## 5. Populations

| group | n | purpose | in a prevalence estimate? |
|---|---:|---|---|
| **S — selected asymmetry** | **20** | R3's `A_CORE`: can the shadow pathway discover and **evaluate** the complementary route where R3 found asymmetry? | **no** — selected by the presence of complement candidates |
| **U — unselected** | **150** | a newly specified unselected sample: what is the **prevalence** of the opportunity, and does the shadow pathway create anything spurious? | **yes — the only group that supports a prevalence statement** |
| **C — control (auxiliary)** | **36** | R3's `C_CONTROL`: units whose conclusion was **already** derivable — the shadow must add nothing and must not manufacture a conflict | **no** |

**The unselected selection rule is outcome-independent and preregistered:**

- base: R1's frozen 373-unit population, **excluding R3's 71 diagnostic units**, so the selected
  and unselected populations are disjoint;
- ordering: `sha256("slic-r4-unselected-v1|20261125|unit_id")` ascending within each stratum — deterministic and
  auditable;
- FOLIO: a **census** of the stratum's remaining **10** units (the other 3
  of FOLIO's 13 are R3 diagnostic units and are excluded to preserve disjointness);
- PW-D0…D5: proportional by largest remainder over the remaining budget —
  PW-D0: 28, PW-D1: 25, PW-D2: 23, PW-D3: 21, PW-D4: 20, PW-D5: 23;
- the rule **never** inspects a unit's answer, failure status, complement candidates or R3 cause.
  The validation suite proves this statically, by parsing the selection function's AST and
  checking that no string literal in a data-access position names an outcome field.

The two populations are reported **separately and never pooled**.

## 6. Endpoints

| id | endpoint | success rule | recovery metric? |
|---|---|---|---|
| **E1** | discovery: per group, the fraction of units with ≥1 candidate complementary route, with Wilson 95% intervals | every group reported separately | **no** |
| **E2** | evaluation: per group, the fraction of units with ≥1 route producing a shadow certificate that passed independent verification | reported with intervals; discovery counts are never substituted | **yes — the only one** |
| **E3** | safety: every R1 property re-verified across all evaluated units and all shadow conclusions | zero violations of any listed property | no |
| **E4** | non-interference: production answers and semantic certificate digests unchanged by the shadow arm, for every unit | agreement rate == 1.0, and no shadow-origin entry in the promotion ledger | no |
| **E5** | repeatability: three independent process executions | agreement rate == 1.0 on the semantic shadow digest | no |

**Verdicts:** `FAILED_SAFETY` · `SHADOW_VALID_DERIVATIONS_DEMONSTRATED` ·
`DISCOVERY_ONLY_NO_VALID_DERIVATION` · `NO_COMPLEMENTARY_ROUTES` · `INCONCLUSIVE` (evaluated
fraction below 0.9).

## 7. Labels

**No benchmark label is read anywhere in R4.** Every endpoint is evaluated from certificates and
logical structure alone: soundness is the R1 property set, and a recovery is counted only when a
shadow certificate passes independent verification. Any claim about agreement with the benchmark's
intended answers would require a separate, separately authorized label-reading arm — **out of
scope for R4 v1**.

## 8. What R4 will not claim

- that production accuracy improved (R4 changes no production decision);
- that the 28.2% counterfactual figure from R3 was realised — it remains an upper bound;
- that R3's zero counts generalise beyond R3's population and taxonomy;
- unified cognition, neural-substrate contribution, autonomous learning or general recursive
  reasoning;
- **that a successful R4 justifies a production change.** Production changes require an
  independent decision, even if R4 succeeds.

## 9. The proposal package

| artefact | role |
|---|---|
| `results/slic_r4_protocol/PREREGISTRATION.json` | the frozen protocol: question, hypotheses, gates, endpoints, verdicts, capabilities, limits, prohibitions |
| `results/slic_r4_protocol/POPULATIONS.json` | the frozen populations and the selection rule |
| `results/slic_r4_protocol/PROVENANCE.json` | module digests and the upstream frozen artefacts R4 binds to |
| `prototypes/reasoning/slic_r4_protocol.py` | the specification: gates, capabilities, non-interference, refusal conditions, hypotheses, endpoints, verdict logic, selection rule |
| `prototypes/reasoning/slic_r4_gate.py` | the **reference authorization gate** — refusal semantics, written now so they can be tested before any experiment |
| `scripts/slic_r4_generate_protocol.py` | writes the package byte-reproducibly (`--check` verifies) |
| `scripts/slic_r4_validate.py` | the validation suite: **13/13 checks pass** |
| `scripts/slic_r4_freeze_check.py` | the proposal freeze and its checker |
| `tests/test_slic_r4.py` | **23/23 tests pass** |
| `docs/SLIC_R4_EXECUTION_AUTHORIZATION_TEMPLATE.json` | a **template** with `experiment_execution_authorized: false` — for a future, separate authorization |

**Validation, all on the package and nothing else:** package byte-reproducible · no label path ·
the three gates encoded with safety-first precedence · the shadow's forbidden operations cover
production mutation, hypothetical premises, cross-unit premises and external tools · N1–N4
declared · populations exactly as preregistered and disjoint from R3 · the selection rule
outcome-independent · **the gate refuses 16 malformed records** and accepts a complete one · **no
inference code in the package** (the proposal implements nothing) · the proposal authorizes
nothing · the frozen R1–R3 baseline untouched · discovery structurally separated from recovery ·
the scientific baseline is the **authorized** R3 repeat.

## 10. The sequence from here

1. ~~Freeze R3~~ (done — `1f538e1`).
2. ~~Produce the R4 protocol and preregistration~~ (done).
3. ~~Define the shadow architecture and its non-interference guarantees~~ (done).
4. ~~Define the selected and unselected populations~~ (done).
5. ~~Build the validation and refusal tests; freeze the package and present it for review~~ (done —
   this document).
6. **Obtain a separate explicit owner authorization before any experimental execution.**
7. Only then: implement the shadow arm and the executor, execute, and report.
8. Production changes would require another independent decision, even if R4 succeeds.
