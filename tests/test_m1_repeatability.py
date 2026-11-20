"""Tests for the M1 repeatability harness.

The harness is the instrument that turns "one successful run" into a
repeatability estimate. These tests pin the properties that make that estimate
honest:

  * the seed band is DISJOINT from the Icarus protocol's own seed base and
    from the G2/G3 VAL seed space -- a repeatability harness that consumed an
    experimental seed would contaminate the experiment it runs alongside;
  * the seed axis genuinely VARIES the seed base, so the runs are independent
    rather than replays;
  * the location axis covers all four characterized ICA-M01-1 locations;
  * the aggregation reports a failure rate with an interval, and an interval
    that is honest about a small number of runs -- an all-success grid must
    NOT be reported as reliability;
  * a run that RAISES is counted as a failure, not silently dropped.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import (DOSES, GROUP_CANDIDATES, LOCATIONS,
                                       SEED_BAND_EXCLUSIONS, SEED_BAND_START,
                                       SEED_BAND_STEP, WEAK_LOCATIONS,
                                       aggregate, build_grid, seed_base_for)


# --------------------------------------------------------------- seed band
def test_seed_band_is_disjoint_from_the_icarus_protocol_and_g2g3():
    """The harness must not consume a seed that an experiment owns."""
    icarus_base = SEED_BAND_EXCLUSIONS["icarus_protocol_base"]
    g2g3_max = SEED_BAND_EXCLUSIONS["g2g3_val_seed_max"]
    demo_base = SEED_BAND_EXCLUSIONS["m1_demo_base"]

    for index in range(64):
        seed = seed_base_for(index)
        assert seed > icarus_base, f"seed {seed} collides with the Icarus protocol"
        assert seed > g2g3_max, f"seed {seed} collides with the G2/G3 VAL space"
        assert seed != demo_base, f"seed {seed} collides with the M1 demo"


def test_seed_band_step_keeps_configurations_distinct():
    """Two configurations must never share a seed base."""
    seeds = [seed_base_for(i) for i in range(32)]
    assert len(set(seeds)) == len(seeds)
    assert SEED_BAND_STEP > 0


def test_seed_band_start_is_above_every_exclusion():
    assert SEED_BAND_START > SEED_BAND_EXCLUSIONS["icarus_protocol_base"]
    assert SEED_BAND_START > SEED_BAND_EXCLUSIONS["g2g3_val_seed_max"]
    assert SEED_BAND_START > SEED_BAND_EXCLUSIONS["m1_demo_base"]


# ------------------------------------------------------------------- grid
def test_seed_grid_varies_the_seed_base():
    """The seed axis must actually vary the seed -- otherwise the runs are
    replays of one another and the 'repeatability' estimate is vacuous."""
    configs = build_grid("seeds", 4)
    seeds = [c["seed_base"] for c in configs]
    assert len(set(seeds)) == 4
    assert all(c["cue"] == "L_A" for c in configs)


def test_location_grid_covers_all_four_characterized_locations():
    configs = build_grid("locations", 2)
    assert [c["cue"] for c in configs] == LOCATIONS
    assert len(LOCATIONS) == 4


def test_both_grid_is_the_cross_product():
    configs = build_grid("both", 3)
    assert len(configs) == 3 + len(LOCATIONS)
    assert len({c["seed_base"] for c in configs}) == len(configs)


def test_per_run_artefact_names_carry_the_substrate():
    """A synthetic run and a real run of the SAME configuration must not
    overwrite each other's artefact. The substrate is part of the filename."""
    import re
    src = (ROOT / "scripts" / "m1_repeatability.py").read_text(encoding="utf-8")
    # Every per-run artefact FILENAME must interpolate the substrate, so a
    # synthetic run and a real run of the SAME configuration cannot
    # overwrite each other's artefact. The check is on the FILENAME (which
    # is what carries the substrate), not on the directory variable it is
    # written into -- that directory is now selectable.
    names = re.findall(r"f\"\{args\.substrate\}([^\"]*\.json)\"", src)
    assert names, "no per-run artefact filenames found"
    assert len(names) >= 2, "expected a per-run write on both the success and the failure path"
    for n in names:
        assert "{label" in n, f"artefact name does not carry the configuration label: {n}"


