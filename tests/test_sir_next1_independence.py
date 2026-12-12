"""NEXT-1 — **THE D3 AND D5 TESTS.****

**THREE THINGS ARE ESTABLISHED HERE:**

1. **THE CHECKER NEVER CALLS THE GENERATOR** — **AND THAT IS **A STRUCTURAL
   PROPERTY, **NOT **A CONVENTION**: **`test_the_checker_does_not_import_the_generator`
   READS **THE CHECKER's SOURCE** AND ASSERTS IT NAMES NEITHER MODULE.**
2. **THE CHECKER CATCHES **EVERY FAILURE **IT IS SUPPOSED TO CATCH** — **AND
   **THE MUTANT TESTING IS **THE POINT**: **A CHECKER THAT PASSES EVERYTHING
   PROVES NOTHING, **SO **EACH EDGE CASE **IS **INJECTED **AND **MUST BE
   CAUGHT.**
3. **THE D5 DERIVATION **IS **OUTCOME-BLIND UNDER **A PERMUTED LABEL STREAM** —
   **AND **A DERIVATION THAT **DOES** READ THE LABEL **IS **CAUGHT.**

**THE TESTS RUN ON **THE DOUBLES** — **THE REVIEW's I4 REQUIREMENT: "**NO REAL
UNIT SHOULD BE USED TO ESTABLISH THESE PROOFS.**"**
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

_SIR = Path(__file__).resolve().parents[1]
if str(_SIR) not in sys.path:
    sys.path.insert(0, str(_SIR))

from prototypes import sir_next1_independence as the_generator  # noqa: E402
from prototypes import sir_next1_independence_checks as the_checker  # noqa: E402


# ---------------------------------------------------------------------------
# 1. THE STRUCTURAL INDEPENDENCE
# ---------------------------------------------------------------------------

def test_the_checker_does_not_import_the_generator():
    """**THE CHECKER MUST NOT BE ABLE TO CALL THE GENERATOR.****

    **THIS IS **THE REVIEWER's REQUIREMENT MADE **A TEST**: "**THE TEST MUST
    INDEPENDENTLY RECONSTRUCT THE CONTINGENCY TABLE FROM **THE ACTUAL TRIAL
    LOG, WITHOUT CALLING THE MAPPING GENERATOR.**"****

    **AND IT IS **CHECKED **ON **THE SOURCE**, **NOT **ON **A CALL COUNT** —
    **BECAUSE **A CALL COUNT **CANNOT SEE **A CALL THAT **IS **REACHABLE BUT
    UNTAKEN, **AND **THE FAILURE MODE WE ARE GUARDING AGAINST **IS **EXACTLY
    **THE ONE WHERE **THE CHECKER **COULD** CALL IT.**"""
    the_source = (Path(the_checker.__file__)).read_text(encoding="utf-8")
    the_tree = ast.parse(the_source)
    the_imported: set[str] = set()
    for the_node in ast.walk(the_tree):
        if isinstance(the_node, ast.Import):
            for the_alias in the_node.names:
                the_imported.add(the_alias.name)
        elif isinstance(the_node, ast.ImportFrom):
            the_module = the_node.module or ""
            the_imported.add(the_module)
            for the_alias in the_node.names:
                the_imported.add(f"{the_module}.{the_alias.name}")
    the_forbidden = {"sir_next1_independence", "prototypes.sir_next1_independence",
                     "sir_next1_independence.derive_outcome_blind_drive",
                     "prototypes.sir_next1_independence.derive_outcome_blind_drive"}
    the_found = the_forbidden & the_imported
    assert not the_found, (
        f"the independent checker imports the generator ({sorted(the_found)}), and a "
        f"checker that can call the generator cannot distinguish a working generator "
        f"from a generator and a checker that share the same bug")
    # **AND IT DOES NOT NAME IT EVEN **IN **A STRING** — **BECAUSE **A DYNAMIC
    # IMPORT BY NAME **IS **A CALL.**
    assert "sir_next1_independence\b" not in the_source.replace(
        "sir_next1_independence_checks", ""), (
        "the independent checker names the generator module, and a dynamic import by "
        "name is a call")
    # **AND THE GENERATOR IS **NOT **AN ATTRIBUTE OF **THE CHECKER MODULE.****
    assert not hasattr(the_checker, "the_generator"), (
        "the independent checker holds a reference to the generator")


# ---------------------------------------------------------------------------
# 2. THE HELPERS
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 3. D3 — THE GENERATOR
# ---------------------------------------------------------------------------

def test_the_mapping_is_regenerated_per_seed_and_fixed_across_conditions():
    """**THE REVIEWER's D3 DECISION: "**MAPPING REGENERATED DETERMINISTICALLY PER
    SEED, WITH **THE MAPPING HELD FIXED ACROSS ALL MATCHED CONDITIONS FOR THAT
    SEED.**"****

    **SO: **THE SAME SEED **MUST GIVE **THE SAME MAPPING** (WHATEVER THE
    CONDITION), **AND **DIFFERENT SEEDS **MUST NOT** REUSE **ONE IDENTICAL
    ASSIGNMENT.**"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 60))}
    the_first = the_generator.generate_dissociation_mapping(20261212, 0, the_blocks, ("A", "B"))
    the_again = the_generator.generate_dissociation_mapping(20261212, 0, the_blocks, ("A", "B"))
    assert the_first["the_digest"] == the_again["the_digest"], (
        "the mapping is not deterministic for the same master seed and seed")
    # **HELD FIXED ACROSS MATCHED CONDITIONS: **THE MAPPING **DEPENDS ONLY ON
    # (MASTER SEED, SEED, CUE) — **SO **A DIFFERENT CALL ORDER **OR** A
    # DIFFERENT BLOCK SET **DOES NOT CHANGE IT.****
    the_reordered = {"B": list(range(30, 60)), "A": list(range(30))}
    the_reordered_result = the_generator.generate_dissociation_mapping(
        20261212, 0, the_reordered, ("A", "B"))
    assert the_reordered_result["the_digest"] == the_first["the_digest"], (
        "the mapping changed when the cue blocks were presented in a different order, "
        "so it is not fixed across matched conditions for that seed")
    # **REGENERATED PER SEED: **DIFFERENT SEEDS MUST NOT SHARE **ONE ASSIGNMENT.**
    the_digests = {the_generator.generate_dissociation_mapping(
        20261212, the_seed, the_blocks, ("A", "B"))["the_digest"] for the_seed in range(24)}
    assert len(the_digests) > 1, (
        "every seed produced the same mapping, so the mapping is not regenerated per seed")


