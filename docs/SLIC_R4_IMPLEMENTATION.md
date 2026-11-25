# SLIC-R4 — Stage A implementation report (frozen, ready for Stage B review)

**Stage A is complete: the instrument is built, validated and frozen. EXPERIMENTAL EXECUTION IS
NOT AUTHORIZED, and the experimental population has never been run.**

**Implementation freeze:** `results/slic_r4_implementation_freeze/FREEZE_MANIFEST.json`,
sha256 `cb38c0df5a088ea3bef81da7fb85c4e7c415fa7b872ee58377b07d72bd3b948c` (23 artefacts across 5 sections). Re-verify with
`python scripts/slic_r4_implementation_freeze_check.py --check`.

## 1. What the instrument is

**Two independent shadow arms**, neither of which touches production state:

| arm | method | what it detects |
|---|---|---|
| **A — relaxed budget** | the **unchanged** production pipeline re-run with a preregistered, relaxed budget | production's fixed point was **interrupted by a limit** (H2) |
| **B — backward proof search** | the shadow grounds the unit's rules **itself** and searches **backward** from the target for a proof, never consulting production's closure | the forward engine is **incomplete** — a proof exists that the forward closure lacks (the stronger H2) |

Arm B is a genuinely different search strategy, not a re-run with different numbers: it does its
own grounding, so a grounding bug — one of the failure modes it exists to detect — cannot hide.

**The shadow's outputs:** candidate routes for the query and its complement; each route's
unsatisfied body literals with their dependency depth; whether a backward proof exists; the
literals the relaxed arm derives beyond production's closure; and a recovery claim that is
made **only** when the relaxed certificate passed independent verification.

## 2. The authorization boundary — enforced, not documented

Under the Stage A grant (`authorization/slic_r4_implementation_2026-11-25.json`, which carries
`experimental_execution_authorized: false`):

```
$ slic_r4_executor.py --population experimental --authorization <stage A> ...
REFUSED experimental_population_not_authorized: this grant authorizes IMPLEMENTATION only;
experimental execution requires a separate Stage B authorization binding the implementation digests
```

**No output directory is created**, and the repeat-pass **worker** refuses it too — each worker
verifies the authorization on its own authority (the R3 INC-5 discipline). The freeze checker
re-runs this refusal on every `--check`, so the boundary cannot be quietly removed.

The experimental population's 206 units were **materialised but never executed**: the inert
manifest `results/slic_r4_implementation/experimental_unit_manifest.json` was rebuilt from R1's
label-free encoded sources, with every unit's problem digest checked against the frozen R4
`POPULATIONS.json`.

## 3. Validation evidence — 13/13 checks, 14/14 tests, real execution

Five **constructed** cases with known expected behaviour (`VAL-01`…`VAL-05`):

| case | construction | production | shadow |
|---|---|---|---|
| **VAL-01** | derivable query | `True`, closure 2 | no route, nothing added |
| **VAL-02** | negated query, complement derivable | `False` | complement route found, already in the closure |
| **VAL-03** | negated query, complement route **blocked by an absent premise** | `Uncertain` | **route discovered** (1 candidate), **not evaluable**, nothing added — the R3 shape, reproduced |
| **VAL-04** | no candidate rules at all | `Uncertain` | nothing discovered |
| **VAL-05** | a chain deeper than production's budget | **`resource_limit`** at iteration 51 | **61 additional literals**, relaxed certificate **verified**, backward search finds a proof the forward closure lacks |

VAL-05 is the H2 case, and it is the reason the instrument is worth running: production
interrupted its own fixed point, an independent backward search found the proof anyway, and the
relaxed arm's certificate passed the **same independent verifier**. The recovery is claimed only
because that certificate verified.

**Checks (13/13):** Stage A refuses the experimental population · Stage A runs the constructed
population · every constructed case behaves exactly as specified · **non-interference is measured**
(not asserted) · three independent process executions agree · a recovery requires a verified
certificate · **both arms are exercised** · the executor refuses a missing, malformed or
mismatched authorization and an existing output directory · the worker verifies its own
authorization · the instrument has no production write surface · the experimental manifest
matches the frozen populations · no label path exists · the frozen R1–R3 baseline is untouched.

**Non-interference, measured per unit:** the production certificate digest is unchanged after
the shadow arm, the production journal is unchanged, the promotion ledger contains **zero**
shadow-origin entries, and the shadow never wrote production state.

## 4. The authorization boundary between stages

| | Stage A (granted) | Stage B (requested next) |
|---|---|---|
| shadow pathway implementation | **authorized, done** | — |
| separate executor development | **authorized, done** | — |
| validation and refusal tests | **authorized, done** | — |
| non-interference instrumentation | **authorized, done** | — |
| evidence-generation infrastructure | **authorized, done** | — |
| experimental population execution | **NOT authorized — refused, proven** | **to be authorized** |
| label access | **not authorized** | **not authorized** |
| production inference modifications | **not authorized** | **not authorized** |
| promotion of shadow conclusions | **not authorized** | **not authorized** |

## 5. What a Stage B grant would need to bind

The implementation digests, frozen in the manifest above — principally:

| artefact | sha256 |
|---|---|
| `prototypes/reasoning/slic_r4_shadow.py` | `b9c252e67be52a40…` |
| `prototypes/reasoning/slic_r4_executor.py` | `b1dafd08eaeec6e7…` |
| `results/slic_r4_implementation/experimental_unit_manifest.json` | `114b028c091b1258…` |
| `results/slic_r4_protocol/POPULATIONS.json` | `4e4331d9910a610a…` |

plus the frozen proposal package's own bindings. The Stage B record must set
`experimental_execution_authorized: true`; until it does, the executor refuses.

## 6. What Stage A does NOT establish

- **No experimental result exists.** Nothing has been measured on R4's population; the
  instrument's behaviour on constructed cases says nothing about prevalence.
- **No production change**, no label access, no promoted shadow conclusion.
- **The R1–R3 baseline is untouched** — R3's freeze still passes, and the original R3 run's
  authorization status is still `UNRESOLVED`.
- **A successful R4 would still not justify a production change**: that is an independent
  decision, exactly as the owner specified.