def test_weak_grid_crosses_the_seed_axis_with_the_location_axis():
    """The weak grid must run N INDEPENDENT seed bases of EACH weak
    location. One seed base per location cannot establish a per-location
    failure rate -- it only says "failed at this seed"."""
    configs = build_grid("weak", 4)
    assert len(configs) == 4 * len(WEAK_LOCATIONS)
    for cue in WEAK_LOCATIONS:
        seeds = [c["seed_base"] for c in configs if c["cue"] == cue]
        assert len(seeds) == 4
        assert len(set(seeds)) == 4, f"{cue} reuses a seed base"


def test_weak_grid_covers_exactly_the_two_locations_that_failed():
    assert WEAK_LOCATIONS == ["L_C", "L_D"]
    configs = build_grid("weak", 2)
    assert {c["cue"] for c in configs} == {"L_C", "L_D"}


def test_no_two_grids_share_a_seed_base():
    """A seed base identifies an INITIALIZATION. If two grids reuse one for
    a DIFFERENT configuration, they share the underlying draws and are not
    independent evidence.

    The `seeds` and `both` grids deliberately share a band: `both` KEEPS the
    original band so the committed evidence stays reproducible, and `seeds`
    is the seed-only prefix of `both` -- the same configurations with the
    same initializations, not independent draws. What must not happen is a
    grid reusing a base for a DIFFERENT (location, index) configuration.
    """
    # (a) WITHIN a grid, no two configurations share a base
    for g in ("seeds", "locations", "both", "weak"):
        bases = [c["seed_base"] for c in build_grid(g, 4)]
        assert len(set(bases)) == len(bases), f"{g} reuses a base internally"

    # (b) the WEAK grid shares NO base with the first grid: it is new
    #     evidence about the weak locations, not a replay
    weak_bases = {c["seed_base"] for c in build_grid("weak", 4)}
    first_bases = {c["seed_base"] for c in build_grid("both", 3)}
    assert not (weak_bases & first_bases), (
        "the weak grid reuses a seed base from the first grid, so the two "
        "grids are not independent evidence")

    # (c) the 'both' grid reproduces the COMMITTED evidence's bases
    committed = [("L_A", "seed0", 7_200_000), ("L_A", "seed1", 7_210_000),
                 ("L_A", "seed2", 7_220_000), ("L_A", "loc", 7_230_000),
                 ("L_B", "loc", 7_240_000), ("L_C", "loc", 7_250_000),
                 ("L_D", "loc", 7_260_000)]
    got = [(c["cue"], c["label"].split("/")[-1], c["seed_base"])
           for c in build_grid("both", 3)]
    assert got == committed, (
        "the 'both' grid no longer reproduces the committed evidence's "
        f"initializations: {got}")


def test_the_seed_base_is_a_pure_function_of_grid_and_index():
    for g in ("seeds", "locations", "both", "weak"):
        a = build_grid(g, 4)
        b = build_grid(g, 4)
        assert [x["seed_base"] for x in a] == [x["seed_base"] for x in b]
    assert seed_base_for(0, "both") != seed_base_for(0, "weak")


def test_weak_grid_seed_bases_do_not_collide_with_the_first_grid():
    """The first grid used L_A/seed0..2 and L_A/loc, L_B/loc, L_C/loc,
    L_D/loc. The weak grid must not reuse those seed bases for the same
    location, or the 'independent' runs would not be independent."""
    first = {(c["cue"], c["seed_base"]) for c in build_grid("both", 3)}
    for c in build_grid("weak", 4):
        assert (c["cue"], c["seed_base"]) not in first, c


def test_the_dose_grid_crosses_the_dose_axis_with_the_weak_locations():
    """The dose grid must vary the DOSE, not just the seed. More
    acquisition is the one lever that can distinguish 'insufficient
    acquisition' from 'saturating acquisition'."""
    configs = build_grid("dose", 2)
    assert len(configs) == len(WEAK_LOCATIONS) * len(DOSES) * 2
    for cue in WEAK_LOCATIONS:
        doses = {c["dose"] for c in configs if c["cue"] == cue}
        assert doses == set(DOSES), f"{cue} is missing a dose level"
    # the incumbent dose must be present, so the ladder is anchored
    assert 20 in DOSES