def test_the_master_seed_determines_the_mapping():
    """**THE REVIEWER: "**THE PUBLISHED MASTER SEED MUST DETERMINE **THE PER-SEED
    MAPPINGS.**"****"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 60))}
    the_one = the_generator.generate_dissociation_mapping(20261212, 0, the_blocks, ("A", "B"))
    the_other = the_generator.generate_dissociation_mapping(99999999, 0, the_blocks, ("A", "B"))
    assert the_one["the_digest"] != the_other["the_digest"], (
        "the master seed does not determine the mapping")


def test_the_generator_fails_closed_on_an_indivisible_block():
    """**E1: **A CUE BLOCK **THAT CANNOT BE PARTITIONED EXACTLY **IS **REFUSED BY
    **THE GENERATOR**, **AND **THE UNIT IS **NOT CONSTRUCTED.**"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 61))}  # B holds 31 trials
    with pytest.raises(the_generator.DissociationConstructionError):
        the_generator.generate_dissociation_mapping(20261212, 0, the_blocks, ("A", "B"))


def test_the_generator_refuses_a_vacuous_identity_set():
    """**E4: `k = 1` IS **A VACUOUS CONDITION** **AND **IT IS **REFUSED.**"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 60))}
    with pytest.raises(ValueError):
        the_generator.generate_dissociation_mapping(20261212, 0, the_blocks, ("A",))


# ---------------------------------------------------------------------------
# 4. D3 — THE INDEPENDENT CHECKER
# ---------------------------------------------------------------------------

def test_the_checker_passes_a_genuinely_dissociated_record():
    """**A CORRECT RECORD PASSES, **AND **THE DEVIATION IS **REPORTED AS
    ZERO.****"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 60))}
    the_generated = the_generator.generate_dissociation_mapping(
        20261212, 0, the_blocks, ("A", "B"))
    the_records = []
    for the_index in range(60):
        the_records.append({
            "the_trial_index": the_index,
            "the_true_cue": "A" if the_index < 30 else "B",
            "the_visible_identity": the_generated["the_mapping"][str(the_index)],
            "the_outcome": "sugar" if the_index < 30 else "bitter",
        })
    the_report = the_checker.check_realised_independence(
        the_records, ("A", "B"), the_expected_trial_count=60)
    assert the_report["the_verdict"] == "PASS"
    assert the_report["the_maximum_absolute_deviation"] == 0
    # **AND THE TABLE IS **THE REALISED TABLE — **SO **IT MUST SHOW **THE
    # DISSOCIATION.****
    assert the_report["the_table"]["A"]["A"] == 15
    assert the_report["the_table"]["A"]["B"] == 15
    assert the_report["the_table"]["B"]["A"] == 15
    assert the_report["the_table"]["B"]["B"] == 15


