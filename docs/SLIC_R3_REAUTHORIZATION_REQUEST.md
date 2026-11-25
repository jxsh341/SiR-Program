# SLIC-R3 — request for a FRESH authorization (repeat run under the corrected executor)

**Status: PREPARED, NOT EXECUTED, NOT AUTHORIZED.** The owner has already decided (2026-11-25):
the INC-6 executor re-bind is **not ratified**, this execution is retained as an
**authorization-unresolved diagnostic**, and the **strict path** is preferred — a fresh
authorization for the corrected executor, then a repeat of the experiment.

## Why a repeat rather than a ratification

The original grant named `executor_sha256 519e2ce7…`; the instrument that actually ran was
`4f6e99cb…` after the INC-6 crash fix. The owner's reasoning — *semantic equivalence is not
authorization equivalence* — stands, and the strict path resolves it without argument: the repeat
is executed by an instrument the grant names, so no ratification of the old run is needed.

**No implementation cycle is proposed.** The executor is already corrected and is **not** to be
changed again. The preregistration, the unit manifest, the mechanism vocabulary, the population
and the endpoints are all **unchanged** from the original authorization. The repeat differs only
in *which instrument executes it* and *where its evidence lands*.

## What the owner is being asked to authorize

| | |
|---|---|
| experiment | SLIC-R3, protocol `slic-r3-v1` (unchanged) |
| preregistration | `a9e537ec63531364…` (unchanged) |
| unit manifest | `78be0b49a278367f…` (unchanged) |
| population | **71 units** — A_CORE 20, B_CONTRAST 15, C_CONTROL 36 (unchanged) |
| mechanism vocabulary | `NO_INFERENCE_ROUTE` · `RULE_BODIES_UNSATISFIED` · `POLARITY_ASYMMETRY` · `CHAIN_CONSTRUCTION` · `DERIVED` (unchanged) |
| executor | `4f6e99cb59d0a032…` — **the corrected executor, unchanged since INC-6** |
| harness / polarity / R2 diagnostics | `1cd2a65802b71a67…` / `9dec3ce62aea00f9…` / `286671ce0f0ce9eb…` (unchanged) |
| endpoints | Q1–Q7 (unchanged), including Q4 non-interference and Q7 Group C exact agreement |
| output | **a new directory** `results/slic_r3_run_authorized/` — the first run's evidence is retained untouched |
| labels / external tools | none read; no external prover; no LLM |
| production mechanism | **not modified** — Q4 proves it again on the repeat |

## The grant the owner would give

A record with `experiment_execution_authorized: true`, `approver: owner`, a creation timestamp,
and every digest above — i.e. the file `docs/SLIC_R3_REAUTHORIZATION_TEMPLATE_2026-11-25.json`
with the flag set and the fields completed. The template already carries the correct digests;
only the owner's fields are missing.

## What happens when it is granted

1. Copy the template to `authorization/slic_r3_reauthorization_2026-11-25.json`, set the flag,
   sign, and bind it to the digests above.
2. Re-verify every bound digest immediately before execution; **STOP** on any change.
3. Execute the complete 71-unit population into `results/slic_r3_run_authorized/` with three
   independent process executions, each worker verifying the authorization itself.
4. Analyse that run's own evidence and report **its** endpoints, on its own evidence.
5. Report the repeat's agreement with the first run as a reproducibility observation about R3
   itself — not as a substitute for the repeat's own evidence.
6. Commit the repeat's evidence separately from this preparation history.

## What a repeat will and will not establish

It will establish that the SLIC-R3 characterisation is **authorized**, produced by the
instrument the grant names, with every endpoint evaluated on its own evidence.

It will not change the scientific reading of R3, which is already known and is recorded in the
first run's report: the 35 investigated failures divide into **candidate discovery (15)** and
**polarity asymmetry (20)**, with **zero** rule-satisfaction cases and **zero**
chain-construction defects; the corrected R2 figure of **20 of 35** is independently confirmed;
the counterfactual remains a **diagnostic upper bound**, not a demonstrated accuracy improvement;
and **no production modification is justified yet**.

The successor scientific question — *can SLIC discover and evaluate complementary inference
routes without sacrificing the conservative soundness demonstrated in R1?* — remains **open and
unauthorized**. It is the foundation of a possible R4, and nothing in this package authorizes it.