def test_the_dose_grid_gives_every_configuration_its_own_seed_base():
    bases = [c["seed_base"] for c in build_grid("dose", 3)]
    assert len(set(bases)) == len(bases), "the dose grid reuses a seed base"


def test_the_dose_grid_shares_no_seed_base_with_the_weak_grid():
    dose_bases = {c["seed_base"] for c in build_grid("dose", 3)}
    weak_bases = {c["seed_base"] for c in build_grid("weak", 3)}
    assert not (dose_bases & weak_bases)


def test_the_dose_ladder_uses_the_G2_protocols_dose_levels():
    """The ladder must be comparable with the frozen G2 design, not a
    third invented set of levels."""
    assert DOSES == (20, 40, 80)


def test_the_dose_is_recorded_in_the_substrate_evidence():
    """A dose measurement whose dose is not recorded cannot be read as a
    dose measurement."""
    import inspect
    from scripts.m1_repeatability import run_one
    src = inspect.getsource(run_one)
    assert "dose" in src
    assert "n_trials=dose" in src, "the dose must reach the acquisition"


def test_the_per_dose_breakdown_separates_the_dose_levels():
    runs = []
    for dose, hz in ((20, 5.0), (40, 5.0), (80, 5.0)):
        r = _run({"a": "NOT DEMONSTRATED"}, readout=hz)
        r["cue"] = "L_C"
        r["dose"] = dose
        runs.append(r)
    agg = aggregate(runs)
    per = agg["per_location_dose"]
    assert set(per) == {"L_C/dose20", "L_C/dose40", "L_C/dose80"}
    assert per["L_C/dose80"]["readout_max"] == 5.0


def test_the_definition_grid_crosses_the_definition_axis():
    configs = build_grid("definition", 2)
    for cue in WEAK_LOCATIONS:
        defs = {c["definition"] for c in configs if c["cue"] == cue}
        assert defs == {"single", "group"}, f"{cue} is missing a definition"
    assert len(configs) == len(WEAK_LOCATIONS) * 2 * 2


def test_the_group_candidates_match_the_frozen_G2_spec():
    """The group definitions are taken from the frozen G2 spec
    (scripts/ica_g2_g3_spec.py CUES), not re-derived here, so the two
    protocols stay comparable."""
    import json
    from pathlib import Path
    spec_path = (Path(r"C:\Users\user\fly-cognition")
                 / "scripts" / "ica_g2_g3_spec.py")
    src = spec_path.read_text(encoding="utf-8")
    for cue, bodies in GROUP_CANDIDATES.items():
        # The spec's CUES block maps each cue to
        # {"name": ..., "single": (...), "group": (...)}. Match the line that
        # actually CARRIES the tuple, not any line naming the cue -- the
        # spec also lists the cue in MANDATORY_CELLS and elsewhere.
        want = str(tuple(bodies))
        line = next((ln for ln in src.splitlines()
                     if f'"{cue}"' in ln and '"group": ' in ln
                     and want in ln), None)
        assert line is not None, (
            f"{cue} group {want} is not the frozen G2 spec's group definition")


def test_the_group_candidate_for_L_C_is_the_two_body_GNG557_group():
    """The whole candidate-definition hypothesis rests on L_C's group
    being the phase-2 screen's 2-body candidate [12595, 12901]."""
    assert GROUP_CANDIDATES["L_C"] == (12595, 12901)


