# SLIC-R4 — final report and closure

> **R4 IS CLOSED.** This is the completed experimental baseline (`fbd1ae1`), accepted subject to
> the reported freeze and safeguard checks. **No production change is authorized, no label was
> read, no shadow conclusion was promoted, and no accuracy claim is made.**

## The finding

**H1 is supported; H2 is not supported.** Within the specified rule set, premises, inference
semantics and execution assumptions, **production reaches its specified least fixed point**. The
investigated completeness obstacles are **not** explained by interrupted search.

Three independent lines of evidence converge, in three independently analysed runs:

| evidence | result | implication |
|---|---:|---|
| relaxed-budget forward closure | **0** additional literals | no demonstrated resource-limited closure |
| independent backward proof search | **0** additional proofs | no demonstrated forward-search incompleteness |
| production execution | **0** resource-limit events | all 206 units completed normally |

**This eliminates one proposed explanation for the R3 completeness obstacles: simply searching
harder.** It does not establish that the represented rules and premises are universally complete.

## The separation between discovery and evaluation

| population | complementary routes discovered | independently verified additional derivations |
|---|---:|---:|
| selected asymmetry (20) | 20/20 (100%, Wilson 83.9–100%) | **0** |
| unselected (150) | 36/150 (24.0%, Wilson 17.9–31.4%) | **0** |
| controls (36) | 32/36 (88.9%, Wilson 74.7–95.6%) | **0** |

The unselected population gives an **operational opportunity prevalence estimate of 24.0%**
(95% Wilson 17.9–31.4%). **That is not a recoverable-answer rate.** The decisive finding is that
discovering a complementary route did not produce an additional valid derivation in any
investigated unit.

R4 therefore independently reinforces R3's characterisation at a broader population level.

## Safety and reproducibility

- **206/206** production units verified before promotion; **0** unsupported assertions; **0**
  spurious conflicts; **0** trusted-state leaks; **0** shadow conclusions promoted; **0**
  shadow-origin promotion-ledger entries; production certificates and journals unchanged.
- **E4 non-interference agreement 1.0**; **E5 repeatability 1.0** (206/206) within every run;
  evaluated fraction 1.0.
- **Reproducibility across the three independent runs:** 206/206 units agree on the production
  semantic certificate digest, the judgment, the shadow route discovery, the additional literals,
  the recovery claim, the backward-only signal and per-unit non-interference.
- The **raw** certificate digest agrees on 62/206, and the difference is **fully
  telemetry-attributable**: 144/144 differing units have a differing telemetry field
  (`elapsed_cpu_seconds`, `peak_memory_bytes`, `certificate_bytes`) — **zero unexplained** — and
  no unit with an identical raw digest has differing telemetry. Semantic reproducibility is intact.

## The scientific position, as recorded

**Established within the evaluated scope:**

- production reaches its specified least fixed point;
- the investigated completeness obstacles are not explained by interrupted search;
- complementary inference routes can be discovered;
- those routes did not yield additional verified derivations;
- shadow execution can preserve the tested production safety properties.

**Not established:**

- accuracy improvement;
- general logical completeness;
- availability of sound additional premises;
- whether alternative inference semantics would improve reasoning safely;
- unified cognitive capability.

> **A closed-world interpretation of negation is not merely an optimization.** It changes
> inference semantics and could introduce unsound conclusions under the existing assumptions. It
> must not be treated as a routine engineering improvement.

## Milestone position at closure

| programme | status |
|---|---|
| SLIC-R1 | completed and frozen |
| SLIC-R2 | completed and frozen |
| SLIC-R3 | completed and frozen |
| SLIC-R4 proposal | frozen |
| SLIC-R4 Stage A | completed and frozen |
| SLIC-R4 Stage B | **executed; H1 supported, H2 not supported** |
| production inference changes | not authorized |
| additional-premise research | new question; **unauthorized** |

## What comes next

**Where could sound additional premises come from?** That is a different question from how SLIC
searches, and it is a separate research proposal — not an extension of R4's experimental claims.
Three candidate sources were noted for it, each of which raises a new problem of whether an
additional premise is actually applicable and trustworthy:

1. **external evidence** — information supplied by an independently verified observation or data
   source;
2. **cross-context evidence** — relevant premises established in another task or context, with
   strict provenance and applicability checks;
3. **learned knowledge** — previously acquired information introduced as premises only when its
   source, validity and scope can be established.

**No such experiment is authorized.**

## The correction history, retained

| event | what it was | how it was handled |
|---|---|---|
| **CORRECTION 1** | the executor's population loader pointed at a path that did not exist | fixed before any measurement; re-validated; re-frozen; a fresh grant obtained |
| **CORRECTION 2** | three defects in the experimental-population path — including an analyser guard that could never fire and a **vacuous** safety check | all corrected before any measurement; the path was made directly testable; the constructed validation was extended from 5 to 8 cases to cover uncovered shapes; re-frozen; a fresh grant obtained |
| **tooling interruption** | the first attempt at run 3 was terminated by the session tooling's 300-second ceiling, **not** by the instrument | the partial directory was **removed** and run 3 was **repeated from scratch** with the frozen instrument; the partial artefacts were discarded, not analysed |
| **implementation freezes** | four successive freezes, each after a correction | **all four retained as historical records** — superseded, not erased |

**R4's achievement is not that SiR became more capable. It is that the limit was located.** The
bottleneck, within the tested scope, is not how hard SLIC searches; it is what SLIC has legitimate
grounds to know.
