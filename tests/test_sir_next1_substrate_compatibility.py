"""Tests for the substrate compatibility screen.

**THE SCREEN'S PURPOSE.** The Icarus repository has advanced past the commit the
frozen SiR-ICE package pins, and the advance is **measurable**: the live
`fly/plasticity.py` no longer declares `WINDOW_HOPS_LEG1`, which the SiR
repository's M1 code imports, so eight SiR test modules no longer collect. The
preregistration's gate item 9 therefore requires the execution to run from a
worktree at the pinned commit - **and that requirement is only worth anything if
it is checked mechanically.**

**THE SCREEN CHECKS TWO DIFFERENT THINGS, AND THE DISTINCTION MATTERS:**

* **A symbol the PINNED tree does not declare is a FAILURE.** The pinned tree
  cannot run the SiR code either, and an unrunnable pinned tree is worthless as
  an execution environment.
* **A symbol the LIVE tree does not declare is a NOTE.** That is drift - the
  live tree has moved - and the closed package must not be retroactively failed
  for it.

**THE COLLECTOR IS DERIVED FROM THE CODE, NOT HAND-WRITTEN**, so it cannot drift
away from what the SiR repository actually asks of the substrate. **And THE
DECLARATION READER COUNTS ONLY REAL DECLARATIONS**, so a stale mention in a
comment or a use inside a function body cannot make a missing symbol look
present - which is the way a screen like this usually gets defeated.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
VERIFIER = SIR / "scripts" / "sir_next1_verify_preregistration_package.py"


def _load_verifier():
    the_spec = importlib.util.spec_from_file_location("sir_next1_verifier_under_test", VERIFIER)
    the_module = importlib.util.module_from_spec(the_spec)
    assert the_spec.loader is not None
    sys.modules[the_spec.name] = the_module
    the_spec.loader.exec_module(the_module)
    return the_module


verifier = _load_verifier()


# 1. THE DECLARATION READER.
def test_declared_names_finds_every_kind_of_top_level_declaration():
    the_source = """
import os
from collections import defaultdict as dd
from .relative import thing

WINDOW_HOPS_LEG1 = (2, 3)
WINDOW_HOPS_LEG2: tuple = (4, 5)


def simulate_lif(*args):
    return None


class LIFParams:
    pass


if True:
    VALID_WINDOW_HOPS = 7
"""
    the_names = verifier.declared_names(the_source)
    for the_expected in ("os", "dd", "thing", "WINDOW_HOPS_LEG1", "WINDOW_HOPS_LEG2",
                         "simulate_lif", "LIFParams", "VALID_WINDOW_HOPS"):
        assert the_expected in the_names, f"the reader missed the declaration of {the_expected}"


def test_declared_names_ignores_a_mention_that_is_not_a_declaration():
    """**THE DEFENSIVE PROPERTY.** A symbol named only in a comment, or only
    used inside a function body, has been REMOVED from the module. The screen
    must not be fooled into believing it is still declared."""
    the_source = """
# WINDOW_HOPS_LEG1 was removed in the ICARUS-ARC programme.


def helper():
    WINDOW_HOPS_LEG1 = 99
    return WINDOW_HOPS_LEG1