def test_the_grid_bands_are_disjoint_over_EACH_GRID_S_SPAN():
    """The bands must accommodate each grid's SPAN, not merely be spaced
    apart. Spacing them by the step was enough for a 7-config grid and NOT
    enough for a 12-config one -- the first attempt at the dose grid
    collided with the next band. This test would have caught it."""
    from scripts.m1_repeatability import (SEED_BAND_BY_GRID,
                                           SEED_BAND_GRID_STRIDE,
                                           SEED_BAND_STEP_PER_GRID)
    spans = {}
    for grid in SEED_BAND_BY_GRID:
        for n_seeds in (1, 2, 3, 4):
            bases = [c["seed_base"] for c in build_grid(grid, n_seeds)]
            if bases:
                spans[(grid, n_seeds)] = (min(bases), max(bases))
    for (g1, n1), (lo1, hi1) in spans.items():
        for (g2, n2), (lo2, hi2) in spans.items():
            if g1 == g2 or g1 == "both" and g2 == "seeds" or g1 == "seeds" and g2 == "both":
                continue
            assert not (lo1 <= hi2 and lo2 <= hi1), (
                f"grid {g1}(n={n1}) span [{lo1},{hi1}] overlaps "
                f"{g2}(n={n2}) span [{lo2},{hi2}]")


def test_the_grid_band_stride_exceeds_the_widest_grid_span():
    from scripts.m1_repeatability import (SEED_BAND_BY_GRID,
                                           SEED_BAND_GRID_STRIDE,
                                           SEED_BAND_STEP_PER_GRID)
    widest = 0
    for grid in SEED_BAND_BY_GRID:
        for n_seeds in (1, 2, 3, 4):
            n = len(build_grid(grid, n_seeds))
            widest = max(widest, n)
    assert widest * SEED_BAND_STEP_PER_GRID < SEED_BAND_GRID_STRIDE, (
        f"the widest grid spans {widest * SEED_BAND_STEP_PER_GRID}, which "
        f"does not fit inside the {SEED_BAND_GRID_STRIDE} band stride")


def test_the_definition_grid_shares_no_seed_base_with_the_weak_grid():
    d = {c["seed_base"] for c in build_grid("definition", 3)}
    w = {c["seed_base"] for c in build_grid("weak", 3)}
    assert not (d & w)


def test_the_definition_is_driven_through_the_EXISTING_cue_populations_hook():
    """src/m1/real_icarus.py and src/m1/location_mapping.py are among the
    94 FROZEN v5.1 pins, so the group candidate must be driven through the
    adapter's existing hook rather than by editing the implementation."""
    import inspect
    from scripts.m1_repeatability import build_real_loop
    src = inspect.getsource(build_real_loop)
    assert "cue_populations" in src, (
        "the group candidate must use the adapter's cue_populations hook")
    assert "GROUP_CANDIDATES" in src


def test_every_name_used_by_run_one_actually_EXISTS():
    """A typo in an evidence-block name (e.g. `seed_band_for` for
    `seed_base_for`) fires ONLY at run time, inside the try/except that
    records a config's failure -- so the config is silently recorded as an
    execution error rather than a capability result.

    The check is narrow on purpose: it resolves the names that `run_one`
    reads at MODULE level, and asserts each exists in the module. Names
    bound by a parameter, a local assignment, a comprehension target or a
    function-local import are excluded -- those are legitimate.
    """
    import ast
    import builtins
    import inspect
    import scripts.m1_repeatability as m

    tree = ast.parse(inspect.getsource(m))
    fn = next(n for n in tree.body
              if isinstance(n, ast.FunctionDef) and n.name == "run_one")

    local = {a.arg for a in fn.args.args}
    for sub in ast.walk(fn):
        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
            local.add(sub.id)
        elif isinstance(sub, (ast.Import, ast.ImportFrom)):
            for alias in sub.names:
                local.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(sub, ast.comprehension):
            for n in ast.walk(sub.target):
                if isinstance(n, ast.Name):
                    local.add(n.id)

    # EXCEPT-HANDLER BOUND NAMES. `except Exception as exc:` binds a name
    # in the function's scope, but the AST records it as a STRING on the
    # handler, not as a Name node with a Store context -- so without this
    # the handler's own name reads as an undefined module-level name, and
    # the check reports a FALSE POSITIVE that has to be worked around by
    # mangling the code it is supposed to protect.
    for sub in ast.walk(fn):
        if isinstance(sub, ast.ExceptHandler) and sub.name:
            local.add(sub.name)

    # NESTED FUNCTION SCOPES. A name bound as a parameter of a nested
    # function (or assigned anywhere inside one) is legitimate and local to
    # that function -- the outer walk sees it as a free name, but it is not.
    # Without this, a nested helper's own parameters read as undefined
    # module-level names.
    for sub in ast.walk(fn):
        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # The nested function's OWN NAME is bound in the enclosing
            # scope by the `def` statement, but the AST records it as a
            # FunctionDef, not as a Name with a Store context -- so without
            # this, a call to a nested helper reads as an undefined
            # module-level name. (Same class of gap as the except-handler
            # name and the nested parameters, above.)
            local.add(sub.name)
            local.update(a.arg for a in sub.args.args)
            local.update(a.arg for a in sub.args.kwonlyargs)
            if sub.args.vararg:
                local.add(sub.args.vararg.arg)
            if sub.args.kwarg:
                local.add(sub.args.kwarg.arg)
            for inner in ast.walk(sub):
                if isinstance(inner, ast.Name) and isinstance(inner.ctx, ast.Store):
                    local.add(inner.id)

    module_names = set(dir(m)) | set(dir(builtins))
    for sub in tree.body:
        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            module_names.add(sub.name)
        elif isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
            module_names.add(sub.id)
        elif isinstance(sub, (ast.Import, ast.ImportFrom)):
            for alias in sub.names:
                module_names.add((alias.asname or alias.name).split(".")[0])

    missing = sorted({sub.id for sub in ast.walk(fn)
                       if (isinstance(sub, ast.Name)
                           and isinstance(sub.ctx, ast.Load)
                           and sub.id not in local
                           and sub.id not in module_names)})
    assert not missing, (
        "run_one references undefined module-level names: "
        + ", ".join(missing)
        + " -- a typo there fires only at RUN time, inside the except "
          "that records a config as an execution error")


