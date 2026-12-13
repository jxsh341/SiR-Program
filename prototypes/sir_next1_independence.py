"""NEXT-1 — **THE D3 AND D5 GENERATION SIDE.****

**THIS MODULE IS **THE GENERATOR**, **AND THE CHECKER FOR **THE SAME THINGS
**LIVES IN `sir_next1_independence_checks.py`, **WHICH MUST NOT IMPORT **THIS
MODULE.**** **THE REASON IS THE REVIEWer's: **"THE KEY DISTINCTION IS BETWEEN
VERIFYING **THE GENERATOR** AND VERIFYING **WHAT **THE EXPERIMENT ACTUALLY
USED.****"**** **A CHECKER THAT CALLS **THE GENERATOR** CANNOT DISTINGUISH **A
WORKING GENERATOR** FROM **A GENERATOR AND **A CHECKER THAT SHARE **THE SAME
BUG** — **SO THE SEPARATION IS STRUCTURAL, NOT A CONVENTION, **AND
`tests/test_sir_next1_independence.py` **ASSERTS IT.**

---

## D3 — the identity-dissociation mapping

**THE REVIEWER's SETTLED DECISION (2026-12-12, R2):**

> "My D3 decision: **mapping regenerated deterministically per seed, with the
> mapping held fixed across all matched conditions for that seed.** The published
> master seed must determine the per-seed mappings. The checker must
> independently reconstruct the realised table from raw trial records and fail
> closed on any discrepancy.
> This avoids reusing one identical identity assignment across all seeds while
> preserving matched comparisons within a seed."

**SO, EXACTLY:**

1. **THE MAPPING IS **A FUNCTION OF `(the_master_seed, the_seed, the_cue_block)`
   **ONLY** — **SO IT IS **THE SAME** FOR EVERY MATCHED CONDITION OF THAT SEED
   (THE C3 DISSOCIATION ARM AND THE C1 DISSOCIATION FLOOR ARE MATCHED BY SEED,
   **AND THEY MUST SEE **THE SAME MAPPING**, **OR THEIR CONTRAST IS NOT **A
   MATCHED COMPARISON).**
2. **THE MASTER SEED IS **THE OWNER's TO PUBLISH (D4)** — **SO IT IS **A
   PARAMETER**, **NOT **A CONSTANT HERE**, **AND **THE PUBLICATION IS **AN OWNER
   DECISION THAT **THE BUILDER CANNOT MAKE.****
3. **THE ASSIGNMENT WITHIN **A CUE BLOCK** IS **A DETERMINISTIC, SEEDED ROTATION
   OVER THE IDENTITY SET** — **THE PROTOCOL's OWN WORDING** ("**THE VISIBLE
   IDENTITY IS ASSIGNED BY A DETERMINISTIC, SEEDED ROTATION OVER THE IDENTITY SET
   WITHIN EACH CUE BLOCK**").

---

## THE BALANCE CONSTRAINT, **AND WHY **THE IDENTITY SET's SIZE IS **A
## DECISION, NOT A CONSTANT**

**THE PROTOCOL's F5 ACCEPTANCE CRITERION:** "**WITHIN EACH TRUE CUE, **THE
VISIBLE IDENTITY IS UNIFORM OVER THE IDENTITY SET**, **SO EACH CELL's COUNT MUST
EQUAL **THE BALANCED VALUE** EXACTLY. […] **THE PERMITTED DEVIATION IS **ZERO**.****"

**SO **THE CRITERION IS SATISFIABLE **ONLY** WHEN **THE CUE BLOCK's TRIAL COUNT
IS DIVISIBLE BY **THE IDENTITY SET's SIZE `k`** — **AND THAT IS **A PROPERTY OF
**THE TASK STREAM**, **NOT **OF **THE MAPPING.** **THE MEASUREMENT, ON **THE
REAL TASK STREAM (`build_task`, 60 SEQUENCES x 15 EPISODES PER SEED):**

| `k` | the divisibility | the seeds that cannot satisfy the criterion |
|---|---|---|
| **2** | **EVERY CUE BLOCK's TRIAL COUNT MUST BE EVEN** — **AND A BLOCK IS `15 x n_SEQUENCES`, **SO `n_SEQUENCES` MUST BE EVEN** | **14 OF 24 SEEDS** (2, 4, 6, 7, 8, 9, 12, 15, 17, 18, 19, 21, 22, 23) |
| **3** | **EVERY CUE BLOCK's TRIAL COUNT IS `15 x n`, **AND **3 DIVIDES 15** — **SO **THE CRITERION IS SATISFIED FOR **EVERY SEED** | **NONE** |
| **5** | **EVERY CUE BLOCK's TRIAL COUNT IS `15 x n`, **AND **5 DIVIDES 15** | **NONE** |

**THIS IS **A REPORTED MEASUREMENT, NOT AN ARGUMENT** — **AND IT IS **THE
REASON `k` IS **A PARAMETER** OF THIS MODULE AND **A DECISION FOR THE OWNER AND
THE REVIEWER**, **NOT **A CONSTANT.** **THE REVIEWER's R2 RULING SETTLED **HOW
THE MAPPING IS GENERATED AND HOW IT IS CHECKED** — **IT DID NOT SETTLE **THE
IDENTITY SET's SIZE, **AND **THE SIZE DECIDES WHETHER **THE PREREGISTERED
CONDITION CAN RUN AT ALL FOR MOST SEEDS.**

---

## D5 — the outcome-blind drive derivation

**THE REVIEWER's SETTLED DECISION (2026-12-12, R2):**

> "My D5 decision: **the drive derivation must use a cue-specific magnitude
> established independently of the outcome labels being tested. The derivation
> must be deterministic, and the same cue must produce bit-identical drive
> values across outcome classes.**
> The independent test must: 1. reconstruct the drive from its recorded inputs;
> 2. verify that the input provenance excludes outcome-conditioned values;
> 3. compare the realised drives across outcome classes; 4. prevent dispatch if
> any condition fails.
> The current criterion is not sufficient until that provenance requirement is
> explicit."

**THE HARNESS's OWN DEFECT, WHICH **THIS MAKES EXPLICIT**: **THE REAL DRIVER's
`_drive()` SETS **THE OUTCOME POPULATION's AMPLITUDE** TO `1.0` FOR SUGAR AND
`0.5` FOR BITTER — **SO **THE DRIVE's MAGNITUDE **IS **A LABEL PROXY**, **AND
**THE PROTOCOL's F6 **IS** THE CONDITION THAT REMOVES IT.**** **THE OUTCOME-BLIND
DERIVATION REPLACES **THE OUTCOME-CONDITIONED AMPLITUDE** WITH **A CUE-SPECIFIC
MAGNITUDE** WHOSE PROVENANCE **EXCLUDES **THE OUTCOME LABELS.**

**THE MAGNITUDE's SOURCE IS **A PARAMETER** FOR **THE SAME REASON `k` IS: **THE
REVIEWER SETTLED **THE PROVENANCE REQUIREMENT**, **NOT** **WHICH
OUTCOME-INDEPENDENT QUANTITY SUPPLIES **THE MAGNITUDE.** **THE DEFAULT IS **THE
CUE POPULATION's OWN DRIVE AMPLITUDE** — **WHICH IS **OUTCOME-INDEPENDENT **BY
CONSTRUCTION**, **BECAUSE **THE CUE'S AMPLITUDE IS **SET **BEFORE **THE OUTCOME
IS KNOWN** — **AND **THE SOURCE AND **ITS PROVENANCE ARE RECORDED **SO **THE
CHECKER CAN VERIFY **THE PROVENANCE CLAIM RATHER THAN TRUST IT.**
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, Mapping, Sequence

#: THE GENERATOR's SCHEMA. THE CHECKER NEVER READS THIS — IT IS HERE SO **THE
#: GENERATED ARTEFACTS** ARE SELF-DESCRIBING.
THE_GENERATOR_SCHEMA = "sir-next1-d3-d5-generator-v1"

#: THE IDENTITY SET **THE VISIBLE IDENTITY** IS DRAWN FROM.
#:
#: **THE REVIEWER's RULING (2026-12-12, R2): "**MY RULING IS `k = 5`**. […] `k=2`
#: […] **SHOULD BE EXCLUDED**: **A DESIGN THAT PREDICTABLY MAKES 14 OF 24 SEEDS
#: UNEXECUTABLE IS NOT ACCEPTABLE WHEN FEASIBLE ALTERNATIVES EXIST.**"**
#:
#: **SO **THE IDENTITY SET HOLDS **FIVE** LABELS — **AND **THE LABELS ARE
#: **DELIBERATELY **NOT** THE TRUE CUE's LABELS ("A", "B"), **BECAUSE **THE
#: VISIBLE IDENTITY **IS **THE ALS's OWN VIEW OF **THE STIMULUS**, **AND **A
#: DISSOCIATION OVER **THE TRUE CUE's OWN VOCABULARY** WOULD BE **A DIFFERENT
#: (AND WEAKER) MANIPULATION** THAN **A DISSOCIATION OVER **A DISJOINT
#: VOCABULARY.**
#:
#: **AND `k` IS STILL **A PARAMETER** OF `generate_dissociation_mapping` — **NOT
#: **A CONSTANT INSIDE **THE FUNCTION** — **SO **THE MEASUREMENT **IS
#: REPRODUCIBLE **AND **THE RULING IS **A BINDING AT **THE CALL SITE**, **WHERE
#: **THE PROTOCOL's IDENTITY SET **AND** ITS MAPPING ARE **DECLARED.**
THE_DEFAULT_IDENTITY_SET: tuple[str, ...] = ("I0", "I1", "I2", "I3", "I4")

#: THE IDENTITY SET's SIZE, **AS RULED**. **THE REVIEWER's RULING IS **k = 5.**
THE_RULED_IDENTITY_SET_SIZE: int = 5

#: **THE MAPPING FROM **A VISIBLE IDENTITY **TO **THE ALS's OWN CUE FEATURE
#: COLUMN.**** **THE ALS's `cue_feature_dim` IS **8**, **SO **FIVE OF **ITS EIGHT
#: CUE COLUMNS CARRY **THE VISIBLE IDENTITY **AND** **THE RESERVED COLUMNS (THE
#: SUBSTRATE's CHANNEL) ARE **UNTOUCHED** — **THE CHANNEL's COLUMN PLACEMENT IS
#: **THE SAME IN **EVERY CONDITION.**
THE_IDENTITY_TO_ALS_COLUMN: Mapping[str, int] = {
    "I0": 0, "I1": 1, "I2": 2, "I3": 3, "I4": 4,
}


class DissociationConstructionError(RuntimeError):
    """**THE CUE BLOCK CANNOT BE PARTITIONED EXACTLY INTO **THE IDENTITY SET —
    **SO **THE UNIT IS **NOT CONSTRUCTED AND **NOT DISPATCHED.****

    **THIS IS **THE FAIL-CLOSED PATH OF **THE GENERATION SIDE.**** **THE
    CHECKER HAS **ITS OWN, INDEPENDENT** DETECTION OF **THE SAME CONDITION** —
    **BECAUSE **THE REVIEWER's REQUIREMENT IS THAT **THE CHECKER MUST NOT
    DEPEND ON **THE GENERATOR.**"""
    def __init__(self, the_cue: str, the_trials: int, the_k: int) -> None:
        super().__init__(
            f"the cue block for {the_cue!r} holds {the_trials} trials, which is not "
            f"divisible by the identity set's size {the_k}, so the block cannot be "
            f"partitioned into exactly equal cells and the zero-deviation criterion "
            f"cannot be satisfied")
        self.the_cue = the_cue
        self.the_trials = the_trials
        self.the_k = the_k


def _the_offset(the_master_seed: int, the_seed: int, the_cue: str, the_k: int) -> int:
    """**THE SEEDED ROTATION's OFFSET FOR **A CUE BLOCK.****

    **`blake2b` IS STABLE ACROSS PROCESSES, PLATFORMS AND RELEASES** — **AND
    `hash()` IS NOT** (THE HARNESS's OWN `build_task` CARRYED **A BUG** FOR
    EXACTLY THIS REASON, **AND THE COMMENT THERE SAYS SO**), **SO **THIS USES
    `blake2b` AND NOT `hash()`.**
    """
    the_material = f"{the_master_seed}:{the_seed}:{the_cue}".encode("utf-8")
    the_digest = hashlib.blake2b(the_material, digest_size=8).digest()
    return int.from_bytes(the_digest, "big") % the_k


def generate_dissociation_mapping(
    the_master_seed: int,
    the_seed: int,
    the_true_cue_blocks: Mapping[str, Sequence[int]],
    the_identity_set: Sequence[str] = THE_DEFAULT_IDENTITY_SET,
) -> Dict[str, Any]:
    """**THE D3 MAPPING: **A DETERMINISTIC, SEEDED ROTATION OVER **THE IDENTITY
    SET WITHIN EACH CUE BLOCK.****

    **`the_true_cue_blocks` MAPS EACH TRUE CUE TO **THE ORDERED LIST OF **THE
    TRIAL INDICES** WITH THAT TRUE CUE, **IN ACQUISITION ORDER.****

    **THE MAPPING DEPENDS ON `(the_master_seed, the_seed, the_cue)` **ONLY** —
    **SO IT IS **IDENTICAL** FOR EVERY MATCHED CONDITION OF THAT SEED** — **AND
    **IT IS **REGENERATED** FOR EVERY SEED, **SO **NO ONE IDENTITY ASSIGNMENT IS
    REUSED ACROSS ALL SEEDS.****

    **RAISES `DissociationConstructionError` WHEN **A CUE BLOCK **CANNOT BE
    PARTITIONED EXACTLY** — **THE FAIL-CLOSED PATH.**
    """
    the_identities = tuple(the_identity_set)
    the_k = len(the_identities)
    if the_k < 2:
        raise ValueError(
            f"the identity set must hold at least two identities for the dissociation "
            f"condition to be non-vacuous, and it holds {the_k}")
    the_mapping: Dict[int, str] = {}
    the_blocks: Dict[str, Any] = {}
    for the_cue in sorted(the_true_cue_blocks):
        the_trials = list(the_true_cue_blocks[the_cue])
        if len(the_trials) % the_k:
            raise DissociationConstructionError(the_cue, len(the_trials), the_k)
        the_offset = _the_offset(the_master_seed, the_seed, the_cue, the_k)
        for the_position, the_trial in enumerate(the_trials):
            the_mapping[the_trial] = the_identities[(the_offset + the_position) % the_k]
        the_blocks[the_cue] = {
            "the_trials": len(the_trials),
            "the_offset": the_offset,
            "the_identities": list(the_identities),
        }
    return {
        "the_schema": THE_GENERATOR_SCHEMA,
        "the_master_seed": the_master_seed,
        "the_seed": the_seed,
        "the_identity_set": list(the_identities),
        "the_k": the_k,
        "the_blocks": the_blocks,
        "the_mapping": {str(the_trial): the_identity
                        for the_trial, the_identity in sorted(the_mapping.items())},
        "the_digest": hashlib.sha256(
            repr(sorted(the_mapping.items())).encode("utf-8")).hexdigest(),
    }


def the_true_cue_blocks(the_records: Sequence[Mapping[str, Any]]) -> Dict[str, list[int]]:
    """**THE TRUE-CUE BLOCKS OF **A TRIAL RECORD, **IN ACQUISITION ORDER.****

    **THIS IS **A READING OF **THE RECORD**, **NOT **A GENERATION** — **AND IT
    IS **THE BLOCK STRUCTURE **THE MAPPING MUST MATCH** — **SO IT IS **SHARED
    BY **THE GENERATOR's CALLER **AND** **THE CHECKER** — **AND **THE CHECKER
    RE-DERIVES **THE TABLE **FROM **THE RECORD ITSELF** RATHER THAN TRUSTING
    **THIS HELPER** (SEE `sir_next1_independence_checks.py`).**
    """
    the_blocks: Dict[str, list[int]] = {}
    for the_index, the_record in enumerate(the_records):
        the_cue = the_record["the_true_cue"]
        the_blocks.setdefault(the_cue, []).append(the_index)
    return the_blocks


#: THE RULE **UNDER WHICH **THE HARNESS's OUTCOME-FREE AMPLITUDE IS **OBTAINED**,
#: **DECLARED ONCE SO **THE CHECKER CAN VERIFY **THE REALISED RECORDS AGAINST
#: **IT** WITHOUT **RE-DERIVING **THE HARNESS's BEHAVIOUR.**
THE_OUTCOME_FREE_AMPLITUDE_RULE = "the_cue_population_amplitude"


def _the_float_key(the_value: Any) -> str:
    """**A FLOAT's EXACT, BIT-LEVEL KEY.****

    **`repr` OF **A FLOAT IS **THE SHORTEST STRING THAT ROUND-TRIPS**, **SO **TWO
    BIT-IDENTICAL FLOATS PRODUCE **THE SAME KEY** **AND **TWO DIFFERENT FLOATS
    PRODUCE **DIFFERENT KEYS.**"""
    return repr(float(the_value))


#: **THE **TWO** RAW AMPLITUDES **THE HARNESS MUST CAPTURE **AT **THE POINT **WHERE
#: **THE DRIVES ARE APPLIED.**** **BOTH ARE **MANDATORY: **THE OUTCOME
#: POPULATION's AMPLITUDE IS **THE ONE **THAT DETECTS **THE OLD PROXY, **SO **ITS
#: **ABSENCE **MUST **FAIL **CLOSED **RATHER **THAN **BE **ASSUMED.**
THE_REQUIRED_APPLIED_AMPLITUDES = ("the_cue_population_amplitude",
                                   "the_outcome_population_amplitude")


def derive_outcome_blind_drive(
    the_cue: str,
    the_cue_magnitudes: Mapping[str, float],
    the_outcome: str | None = None,
    *,
    the_source_values: Mapping[str, float],
) -> Dict[str, Any]:
    """**THE D5 DERIVATION: **A DRIVE MAGNITUDE THAT **IS NOT **A FUNCTION OF **THE
    OUTCOME.****

    **`the_outcome` IS ACCEPTED **AND IGNORED — **DELIBERATELY, AND **THE
    IGNORANCE IS **THE POINT**: **THE CALLER PASSES **THE OUTCOME **SO **THE
    DERIVATION's SIGNATURE **SHOWS **THAT **THE OUTCOME **IS NOT **AN INPUT**,
    **AND **THE RECORDED INPUT SET **PROVES **IT.****

    **`the_cue_magnitudes` MAPS EACH CUE TO **ITS MAGNITUDE**, **AND **THE
    MAGNITUDE's PROVENANCE IS **RECORDED** — **SO **THE CHECKER CAN VERIFY
    **THE PROVENANCE CLAIM RATHER THAN TRUST IT.**

    **`the_source_values` ARE **THE HARNESS's **OWN RAW AMPLITUDES** — **THE
    AMPLITUDE IT APPLIED TO **THE CUE POPULATION **AND** **THE AMPLITUDE IT
    APPLIED TO **THE OUTCOME POPULATION** — **AND **THEY ARE **RECORDED
    VERBATIM, **SO **THE CHECKER CAN RE-DERIVE **THE MAGNITUDE FROM **THE
    ACTUAL RECORDED VALUES** RATHER THAN TRUSTING **THIS FUNCTION.** **THE
    REVIEWER: "**THE INDEPENDENT CHECKER SHOULD THEN VERIFY THE PROVENANCE FROM
    THE ACTUAL RECORDED INPUTS — **NOT MERELY CONFIRM THAT THE DERIVATION
    FUNCTION BEHAVES AS SPECIFIED.**"****
    """
    if the_cue not in the_cue_magnitudes:
        raise KeyError(f"no magnitude is recorded for the cue {the_cue!r}")
    the_magnitude = float(the_cue_magnitudes[the_cue])
    # **THE APPLIED AMPLITUDES **ARE **MANDATORY **AND **THEY **ARE **NOT
    # **DEFAULTED.**** **THE REVIEWER's D5-1: "**WHEN `the_source_values` IS
    # OMITTED, **THE GENERATOR […] RECORDS **THE DERIVED MAGNITUDE AS **THE CUE
    # POPULATION AMPLITUDE […] AND RECORDS THAT SAME MAGNITUDE AS **THE OUTCOME
    # POPULATION AMPLITUDE. […] **THAT CREATES A PLAUSIBLE-LOOKING PROVENANCE
    # RECORD WITHOUT REQUIRING EITHER VALUE TO HAVE BEEN CAPTURED FROM **THE
    # HARNESS's ACTUAL APPLIED AMPLITUDES. […] **THAT IS NOT **THE PROVENANCE
    # ASSURANCE I REQUESTED.**"****
    # **SO **THE GENERATOR **REFUSES **TO **PRODUCE **A RECORD **WITHOUT **THE
    # OBSERVED AMPLITUDES — **AND **IT **NEVER **SUPPLIES **THEM **ITSELF.**
    the_recorded_sources = dict(the_source_values)
    the_missing = [the_name for the_name in THE_REQUIRED_APPLIED_AMPLITUDES
                   if the_name not in the_recorded_sources]
    if the_missing:
        raise ValueError(
            f"the applied amplitudes {the_missing} were not captured, and the "
            f"generator will not invent them: they must be observed at the point "
            f"where the drives are applied, because their absence is exactly what "
            f"a fabricated provenance would look like")
    # **AND **THE OBSERVED CUE AMPLITUDE **MUST BE **THE DECLARED MAGNITUDE — **SO
    # **A RECORD **CANNOT **CLAIM **A SOURCE **THAT **CONTRADICTS **THE DRIVE.**
    if _the_float_key(the_recorded_sources["the_cue_population_amplitude"]) \
            != _the_float_key(the_magnitude):
        raise ValueError(
            f"the observed cue population amplitude "
            f"{the_recorded_sources['the_cue_population_amplitude']!r} is not the "
            f"declared magnitude {the_magnitude!r} for the cue {the_cue!r}")
    return {
        "the_schema": "sir-next1-outcome-blind-drive-v2",
        "the_cue": the_cue,
        "the_magnitude": the_magnitude,
        # **THE INPUT SET **IS** THE RECORDED PROOF. **THE OUTCOME IS **NOT** IN
        # IT, **AND **THE CHECKER REJECTS **A RECORD **THAT **CARRIES **ONE.**
        "the_inputs": {
            "the_cue": the_cue,
            "the_cue_magnitude": the_magnitude,
        },
        # **THE RAW SOURCE VALUES, **AS **THE HARNESS RECORDED THEM.**
        "the_source_values": the_recorded_sources,
        "the_rule": THE_OUTCOME_FREE_AMPLITUDE_RULE,
        "the_provenance": {
            "the_source": "the_cue_population_drive_amplitude",
            "the_outcome_conditioned": False,
            "the_note": "the magnitude is the cue population's own drive amplitude, which is "
                        "set before the outcome is known and is therefore identical for the "
                        "same cue under every outcome class",
        },
        "the_outcome_was_supplied_but_not_used": the_outcome is not None,
    }


def derive_misaligned_drive(
    the_cue: str,
    the_cue_magnitudes: Mapping[str, float],
    the_outcome: str | None = None,
    *,
    the_source_values: Mapping[str, float],
    the_misrouted_population: str | None = None,
) -> Dict[str, Any]:
    """**THE MISALIGNED-CONTROL DERIVATION: **A DELIBERATE, PREREGISTERED ROUTING
    MANIPULATION WITH **AN OUTCOME-FREE MAGNITUDE.****

    **THIS IS NOT AN ALTERNATIVE ORDINARY D5 PATH.** The true cue and the true
    outcome population are both driven at zero; the cue's amplitude is routed to
    the OTHER outcome population. The record preserves all three actual tensor
    amplitudes, so the checker can distinguish this intentional control from an
    accidental outcome-conditioned magnitude.
    """
    if the_cue not in the_cue_magnitudes:
        raise KeyError(f"no magnitude is recorded for the cue {the_cue!r}")
    the_sources = dict(the_source_values)
    the_required = ("the_cue_population_amplitude",
                    "the_outcome_population_amplitude",
                    "the_misrouted_population_amplitude")
    the_missing = [the_name for the_name in the_required if the_name not in the_sources]
    if the_missing:
        raise ValueError(
            f"the misaligned control's applied amplitudes {the_missing} were not "
            f"captured, and the derivation will not invent them")
    the_cue_amplitude = float(the_sources["the_cue_population_amplitude"])
    the_outcome_amplitude = float(the_sources["the_outcome_population_amplitude"])
    the_misrouted_amplitude = float(the_sources["the_misrouted_population_amplitude"])
    if the_cue_amplitude != 0.0 or the_outcome_amplitude != 0.0:
        raise ValueError(
            f"the misaligned control must drive the true cue and true outcome "
            f"populations at exactly zero, but it recorded "
            f"{the_cue_amplitude!r} and {the_outcome_amplitude!r}")
    if the_misrouted_amplitude <= 0.0:
        raise ValueError(
            f"the misaligned control routed no drive to the other population "
            f"({the_misrouted_amplitude!r}), so the control is inert")
    the_magnitude = the_misrouted_amplitude
    if _the_float_key(the_magnitude) != _the_float_key(the_cue_magnitudes[the_cue]):
        raise ValueError(
            f"the misrouted amplitude {the_magnitude!r} is not the declared cue "
            f"magnitude {the_cue_magnitudes[the_cue]!r} for the cue {the_cue!r}")
    if the_misrouted_population is None:
        if the_outcome not in ("sugar", "bitter"):
            raise ValueError(
                "the misrouted population was not supplied and cannot be inferred "
                f"from the outcome {the_outcome!r}")
        the_misrouted_population = "bitter" if the_outcome == "sugar" else "sugar"
    if the_misrouted_population not in ("sugar", "bitter"):
        raise ValueError(
            f"the misrouted population {the_misrouted_population!r} is not an "
            f"outcome population")
    if the_outcome is not None and the_misrouted_population == the_outcome:
        raise ValueError(
            f"the drive was routed to the TRUE outcome population "
            f"{the_outcome!r}, not to the misaligned control's other population")
    return {
        "the_schema": "sir-next1-misaligned-drive-control-v1",
        "the_cue": the_cue,
        "the_magnitude": the_magnitude,
        "the_inputs": {"the_cue": the_cue, "the_cue_magnitude": the_magnitude},
        "the_source_values": the_sources,
        "the_rule": "the_misrouted_population_amplitude",
        "the_provenance": {
            "the_source": "the_misrouted_population_drive_amplitude",
            "the_outcome_conditioned": False,
            "the_control": "misaligned_drive",
            "the_note": ("the magnitude is the cue's own amplitude after the "
                          "preregistered routing manipulation; the outcome chooses "
                          "the routing target, never the magnitude"),
        },
        "the_control": {
            "the_name": "misaligned_drive",
            "the_misrouted_population": the_misrouted_population,
            "the_true_cue_population_amplitude": the_cue_amplitude,
            "the_true_outcome_population_amplitude": the_outcome_amplitude,
            "the_intentional": True,
        },
        "the_outcome_was_supplied_but_not_used_for_the_magnitude": (
            the_outcome is not None),
    }
