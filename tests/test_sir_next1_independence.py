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
    #
    # **THE NAME IS MATCHED **ON **A WORD BOUNDARY **AND **WITH **THE
    # `_checks` SUFFIX EXCLUDED, **SO **THE CHECKER's OWN MODULE NAME — **WHICH
    # **CONTAINS **THE GENERATOR's NAME **AS **A PREFIX** — **DOES NOT **TRIP
    # **THE ASSERTION.** **THE EARLIER VERSION OF **THIS ASSERTION USED **A
    # NEGATIVE LOOKAHEAD THAT **DID **NOT **HANDLE **THE PREFIX, **AND **THE
    # TEST FAILED **ON **THE CHECKER's OWN NAME** — **A FALSE POSITIVE, **AND
    # **THE PROOF **IT **WAS **MEANT **TO **GIVE** WAS **NOT **BEING **GIVEN.**
    # **THE GENERATOR's NAME **MUST NOT **APPEAR **IN **ANY **EXECUTABLE
    # **EXPRESSION** — **AND **THE TEST **MUST **LOOK AT **THE CODE, **NOT **THE
    # **PROSE.**** **THE CHECKER's DOCSTRING NAMES **THE GENERATOR **IN
    # **ENGLISH** ("**IT MUST NOT IMPORT `sir_next1_independence.py`**"), **AND
    # **THE FIRST VERSION OF **THIS ASSERTION **SCANNED **THE RAW SOURCE** — **SO
    # **IT FAILED **ON **THE CHECKER's OWN EXPLANATION OF **THE RULE.** **A
    # **PROSE MENTION IS NOT **A CALL, **AND **THE TEST **MUST **DISTINGUISH
    # **THEM.**
    # **THE DOCSTRINGS ARE EXCLUDED **BY **THE AST ITSELF — **THE SOURCE's OWN
    # **PARSER** — **NOT **BY **A LINE FILTER, **WHICH **CANNOT **TELL **A
    # **DOCSTRING **FROM **CODE, **AND **NOT **BY **`ast.dump`, **WHICH
    # **INCLUDES **THE DOCSTRINGS **AS **CONSTANTS** AND **SO **REPORTS **THE
    # **CHECKER's OWN EXPLANATION OF **THE RULE** **AS **A VIOLATION.** **THE
    # **TEST **HAS **NOW **FAILED **ON **THE PROSE **TWICE, **AND **BOTH **TIMES
    # **THE PROSE **WAS **INNOCENT.**
    the_docstrings = set()
    for the_node in ast.walk(the_tree):
        if isinstance(the_node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                                 ast.AsyncFunctionDef)):
            the_body = getattr(the_node, "body", [])
            if the_body and isinstance(the_body[0], ast.Expr) and \
                    isinstance(the_body[0].value, ast.Constant) and \
                    isinstance(the_body[0].value.value, str):
                the_docstrings.add(id(the_body[0].value))
    the_executable_names: list[str] = []
    the_string_constants: list[str] = []
    for the_node in ast.walk(the_tree):
        if isinstance(the_node, ast.Constant) and isinstance(the_node.value, str):
            if id(the_node) in the_docstrings:
                continue  # **A DOCSTRING IS PROSE, NOT A CALL.**
            the_string_constants.append(the_node.value)
        if isinstance(the_node, ast.Name):
            the_executable_names.append(the_node.id)
        elif isinstance(the_node, ast.Attribute):
            the_executable_names.append(the_node.attr)
    the_executable_text = " ".join(the_executable_names)
    assert "sir_next1_independence" not in the_executable_text.replace(
        "sir_next1_independence_checks", ""), (
        "the independent checker names the generator module in executable code, and a "
        "dynamic import by name is a call")
    # **AND **THE **STRING **CONSTANTS **ARE **CHECKED **TOO — **BECAUSE **A
    # **STRING **IS **AN **EXECUTABLE **DYNAMIC IMPORT.**
    for the_value in the_string_constants:
        if "sir_next1_independence" in the_value.replace(
                "sir_next1_independence_checks", ""):
            raise AssertionError(
                f"the independent checker holds the string {the_value!r}, and a "
                f"string naming the generator is a dynamic import waiting to happen")
    # **AND THE GENERATOR IS **NOT **AN ATTRIBUTE OF **THE CHECKER MODULE.****
    assert not hasattr(the_checker, "the_generator"), (
        "the independent checker holds a reference to the generator")