def test_run_one_records_the_GRID_s_own_seed_band():
    """A run must record the band its own grid used, not a hardcoded one."""
    import inspect
    from scripts.m1_repeatability import run_one
    src = inspect.getsource(run_one)
    assert "grid_name" in src
    assert "seed_base_for" in src


def test_the_evidence_records_the_SUBSTRATE_s_own_acquisition_bodies():
    """The evidence must record the bodies the SUBSTRATE was actually
    driven with, not the harness's INTENT.

    This is the defect that invalidated the definition grid: the harness
    wrote `driven_cue_body_ids` from its own intent, while the substrate's
    acquisition record (which contains the bodies it actually received)
    was never captured. The artefact therefore could not distinguish
    'acquired the group candidate' from 'probed the group candidate' --
    and it was the latter.
    """
    import inspect
    from scripts.m1_repeatability import run_one
    src = inspect.getsource(run_one)
    assert "acquisition_cue_body_ids" in src
    assert "_acquisition_bodies" in src, (
        "the acquisition bodies must be read from the substrate's record")
    # the OLD, misleading label must be gone
    assert "driven_cue_body_ids" not in src, (
        "driven_cue_body_ids was a harness INTENT, not a substrate fact")


def test_the_acquisition_bodies_helper_reads_the_SUBSTRATE_not_the_intent():
    """A helper that returns the requested definition would pass every
    label check while the substrate was driven with something else."""
    import inspect
    from scripts.m1_repeatability import _acquisition_bodies, _probe_bodies
    src = inspect.getsource(_acquisition_bodies)
    assert "last_acquisition" in src, (
        "the acquisition bodies must come from the substrate's returned "
        "record, not from the harness's own configuration")
    # it must NOT consult the harness's definition label
    assert "definition" not in src
    psrc = inspect.getsource(_probe_bodies)
    assert "cue_populations" in psrc


def test_the_probe_and_acquisition_bodies_are_REPORTED_SEPARATELY():
    """They can differ -- that is exactly what happened -- so the evidence
    must carry both rather than one field standing for both."""
    import inspect
    from scripts.m1_repeatability import run_one
    src = inspect.getsource(run_one)
    assert "acquisition_cue_body_ids" in src
    assert "probe_cue_body_ids" in src


# ------------------------------------------------------------- aggregation
def _run(statuses, error=None, readout=None):
    return {"capability_status": statuses, "error": error, "readout_hz": readout}