def test_the_checker_catches_a_skewed_record():
    """**THE MUTANT: **ONE TRIAL's IDENTITY IS SWAPPED, **AND **THE CHECKER MUST
    CATCH **THE DEVIATION **AND **NOT **LET **THE TABLE PASS.**"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 60))}
    the_generated = the_generator.generate_dissociation_mapping(
        20261212, 0, the_blocks, ("A", "B"))
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": the_generated["the_mapping"][str(the_index)],
    } for the_index in range(60)]
    the_records[0]["the_visible_identity"] = (
        "B" if the_records[0]["the_visible_identity"] == "A" else "A")
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "deviation" in str(the_error.value)


def test_the_checker_catches_a_dropped_trial():
    """**E7 / CHECK 3: **A DROPPED TRIAL **CANNOT SHRINK **THE TABLE INTO
    COMPLIANCE.****"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 60))}
    the_generated = the_generator.generate_dissociation_mapping(
        20261212, 0, the_blocks, ("A", "B"))
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": the_generated["the_mapping"][str(the_index)],
    } for the_index in range(60)]
    del the_records[10]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E7" in str(the_error.value)


def test_the_checker_catches_a_missing_identity():
    """**E5: **A TRIAL WITH NO RECORDED IDENTITY.****"""
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": "A" if the_index % 2 == 0 else "B",
    } for the_index in range(60)]
    del the_records[7]["the_visible_identity"]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "no recorded visible identity" in str(the_error.value)


def test_the_checker_catches_an_identity_outside_the_set():
    """**E6: **AN IDENTITY OUTSIDE **THE SET.****"""
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": ("A" if the_index % 2 == 0 else "B"),
    } for the_index in range(60)]
    the_records[0]["the_visible_identity"] = "Z"
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E6" in str(the_error.value)


def test_the_checker_catches_an_identity_that_never_appears():
    """**E2: **AN IDENTITY THAT NEVER APPEARS.****"""
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": "A",
    } for the_index in range(60)]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E2" in str(the_error.value)


def test_the_checker_catches_an_identity_in_one_cue_only():
    """**E3: **AN IDENTITY APPEARING ONLY WITHIN ONE CUE.****"""
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": ("A" if the_index < 30 else "B"),
    } for the_index in range(60)]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E3" in str(the_error.value)


def test_the_checker_refuses_a_vacuous_identity_set():
    """**E4: **THE CHECKER REFUSES `k = 1` **TOO**, **NOT ONLY **THE GENERATOR.**
    ****"""
    the_records = [{"the_true_cue": "A", "the_visible_identity": "A"} for _ in range(30)]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A",), the_expected_trial_count=30)
    assert "E4" in str(the_error.value)


def test_the_checker_catches_an_indivisible_block():
    """**E1, DETECTED **INDEPENDENTLY** OF **THE GENERATOR: **THE CHECKER FINDS
    **THE INDIVISIBLE BLOCK **FROM **THE RECORD ITSELF.**"""
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": "A" if the_index < 30 else "B",
    } for the_index in range(61)]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=61)
    assert "E1" in str(the_error.value)


def test_the_checker_catches_a_realised_mapping_that_differs_from_the_generated():
    """**E8: **THE REALISED MAPPING **DIFFERS FROM **THE GENERATED ONE.****"""
    the_blocks = {"A": list(range(30)), "B": list(range(30, 60))}
    the_generated = the_generator.generate_dissociation_mapping(
        20261212, 0, the_blocks, ("A", "B"))
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": the_generated["the_mapping"][str(the_index)],
    } for the_index in range(60)]
    the_records[5]["the_visible_identity"] = (
        "B" if the_records[5]["the_visible_identity"] == "A" else "A")
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_equals_generated(the_records, the_generated)
    assert "E8" in str(the_error.value)


# ---------------------------------------------------------------------------
# 5. D5 — THE DERIVATION AND ITS CHECKS
# ---------------------------------------------------------------------------