def test_the_checker_cannot_reach_the_generator_by_any_indirect_path():
    """**THE REVIEWER's REQUIREMENT: "**THE AST TEST IS USEFUL, BUT ABSENCE OF
    THE GENERATOR's NAME IN IMPORTS IS NOT, BY ITSELF, PROOF THAT THE CHECKER
    CANNOT REACH IT. **THE CHECKER SHOULD BE TESTED AGAINST INDIRECT ACCESS
    PATHS AS WELL, INCLUDING DYNAMIC IMPORTS AND ALIASES.**"****

    **SO **THIS TEST **ATTACKS **THE CHECKER **THE WAY **AN INDIRECT PATH
    WOULD** — **AND **IT DOES **SO **AT RUNTIME, **BY **THE CHECKER's OWN
    MODULE NAMESPACE:****

    - **THE DYNAMIC IMPORT MACHINERY** (`importlib`, `__import__`, `exec`,
      `eval`, `globals`, `vars`, `getattr` on a module) **MUST NOT BE USED** **IN
      **A WAY THAT COULD REACH **THE GENERATOR.**
    - **THE CHECKER's OWN GLOBALS **MUST NOT **CONTAIN **A REFERENCE TO **THE
      GENERATOR** — **NOR **AN ALIAS OF **ONE** — **WHICH **MEANS **THE TEST
      **MUST **LOOK AT **THE VALUES, **NOT **JUST **THE NAMES.**
    - **AND **THE CHECKER **MUST BE **ABLE TO RUN **WITH **THE GENERATOR
      **NOTHING AT ALL** — **WHICH **IS **THE **DECISIVE **TEST: **THE CHECKER
      **IS EXECUTED IN **A SUBPROCESS **WHERE **THE GENERATOR MODULE IS
      **UNIMPORTABLE, **AND **IT MUST **STILL **PASS.**"""
    import subprocess
    import sys
    import textwrap

    the_source = Path(the_checker.__file__).read_text(encoding="utf-8")
    the_tree = ast.parse(the_source)
    the_forbidden_calls = {"importlib", "__import__", "exec", "eval", "globals",
                           "vars", "compile"}
    for the_node in ast.walk(the_tree):
        the_name = None
        if isinstance(the_node, ast.Call):
            the_func = the_node.func
            if isinstance(the_func, ast.Name):
                the_name = the_func.id
            elif isinstance(the_func, ast.Attribute):
                the_name = the_func.attr
        if the_name in the_forbidden_calls:
            raise AssertionError(
                f"the independent checker calls {the_name!r}, and a dynamic import or "
                f"an exec can reach the generator without naming it in an import")
        if isinstance(the_node, ast.Attribute) and the_node.attr == "import_module":
            raise AssertionError(
                "the independent checker uses importlib.import_module, and that is a "
                "dynamic import by name")

    # **THE CHECKER's OWN GLOBALS **MUST NOT HOLD **THE GENERATOR **OR **AN
    # ALIAS OF IT** — **AND **THE TEST LOOKS AT **THE VALUES.****
    the_generator_module = sys.modules.get("prototypes.sir_next1_independence")
    if the_generator_module is not None:
        for the_name, the_value in vars(the_checker).items():
            if the_value is the_generator_module:
                raise AssertionError(
                    f"the independent checker's global {the_name!r} IS the generator "
                    f"module")
            if the_value is the_generator_module.generate_dissociation_mapping:
                raise AssertionError(
                    f"the independent checker's global {the_name!r} IS the generator's "
                    f"mapping function")
            if the_value is the_generator_module.derive_outcome_blind_drive:
                raise AssertionError(
                    f"the independent checker's global {the_name!r} IS the generator's "
                    f"drive derivation")
            if isinstance(the_value, type(sys)) and the_value.__name__ == "module":
                if the_value.__name__.endswith("sir_next1_independence"):
                    raise AssertionError(
                        f"the independent checker's global {the_name!r} IS a module named "
                        f"{the_value.__name__!r}")

    # **THE DECISIVE TEST: **THE CHECKER **RUNS **WITH **THE GENERATOR
    # UNIMPORTABLE.****
    the_script = textwrap.dedent(f"""
        import sys

        class _TheBlocker:
            def find_module(self, the_name, the_path=None):
                return None
            def find_spec(self, the_name, the_path=None, the_target=None):
                if the_name.endswith("sir_next1_independence") and \
                        not the_name.endswith("sir_next1_independence_checks"):
                    raise ImportError(
                        "the generator is deliberately unimportable in this test")
                return None

        sys.meta_path.insert(0, _TheBlocker())

        sys.path.insert(0, {str(_SIR)!r})
        from prototypes import sir_next1_independence_checks as the_checker

        # **THE GENERATOR **CANNOT **BE **IMPORTED **AT ALL.**
        try:
            import prototypes.sir_next1_independence as the_generator
        except ImportError:
            the_generator = None
        assert the_generator is None, "the generator was importable, so the test proves nothing"

        # **AND **THE CHECKER **STILL **DOES **ITS WORK.****
        # **A GENUINELY DISSOCIATED RECORD: **EACH CUE's BLOCK CARRIES **BOTH**
        # **IDENTITIES **IN EQUAL NUMBERS.** **THE EARLIER FIXTURE PUT IDENTITY
        # 'A' **ONLY** IN CUE 'A', **WHICH **IS **NOT **DISSOCIATED **AT ALL** —
        # **AND **THE CHECKER **CORRECTLY **REJECTED **IT.**
        the_records = []
        for the_index in range(60):
            the_cue = "A" if the_index < 30 else "B"
            the_position = the_index if the_cue == "A" else the_index - 30
            the_records.append({{
                "the_trial_index": the_index,
                "the_true_cue": the_cue,
                "the_visible_identity": "A" if the_position % 2 == 0 else "B",
            }})
        the_report = the_checker.check_realised_independence(
            the_records, ("A", "B"), the_expected_trial_count=60)
        assert the_report["the_verdict"] == "PASS", the_report
        assert the_report["the_maximum_absolute_deviation"] == 0, the_report

        the_generated = {{"the_mapping": {{str(the_record["the_trial_index"]):
                                          the_record["the_visible_identity"]
                                          for the_record in the_records}}}}
        the_report2 = the_checker.check_realised_equals_generated(the_records, the_generated)
        assert the_report2["the_verdict"] == "PASS", the_report2

        print("THE CHECKER RAN WITH THE GENERATOR UNIMPORTABLE")
    """)
    the_result = subprocess.run([sys.executable, "-c", the_script],
                                capture_output=True, text=True, timeout=180)
    assert the_result.returncode == 0, (
        f"the checker could not run with the generator unimportable, which means it "
        f"does reach it indirectly:\n{the_result.stdout}\n{the_result.stderr}")
    assert "THE CHECKER RAN WITH THE GENERATOR UNIMPORTABLE" in the_result.stdout, (
        f"the subprocess did not report success:\n{the_result.stdout}\n{the_result.stderr}")