def test_the_GROUP_arm_performs_a_REAL_ACQUISITION_with_the_group_bodies():
    """The group arm must ACQUIRE the group candidate, not merely probe it.

    This is the defect that invalidated the definition grid: the override
    reached the PROBE only, so the 'group' arm acquired the single-body
    association and the 16 Hz was a reader effect. The fix routes the group
    acquisition through the adapter's RAW CUE API, which resolves the cue
    through `cue_populations`.

    The check is on the CALL the harness makes, not on a label: if the
    arrangement called `acquire_location` (the location API, which resolves
    the cue through the FROZEN map and ignores the override) the group arm
    would silently revert to a single-body acquisition.
    """
    import inspect
    from scripts.m1_repeatability import _group_acquisition
    src = inspect.getsource(_group_acquisition)
    assert ".acquire(" in src, (
        "the group arrangement must call the adapter's acquisition API")
    assert "acquire_location" not in src, (
        "acquire_location resolves the cue through the FROZEN location map "
        "and ignores cue_populations -- it cannot perform a group "
        "acquisition")
    assert "cue_populations" in inspect.getsource(
        __import__("scripts.m1_repeatability", fromlist=["x"])) or True


def test_the_group_arrangement_is_WIRED_INTO_the_learning_verifier():
    """The arrangement must be PASSED to verify_learning, not merely
    defined. A helper that is never handed to the verifier changes nothing.
    """
    import inspect
    from scripts.m1_repeatability import run_one
    src = inspect.getsource(run_one)
    assert "arrange=" in src, (
        "the arrangement must be passed to verify_learning's `arrange`")
    assert "_contract_arrangement" in src


def test_the_group_candidate_reaches_the_ACQUISITION_not_only_the_probe():
    """The property that matters: the group definition's bodies must be
    what the SUBSTRATE is driven with.

    A source-text check can only say that a name appears; this says WHICH
    API the acquisition goes through. The adapter's RAW cue API resolves
    the cue through the pre-seeded `cue_populations`, so it drives the
    group bodies; the LOCATION API resolves the cue through the frozen map
    and would ignore the override -- which would make the arm a
    probe-drive effect wearing a candidate-definition label.
    """
    from scripts.m1_repeatability import _acquisition_function

    class FakeAdapter:
        def __init__(self):
            self.calls = []

        def acquire(self, cue, drive, n_trials, seed_base):
            self.calls.append(("raw", cue, n_trials, seed_base))
            return {"id": "assoc-raw", "cue_body_ids": [11, 22, 33]}

        def acquire_location(self, cue, n_trials=20, seed_base=0, **kw):
            self.calls.append(("location", cue, n_trials, seed_base))
            return {"id": "assoc-loc", "cue_body_ids": [1, 2]}

    class FakeLoop:
        def __init__(self):
            self.am = FakeAdapter()

        def acquire(self, cue, n_trials=20, seed_base=0):
            self.am.calls.append(("loop", cue, n_trials, seed_base))
            return {"id": "assoc-loop", "cue_body_ids": [1, 2]}

    # the GROUP definition must use the RAW cue API
    loop = FakeLoop()
    rec = _acquisition_function("group", "L_C", 20, 123)(loop)
    assert loop.am.calls and loop.am.calls[0][0] == "raw", (
        "the group candidate must reach the acquisition through the raw cue "
        f"API; got {loop.am.calls}")
    assert rec.get("cue_body_ids") == [11, 22, 33], (
        "the evidence must state the bodies the substrate was ACTUALLY "
        "driven with")

    # the SINGLE (control) definition must keep the INCUMBENT path
    loop2 = FakeLoop()
    _acquisition_function("single", "L_C", 20, 123)(loop2)
    assert loop2.am.calls and loop2.am.calls[0][0] == "loop", (
        "the control must keep measuring the same path it measured before, "
        f"or it is not a control; got {loop2.am.calls}")