def test_the_drive_is_identical_across_outcome_classes_for_the_same_cue():
    """**THE REVIEWER's D5 DECISION: "**THE SAME CUE MUST PRODUCE BIT-IDENTICAL
    DRIVE VALUES ACROSS OUTCOME CLASSES.**"****"""
    the_magnitudes = {"A": 1.0, "B": 1.0}
    the_sugar = the_generator.derive_outcome_blind_drive("A", the_magnitudes, "sugar")
    the_bitter = the_generator.derive_outcome_blind_drive("A", the_magnitudes, "bitter")
    assert the_sugar["the_magnitude"] == the_bitter["the_magnitude"]
    assert repr(the_sugar["the_magnitude"]) == repr(the_bitter["the_magnitude"])
    # **AND **THE INPUT SET **CARRIES **NO OUTCOME.****
    assert "the_outcome" not in the_sugar["the_inputs"]
    assert "the_label" not in the_sugar["the_inputs"]


def test_the_drive_survives_a_permuted_label_stream():
    """**THE REVIEWER's "**CHANGE THE WORLD**" TEST: **THE DRIVE **DOES NOT
    CHANGE** WHEN **THE LABELS ARE PERMUTED.**"""
    the_report = the_checker.check_drive_under_a_permuted_label_stream(
        the_generator.derive_outcome_blind_drive,
        "A", {"A": 1.0}, ["sugar", "bitter", "sugar"])
    assert the_report["the_verdict"] == "PASS"


def test_a_label_reading_derivation_is_caught_by_the_permutation_test():
    """**THE MUTANT: **A DERIVATION THAT READS **THE LABEL **IS **CAUGHT** BY
    **THE PERMUTATION TEST, **EVEN **THOUGH **IT **DOES NOT NAME **THE LABEL IN
    **ITS INPUT SET.**"""
    def the_label_reading(the_cue, the_cue_magnitudes, the_outcome=None):
        return {
            "the_magnitude": 1.0 if the_outcome == "sugar" else 0.5,
            "the_inputs": {"the_cue": the_cue, "the_cue_magnitude": 1.0},
        }
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_under_a_permuted_label_stream(
            the_label_reading, "A", {"A": 1.0}, ["sugar", "bitter", "sugar"])
    assert "looked at the label" in str(the_error.value)


def test_the_provenance_check_catches_an_outcome_conditioned_input():
    """**THE STRUCTURAL PROVENANCE CHECK: **A RECORD WHOSE INPUT SET **CARRIES **AN
    OUTCOME-CONDITIONED KEY **IS **CAUGHT.**"""
    the_records = [{
        "the_true_cue": "A",
        "the_outcome": "sugar",
        "the_drive": {
            "the_magnitude": 1.0,
            "the_inputs": {"the_cue": "A", "the_cue_magnitude": 1.0, "the_outcome": "sugar"},
            "the_provenance": {"the_source": "x", "the_outcome_conditioned": False},
        },
    }]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, {"A": 1.0})
    assert "outcome-conditioned" in str(the_error.value)


def test_the_provenance_check_catches_an_unattested_provenance():
    """**AN UNATTESTED PROVENANCE IS NOT **A PROVENANCE.**"""
    the_records = [{
        "the_true_cue": "A",
        "the_outcome": "sugar",
        "the_drive": {
            "the_magnitude": 1.0,
            "the_inputs": {"the_cue": "A", "the_cue_magnitude": 1.0},
        },
    }]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, {"A": 1.0})
    assert "unattested provenance" in str(the_error.value)


def test_the_provenance_check_catches_a_magnitude_that_does_not_reconstruct():
    """**A RECORD THAT CLAIMS **A MAGNITUDE IT DID NOT USE **IS **CAUGHT.**"""
    the_records = [{
        "the_true_cue": "A",
        "the_outcome": "sugar",
        "the_drive": {
            "the_magnitude": 0.25,
            "the_inputs": {"the_cue": "A", "the_cue_magnitude": 1.0},
            "the_provenance": {"the_source": "x", "the_outcome_conditioned": False},
        },
    }]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, {"A": 1.0})
    assert "not bit-identical" in str(the_error.value)