def test_the_realised_table_reconstruction_is_self_contained():
    """**THE REVIEWER: "**MORE IMPORTANTLY, ITS REALISED-TABLE RECONSTRUCTION MUST
    REMAIN SELF-CONTAINED AND OPERATE ONLY ON RAW TRIAL RECORDS AND DECLARED
    INPUTS.**"****

    **SO **THE RECONSTRUCTION **IS **EXERCISED ON **A RECORD **THAT **CARRIES
    **ONLY **THE RAW FIELDS** — **NO SCHEMA, **NO GENERATOR OUTPUT, **NO
    PRE-SEEDED TABLE — **AND **IT **MUST **PRODUCE **THE TABLE **FROM **THEM
    ALONE.****"""
    the_records = [
        {"the_true_cue": "A", "the_visible_identity": "I0"},
        {"the_true_cue": "A", "the_visible_identity": "I1"},
        {"the_true_cue": "A", "the_visible_identity": "I0"},
        {"the_true_cue": "B", "the_visible_identity": "I1"},
        {"the_true_cue": "B", "the_visible_identity": "I0"},
    ]
    the_table = the_checker.the_contingency_table(the_records)
    assert the_table == {"A": {"I0": 2, "I1": 1}, "B": {"I1": 1, "I0": 1}}, (
        f"the reconstruction did not build the table from the raw records alone: {the_table}")
    # **AND **IT **MUST NOT **BE **ABLE TO **BE **FOOLED **BY **A RECORD
    # **THAT **CARRIES **A PRE-SEEDED TABLE** — **THERE IS **NO SUCH FIELD.**
    the_have = {the_key for the_record in the_records for the_key in the_record}
    assert "the_table" not in the_have
    assert "the_contingency" not in the_have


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
    the_observed = {"the_cue_population_amplitude": 1.0,
                    "the_outcome_population_amplitude": 1.0}
    the_sugar = the_generator.derive_outcome_blind_drive(
        "A", the_magnitudes, "sugar", the_source_values=the_observed)
    the_bitter = the_generator.derive_outcome_blind_drive(
        "A", the_magnitudes, "bitter", the_source_values=the_observed)
    assert the_sugar["the_magnitude"] == the_bitter["the_magnitude"]
    assert repr(the_sugar["the_magnitude"]) == repr(the_bitter["the_magnitude"])
    # **AND **THE INPUT SET **CARRIES **NO OUTCOME.****
    assert "the_outcome" not in the_sugar["the_inputs"]
    assert "the_label" not in the_sugar["the_inputs"]


def test_the_drive_survives_a_permuted_label_stream():
    """**THE REVIEWER's "**CHANGE THE WORLD**" TEST: **THE DRIVE **DOES NOT
    CHANGE** WHEN **THE LABELS ARE PERMUTED.**"""
    the_records = _the_outcome_records(["sugar", "bitter", "sugar"])
    the_report = the_checker.check_drive_under_a_permuted_label_stream(
        the_generator.derive_outcome_blind_drive,
        "A", {"A": 1.0}, ["sugar", "bitter", "sugar"],
        the_permutation=["bitter", "sugar", "sugar"],
        the_source_values={"the_cue_population_amplitude": 1.0,
                           "the_outcome_population_amplitude": 1.0},
        the_records=the_records)
    assert the_report["the_verdict"] == "PASS"


def test_a_label_reading_derivation_is_caught_by_the_permutation_test():
    """**THE MUTANT: **A DERIVATION THAT READS **THE LABEL **IS **CAUGHT** BY
    **THE PERMUTATION TEST, **EVEN **THOUGH **IT **DOES NOT NAME **THE LABEL IN
    **ITS INPUT SET.**"""
    def the_label_reading(the_cue, the_cue_magnitudes, the_outcome=None, *,
                          the_source_values=None):
        # **THE MUTANT **READS **THE **LABEL **AND **NOTHING **ELSE** — **AND **IT
        # **HANDLES **THE **OBSERVED AMPLITUDES **CORRECTLY, **SO **THE **CHECK
        # **CATCHES **EXACTLY **THE **LABEL **READING **AND **NOT **AN
        # **ARTEFACT OF **THE **CALL **CONTRACT.**
        return {
            "the_magnitude": 1.0 if the_outcome == "sugar" else 0.5,
            "the_inputs": {"the_cue": the_cue, "the_cue_magnitude": 1.0},
        }
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_under_a_permuted_label_stream(
            the_label_reading, "A", {"A": 1.0}, ["sugar", "bitter", "sugar"],
            the_permutation=["bitter", "sugar", "sugar"],
            the_source_values={"the_cue_population_amplitude": 1.0,
                               "the_outcome_population_amplitude": 1.0},
            the_records=_the_outcome_records(["sugar", "bitter", "sugar"]))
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
                the_cue, the_magnitudes, the_outcome,
                the_source_values={"the_cue_population_amplitude": 1.0,
                                   "the_outcome_population_amplitude": 1.0}),
        })
    assert the_checker.check_drive_provenance(the_records, the_magnitudes)["the_verdict"] == "PASS"
    assert the_checker.check_realised_drives_across_outcome_classes(
        the_records)["the_verdict"] == "PASS"
    the_actual_stream = [the_record["the_outcome"] for the_record in the_records]
    the_report = the_checker.check_drive_under_a_permuted_label_stream(
        the_generator.derive_outcome_blind_drive, "A", the_magnitudes,
        the_actual_stream,
        the_source_values={"the_cue_population_amplitude": 1.0,
                           "the_outcome_population_amplitude": 1.0},
        the_records=the_records)
    assert the_report["the_verdict"] == "PASS"
    assert the_report["the_outcome_stream_length"] == 8
    assert the_report["the_permuted_stream_length"] == 8


