"""NEXT-1 — **THE INDEPENDENT CHECKER FOR **D3 AND **D5.****

**THIS MODULE **MUST NOT** IMPORT `sir_next1_independence.py`.**** **THAT IS **THE
REVIEWER's REQUIREMENT MADE STRUCTURAL:**

> "But the key distinction is between verifying the generator and verifying what
> the experiment actually used. A test that regenerates the expected mapping and
> confirms its arithmetic does not establish that the realised trial records used
> that mapping. **The test must independently reconstruct the contingency table
> from the actual trial log, without calling the mapping generator.**"

**SO EVERY FUNCTION HERE TAKES **THE REALISED TRIAL RECORDS** — **THE RAW
PER-TRIAL LOG** — **AND RECONSTRUCTS **THE QUANTITY **IT CHECKS FROM THEM.** **THE
GENERATOR IS **AN INPUT TO **THE COMPARISON**, **NEVER A SOURCE OF **THE
EXPECTATION.****

---

## THE THREE D3 CHECKS, WHICH ARE NOT INTERCHANGEABLE

1. **THE REALISED INDEPENDENCE** — **THE (TRUE CUE, VISIBLE IDENTITY) TABLE,
   BUILT FROM **THE RAW RECORD**, HAS **MAXIMUM ABSOLUTE DEVIATION ZERO** FROM
   **THE WITHIN-CUE BALANCED VALUES DERIVED FROM **THE REALISED RECORD's OWN
   MARGINS.** **THE CHECKER NEVER CALLS **THE GENERATOR**, **AND **THE
   BALANCED VALUES COME FROM **THE RECORD**, **NOT FROM **THE GENERATOR's
   INTENT.**
2. **THE REALISED-FILE-WITH-GENERATED-MAPPING** — **THE REALISED MAPPING
   **EQUALS** **THE GENERATED MAPPING** **EXACTLY.** **THE GENERATED MAPPING IS
   PASSED IN **AS DATA** — **THE COMPARISON IS **A COMPARISON**, **NOT **A
   REGENERATION.**
3. **THE RECORDS' COMPLETENESS** — **THE RECORD's TRIAL COUNT EQUALS **THE
   ACQUISITION's TRIAL COUNT, **SO **A DROPPED OR DUPLICATED TRIAL CANNOT
   SHRINK **THE TABLE INTO COMPLIANCE.**

**AND **THE EIGHT EDGE CASES **FAIL CLOSED**: **E1** a cue block's length not
divisible by `k`; **E2** an identity that never appears; **E3** an identity
appearing only within one cue; **E4** `k = 1` (a vacuous condition); **E5** a
trial with no recorded identity; **E6** an identity outside the set; **E7** a
trial-count mismatch; **E8** the realised mapping differing from the generated
one.

---

## THE FOUR D5 CHECKS, AS THE REVIEWER SET THEM

1. **RECONSTRUCT THE DRIVE FROM ITS RECORDED INPUTS.**
2. **VERIFY THAT THE INPUT PROVENANCE EXCLUDES OUTCOME-CONDITIONED VALUES.**
3. **COMPARE THE REALISED DRIVES ACROSS OUTCOME CLASSES.**
4. **PREVENT DISPATCH IF ANY CONDITION FAILS.**

**AND THE REVIEWER's "**CHANGE THE WORLD**" TEST IS IMPLEMENTED HERE TOO:
`check_drive_under_a_permuted_label_stream` RE-DERIVES THE DRIVE FROM **A
PERMUTED** LABEL STREAM AND REQUIRES **BIT-IDENTICAL** RESULTS — **SO IF **THE
DERIVATION LOOKED AT **THE LABEL AT ALL, **EVEN TO COMPARE TWO VALUES, **THE
PERMUTATION WOULD CHANGE **THE RESULT.**"
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, Mapping, Sequence

#: THE CHECKER's SCHEMA. **IT IS SEPARATE FROM **THE GENERATOR's SCHEMA **ON
#: PURPOSE: **A RECORD CARRIES WHICH SCHEMA IT CAME FROM, **AND **THE CHECKER
#: DOES NOT CARE WHICH — **IT RECONSTRUCTS FROM **THE RAW FIELDS.**
THE_CHECKER_SCHEMA = "sir-next1-d3-d5-independent-checker-v1"

#: **THE OUTCOME-CONDITIONED KEY NAMES **THE D5 CHECKER REFUSES** IN **A DRIVE
#: RECORD's INPUT SET.**** **THE CHECK IS **STRUCTURAL** — **IT LOOKS AT **THE
#: RECORDED INPUT SET's KEYS** — **SO IT CATCHES **A DERIVATION THAT READS **A
#: LABEL **UNDER **AN UNEXPECTED NAME.** **AND **IT IS **BACKED BY **THE
#: PERMUTATION TEST, **WHICH CATCHES **A DERIVATION THAT READS **A LABEL
#: WITHOUT NAMING IT.**
#: **THE ONLY OUTCOME-FREE AMPLITUDE RULE **THE CHECKER ACCEPTS.**** **IT IS
#: **DECLARED HERE, **IN **THE CHECKER, **SO **THE CHECKER's ACCEPTANCE SET **IS
#: **THE CHECKER's OWN** — **AND NOT **THE GENERATOR's.**
THE_OUTCOME_FREE_AMPLITUDE_RULE = "the_cue_population_amplitude"

#: **THE **ONLY** SOURCE NAMES **A DRIVE RECORD **MAY **CARRY.**** **THIS IS **A
#: **POSITIVE** LIST, **NOT **A BLACKLIST — **AND **THE DISTINCTION MATTERS:
#: **A BLACKLIST **CATCHES **ONLY **THE NAMES **IT **HAS **HEARD **OF, **AND **A
#: **SOURCE **UNDER **AN **UNEXPECTED **NAME **SLIPS **THROUGH **IT.** **THE
#: REVIEWER: "**THE INDEPENDENT CHECKER SHOULD THEN VERIFY THE PROVENANCE FROM
#: THE ACTUAL RECORDED INPUTS — **NOT MERELY CONFIRM THAT THE DERIVATION FUNCTION
#: BEHAVES AS SPECIFIED.**"**** **SO **THE CHECKER **ACCEPTS **ONLY **THE
#: SOURCES **IT **HAS **REASONED **ABOUT, **AND **REJECTS **EVERYTHING **ELSE.**
THE_ALLOWED_SOURCE_NAMES = frozenset({
    "the_cue_population_amplitude",
    "the_outcome_population_amplitude",
})

#: **THE MISALIGNED CONTROL's OWN ACCEPTANCE SET.** **THIS IS NOT PART OF **THE
#: ORDINARY D5 PATH.** **A MISALIGNED RECORD CARRIES THE THIRD ACTUAL AMPLITUDE —
#: **THE POPULATION THAT RECEIVED THE MISROUTED DRIVE — **AND **THE ORDINARY
#: CHECKER STILL REJECTS IT.**
THE_MISALIGNED_DRIVE_RULE = "the_misrouted_population_amplitude"
THE_MISALIGNED_CONTROL = "misaligned_drive"
THE_MISALIGNED_ALLOWED_SOURCE_NAMES = THE_ALLOWED_SOURCE_NAMES | {
    THE_MISALIGNED_DRIVE_RULE,
}

THE_OUTCOME_CONDITIONED_KEYS = frozenset({
    "the_outcome", "the_label", "the_outcome_class", "the_outcome_label",
    "outcome", "label", "the_reward", "the_rewarded_cue", "the_class",
})


class IndependenceCheckError(RuntimeError):
    """**THE INDEPENDENCE CHECK FAILED — **THE UNIT IS **NOT DISPATCHED.**"""


def _the_float_key(the_value: Any) -> str:
    """**A FLOAT's EXACT, BIT-LEVEL KEY.****

    **`repr` OF **A FLOAT IS **THE SHORTEST STRING THAT ROUND-TRIPS**, **SO
    **TWO BIT-IDENTICAL FLOATS PRODUCE **THE SAME KEY** **AND **TWO DIFFERENT
    FLOATS PRODUCE **DIFFERENT KEYS** — **WHICH IS **WHAT "**BIT-IDENTICAL**"
    REQUIRES, **AND **IT IS **STRICTLY STRONGER THAN **A NUMERIC TOLERANCE.**"""
    return repr(float(the_value))


def the_contingency_table(
    the_records: Sequence[Mapping[str, Any]],
    the_identity_key: str = "the_visible_identity",
) -> Dict[str, Dict[str, int]]:
    """**THE (TRUE CUE) x (VISIBLE IDENTITY) TRIAL-COUNT TABLE, **BUILT FROM **THE
    RAW RECORD.****

    **THIS IS **THE TABLE THE REVIEWER ASKED FOR: "**THE (TRUE CUE, VISIBLE
    IDENTITY) PAIR OF EACH TRIAL AS IT WAS ACTUALLY USED, TAKEN FROM **THE RAW
    TRIAL LOG — **NOT FROM **THE GENERATOR's OUTPUT.**"****

    **THE TABLE IS **THE COUNT OF **THE RECORDED PAIRS** — **AND **THE GENERATOR
    IS NEVER CONSULTED.**
    """
    the_table: Dict[str, Dict[str, int]] = {}
    for the_record in the_records:
        the_cue = the_record.get("the_true_cue")
        the_identity = the_record.get(the_identity_key)
        if the_cue is None:
            raise IndependenceCheckError(
                "a trial has no recorded true cue, so the contingency table cannot be "
                "built and the unit must not be dispatched")
        if the_identity is None:
            raise IndependenceCheckError(
                f"a trial (cue {the_cue!r}) has no recorded visible identity, so the "
                f"contingency table cannot be built and the unit must not be dispatched")
        the_table.setdefault(str(the_cue), {})
        the_table[str(the_cue)][str(the_identity)] = \
            the_table[str(the_cue)].get(str(the_identity), 0) + 1
    return the_table


def check_realised_independence(
    the_records: Sequence[Mapping[str, Any]],
    the_identity_set: Sequence[str],
    the_expected_trial_count: int | None = None,
    the_identity_key: str = "the_visible_identity",
) -> Dict[str, Any]:
    """**CHECK 1 AND CHECK 3: **THE REALISED INDEPENDENCE **AND **THE RECORDS'
    COMPLETENESS.****

    **THE BALANCED VALUES ARE DERIVED FROM **THE REALISED RECORD's OWN
    MARGINS**: **FOR EACH TRUE CUE, **THE EXPECTED CELL COUNT IS **THE CUE's
    REALISED TRIAL COUNT DIVIDED BY **THE IDENTITY SET's SIZE** — **AND **THE
    COMPARISON IS **EXACT**, **SO **THE DEVIATION MUST BE **ZERO** **AND **THE
    BALANCED VALUE MUST **BE AN INTEGER** (WHICH IS **WHERE E1's FAIL-CLOSED
    PATH ENTERS).****

    **RETURNS **A REPORT. **IT RAISES `IndependenceCheckError` ON ANY FAILURE** —
    **THE CALLER MUST **NOT** DISPATCH THEN.**
    """
    the_identities = tuple(the_identity_set)
    the_k = len(the_identities)
    the_failures: list[str] = []

    # **E4 — k = 1 IS A VACUOUS CONDITION.** **A DISSOCIATION OVER ONE IDENTITY
    # DECORRELATES NOTHING, **SO **IT FAILS CLOSED RATHER THAN PASSING
    # TRIVIALLY.**
    if the_k < 2:
        raise IndependenceCheckError(
            f"E4: the identity set holds {the_k} identities, so the dissociation "
            f"condition is vacuous and the unit must not be dispatched")

    # **CHECK 3 — THE RECORDS' COMPLETENESS.****
    if the_expected_trial_count is not None and len(the_records) != the_expected_trial_count:
        the_failures.append(
            f"E7: the record holds {len(the_records)} trials and the acquisition's "
            f"trial count is {the_expected_trial_count}, so a dropped or duplicated "
            f"trial could shrink the table into compliance")

    the_table = the_contingency_table(the_records, the_identity_key=the_identity_key)

    # **E6 — AN IDENTITY OUTSIDE THE SET.****
    for the_cue, the_row in the_table.items():
        for the_identity in the_row:
            if the_identity not in the_identities:
                the_failures.append(
                    f"E6: the cue {the_cue!r} carries the visible identity "
                    f"{the_identity!r}, which is outside the identity set "
                    f"{list(the_identities)}")

    # **E2 — AN IDENTITY THAT NEVER APPEARS.****
    the_appeared = {the_identity for the_row in the_table.values() for the_identity in the_row}
    for the_identity in the_identities:
        if the_identity not in the_appeared:
            the_failures.append(
                f"E2: the visible identity {the_identity!r} never appears in the record")

    # **E3 — AN IDENTITY APPEARING ONLY WITHIN ONE CUE.****
    for the_identity in the_identities:
        the_cues_with = [the_cue for the_cue, the_row in the_table.items()
                         if the_identity in the_row]
        if len(the_cues_with) == 1 and len(the_table) > 1:
            the_failures.append(
                f"E3: the visible identity {the_identity!r} appears only within the "
                f"cue {the_cues_with[0]!r}, so it is not dissociated from the cue")

    # **CHECK 1 — THE REALISED INDEPENDENCE, WITH **THE BALANCED VALUES TAKEN
    # FROM **THE REALISED MARGINS.****
    the_balanced: Dict[str, Any] = {}
    the_maximum_deviation = 0.0
    for the_cue, the_row in sorted(the_table.items()):
        the_margin = sum(the_row.values())
        if the_margin % the_k:
            # **E1 — THE BLOCK CANNOT BE PARTITIONED EXACTLY.****
            the_failures.append(
                f"E1: the cue block for {the_cue!r} holds {the_margin} trials, which is "
                f"not divisible by the identity set's size {the_k}, so the zero-deviation "
                f"criterion cannot be satisfied")
            the_balanced[the_cue] = {"the_margin": the_margin,
                                     "the_balanced_value": the_margin / the_k,
                                     "the_integer": False}
            continue
        the_balanced_value = the_margin // the_k
        the_balanced[the_cue] = {"the_margin": the_margin,
                                 "the_balanced_value": the_balanced_value,
                                 "the_integer": True}
        for the_identity in the_identities:
            the_count = the_row.get(the_identity, 0)
            the_deviation = abs(the_count - the_balanced_value)
            if the_deviation > the_maximum_deviation:
                the_maximum_deviation = the_deviation
            if the_deviation:
                the_failures.append(
                    f"the cell ({the_cue!r}, {the_identity!r}) holds {the_count} trials "
                    f"and the balanced value is {the_balanced_value}, so the absolute "
                    f"deviation is {the_deviation} and the permitted deviation is zero")

    the_report = {
        "the_schema": THE_CHECKER_SCHEMA,
        "the_check": "the_realised_independence",
        "the_table": the_table,
        "the_balanced": the_balanced,
        "the_maximum_absolute_deviation": the_maximum_deviation,
        "the_trial_count": len(the_records),
        "the_expected_trial_count": the_expected_trial_count,
        "the_identity_set": list(the_identities),
        "the_failures": the_failures,
        "the_verdict": "FAIL" if the_failures else "PASS",
    }
    if the_failures:
        raise IndependenceCheckError(
            "the realised independence check failed and the unit must not be dispatched: "
            + "; ".join(the_failures))
    return the_report


def check_realised_equals_generated(
    the_records: Sequence[Mapping[str, Any]],
    the_generated_mapping: Mapping[str, Any],
    the_identity_key: str = "the_visible_identity",
) -> Dict[str, Any]:
    """**CHECK 2: **THE REALISED MAPPING **EQUALS** **THE GENERATED MAPPING**
    EXACTLY.****

    **THE GENERATED MAPPING IS **AN INPUT** — **THE COMPARISON IS **A
    COMPARISON**, **NOT **A REGENERATION** — **AND **THE GENERATOR IS NEVER
    CALLED.** **A FAILURE IS **E8**, **AND **THE UNIT IS **NOT DISPATCHED.**
    """
    the_expected = the_generated_mapping.get("the_mapping", the_generated_mapping)
    the_failures: list[str] = []
    the_realised: Dict[str, str] = {}
    for the_index, the_record in enumerate(the_records):
        the_identity = the_record.get(the_identity_key)
        if the_identity is None:
            the_failures.append(
                f"E5: the trial at index {the_index} has no recorded visible identity")
            continue
        the_realised[str(the_index)] = str(the_identity)
    # **THE COVERAGE MUST BE **EXACT **IN **BOTH **DIRECTIONS.**** **THE
    # REVIEWER's D3 INTEGRATION REQUIREMENT: "**IT ITERATES OVER GENERATED
    # MAPPING ENTRIES, BUT DOES NOT INDEPENDENTLY REJECT EXTRA REALISED RECORDS
    # OR AN INCOMPLETE GENERATED MAPPING. […] **THE INTEGRATION MUST ALSO
    # ESTABLISH THAT **THE GENERATED MAPPING COVERS EXACTLY **THE COMPLETE SET OF
    # TRIAL INDICES.**"****
    # **SO: **THE GENERATED MAPPING's KEY SET **MUST BE **THE REALISED RECORD's
    # **CONTIGUOUS** INDEX SET — **NO **MISSING **TRIAL, **NO **EXTRA **TRIAL, **AND
    # **NO **GAP** — **AND **THE COMPARISON BELOW **IS **THE **PER-TRIAL ONE.**
    the_generated_indices = set()
    for the_key in the_expected:
        try:
            the_generated_indices.add(int(the_key))
        except (TypeError, ValueError):
            the_failures.append(
                f"E7: the generated mapping's key {the_key!r} is not a trial index")
    the_realised_indices = set(range(len(the_records)))
    if the_generated_indices != the_realised_indices:
        the_missing = sorted(the_realised_indices - the_generated_indices)
        the_extra = sorted(the_generated_indices - the_realised_indices)
        the_detail = []
        if the_missing:
            the_detail.append(f"the generated mapping omits the trial indices {the_missing}")
        if the_extra:
            the_detail.append(f"the generated mapping carries the trial indices {the_extra}, "
                              f"which the realised record does not have")
        the_failures.append(
            "E7: the generated mapping does not cover exactly the complete set of "
            "trial indices — " + "; ".join(the_detail))
    for the_index in sorted(the_expected, key=lambda the_key: int(the_key)):
        the_wanted = the_expected[the_index]
        the_got = the_realised.get(str(the_index))
        if the_got is None:
            the_failures.append(
                f"E7: the trial at index {the_index} is in the generated mapping but "
                f"not in the realised record")
        elif the_got != str(the_wanted):
            the_failures.append(
                f"E8: the trial at index {the_index} used the visible identity "
                f"{the_got!r} and the generated mapping holds {the_wanted!r}")
    the_report = {
        "the_schema": THE_CHECKER_SCHEMA,
        "the_check": "the_realised_equals_the_generated",
        "the_generated_digest": the_generated_mapping.get("the_digest"),
        "the_trials_compared": len(the_expected),
        "the_failures": the_failures,
        "the_verdict": "FAIL" if the_failures else "PASS",
    }
    if the_failures:
        raise IndependenceCheckError(
            "the realised mapping differs from the generated mapping and the unit must "
            "not be dispatched: " + "; ".join(the_failures))
    return the_report


def check_drive_provenance(
    the_records: Sequence[Mapping[str, Any]],
    the_cue_magnitudes: Mapping[str, float],
) -> Dict[str, Any]:
    """**D5 CHECKS 1 AND 2: **RECONSTRUCT THE DRIVE FROM ITS RECORDED INPUTS **AND
    VERIFY THAT **THE INPUT PROVENANCE EXCLUDES OUTCOME-CONDITIONED VALUES.****

    **EACH RECORD MUST CARRY `the_drive`, **WITH `the_inputs` AND
    `the_provenance`.**** **THE CHECKER:**

    - **RECONSTRUCTS **THE MAGNITUDE** FROM `the_inputs["the_cue_magnitude"]` **AND
      COMPARES IT **BIT-IDENTICALLY** AGAINST `the_drive["the_magnitude"]` — **SO **A
      RECORD THAT CLAIMS **A MAGNITUDE IT DID NOT USE** FAILS.**
    - **REFUSES **A RECORD WHOSE INPUT SET **CARRIES **AN OUTCOME-CONDITIONED
      KEY** — **THE CHECK IS **STRUCTURAL, **SO **IT CATCHES **A DERIVATION THAT
      READS **A LABEL **UNDER **AN UNEXPECTED NAME.**
    - **REFUSES **A RECORD WHOSE PROVENANCE **DECLARES **ITSELF
      OUTCOME-CONDITIONED**, **OR **WHOSE PROVENANCE **IS **ABSENT** — **AN
      UNATTESTED PROVENANCE IS NOT **A PROVENANCE.**
    - **REQUIRES **THE SAME CUE's MAGNITUDE TO BE **THE SAME** UNDER EVERY
      OUTCOME CLASS** — **WHICH IS **THE D5 DECISION'S OWN REQUIREMENT, **AND
      **WHICH **THE PROVENANCE CHECK **CANNOT ESTABLISH **ON ITS OWN** (A
      DECLARATION IS NOT **A MEASUREMENT).**
    """
    the_failures: list[str] = []
    the_by_cue: Dict[str, Dict[str, list[str]]] = {}
    for the_index, the_record in enumerate(the_records):
        the_drive = the_record.get("the_drive")
        if not isinstance(the_drive, Mapping):
            the_failures.append(
                f"the trial at index {the_index} carries no drive record, so the "
                f"outcome-blindness of the drive cannot be verified")
            continue
        the_inputs = the_drive.get("the_inputs")
        the_provenance = the_drive.get("the_provenance")
        if not isinstance(the_inputs, Mapping):
            the_failures.append(
                f"the trial at index {the_index} carries a drive with no recorded "
                f"input set, so the drive cannot be reconstructed")
            continue
        if not isinstance(the_provenance, Mapping):
            the_failures.append(
                f"the trial at index {the_index} carries a drive with no recorded "
                f"provenance, and an unattested provenance is not a provenance")
            continue
        # **THE RECONSTRUCTION.**
        the_recorded_magnitude = the_drive.get("the_magnitude")
        the_input_magnitude = the_inputs.get("the_cue_magnitude")
        if the_input_magnitude is None:
            the_failures.append(
                f"the trial at index {the_index} records no cue magnitude among its "
                f"drive's inputs, so the drive cannot be reconstructed")
            continue
        if _the_float_key(the_input_magnitude) != _the_float_key(the_recorded_magnitude):
            the_failures.append(
                f"the trial at index {the_index} records the drive magnitude "
                f"{the_recorded_magnitude!r} but its inputs reconstruct "
                f"{the_input_magnitude!r}, and they are not bit-identical")
        # **THE PROVENANCE IS VERIFIED **FROM **THE ACTUAL RECORDED SOURCE
        # VALUES — **NOT** FROM **THE DERIVATION FUNCTION's BEHAVIOUR.****
        # **THE REVIEWER: "**THE INDEPENDENT CHECKER SHOULD THEN VERIFY THE
        # PROVENANCE FROM **THE ACTUAL RECORDED INPUTS — **NOT MERELY CONFIRM THAT
        # THE DERIVATION FUNCTION BEHAVES AS SPECIFIED.**"**** **SO **THE CHECKER
        # READS **THE HARNESS's OWN RAW AMPLITUDES** — **THE AMPLITUDE **IT
        # APPLIED TO **THE CUE POPULATION **AND** **THE AMPLITUDE **IT APPLIED TO
        # **THE OUTCOME POPULATION** — **AND **RE-DERIVES **THE MAGNITUDE FROM
        # **THEM** UNDER **THE DECLARED RULE.**** **A FUNCTION THAT BEHAVED
        # CORRECTLY WHILE RECORDING **A FALSE PROVENANCE **WOULD BE CAUGHT
        # HERE.**
        the_sources = the_drive.get("the_source_values")
        the_rule = the_drive.get("the_rule")
        if not isinstance(the_sources, Mapping) or not the_sources:
            the_failures.append(
                f"the trial at index {the_index} carries no raw source values, so the "
                f"drive's provenance cannot be verified from the actual recorded inputs")
        elif the_rule != THE_OUTCOME_FREE_AMPLITUDE_RULE:
            the_failures.append(
                f"the trial at index {the_index} declares the amplitude rule "
                f"{the_rule!r}, and the only outcome-free rule is "
                f"{THE_OUTCOME_FREE_AMPLITUDE_RULE!r}")
        else:
            the_source_value = the_sources.get(THE_OUTCOME_FREE_AMPLITUDE_RULE)
            if the_source_value is None:
                the_failures.append(
                    f"the trial at index {the_index} declares the rule "
                    f"{THE_OUTCOME_FREE_AMPLITUDE_RULE!r} but records no value under it")
            elif _the_float_key(the_source_value) != _the_float_key(the_recorded_magnitude):
                the_failures.append(
                    f"the trial at index {the_index} records the drive magnitude "
                    f"{the_recorded_magnitude!r} but its own recorded source value under "
                    f"the declared rule is {the_source_value!r}, so the recorded "
                    f"provenance does not reproduce the drive")
            # **AND **THE OUTCOME POPULATION's OWN AMPLITUDE **MUST BE **THE SAME
            # NUMBER** — **BECAUSE **IF **THE HARNESS **APPLIED **A DIFFERENT
            # AMPLITUDE TO **THE OUTCOME POPULATION**, **THAT AMPLITUDE **IS **THE
            # PROXY, **AND **THE RECORD **WOULD SAY SO.**
            # **D5-2: **THE OUTCOME POPULATION's AMPLITUDE **IS **MANDATORY, **AND
            # **ITS **ABSENCE **FAILS **CLOSED.** **IT IS **THE ONE **QUANTITY
            # **THAT DETECTS **THE OLD PROXY, **SO **AN **ABSENT **ONE **CANNOT
            # **BE **TREATED **AS **ABSENT **RATHER **THAN **AS **MISSING.**
            the_outcome_amplitude = the_sources.get("the_outcome_population_amplitude")
            if the_outcome_amplitude is None:
                the_failures.append(
                    f"the trial at index {the_index} records no amplitude for the "
                    f"outcome population, and its absence must fail closed, because "
                    f"that amplitude is the quantity which detects the old "
                    f"outcome-conditioned proxy")
            elif _the_float_key(the_outcome_amplitude) != _the_float_key(the_recorded_magnitude):
                the_failures.append(
                    f"the trial at index {the_index} applied the amplitude "
                    f"{the_outcome_amplitude!r} to the outcome population and "
                    f"{the_recorded_magnitude!r} to the drive, so the drive magnitude "
                    f"and the outcome population's amplitude disagree")
            # **AND **NO SOURCE VALUE **MAY **BE **AN OUTCOME-CONDITIONED
            # QUANTITY.** **AND **THE CHECK IS **NOT **A NAME BLACKLIST **ALONE**
            # — **BECAUSE **A NAME **THE CHECKER **HAS **NEVER **SEEN **WOULD
            # SLIP THROUGH **A LIST** — **SO **THE CHECK IS **ALSO **A
            # **STRUCTURAL** ONE: **ONLY **THE DECLARED, OUTCOME-FREE SOURCE
            # **NAMES **MAY **APPEAR, **AND **ANY **OTHER **NAME **IS **A
            # **VIOLATION.** **THE REVIEWER's POINT: **THE PROVENANCE MUST BE
            # **VERIFIED FROM **THE ACTUAL RECORDED INPUTS — **AND **A LIST OF
            # **TRUSTED NAMES **IS **THE ONLY WAY **TO **VERIFY **THAT **FROM
            # **THE RECORD ALONE.**
            for the_key in the_sources:
                the_normalised = str(the_key).lower()
                if the_normalised in THE_OUTCOME_CONDITIONED_KEYS:
                    the_failures.append(
                        f"the trial at index {the_index} records the outcome-conditioned "
                        f"source {the_key!r}, so the drive's magnitude is not "
                        f"outcome-independent")
                elif the_normalised not in THE_ALLOWED_SOURCE_NAMES:
                    the_failures.append(
                        f"the trial at index {the_index} records the source {the_key!r}, "
                        f"which is not one of the declared outcome-free sources "
                        f"{sorted(THE_ALLOWED_SOURCE_NAMES)}, so its provenance cannot "
                        f"be established from the recorded inputs")
        # **THE PROVENANCE'S STRUCTURE.**
        for the_key in the_inputs:
            if str(the_key).lower() in THE_OUTCOME_CONDITIONED_KEYS:
                the_failures.append(
                    f"the trial at index {the_index} records the outcome-conditioned key "
                    f"{the_key!r} among its drive's inputs, so the drive is not "
                    f"outcome-blind")
        if the_provenance.get("the_outcome_conditioned") is not False:
            the_failures.append(
                f"the trial at index {the_index} does not attest that its drive's "
                f"provenance is outcome-independent")
        # **THE CUE'S MAGNITUDE MUST MATCH **THE RECORDED TABLE.**
        the_cue = the_inputs.get("the_cue")
        if the_cue in the_cue_magnitudes:
            if _the_float_key(the_cue_magnitudes[the_cue]) != _the_float_key(the_input_magnitude):
                the_failures.append(
                    f"the trial at index {the_index} used the cue magnitude "
                    f"{the_input_magnitude!r} for the cue {the_cue!r} and the recorded "
                    f"magnitude for that cue is {the_cue_magnitudes[the_cue]!r}")
        # **THE MEASUREMENT ACROSS OUTCOME CLASSES.**
        the_outcome = str(the_record.get("the_outcome"))
        the_by_cue.setdefault(str(the_cue), {}).setdefault(
            _the_float_key(the_input_magnitude), []).append(the_outcome)

    # **THE SAME CUE, **THE SAME MAGNITUDE, **UNDER EVERY OUTCOME CLASS.****
    for the_cue, the_magnitudes in sorted(the_by_cue.items()):
        if len(the_magnitudes) > 1:
            the_detail = "; ".join(
                f"{the_magnitude} under {sorted(set(the_outcomes))}"
                for the_magnitude, the_outcomes in sorted(the_magnitudes.items()))
            the_failures.append(
                f"the cue {the_cue!r} was driven with more than one magnitude across "
                f"the outcome classes ({the_detail}), so the drive is not outcome-blind "
                f"and the same cue must produce bit-identical drive values")

    the_report = {
        "the_schema": THE_CHECKER_SCHEMA,
        "the_check": "the_drive_provenance",
        "the_failures": the_failures,
        "the_verdict": "FAIL" if the_failures else "PASS",
    }
    if the_failures:
        raise IndependenceCheckError(
            "the drive's outcome-blindness check failed and the unit must not be "
            "dispatched: " + "; ".join(the_failures))
    return the_report


def check_realised_drives_across_outcome_classes(
    the_records: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """**D5 CHECK 3: **COMPARE THE REALISED DRIVES ACROSS OUTCOME CLASSES.****

    **FOR EACH CUE, **THE SET OF **THE BIT-LEVEL KEYS** OF **THE REALISED
    MAGNITUDES MUST HOLD **EXACTLY ONE** MEMBER — **SO **THE DRIVE OF **THE TWO
    OUTCOME CLASSES FOR **THE SAME CUE IS **BIT-IDENTICAL.****

    **THIS IS **THE MEASUREMENT, **AND **IT IS **SEPARATE FROM **THE
    PROVENANCE'S DECLARATION** — **BECAUSE **A DECLARATION IS NOT **A
    MEASUREMENT.**
    """
    the_failures: list[str] = []
    the_by_cue: Dict[str, set[str]] = {}
    for the_record in the_records:
        the_drive = the_record.get("the_drive")
        if not isinstance(the_drive, Mapping):
            continue
        the_cue = str(the_drive.get("the_inputs", {}).get("the_cue"))
        the_by_cue.setdefault(the_cue, set()).add(_the_float_key(the_drive.get("the_magnitude")))
    the_table = {the_cue: sorted(the_values) for the_cue, the_values in sorted(the_by_cue.items())}
    for the_cue, the_values in the_table.items():
        if len(the_values) != 1:
            the_failures.append(
                f"the cue {the_cue!r} has {len(the_values)} distinct realised drive "
                f"magnitudes ({the_values}), and each (cue, outcome) cell must have "
                f"exactly one")
    the_report = {
        "the_schema": THE_CHECKER_SCHEMA,
        "the_check": "the_realised_drives_across_outcome_classes",
        "the_table": the_table,
        "the_failures": the_failures,
        "the_verdict": "FAIL" if the_failures else "PASS",
    }
    if the_failures:
        raise IndependenceCheckError(
            "the realised drives are not identical across the outcome classes and the "
            "unit must not be dispatched: " + "; ".join(the_failures))
    return the_report


def _the_realised_outcome_stream(
    the_records: Sequence[Mapping[str, Any]],
) -> list[str]:
    """**THE ACTUAL ORDERED OUTCOME LABELS FROM THE REALISED TRIAL RECORDS.****

    **MISSING OR INCOMPLETE OUTCOMES FAIL CLOSED.** **THE STREAM IS THE
    ACQUISITION's OWN ORDERED STREAM, NOT A SYNTHETIC TWO-LABEL SUBSTITUTE.**
    """
    if not the_records:
        raise IndependenceCheckError(
            "the permuted-label-stream test requires the realised trial records, "
            "and the unit must not be dispatched without them")
    the_stream: list[str] = []
    for the_index, the_record in enumerate(the_records):
        if not isinstance(the_record, Mapping):
            raise IndependenceCheckError(
                f"the realised trial record at index {the_index} is not a mapping")
        the_outcome = the_record.get("the_outcome")
        if the_outcome is None or not str(the_outcome).strip():
            raise IndependenceCheckError(
                f"the realised outcome stream is incomplete at trial index "
                f"{the_index}, and the unit must not be dispatched")
        the_stream.append(str(the_outcome))
    return the_stream


def check_drive_under_a_permuted_label_stream(
    the_derive: Any,
    the_cue: str,
    the_cue_magnitudes: Mapping[str, float],
    the_outcomes: Sequence[str] | None = None,
    the_permutation: Sequence[str] | None = None,
    the_source_values: Mapping[str, float] | None = None,
    the_records: Sequence[Mapping[str, Any]] = (),
) -> Dict[str, Any]:
    """**THE REVIEWER's "**CHANGE THE WORLD**" TEST, BOUND TO THE REALISED
    OUTCOME STREAM.****

    **THE TRUE STREAM COMES FROM THE REALISED RECORDS. **AN EXPLICIT STREAM, IF
    SUPPLIED, MUST MATCH THOSE RECORDS EXACTLY.** **THE PERMUTED STREAM MUST HAVE
    THE SAME LENGTH AND ELEMENTS, AND MUST ACTUALLY CHANGE THE ORDER.** **ALL
    STREAM VALIDATION HAPPENS BEFORE THE DERIVATION IS CALLED.**
    """
    the_realised_stream = _the_realised_outcome_stream(the_records)
    if the_outcomes is None:
        the_stream = the_realised_stream
    else:
        the_stream = list(the_outcomes)
        if the_stream != the_realised_stream:
            raise IndependenceCheckError(
                "the explicitly supplied outcome stream does not match the realised "
                "trial records, so the permuted-label-stream test would not test "
                "the acquisition's actual stream and the unit must not be dispatched")

    if the_permutation is not None:
        the_permuted_stream = list(the_permutation)
    else:
        # **THE DEFAULT IS A ROTATION BY ONE, WHICH IS NON-TRIVIAL FOR ANY STREAM
        # WITH AT LEAST ONE ADJACENT CHANGE.**
        the_permuted_stream = the_stream[1:] + the_stream[:1]

    the_stream_failures: list[str] = []
    if len(the_permuted_stream) != len(the_stream):
        the_stream_failures.append(
            f"the permuted stream has length {len(the_permuted_stream)} and the "
            f"realised stream has length {len(the_stream)}, so part of the intended "
            f"comparison would be left unchecked")
    if sorted(the_permuted_stream) != sorted(the_stream):
        the_stream_failures.append(
            "the permuted stream does not contain exactly the same elements as the "
            "realised outcome stream")
    if the_permuted_stream == the_stream:
        the_stream_failures.append(
            "the permuted stream is unchanged from the realised outcome stream, so "
            "the required non-trivial permutation was not performed")
    if the_stream_failures:
        raise IndependenceCheckError(
            "the permutation is not a valid non-trivial permutation of the realised "
            "outcome stream and the unit must not be dispatched: "
            + "; ".join(the_stream_failures))

    the_failures: list[str] = []
    the_true_magnitudes: list[str] = []
    the_permuted_magnitudes: list[str] = []
    the_true_digests: list[str] = []
    the_permuted_digests: list[str] = []
    # **THE SAME OBSERVATIONS ARE USED FOR BOTH CALLS: THE PERMUTATION CHANGES
    # THE LABEL STREAM, NOT THE PHYSICS OF THE DRIVE.**
    the_observed = dict(the_source_values or {})
    if not the_observed:
        for the_trial_record in the_records:
            the_drive = the_trial_record.get("the_drive")
            if isinstance(the_drive, Mapping) and \
                    isinstance(the_drive.get("the_source_values"), Mapping):
                the_observed = dict(the_drive["the_source_values"])
                break
    if not the_observed:
        raise IndependenceCheckError(
            "the permuted-label-stream test has no observed amplitudes to derive "
            "from, so it would verify nothing, and the unit must not be dispatched")

    # **INDEX-BASED COMPARISON, NOT zip(): THE LENGTHS ARE VALIDATED ABOVE AND
    # EVERY POSITION IS COMPARED.**
    for the_position in range(len(the_stream)):
        the_true = the_derive(the_cue, the_cue_magnitudes, the_stream[the_position],
                              the_source_values=the_observed)
        the_permuted = the_derive(the_cue, the_cue_magnitudes,
                                  the_permuted_stream[the_position],
                                  the_source_values=the_observed)
        the_true_magnitudes.append(_the_float_key(the_true["the_magnitude"]))
        the_permuted_magnitudes.append(_the_float_key(the_permuted["the_magnitude"]))
        the_true_digests.append(hashlib.sha256(
            repr(sorted(the_true["the_inputs"].items())).encode("utf-8")).hexdigest())
        the_permuted_digests.append(hashlib.sha256(
            repr(sorted(the_permuted["the_inputs"].items())).encode("utf-8")).hexdigest())
        if the_true_magnitudes[-1] != the_permuted_magnitudes[-1]:
            the_failures.append(
                f"at position {the_position} the drive derived under the true label "
                f"stream is {the_true['the_magnitude']!r} and under the permuted one it "
                f"is {the_permuted['the_magnitude']!r}, so the derivation looked at the "
                f"label")
        if the_true_digests[-1] != the_permuted_digests[-1]:
            the_failures.append(
                f"at position {the_position} the drive's recorded input set differs "
                f"between the true and the permuted label streams, so the derivation's "
                f"inputs carry label information")
    the_true = the_derive(the_cue, the_cue_magnitudes, the_stream[0],
                          the_source_values=the_observed)
    the_permuted = the_derive(the_cue, the_cue_magnitudes, the_permuted_stream[0],
                              the_source_values=the_observed)
    the_report = {
        "the_schema": THE_CHECKER_SCHEMA,
        "the_check": "the_drive_under_a_permuted_label_stream",
        "the_outcome_stream_length": len(the_stream),
        "the_permuted_stream_length": len(the_permuted_stream),
        "the_true_magnitude": the_true["the_magnitude"],
        "the_permuted_magnitude": the_permuted["the_magnitude"],
        "the_failures": the_failures,
        "the_verdict": "FAIL" if the_failures else "PASS",
    }
    if the_failures:
        raise IndependenceCheckError(
            "the drive changed under a permuted label stream, so it is not outcome-blind "
            "and the unit must not be dispatched: " + "; ".join(the_failures))
    return the_report


def check_misaligned_drive_provenance(
    the_records: Sequence[Mapping[str, Any]],
    the_cue_magnitudes: Mapping[str, float],
) -> Dict[str, Any]:
    """**THE MISALIGNED CONTROL's INDEPENDENT PROVENANCE CHECK.****

    **THE ORDINARY D5 CHECK IS NOT WEAKENED AND IS NOT USED HERE.** **THIS CHECK
    REQUIRES THE DELIBERATE ZEROS, THE MISROUTED POPULATION's ACTUAL AMPLITUDE,
    AND **THE CONTROL's OWN MARKER — **SO **AN ACCIDENTAL OUTCOME-CONDITIONED
    MAGNITUDE CANNOT PASS AS **THIS CONTROL.**
    """
    the_failures: list[str] = []
    for the_index, the_record in enumerate(the_records):
        the_drive = the_record.get("the_drive")
        if not isinstance(the_drive, Mapping):
            the_failures.append(
                f"the misaligned-control record at index {the_index} carries no drive")
            continue
        the_control = the_drive.get("the_control")
        if not isinstance(the_control, Mapping):
            the_failures.append(
                f"the misaligned-control record at index {the_index} carries no "
                f"control marker, so it cannot be distinguished from an accidental "
                f"outcome-conditioned magnitude")
            continue
        if the_control.get("the_name") != THE_MISALIGNED_CONTROL:
            the_failures.append(
                f"the record at index {the_index} names the control "
                f"{the_control.get('the_name')!r}, not {THE_MISALIGNED_CONTROL!r}")
        if the_control.get("the_intentional") is not True:
            the_failures.append(
                f"the record at index {the_index} does not attest that the "
                f"misalignment was intentional")
        the_sources = the_drive.get("the_source_values")
        if not isinstance(the_sources, Mapping):
            the_failures.append(
                f"the misaligned-control record at index {the_index} carries no "
                f"raw source values")
            continue
        for the_key in the_sources:
            if str(the_key).lower() not in THE_MISALIGNED_ALLOWED_SOURCE_NAMES:
                the_failures.append(
                    f"the misaligned-control record at index {the_index} records the "
                    f"source {the_key!r}, which is not one of the control's declared "
                    f"sources {sorted(THE_MISALIGNED_ALLOWED_SOURCE_NAMES)}")
        for the_name in ("the_cue_population_amplitude",
                         "the_outcome_population_amplitude",
                         THE_MISALIGNED_DRIVE_RULE):
            if the_name not in the_sources:
                the_failures.append(
                    f"the misaligned-control record at index {the_index} is missing "
                    f"the actual amplitude {the_name!r}")
        if the_drive.get("the_rule") != THE_MISALIGNED_DRIVE_RULE:
            the_failures.append(
                f"the misaligned-control record at index {the_index} declares the "
                f"rule {the_drive.get('the_rule')!r}, not {THE_MISALIGNED_DRIVE_RULE!r}")
            continue
        the_magnitude = the_drive.get("the_magnitude")
        the_inputs = the_drive.get("the_inputs")
        if not isinstance(the_inputs, Mapping) or \
                the_inputs.get("the_cue_magnitude") is None:
            the_failures.append(
                f"the misaligned-control record at index {the_index} cannot "
                f"reconstruct its magnitude")
            continue
        if _the_float_key(the_inputs["the_cue_magnitude"]) != _the_float_key(the_magnitude):
            the_failures.append(
                f"the misaligned-control record at index {the_index} does not "
                f"reconstruct its magnitude from its inputs")
        try:
            the_cue_amplitude = float(the_sources["the_cue_population_amplitude"])
            the_outcome_amplitude = float(the_sources["the_outcome_population_amplitude"])
            the_misrouted_amplitude = float(the_sources[THE_MISALIGNED_DRIVE_RULE])
        except (KeyError, TypeError, ValueError) as the_error:
            the_failures.append(
                f"the misaligned-control record at index {the_index} has an "
                f"unreadable amplitude: {the_error}")
            continue
        if the_cue_amplitude != 0.0 or the_outcome_amplitude != 0.0:
            the_failures.append(
                f"the misaligned-control record at index {the_index} applied "
                f"{the_cue_amplitude!r} to the true cue and {the_outcome_amplitude!r} "
                f"to the true outcome; both must be exactly zero")
        if the_misrouted_amplitude <= 0.0:
            the_failures.append(
                f"the misaligned-control record at index {the_index} routed "
                f"{the_misrouted_amplitude!r} to the other population, so the "
                f"control is inert")
        elif _the_float_key(the_misrouted_amplitude) != _the_float_key(the_magnitude):
            the_failures.append(
                f"the misaligned-control record at index {the_index} routed "
                f"{the_misrouted_amplitude!r} but declared the magnitude "
                f"{the_magnitude!r}")
        the_outcome = the_record.get("the_outcome")
        the_expected_other = {"sugar": "bitter", "bitter": "sugar"}.get(the_outcome)
        the_misrouted_population = the_control.get("the_misrouted_population")
        if the_expected_other is None:
            the_failures.append(
                f"the misaligned-control record at index {the_index} has no outcome, "
                f"so its routing target cannot be verified")
        elif the_misrouted_population != the_expected_other:
            the_failures.append(
                f"the misaligned-control record at index {the_index} routed to "
                f"{the_misrouted_population!r}, but the outcome {the_outcome!r} "
                f"requires {the_expected_other!r}")
        the_provenance = the_drive.get("the_provenance")
        if not isinstance(the_provenance, Mapping) or \
                the_provenance.get("the_control") != THE_MISALIGNED_CONTROL:
            the_failures.append(
                f"the misaligned-control record at index {the_index} does not attest "
                f"its provenance as the misaligned control")
        elif the_provenance.get("the_outcome_conditioned") is not False:
            the_failures.append(
                f"the misaligned-control record at index {the_index} does not attest "
                f"that its magnitude is outcome-independent")
        the_cue = the_record.get("the_true_cue")
        if the_cue in the_cue_magnitudes and _the_float_key(
                the_cue_magnitudes[the_cue]) != _the_float_key(the_magnitude):
            the_failures.append(
                f"the misaligned-control record at index {the_index} declares the cue "
                f"magnitude {the_cue_magnitudes[the_cue]!r} but routed "
                f"{the_magnitude!r}")
    if the_failures:
        raise IndependenceCheckError(
            "the misaligned-drive control's provenance check failed and the unit must "
            "not be dispatched: " + "; ".join(the_failures))
    return {
        "the_schema": THE_CHECKER_SCHEMA,
        "the_check": "the_misaligned_drive_provenance",
        "the_verdict": "PASS",
    }