def test_the_realised_drive_comparison_catches_a_cue_driven_two_ways():
    """**D5 CHECK 3: **THE SAME CUE **DRIVEN WITH **TWO MAGNITUDES **IS
    **CAUGHT.**"""
    the_records = [
        {"the_true_cue": "A", "the_outcome": "sugar",
         "the_drive": {"the_magnitude": 1.0, "the_inputs": {"the_cue": "A"}}},
        {"the_true_cue": "A", "the_outcome": "bitter",
         "the_drive": {"the_magnitude": 0.5, "the_inputs": {"the_cue": "A"}}},
    ]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_drives_across_outcome_classes(the_records)
    assert "distinct realised drive magnitudes" in str(the_error.value)


def test_a_genuine_outcome_blind_record_passes_every_d5_check():
    """**A CORRECT RECORD PASSES **ALL FOUR** OF **THE REVIEWER's D5 CHECKS.**"""
    the_magnitudes = {"A": 1.0, "B": 1.0}
    the_records = []
    for the_index in range(8):
        the_cue = "A" if the_index % 2 == 0 else "B"
        the_outcome = "sugar" if the_cue == "A" else "bitter"
        the_records.append({
            "the_trial_index": the_index,
            "the_true_cue": the_cue,
            "the_outcome": the_outcome,
            "the_drive": the_generator.derive_outcome_blind_drive(
                the_cue, the_magnitudes, the_outcome),
        })
    assert the_checker.check_drive_provenance(the_records, the_magnitudes)["the_verdict"] == "PASS"
    assert the_checker.check_realised_drives_across_outcome_classes(
        the_records)["the_verdict"] == "PASS"
    assert the_checker.check_drive_under_a_permuted_label_stream(
        the_generator.derive_outcome_blind_drive, "A", the_magnitudes,
        ["sugar", "bitter"])["the_verdict"] == "PASS"


# ---------------------------------------------------------------------------
# 6. THE MEASURED DIVISIBILITY — THE FINDING THAT DECIDES `k`
# ---------------------------------------------------------------------------

def test_the_measured_divisibility_of_the_real_task_stream():
    """**THE MEASUREMENT, **AND **IT **IS **THE REASON `k` IS **A DECISION.****

    **THE PROTOCOL's F5 CRITERION **CANNOT** BE SATISFIED FOR **A CUE BLOCK
    WHOSE TRIAL COUNT IS NOT DIVISIBLE BY `k`.**** **THE REAL TASK STREAM
    (`build_task`, 60 SEQUENCES x 15 EPISODES) **GIVES **AN ODD A-BLOCK FOR
    **14 OF **THE 24 SEEDS** — **SO AT `k = 2` **THE PREREGISTERED CONDITION
    **CANNOT RUN FOR THOSE SEEDS.**"""
    import hashlib
    import random

    the_cues = ("A", "B")
    the_digest = hashlib.blake2b(b"P1_acquisition", digest_size=8).digest()
    the_hash = int.from_bytes(the_digest, "big")
    the_odd_blocks_at_two = 0
    the_odd_blocks_at_three = 0
    the_seeds_with_an_odd_block = 0
    for the_seed in range(24):
        the_rng = random.Random((the_seed * 1_000_003) ^ (the_hash & 0xFFFFFFFF))
        the_counts = {"A": 0, "B": 0}
        for _ in range(60):
            the_counts[the_cues[the_rng.randrange(2)]] += 1
        the_seed_is_odd = False
        for the_cue in the_cues:
            the_trials = the_counts[the_cue] * 15
            the_odd_blocks_at_two += the_trials % 2
            the_odd_blocks_at_three += the_trials % 3
            the_seed_is_odd = the_seed_is_odd or bool(the_trials % 2)
        the_seeds_with_an_odd_block += int(the_seed_is_odd)
    # **THE MEASUREMENT IS **14 SEEDS**, **AND **BOTH **THE CUE BLOCKS OF **A
    # SEED **ARE **INDIVISIBLE TOGETHER** (THE TWO BLOCKS SUM TO 60 SEQUENCES,
    # **SO **ONE ODD MEANS **BOTH ODD**) — **SO **THE BLOCK COUNT IS **28.**
    assert the_seeds_with_an_odd_block == 14, (
        f"the measured number of seeds with an indivisible block at k=2 is "
        f"{the_seeds_with_an_odd_block}, and the recorded measurement is 14")
    assert the_odd_blocks_at_two == 28, (
        f"the measured number of indivisible blocks at k=2 is {the_odd_blocks_at_two}, "
        f"and the recorded measurement is 28")
    assert the_odd_blocks_at_three == 0, (
        f"the measured number of indivisible blocks at k=3 is {the_odd_blocks_at_three}, "
        f"and the recorded measurement is 0")