def _the_outcome_records(the_outcomes):
    """**REALISED RECORDS FOR THE PERMUTATION TEST, WITH ACTUAL DRIVES.****"""
    the_magnitudes = {"A": 1.0, "B": 1.0}
    the_records = []
    for the_index, the_outcome in enumerate(the_outcomes):
        the_cue = "A" if the_index % 2 == 0 else "B"
        the_records.append({
            "the_trial_index": the_index,
            "the_true_cue": the_cue,
            "the_outcome": the_outcome,
            "the_drive": the_generator.derive_outcome_blind_drive(
                the_cue, the_magnitudes, the_outcome,
                the_source_values={"the_cue_population_amplitude": 1.0,
                                   "the_outcome_population_amplitude": 1.0}),
        })
    return the_records


def test_missing_outcome_fails_closed_before_the_derivation_runs():
    """**A MISSING REALISED OUTCOME FAILS CLOSED.****"""
    the_records = _the_outcome_records(["sugar", "bitter", "sugar"])
    del the_records[1]["the_outcome"]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_under_a_permuted_label_stream(
            the_generator.derive_outcome_blind_drive, "A", {"A": 1.0},
            the_records=the_records)
    assert "incomplete at trial index 1" in str(the_error.value)


def test_truncated_permutation_fails_closed():
    """**A SHORTENED PERMUTATION CANNOT LEAVE PART OF THE COMPARISON UNCHECKED.****"""
    the_records = _the_outcome_records(["sugar", "bitter", "sugar"])
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_under_a_permuted_label_stream(
            the_generator.derive_outcome_blind_drive, "A", {"A": 1.0},
            the_permutation=["bitter", "sugar"], the_records=the_records)
    assert "length" in str(the_error.value)
    assert "unchecked" in str(the_error.value)


def test_unchanged_permutation_fails_closed():
    """**A NON-TRIVIAL PERMUTATION IS REQUIRED.****"""
    the_records = _the_outcome_records(["sugar", "bitter", "sugar"])
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_under_a_permuted_label_stream(
            the_generator.derive_outcome_blind_drive, "A", {"A": 1.0},
            the_permutation=["sugar", "bitter", "sugar"], the_records=the_records)
    assert "unchanged" in str(the_error.value)


def test_permutation_with_different_elements_fails_closed():
    """**SAME LENGTH IS NOT ENOUGH: THE ELEMENTS MUST ALSO MATCH.****"""
    the_records = _the_outcome_records(["sugar", "bitter", "sugar"])
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_under_a_permuted_label_stream(
            the_generator.derive_outcome_blind_drive, "A", {"A": 1.0},
            the_permutation=["bitter", "bitter", "sugar"], the_records=the_records)
    assert "same elements" in str(the_error.value)


def test_explicit_stream_must_match_the_realised_records():
    """**AN EXPLICIT SYNTHETIC STREAM CANNOT REPLACE THE REALISED STREAM.****"""
    the_records = _the_outcome_records(["sugar", "bitter", "sugar"])
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_under_a_permuted_label_stream(
            the_generator.derive_outcome_blind_drive, "A", {"A": 1.0},
            ["sugar", "bitter"], the_records=the_records)
    assert "does not match the realised trial records" in str(the_error.value)


def test_the_gate_uses_the_full_realised_outcome_stream():
    """**THE GATE'S PERMUTATION TEST USES ALL 60 REALISED OUTCOMES, NOT TWO.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    the_report = the_gate.the_drive_pre_dispatch_gate(_the_complete_gate_evidence())
    the_permutation_report = the_report["the_reports"][
        "the_drive_under_a_permuted_label_stream"]
    assert the_permutation_report["the_outcome_stream_length"] == 60
    assert the_permutation_report["the_permuted_stream_length"] == 60


def test_the_gate_refuses_a_missing_realised_outcome_at_its_boundary():
    """**A MISSING OUTCOME REFUSES THE UNIT AT THE GATE BOUNDARY.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    the_evidence = _the_complete_gate_evidence()
    del the_evidence["the_records"][0]["the_outcome"]
    with pytest.raises(the_gate.PreDispatchGateError) as the_error:
        the_gate.the_drive_pre_dispatch_gate(the_evidence)
    assert "incomplete at trial index 0" in str(the_error.value)


# ---------------------------------------------------------------------------
# 5a. THE CHECKER-SIDE MUTANT COVERAGE — **THE REVIEWER's REQUIREMENT**
#
# "E1–E8 and the D5 mutants should each demonstrate that the relevant defect
#  is detected **by the checker itself**. A test that only detects a defect in
#  the generator is not evidence that the independent checker would reject a bad
#  realised record."
#
# **SO **EVERY MUTANT BELOW **IS **A **REALISED RECORD** THAT IS **WRONG** — **AND
# **THE **CHECKER** MUST **REJECT **IT.**** **THE GENERATOR IS **NOT **INVOLVED
# **IN **ANY **OF **THEM.**
# ---------------------------------------------------------------------------

def _the_dissociated_records(the_cue_blocks, the_identities):
    """**A REALISED RECORD **WITH **THE RAW FIELDS ONLY.****"""
    the_records = []
    for the_cue, the_count in the_cue_blocks:
        for the_index in range(the_count):
            the_records.append({
                "the_trial_index": the_index,
                "the_true_cue": the_cue,
                "the_visible_identity": the_identities[
                    (the_offset := the_index) % len(the_identities)],
            })
    return the_records


def test_e1_is_caught_by_the_checker_on_a_realised_record():
    """**E1: **AN INDIVISIBLE CUE BLOCK, **DETECTED **BY **THE CHECKER **FROM
    **THE RECORD ITSELF** — **NOT **BY **THE GENERATOR.****"""
    the_records = _the_dissociated_records([("A", 30), ("B", 31)], ("A", "B"))
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=61)
    assert "E1" in str(the_error.value)


def test_e2_is_caught_by_the_checker_on_a_realised_record():
    """**E2: **AN IDENTITY THAT NEVER APPEARS.****"""
    the_records = _the_dissociated_records([("A", 30), ("B", 30)], ("A",))
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E2" in str(the_error.value)


