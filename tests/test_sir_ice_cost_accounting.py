"""THE COLLECTOR'S ACCOUNTING MUST BE EXCLUSIVE, COMPLETE AND HONEST.

THREE REGRESSIONS, ONE FOR EACH DEFECT THE FIRST REAL RUN FOUND:
  1. the totals double-counted the nested stages;
  2. the substrate's acquisition protocol had no stage, so 48% of the most
     expensive cell was invisible;
  3. the provenance claimed every value was observed while carrying a
     calculated aggregate that was wrong.
"""
import ast
from pathlib import Path

from prototypes.sir_ice_harness import PhaseTelemetry

HARNESS = Path(__file__).resolve().parents[1] / "prototypes" / "sir_ice_harness.py"


def test_the_nesting_relation_is_declared_and_acyclic():
    children = set()
    for parent, kids in PhaseTelemetry.NESTING.items():
        assert parent in PhaseTelemetry.STAGES, (
            f"the nesting relation names {parent!r}, which is not a stage")
        for kid in kids:
            assert kid in PhaseTelemetry.STAGES, (
                f"{parent!r} lists {kid!r}, which is not a stage")
            assert kid != parent, "a stage cannot be its own child"
            children.add(kid)
    # ACYCLIC: no stage may reach itself through the child relation.
    def reaches(start, target, seen=None):
        seen = seen if seen is not None else set()
        if start in seen:
            return False
        seen.add(start)
        for kid in PhaseTelemetry.NESTING.get(start, ()):
            if kid == target or reaches(kid, target, seen):
                return True
        return False
    for stage in PhaseTelemetry.STAGES:
        assert not reaches(stage, stage), (
            f"the nesting relation has a cycle through {stage!r}")


def test_the_top_level_stages_are_those_that_are_not_a_child():
    top = set(PhaseTelemetry._the_top_level_stages())
    children = set()
    for kids in PhaseTelemetry.NESTING.values():
        children.update(kids)
    assert top == (set(PhaseTelemetry.STAGES) - children), (
        "the top-level stages must be exactly the stages that are not a "
        "child of any other stage. The leaves are children too.")


def test_the_totals_are_the_top_level_sum_and_not_the_sum_of_every_stage():
    tel = PhaseTelemetry(enabled=True)
    with tel.stage("acquisition"):
        with tel.stage("substrate_trial"):
            pass
    with tel.stage("substrate_trial"):
        pass
    out = tel.as_dict()
    top = PhaseTelemetry._the_top_level_stages()
    expected = sum(out["the_stages"][s]["wall_s"] for s in top
                   if s in out["the_stages"])
    assert out["the_totals"]["wall_s"] == round(expected, 6), (
        "the totals must be the top-level stages' sum")
    assert "the_sum_of_every_stage_wall_s" in out, (
        "the old double-counting sum must be preserved and labelled, so the "
        "correction is auditable")


def test_the_exclusive_duration_excludes_the_children():
    tel = PhaseTelemetry(enabled=True)
    with tel.stage("acquisition"):
        with tel.stage("substrate_trial"):
            pass
    out = tel.as_dict()
    acq = out["the_stages"]["acquisition"]
    sub = out["the_stages"]["substrate_trial"]
    assert acq["the_inclusive_s"] >= acq["the_exclusive_s"], (
        "the exclusive duration cannot exceed the inclusive one")
    # THE TOLERANCE MUST EXCEED THE COLLECTOR'S ROUNDING. The exclusive
    # duration is computed from the children's RAW wall values and then
    # rounded; the assertion compares it against the children's ROUNDED
    # inclusive values. The two can differ by a microsecond or so.
    assert abs(acq["the_exclusive_s"] - (acq["the_inclusive_s"]
                                         - sub["the_inclusive_s"])) < 1e-3, (
        "the exclusive duration is the inclusive minus the children's "
        "inclusive")


def test_the_provenance_distinguishes_observed_from_calculated():
    out = PhaseTelemetry(enabled=True).as_dict()
    prov = out["the_provenance"]
    assert isinstance(prov, dict), "the provenance must be structured"
    for key in ("the_observed", "the_calculated",
                "the_calculation_of_the_exclusive_duration",
                "the_calculation_of_the_totals"):
        assert key in prov, f"the provenance must carry {key!r}"


def test_the_acquisition_call_site_is_wrapped_in_its_own_stage():
    """THE STATIC GUARD: THE SUBSTRATE'S ACQUISITION PROTOCOL MUST BE TIMED.

    It is a PROTOCOL - 15 extra trials per sequence - and a protocol is not
    measured by timing its invocation. The call site must be wrapped in the
    `substrate_acquisition` stage.
    """
    source = HARNESS.read_text(encoding="utf-8")
    tree = ast.parse(source)
    found = False
    # THE SEARCH MUST GO FROM THE `with` DOWN TO THE CALL, NOT THE OTHER WAY
    # ROUND. The first version walked the CALL's own subtree looking for an
    # enclosing `with`, which can never succeed: an enclosing node is not in
    # its descendant's subtree. The test failed for that reason and it looked
    # exactly like a finding about the harness.
    for node in ast.walk(tree):
        if not isinstance(node, ast.With):
            continue
        contexts = [ast.unparse(item.context_expr) for item in node.items]
        if not any("_telemetry_stage" in c and "substrate_acquisition" in c
                   for c in contexts):
            continue
        for sub in ast.walk(node):
            if (isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
                    and sub.func.attr == "_acquire_associations"):
                found = True
    assert found, (
        "the substrate's acquisition protocol is not wrapped in the "
        "`substrate_acquisition` stage - it was 48% of the Icarus-learning "
        "cell and it was invisible")


def test_the_acquisition_stage_exists():
    assert "substrate_acquisition" in PhaseTelemetry.STAGES