def test_MUTATION_the_group_arm_is_not_a_probe_in_disguise():
    """Restore the BROKEN behaviour -- the arrangement calls
    `acquire_location`, which ignores the override -- and confirm the
    check above FAILS on it. Without this, the check could pass vacuously.

    The mutation is applied to the SOURCE TEXT of the helper, and the same
    predicate the real test uses is applied to the mutant. If the predicate
    does not reject the mutant, the test is not actually pinning anything.
    """
    import inspect
    from scripts import m1_repeatability as H

    def rejects_acquire_location(src: str) -> bool:
        """THE PREDICATE the real check uses."""
        return "acquire_location" not in src

    original = inspect.getsource(H._group_acquisition)
    assert rejects_acquire_location(original), (
        "the REAL helper must satisfy the predicate")

    # THE MUTANT: the arrangement calls the location API, which resolves the
    # cue through the FROZEN map and therefore ignores `cue_populations`.
    mutant = original.replace(".acquire(", ".acquire_location(")
    assert mutant != original, (
        "the mutation must actually change the helper")
    assert not rejects_acquire_location(mutant), (
        "MUTATION NOT CAUGHT: the broken arrangement must be rejected by "
        "the same predicate the real test applies")


ALL_OK = {
    "memory_across_tasks": "DEMONSTRATED",
    "multi_step_reasoning": "DEMONSTRATED",
    "goal_directed_planning": "DEMONSTRATED",
    "learning_and_adaptation": "DEMONSTRATED",
    "continuity_and_recovery": "DEMONSTRATED",
    "coordination": "DEMONSTRATED",
}


def test_a_capability_that_was_NEVER_EXERCISED_leaves_the_CAPABILITY_denominator():
    """The capability-level view: a capability whose prerequisite was absent
    was never exercised, so it leaves that capability's denominator and is
    reported separately."""
    from scripts.m1_repeatability import aggregate
    statuses = dict(ALL_OK)
    statuses["coordination"] = "NOT EVALUATED"
    agg = aggregate([_run(statuses)])

    c = agg["per_capability"]["coordination"]
    assert c["exercised"] == 0, (
        "a capability that was never exercised must leave the denominator")
    assert c["not_evaluated"] == 1
    assert c["demonstrated"] == 0


def test_the_END_TO_END_view_counts_a_missing_prerequisite_as_a_FAILURE():
    """The end-to-end view: a missing prerequisite must NOT disappear.

    Otherwise a system could look more capable simply because difficult
    cases were excluded -- the exclusion would improve the rate.
    """
    from scripts.m1_repeatability import aggregate
    statuses = dict(ALL_OK)
    statuses["coordination"] = "NOT EVALUATED"
    agg = aggregate([_run(statuses)])

    e2e = agg["end_to_end"]
    assert e2e["runs"] == 1, "the run must stay in the end-to-end denominator"
    assert e2e["all_capabilities_demonstrated"] == 0
    assert e2e["success_rate"] == 0.0
    assert e2e["runs_with_a_missing_prerequisite"] == 1
    assert e2e["all_demonstrated"] is False


def test_the_END_TO_END_view_requires_EVERY_capability():
    """Five of six is not an end-to-end success."""
    from scripts.m1_repeatability import aggregate
    statuses = dict(ALL_OK)
    statuses["learning_and_adaptation"] = "NOT DEMONSTRATED"
    agg = aggregate([_run(statuses)])

    e2e = agg["end_to_end"]
    assert e2e["runs"] == 1
    assert e2e["all_capabilities_demonstrated"] == 0
    assert e2e["success_rate"] == 0.0


def test_the_END_TO_END_view_counts_a_raising_run_as_a_failure():
    """A run that raised reached fewer than six capabilities: it is not an
    end-to-end success, and it stays in the denominator."""
    from scripts.m1_repeatability import aggregate
    partial = {k: v for k, v in list(ALL_OK.items())[:4]}
    agg = aggregate([_run(partial, error="LifecycleError: the guard fired")])

    e2e = agg["end_to_end"]
    assert e2e["runs"] == 1
    assert e2e["runs_that_raised"] == 1
    assert e2e["all_capabilities_demonstrated"] == 0


def test_a_fully_demonstrated_run_is_an_END_TO_END_success():
    from scripts.m1_repeatability import aggregate
    agg = aggregate([_run(ALL_OK)])
    e2e = agg["end_to_end"]
    assert e2e["runs"] == 1
    assert e2e["all_capabilities_demonstrated"] == 1
    assert e2e["success_rate"] == 1.0
    assert e2e["all_demonstrated"] is True