def test_e3_is_caught_by_the_checker_on_a_realised_record():
    """**E3: **AN IDENTITY APPEARING ONLY WITHIN ONE CUE.****"""
    the_records = _the_dissociated_records([("A", 30), ("B", 30)], ("A",))
    the_records[30]["the_visible_identity"] = "B"
    the_records[31]["the_visible_identity"] = "B"
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E3" in str(the_error.value)


def test_e4_is_caught_by_the_checker_on_a_realised_record():
    """**E4: `k = 1` IS VACUOUS **AND **THE CHECKER **REFUSES IT.****"""
    the_records = _the_dissociated_records([("A", 30)], ("A",))
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A",),
                                                the_expected_trial_count=30)
    assert "E4" in str(the_error.value)


def test_e5_is_caught_by_the_checker_on_a_realised_record():
    """**E5: **A TRIAL WITH NO RECORDED IDENTITY.****"""
    the_records = _the_dissociated_records([("A", 30), ("B", 30)], ("A", "B"))
    del the_records[3]["the_visible_identity"]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "no recorded visible identity" in str(the_error.value)


def test_e6_is_caught_by_the_checker_on_a_realised_record():
    """**E6: **AN IDENTITY OUTSIDE **THE SET.****"""
    the_records = _the_dissociated_records([("A", 30), ("B", 30)], ("A", "B"))
    the_records[7]["the_visible_identity"] = "Z"
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E6" in str(the_error.value)


def test_e7_is_caught_by_the_checker_on_a_realised_record():
    """**E7: **A TRIAL-COUNT MISMATCH — **A DROPPED TRIAL **CANNOT SHRINK **THE
    TABLE INTO COMPLIANCE.****"""
    the_records = _the_dissociated_records([("A", 30), ("B", 30)], ("A", "B"))
    del the_records[12]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_independence(the_records, ("A", "B"),
                                                the_expected_trial_count=60)
    assert "E7" in str(the_error.value)


def test_e8_is_caught_by_the_checker_on_a_realised_record():
    """**E8: **THE REALISED MAPPING **DIFFERS FROM **THE GENERATED ONE.****
    **AND **THE GENERATED MAPPING **IS **PASSED IN **AS DATA** — **THE
    GENERATOR IS **NOT **CALLED.****"""
    the_generated = {"the_mapping": {str(the_index): ("A" if the_index % 2 == 0 else "B")
                                     for the_index in range(60)}}
    the_records = _the_dissociated_records([("A", 30), ("B", 30)], ("A", "B"))
    the_records[3]["the_visible_identity"] = (
        "B" if the_records[3]["the_visible_identity"] == "A" else "A")
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_equals_generated(the_records, the_generated)
    assert "E8" in str(the_error.value)


def test_the_d5_mutants_are_caught_by_the_checker_on_realised_records():
    """**THE D5 MUTANTS, **EACH **DETECTED **BY **THE CHECKER **ON **A BAD
    REALISED RECORD.****"""
    the_magnitudes = {"A": 1.0, "B": 1.0}

    def the_good_records():
        the_records = []
        for the_index in range(8):
            the_cue = "A" if the_index % 2 == 0 else "B"
            the_outcome = "sugar" if the_cue == "A" else "bitter"
            the_records.append({
                "the_trial_index": the_index,
                "the_true_cue": the_cue,
                "the_outcome": the_outcome,
                "the_drive": the_generator.derive_outcome_blind_drive(
                    the_cue, the_magnitudes, the_outcome,
                    the_source_values={"the_cue_population_amplitude": 1.0,
                                       "the_outcome_population_amplitude": 1.0}),
            })
        return the_records

    # **THE GOOD RECORD **PASSES — **OR **THE MUTANTS BELOW **PROVE NOTHING.**
    the_checker.check_drive_provenance(the_good_records(), the_magnitudes)

    # **MUTANT 1: **THE HARNESS **APPLIED **AN OUTCOME-CONDITIONED AMPLITUDE AND
    # **RECORDED **IT **HONESTLY** — **SO **THE PROVENANCE CHECK **MUST **CATCH
    # **THE **DISAGREEMENT **BETWEEN **THE RECORDED SOURCE **AND** **THE DRIVE.**
    the_records = the_good_records()
    the_records[0]["the_drive"]["the_source_values"]["the_outcome_population_amplitude"] = 0.5
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, the_magnitudes)
    assert "outcome population's amplitude disagree" in str(the_error.value)

    # **MUTANT 2: **THE RECORDED SOURCE VALUE **DOES NOT REPRODUCE **THE DRIVE.**
    the_records = the_good_records()
    the_records[1]["the_drive"]["the_source_values"]["the_cue_population_amplitude"] = 0.25
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, the_magnitudes)
    assert "does not reproduce the drive" in str(the_error.value)

    # **MUTANT 3: **AN OUTCOME-CONDITIONED SOURCE **UNDER **AN UNEXPECTED NAME.**
    the_records = the_good_records()
    the_records[2]["the_drive"]["the_source_values"]["the_sugar_specific_gain"] = 1.0
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, the_magnitudes)
    # **THE MESSAGE **IS **THE POSITIVE LIST's** — **AND **THAT IS **THE POINT:
    # **THE SOURCE **IS **REJECTED **BECAUSE **IT **IS NOT **ONE OF **THE
    # **DECLARED **OUTCOME-FREE **SOURCES**, **NOT **ONLY **BECAUSE **ITS NAME
    # **LOOKED **SUSPICIOUS.**
    assert ("not outcome-independent" in str(the_error.value)
            or "not one of the declared outcome-free sources" in str(the_error.value))

    # **MUTANT 4: **A DECLARED RULE **THAT **IS NOT **THE OUTCOME-FREE ONE.**
    the_records = the_good_records()
    the_records[3]["the_drive"]["the_rule"] = "the_outcome_magnitude"
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, the_magnitudes)
    assert "the only outcome-free rule" in str(the_error.value)

    # **MUTANT 5: **THE SAME CUE **DRIVEN **TWO **WAYS **ACROSS **THE OUTCOME
    # CLASSES.**
    the_records = the_good_records()
    the_records[1]["the_drive"]["the_magnitude"] = 0.5
    the_records[1]["the_drive"]["the_inputs"]["the_cue_magnitude"] = 0.5
    the_records[1]["the_drive"]["the_source_values"]["the_cue_population_amplitude"] = 0.5
    the_records[1]["the_drive"]["the_source_values"]["the_outcome_population_amplitude"] = 0.5
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_drives_across_outcome_classes(the_records)
    assert "distinct realised drive magnitudes" in str(the_error.value)

    # **MUTANT 6: **THE PROVENANCE **IS **NOT **ATTESTED.**
    the_records = the_good_records()
    del the_records[4]["the_drive"]["the_provenance"]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, the_magnitudes)
    assert "unattested provenance" in str(the_error.value)