"""
    the_names = verifier.declared_names(the_source)
    assert "WINDOW_HOPS_LEG1" not in the_names, "a non-declaration was counted as a declaration"
    assert "helper" in the_names


def test_declared_names_on_unparseable_source_is_empty_not_an_exception():
    """**A SCREEN THAT CRASHES IS NOT A SCREEN.** Malformed source must yield an
    empty declaration set, so the caller sees a missing symbol rather than an
    unhandled exception."""
    assert verifier.declared_names("def broken(:\n    pass") == set()


# 2. THE SCREEN.
def test_a_symbol_missing_from_the_pinned_tree_is_a_failure():
    """**THE PINNED TREE MUST BE RUNNABLE.** If the pinned tree does not declare
    a symbol the SiR code imports, the pinned tree cannot run the SiR code, and
    that is a real failure of the execution environment."""
    the_failures, the_notes = verifier.screen_substrate_compatibility(
        {"fly.plasticity": {"WINDOW_HOPS_LEG1"}},
        {"fly.plasticity": "VALID_WINDOW_HOPS = 7\n"},
        {"fly.plasticity": "VALID_WINDOW_HOPS = 7\n"},
    )
    assert the_failures, "a symbol missing from the pinned tree was not reported as a failure"
    assert "WINDOW_HOPS_LEG1" in the_failures[0]
    assert not the_notes, "a pinned-tree failure must not also be reported as drift"


def test_a_symbol_missing_only_from_the_live_tree_is_a_note_not_a_failure():
    """**THE LIVE TREE HAS MOVED; THAT IS NOT A DEFECT OF THE CLOSED PACKAGE.**
    The exact situation the Icarus repository is in now."""
    the_failures, the_notes = verifier.screen_substrate_compatibility(
        {"fly.plasticity": {"WINDOW_HOPS_LEG1"}},
        {"fly.plasticity": "WINDOW_HOPS_LEG1 = (2, 3)\n"},
        {"fly.plasticity": "# removed by the ICARUS-ARC programme\n"},
    )
    assert not the_failures, "live-tree drift was wrongly reported as a failure"
    assert the_notes, "live-tree drift was not reported at all"
    assert "WINDOW_HOPS_LEG1" in the_notes[0]


def test_a_symbol_declared_in_both_trees_produces_neither_a_failure_nor_a_note():
    the_failures, the_notes = verifier.screen_substrate_compatibility(
        {"fly.plasticity": {"WINDOW_HOPS_LEG1"}},
        {"fly.plasticity": "WINDOW_HOPS_LEG1 = (2, 3)\n"},
        {"fly.plasticity": "WINDOW_HOPS_LEG1 = (2, 3)\n"},
    )
    assert not the_failures and not the_notes


def test_a_missing_module_is_reported_as_a_failure_for_every_symbol_it_owed():
    """**AN ABSENT MODULE OWES ALL OF ITS SYMBOLS.** A module that is not there
    at all must not silently satisfy the screen."""
    the_failures, _ = verifier.screen_substrate_compatibility(
        {"fly.dynamics.lif": {"simulate_lif", "LIFParams"}},
        {},
        {},
    )
    assert len(the_failures) == 2, f"expected one failure per owed symbol, got {the_failures}"


def test_the_informational_tier_never_fails_and_is_marked_as_a_note():
    """**THE WHOLE-REPOSITORY TIER IS INFORMATIONAL ONLY.** Some SiR modules
    import substrate symbols the substrate does not own - `fly.dynamics.
    lif_stateful` is the SiR repository's own REFERENCE implementation, kept
    under `requirements/reference/` and copied into a work tree by the
    prototypes, and it has never existed in the Icarus repository. **A gap
    there must be a note, never a failure**, or the screen would fail the
    package for a module that was never supposed to be there."""
    the_failures, the_notes = verifier.screen_substrate_compatibility(
        {"fly.dynamics.lif_stateful": {"initial_state", "step_lif"}},
        {},
        {},
        hard_modules=set(),
    )
    assert not the_failures, f"the informational tier produced a failure: {the_failures}"
    assert len(the_notes) == 2
    assert all(the_note.startswith("NOTE:") for the_note in the_notes)


# 3. THE COLLECTOR.
def test_the_collector_derives_the_requirements_from_the_code_not_from_a_hand_list(tmp_path):
    """**THE COLLECTOR MUST READ THE REPOSITORY.** A hand-written list of
    required symbols would drift; this one cannot."""
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "consumer.py").write_text(
        "from fly.plasticity import WINDOW_HOPS_LEG1, WINDOW_HOPS_LEG2\n"
        "from fly.api import FlySubstrate\n"
        "from fly.dynamics.lif import (\n"
        "    simulate_lif,\n"
        "    LIFParams,\n"
        ")\n"
        "import numpy as np\n",
        encoding="utf-8",
    )
    the_requirements = verifier.collect_fly_requirements(tmp_path)
    assert the_requirements["fly.plasticity"] == {"WINDOW_HOPS_LEG1", "WINDOW_HOPS_LEG2"}
    assert the_requirements["fly.api"] == {"FlySubstrate"}
    assert the_requirements["fly.dynamics.lif"] == {"simulate_lif", "LIFParams"}
    assert "numpy" not in the_requirements


def test_the_collector_ignores_results_and_caches(tmp_path):
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "stale.py").write_text(
        "from fly.plasticity import GHOST_SYMBOL\n", encoding="utf-8")
    the_requirements = verifier.collect_fly_requirements(tmp_path)
    assert "fly.plasticity" not in the_requirements


def test_the_collector_finds_the_real_requirement_set_in_this_repository():
    """**THE REAL SCOPE.** The SiR repository imports fifteen symbols from five
    Icarus modules, and `fly.plasticity` owes exactly the three window
    constants that the live tree has dropped. If this changes, the screen is
    tracking the code, which is the point."""
    the_requirements = verifier.collect_fly_requirements(SIR)
    assert set(the_requirements) == {"fly.api", "fly.dynamics.lif", "fly.dynamics.lif_stateful",
                                     "fly.plasticity", "fly.training"}
    assert the_requirements["fly.plasticity"] == {"Semantics", "VALID_WINDOW_HOPS",
                                                  "WINDOW_HOPS_LEG1", "WINDOW_HOPS_LEG2",
                                                  "eligible_pairs"}


def test_the_screen_agrees_with_the_real_pinned_and_live_trees():
    """**THE END-TO-END PROPERTY ON THE REAL REPOSITORIES.**

    * **The pinned commit must satisfy the EXECUTION PATH** - that is the hard
      tier, and a failure there would mean the pinned tree could not run the
      experiment.
    * **The live tree must be the one that has lost the M1 window constants** -
      that is what the informational tier has to detect, because it is the
      observable symptom of the external repository's advance.
    * **The reference module the substrate never owned** must be a note, not a
      failure.
    """
    import subprocess
    the_icarus = Path(r"C:\Users\user\fly-cognition")
    if not (the_icarus / "fly" / "plasticity.py").exists():
        pytest.skip("the Icarus repository is not present on this host")
    the_commit = "d403a39d430c2b3eede459d2b0c2596ef72b5e30"
    the_execution_files: list[Path] = []
    for the_glob in verifier.EXECUTION_PATH_GLOBS:
        the_execution_files.extend(SIR.glob(the_glob))
    the_execution_requirements = verifier.collect_fly_requirements(SIR, the_execution_files)
    the_requirements = verifier.collect_fly_requirements(SIR)
    the_pinned_sources: dict[str, str] = {}
    the_live_sources: dict[str, str] = {}
    for the_module in the_requirements:
        the_inner = the_module.replace(".", "/") + ".py"
        the_blob = subprocess.run(["git", "-C", str(the_icarus), "show", f"{the_commit}:{the_inner}"],
                                  capture_output=True).stdout
        the_pinned_sources[the_module] = the_blob.decode("utf-8", errors="replace")
        the_live_file = the_icarus / the_inner
        the_live_sources[the_module] = (the_live_file.read_text(encoding="utf-8", errors="replace")
                                         if the_live_file.exists() else "")
    the_failures, _ = verifier.screen_substrate_compatibility(
        the_execution_requirements, the_pinned_sources, the_live_sources,
        hard_modules=set(the_execution_requirements))
    assert not the_failures, f"the PINNED tree failed the execution-path screen: {the_failures}"
    _, the_notes = verifier.screen_substrate_compatibility(
        the_requirements, the_pinned_sources, the_live_sources, hard_modules=set())
    assert any("WINDOW_HOPS_LEG1" in the_note for the_note in the_notes), (
        f"the live tree's loss of WINDOW_HOPS_LEG1 was not detected: {the_notes}")
    assert any("lif_stateful" in the_note for the_note in the_notes), (
        f"the reference module the substrate never owned was not reported: {the_notes}")