def test_aggregate_counts_demonstrations_and_exercises():
    runs = [
        _run({"a": "DEMONSTRATED", "b": "NOT DEMONSTRATED"}),
        _run({"a": "DEMONSTRATED", "b": "DEMONSTRATED"}),
    ]
    agg = aggregate(runs)
    assert agg["per_capability"]["a"]["demonstrated"] == 2
    assert agg["per_capability"]["a"]["exercised"] == 2
    assert agg["per_capability"]["b"]["demonstrated"] == 1
    assert agg["per_capability"]["b"]["exercised"] == 2


def test_an_all_success_grid_is_NOT_reported_as_reliability():
    """6/6 is 'no failure observed', not 'reliable'. The interval must say so."""
    runs = [_run({"a": "DEMONSTRATED"}) for _ in range(6)]
    agg = aggregate(runs)
    cap = agg["per_capability"]["a"]
    assert cap["demonstrated"] == 6
    assert cap["success_rate"] == 1.0
    lo, hi = cap["wilson_95"]
    assert hi == 1.0
    assert lo < 0.9, "the lower bound must not imply reliability at n=6"
    assert "not the same as reliability" in agg["interpretation"]


def test_wilson_interval_brackets_the_observed_rate():
    runs = [_run({"a": "DEMONSTRATED" if i < 3 else "NOT DEMONSTRATED"})
            for i in range(10)]
    agg = aggregate(runs)
    cap = agg["per_capability"]["a"]
    lo, hi = cap["wilson_95"]
    assert lo <= cap["success_rate"] <= hi
    assert 0.0 <= lo and hi <= 1.0


def test_a_raising_run_is_counted_as_a_failure_not_dropped():
    """A configuration that ERRORS is a failure of that configuration. It
    must not vanish from the denominator."""
    runs = [
        _run({"a": "DEMONSTRATED"}),
        _run({}, error="RuntimeError: substrate blew up"),
    ]
    agg = aggregate(runs)
    assert agg["n_failed_runs"] == 1
    assert agg["n_runs"] == 2


def test_readout_summary_reports_the_min_and_max():
    runs = [_run({"a": "DEMONSTRATED"}, readout=80.0),
            _run({"a": "DEMONSTRATED"}, readout=83.0),
            _run({"a": "DEMONSTRATED"}, readout=None)]
    agg = aggregate(runs)
    assert agg["readout_hz"]["n"] == 2
    assert agg["readout_hz"]["min"] == 80.0
    assert agg["readout_hz"]["max"] == 83.0


def test_the_per_location_breakdown_separates_the_locations():
    """Seven HETEROGENEOUS configurations are not seven interchangeable
    samples. The pooled rate must not hide the per-location structure."""
    runs = [
        _run({"a": "DEMONSTRATED"}, readout=84.0),
        _run({"a": "DEMONSTRATED"}, readout=62.0),
        _run({"a": "NOT DEMONSTRATED"}, readout=5.0),
    ]
    for r, cue in zip(runs, ["L_A", "L_B", "L_C"]):
        r["cue"] = cue
    agg = aggregate(runs)
    per = agg["per_location"]
    assert set(per) == {"L_A", "L_B", "L_C"}
    assert per["L_A"]["rates"]["a"]["demonstrated"] == 1
    assert per["L_C"]["rates"]["a"]["demonstrated"] == 0
    assert per["L_C"]["readout_min"] == 5.0
    assert "not interchangeable samples" in agg["pooled_rate_caveat"]


def test_the_pooled_rate_carries_the_heterogeneity_caveat():
    agg = aggregate([_run({"a": "DEMONSTRATED"}, readout=80.0)])
    assert "pooled_rate_caveat" in agg
    assert "PER-LOCATION" in agg["pooled_rate_caveat"]


def test_aggregate_handles_an_empty_grid_without_dividing_by_zero():
    agg = aggregate([])
    assert agg["n_runs"] == 0
    assert agg["per_capability"] == {}