def test_the_k_five_ruling_satisfies_every_seed():
    """**THE REVIEWER's RULING IS `k = 5`, **AND **THE CLAIM **IT MAKES —
    "**IT DIVIDES THE 15-SEQUENCE BLOCK, SO THE ZERO-DEVIATION CRITERION REMAINS
    ATTAINABLE FOR EVERY SEED**" — **MUST BE **TRUE **ON **THE REAL TASK
    STREAM.****"""
    import hashlib
    import random

    the_cues = ("A", "B")
    the_digest = hashlib.blake2b(b"P1_acquisition", digest_size=8).digest()
    the_hash = int.from_bytes(the_digest, "big")
    the_k = the_generator.THE_RULED_IDENTITY_SET_SIZE
    assert the_k == 5
    for the_seed in range(24):
        the_rng = random.Random((the_seed * 1_000_003) ^ (the_hash & 0xFFFFFFFF))
        the_counts = {"A": 0, "B": 0}
        for _ in range(60):
            the_counts[the_cues[the_rng.randrange(2)]] += 1
        for the_cue in the_cues:
            the_trials = the_counts[the_cue] * 15
            assert the_trials % the_k == 0, (
                f"the seed {the_seed}'s {the_cue} block holds {the_trials} trials, which "
                f"is not divisible by k={the_k}")
    # **AND **THE FIVE IDENTITIES **MUST FIT INSIDE **THE ALS's OWN CUE FEATURE
    # SPACE.** **THE HARNESS's REAL DRIVER DECLARES `cue_feature_dim = 8`.**
    the_harness = (sir_path := (_SIR / "prototypes" / "sir_ice_harness.py")).read_text(
        encoding="utf-8", errors="replace")
    assert "self.cue_feature_dim = 8" in the_harness, (
        "the ALS's cue feature dimension is no longer 8, so the k=5 ruling's fit "
        "within it must be re-checked")
    assert len(the_generator.THE_IDENTITY_TO_ALS_COLUMN) == the_k
    assert max(the_generator.THE_IDENTITY_TO_ALS_COLUMN.values()) < 8


# ---------------------------------------------------------------------------
# 5b. THE REVIEWER's D5-1 AND D5-2, AND **THE D3 COVERAGE REQUIREMENT
# ---------------------------------------------------------------------------

def test_d5_1_the_generator_refuses_to_invent_the_applied_amplitudes():
    """**D5-1: "**THE GENERATOR CAN MANUFACTURE ITS OWN PROVENANCE […] WHEN
    `the_source_values` IS OMITTED, **THE GENERATOR […] RECORDS **THE DERIVED
    MAGNITUDE AS **THE CUE POPULATION AMPLITUDE […] AND RECORDS THAT SAME
    MAGNITUDE AS **THE OUTCOME POPULATION AMPLITUDE. […] **THAT CREATES A
    PLAUSIBLE-LOOKING PROVENANCE RECORD WITHOUT REQUIRING EITHER VALUE TO HAVE
    BEEN CAPTURED FROM **THE HARNESS's ACTUAL APPLIED AMPLITUDES.**"****

    **SO: **THE AMPLITUDES **ARE **NOW **A **REQUIRED **KEYWORD-ONLY **ARGUMENT**
    **— **AND **THE CALL **CANNOT **OMIT **THEM — **AND **THE GENERATOR **RAISES
    **IF **THEY **ARE **NOT **SUPPLIED **OR **IF **THEY **ARE **INCOMPLETE.**"""
    with pytest.raises(TypeError):
        # **THE SOURCE VALUES **CANNOT **BE **OMITTED — **THE SIGNATURE **REQUIRES
        # **THEM.**
        the_generator.derive_outcome_blind_drive("A", {"A": 1.0}, "sugar")
    with pytest.raises(ValueError):
        # **AND **AN **INCOMPLETE **SET **IS **REFUSED — **THE OUTCOME
        # **POPULATION's AMPLITUDE **CANNOT **BE **OMITTED **AND **ASSUMED.**
        the_generator.derive_outcome_blind_drive(
            "A", {"A": 1.0}, "sugar",
            the_source_values={"the_cue_population_amplitude": 1.0})


def test_d5_1_the_generator_refuses_a_source_that_contradicts_the_drive():
    """**A RECORD **CANNOT **CLAIM **A SOURCE **THAT **CONTRADICTS **THE DRIVE.**"""
    with pytest.raises(ValueError):
        the_generator.derive_outcome_blind_drive(
            "A", {"A": 1.0}, "sugar",
            the_source_values={"the_cue_population_amplitude": 0.25,
                               "the_outcome_population_amplitude": 0.25})


