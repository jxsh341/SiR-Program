# M1 Stage 3 — Statistical Analysis Plan (frozen before execution)

## Endpoints

- **Primary:** per-criterion success proportions (A: T2 correct fraction + acquisition success over 8 reps; B: chain completion + perturbation response; C: obstacle success + replan count; D: verified behavioural change; E: resume equivalence). **Secondary:** replan counts, repeated-action counts, readout_hz values, weight hashes, footprints, journal chain validity.
- **Experimental units:** 8 independent substrate acquisitions (substrate claims); 5 env seeds (task claims); 5 twin pairs (resume claims). Repeated retrieval probes are repeated measures on one unit — never pooled as independent samples.

## Inference

- Exact **Clopper–Pearson 95% CIs** for all proportions, implemented exactly (binomial-CDF bisection, stdlib-only) and boundary-tested in validation: CP(8/8) lower = 0.6306 (textbook), CP(5/5) lower = 0.025^0.2 = 0.4782, CP(0/5) upper = 0.5218, containment of the point estimate, rejection of k>n.
- Paired comparisons where twins exist (resume vs uninterrupted: same env seed — paired by seed). Unpaired across independent acquisitions.
- **Multiple comparisons:** the five criteria are separate pre-registered hypotheses, each reported with its own CI; no pooling, no post-hoc method selection, no threshold tuning.
- **Effect sizes:** proportions with CIs (not binary PASS/FAIL alone); for continuous readouts, per-seed post−pre deltas with the frozen threshold as the decision boundary.

## Fixed decision rules

- Acceptance thresholds unchanged from `docs/SIR_M1_ACCEPTANCE_CRITERIA.md` (OD-8: fixed pre-run).
- **Guard events:** any guard firing ⇒ condition FAIL regardless of other metrics (absolute precedence; reported with spike counts). Never overridden by a successful readout (adversarial test enforces).
- **Incomplete repetitions:** excluded with a documented reason; **no replacement, no additional repetitions** (Gate 1 forbids them; a shortfall is reported, not backfilled).
- **Missing data:** a missing artefact = failed condition; nothing imputed.
- **Control discrimination:** a negative control that passes ⇒ INCONCLUSIVE for that mechanism (not a pass).

## Interpretation boundaries

Component-level success, end-to-end success, control discrimination, reproducibility, and generalization are reported as **separate** claims. Narrow-regime success (GNG521-class, one readout, one task family) is never generalized to broad capability.