def test_d5_2_a_missing_outcome_amplitude_is_rejected_by_the_checker():
    """**D5-2: "**THE CHECKER REJECTS A MISMATCHING OUTCOME AMPLITUDE WHEN ONE IS
    PRESENT. **BUT IT DOES NOT REQUIRE THAT VALUE TO BE PRESENT. […] ITS
    ABSENCE MUST FAIL CLOSED.**"****

    **SO: **A RECORD **WITHOUT **THE OUTCOME POPULATION's AMPLITUDE **IS
    **REJECTED — **AND **THE CHECKER'S OWN MESSAGE **SAYS **WHY.**"""
    the_records = [{
        "the_true_cue": "A",
        "the_outcome": "sugar",
        "the_drive": {
            "the_magnitude": 1.0,
            "the_inputs": {"the_cue": "A", "the_cue_magnitude": 1.0},
            "the_source_values": {"the_cue_population_amplitude": 1.0},
            "the_rule": the_checker.THE_OUTCOME_FREE_AMPLITUDE_RULE,
            "the_provenance": {"the_source": "x", "the_outcome_conditioned": False},
        },
    }]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, {"A": 1.0})
    assert "must fail closed" in str(the_error.value)


def test_d5_2_a_missing_cue_amplitude_is_rejected_by_the_checker():
    """**THE CUE POPULATION's AMPLITUDE **IS **ALSO **MANDATORY.**"""
    # **THE RECORD **IS **BUILT **BY **HAND** — **AND **THAT IS **THE POINT:
    # **THE **GENERATOR **NO **LONGER **PRODUCES **A **RECORD **WITHOUT **THE
    # **OBSERVED AMPLITUDES, **SO **A **HAND-BUILT **ONE **IS **EXACTLY **THE
    # **FORGERY **THE **CHECKER **MUST **REJECT.**
    the_records = [{
        "the_true_cue": "A",
        "the_outcome": "sugar",
        "the_drive": {
            "the_magnitude": 1.0,
            "the_inputs": {"the_cue": "A", "the_cue_magnitude": 1.0},
            "the_source_values": {"the_outcome_population_amplitude": 1.0},
            "the_rule": the_checker.THE_OUTCOME_FREE_AMPLITUDE_RULE,
            "the_provenance": {"the_source": "x", "the_outcome_conditioned": False},
        },
    }]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_drive_provenance(the_records, {"A": 1.0})
    # **THE **RECORD **DECLARES **THE **OUTCOME-FREE **RULE **BUT **RECORDS **NO
    # **VALUE **UNDER **IT — **AND **THAT IS **THE **MISSING-AMPLITUDE **CASE
    # **EXACTLY.**** **THE **ASSERTION **IS **ON **THE **SUBSTANCE** — **THAT **THE
    # **MISSING **OBSERVATION **IS **NAMED** — **AND NOT **ON **ONE **PARTICULAR
    # **WORDING**, **BECAUSE **THE **CHECKER **HAS **MORE **THAN **ONE **WAY **OF
    # **SAYING **IT** — **AND **THE **FIRST VERSION OF **THIS ASSERTION **NAMED
    # **ONLY **ONE **OF **THEM.**
    the_message = str(the_error.value)
    assert ("records no value under it" in the_message
            or "does not reproduce the drive" in the_message), the_message
    assert "must not be dispatched" in the_message


def test_d3_the_generated_mapping_must_cover_exactly_the_complete_trial_set():
    """**THE REVIEWER's D3 INTEGRATION REQUIREMENT: "**IT ITERATES OVER GENERATED
    MAPPING ENTRIES, BUT DOES NOT INDEPENDENTLY REJECT EXTRA REALISED RECORDS OR
    AN INCOMPLETE GENERATED MAPPING. […] **THE INTEGRATION MUST ALSO ESTABLISH
    THAT **THE GENERATED MAPPING COVERS EXACTLY **THE COMPLETE SET OF TRIAL
    INDICES.**"****

    **SO: **AN INCOMPLETE **GENERATED MAPPING, **A GENERATED MAPPING **WITH **AN
    EXTRA **ENTRY, **AND **AN **EXTRA **REALISED RECORD **ARE **EACH
    **REJECTED.**"""
    the_records = [{
        "the_trial_index": the_index,
        "the_true_cue": "A" if the_index < 30 else "B",
        "the_visible_identity": ("A" if (the_index % 2 == 0) else "B"),
    } for the_index in range(60)]

    # **THE COMPLETE, CORRECT **MAPPING **PASSES.**
    the_good = {"the_mapping": {str(the_record["the_trial_index"]):
                                 the_record["the_visible_identity"]
                                 for the_record in the_records}}
    the_checker.check_realised_equals_generated(the_records, the_good)

    # **AN INCOMPLETE GENERATED MAPPING **IS **REJECTED.**
    the_short = {"the_mapping": {str(the_record["the_trial_index"]):
                                  the_record["the_visible_identity"]
                                  for the_record in the_records[:-1]}}
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_equals_generated(the_records, the_short)
    assert "E7" in str(the_error.value)
    assert "omits the trial indices" in str(the_error.value)

    # **A GENERATED MAPPING **WITH **AN **EXTRA **ENTRY **IS **REJECTED.**
    the_long = {"the_mapping": dict(the_good["the_mapping"])}
    the_long["the_mapping"]["60"] = "A"
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_equals_generated(the_records, the_long)
    assert "E7" in str(the_error.value)

    # **AN **EXTRA **REALISED **RECORD **IS **REJECTED** — **THE **REALISED
    # **RECORD's **COUNT **IS **NOT **TAKEN **ON **TRUST **FROM **THE
    # **GENERATED **MAPPING.**
    the_extra = the_records + [{"the_trial_index": 60, "the_true_cue": "B",
                                 "the_visible_identity": "A"}]
    with pytest.raises(the_checker.IndependenceCheckError) as the_error:
        the_checker.check_realised_equals_generated(the_extra, the_good)
    assert "E7" in str(the_error.value)


# ---------------------------------------------------------------------------
# 5c. THE SINGLE PRE-DISPATCH GATE — ONE MANDATORY EVIDENCE OBJECT
# ---------------------------------------------------------------------------

def _the_complete_gate_evidence():
    """**A COMPLETE OBJECT THAT PASSES BOTH THE D3 AND D5 GATES.****"""
    the_identities = ("I0", "I1", "I2", "I3", "I4")
    the_records = []
    for the_index in range(60):
        the_cue = "A" if the_index < 30 else "B"
        the_position = the_index if the_cue == "A" else the_index - 30
        the_outcome = "sugar" if the_cue == "A" else "bitter"
        the_records.append({
            "the_trial_index": the_index,
            "the_true_cue": the_cue,
            "the_visible_identity": the_identities[the_position % 5],
            "the_outcome": the_outcome,
            "the_drive": {
                "the_magnitude": 1.0,
                "the_inputs": {"the_cue": the_cue, "the_cue_magnitude": 1.0},
                "the_source_values": {
                    "the_cue_population_amplitude": 1.0,
                    "the_outcome_population_amplitude": 1.0,
                },
                "the_rule": the_checker.THE_OUTCOME_FREE_AMPLITUDE_RULE,
                "the_provenance": {
                    "the_source": "the_cue_population_drive_amplitude",
                    "the_outcome_conditioned": False,
                },
            },
        })
    return {
        "the_records": the_records,
        "the_generated_mapping": {
            "the_mapping": {
                str(the_record["the_trial_index"]): the_record["the_visible_identity"]
                for the_record in the_records
            }
        },
        "the_identity_set": the_identities,
        "the_expected_trial_count": 60,
        "the_cue_magnitudes": {"A": 1.0, "B": 1.0},
        "the_derive": the_generator.derive_outcome_blind_drive,
    }


def test_the_combined_gate_runs_both_conditions_from_one_complete_object():
    """**THE COMBINED GATE RUNS D3 AND D5 UNCONDITIONALLY.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    the_report = the_gate.the_pre_dispatch_gate(_the_complete_gate_evidence())
    assert the_report["the_verdict"] == "PASS"
    assert the_report["the_gates_that_ran"] == [
        "the_identity_dissociation", "the_outcome_blind_drive"]


def test_the_gate_runs_all_three_d3_checks_and_refuses_on_any_failure():
    """**THE D3 GATE RUNS ALL THREE CHECKS.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    the_report = the_gate.the_dissociation_pre_dispatch_gate(
        _the_complete_gate_evidence())
    assert the_report["the_verdict"] == "PASS"
    assert set(the_report["the_reports"]) == {
        "the_realised_independence", "the_realised_equals_the_generated",
        "the_acquisition_completeness"}

    the_evidence = _the_complete_gate_evidence()
    the_evidence["the_expected_trial_count"] = 59
    with pytest.raises(the_gate.PreDispatchGateError) as the_error:
        the_gate.the_dissociation_pre_dispatch_gate(the_evidence)
    assert "must not be dispatched" in str(the_error.value)


def test_the_gate_refuses_a_unit_with_no_verification_to_report():
    """**AN EMPTY EVIDENCE OBJECT IS REFUSED, NOT PASSED VACUOUSLY.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    with pytest.raises(the_gate.PreDispatchGateError) as the_error:
        the_gate.the_pre_dispatch_gate({})
    assert "missing the required fields" in str(the_error.value)


@pytest.mark.parametrize("the_field", [
    "the_records",
    "the_generated_mapping",
    "the_identity_set",
    "the_expected_trial_count",
    "the_cue_magnitudes",
    "the_derive",
])
def test_each_required_evidence_field_is_mandatory(the_field):
    """**OMITTING EACH REQUIRED FIELD INDEPENDENTLY REFUSES THE UNIT.****

    **THIS COVERS BOTH OPTIONAL-GATE BYPASSES: **NO D3-ONLY PASS AND NO
    D5-ONLY PASS.**
    """
    from prototypes import sir_next1_independence_gate as the_gate
    the_evidence = _the_complete_gate_evidence()
    del the_evidence[the_field]
    with pytest.raises(the_gate.PreDispatchGateError) as the_error:
        the_gate.the_pre_dispatch_gate(the_evidence)
    assert the_field in str(the_error.value)
    assert "no check was run" in str(the_error.value)


def test_the_d5_gate_rejects_a_missing_derivation_callable():
    """**THE D5 PERMUTATION TEST CANNOT BE SKIPPED BY OMITTING THE DERIVATION.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    the_evidence = _the_complete_gate_evidence()
    the_evidence["the_derive"] = None
    with pytest.raises(the_gate.PreDispatchGateError) as the_error:
        the_gate.the_drive_pre_dispatch_gate(the_evidence)
    assert "the_derive" in str(the_error.value)


def test_the_d5_gate_rejects_a_non_callable_derivation():
    """**A NON-CALLABLE DERIVATION IS NOT A DERIVATION.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    the_evidence = _the_complete_gate_evidence()
    the_evidence["the_derive"] = "not callable"
    with pytest.raises(the_gate.PreDispatchGateError) as the_error:
        the_gate.the_pre_dispatch_gate(the_evidence)
    assert "derivation callable" in str(the_error.value)


def test_the_d5_gate_refuses_a_fabricated_provenance():
    """**THE D5 GATE REFUSES A RECORD WITH A REMOVED OBSERVATION.****"""
    from prototypes import sir_next1_independence_gate as the_gate
    the_evidence = _the_complete_gate_evidence()
    the_evidence["the_records"][0]["the_drive"]["the_source_values"].pop(
        "the_outcome_population_amplitude")
    with pytest.raises(the_gate.PreDispatchGateError) as the_error:
        the_gate.the_drive_pre_dispatch_gate(the_evidence)
    assert "must not be dispatched" in str(the_error.value)
    assert "drive provenance check failed" in str(the_error.value)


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
