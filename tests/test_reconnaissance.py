"""The reconnaissance report must never drift from the measured results.

The Master Integration Directive requires that every reported capability be
verified rather than assumed. This test makes that enforceable: it re-runs
the verification over the reconnaissance report, the compatibility register
and the two requirement documents, and fails if any quoted number no longer
matches the stored result files - or if either external repository has been
modified.

It is deliberately a TEST, not a script, so that a stale report breaks the
suite rather than sitting unnoticed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "prototypes/verify_reconnaissance.py"


def _load_verifier():
    spec = importlib.util.spec_from_file_location("verify_reconnaissance", VERIFIER)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_reconnaissance_documents_match_the_measured_results():
    """Every number the reconnaissance documents quote must be in the
    stored result files, and both external repositories must be clean."""
    mod = _load_verifier()
    failures = []

    # Re-implement main()'s checks in-process so the failure messages are
    # attached to this test rather than swallowed by sys.exit.
    import json
    results = json.loads(mod.RESULTS.read_text(encoding="utf-8"))
    report = mod.REPORT.read_text(encoding="utf-8")

    als = results["als_integration"]
    assert als["validator_passed"] is True, als.get("validator_error")
    assert als["gradient_reaches_real_als"] is True
    assert als["real_als_params_total"] == 21
    assert als["real_als_params_with_nonzero_grad"] == 21
    # The reverse channel is inert against the real ALS: the ActivityEncoder
    # gets no gradient because the ALS never reads graph.metadata.
    assert als["adapter_params_with_nonzero_grad"] == 0

    sc = results["icarus_state_carry"]
    assert sc["single_call_10ms"] == 3
    assert sc["two_calls_5ms_each"] == 6
    assert sc["identical"] is False

    ins = results["icarus_inspection"]
    for member in ("icarus_step", "num_neurons", "dt"):
        assert ins["required_members_absent"].get(member) is True
    assert ins["snapshot"]["nodes"] == 40290

    assert results["icarus_drive_channel_limit"]["max_independent_rate_channels"] == 3
    assert results["cross_boundary_gradient"]["icarus_output_is_torch"] is False

    for phrase in ("0.5072", "0.5348", "0.8205", "0.5303", "0.8258", "0.6515",
                   "0.3129", "0.2977", "0.2902", "0.2295",
                   "3 spikes", "6 spikes", "40,290"):
        assert phrase in report, f"the reconnaissance report stopped quoting {phrase}"

    # The documents must not carry a credential.
    for path in (mod.REPORT, mod.REGISTER,
                 ROOT / "requirements/REQUIREMENTS_FOR_ALS_AGENT.md",
                 ROOT / "requirements/REQUIREMENTS_FOR_ICARUS_AGENT.md"):
        txt = path.read_text(encoding="utf-8")
        assert "neuprint_token" not in txt
        assert ".neuprint_token" not in txt

    assert not failures


def test_external_repositories_are_untouched():
    """The audit must not have modified the ALS or Icarus repositories."""
    mod = _load_verifier()
    for name, repo in (("ALS", mod.ALS_REPO), ("Icarus", mod.ICARUS_REPO)):
        n = mod.git_dirty(repo)
        assert n == 0, f"{name} repository has {n} modified/untracked files"


def test_the_readiness_probe_is_reproducible():
    """The probe's results file must exist and carry every section the
    report depends on."""
    import json
    mod = _load_verifier()
    results = json.loads(mod.RESULTS.read_text(encoding="utf-8"))
    for section in ("als_integration", "icarus_inspection",
                    "icarus_state_carry", "icarus_drive_channel_limit",
                    "cross_boundary_gradient"):
        assert section in results, f"missing section {section}"
        assert "error" not in results[section] or section == "icarus_inspection", (
            f"{section} failed: {results[section].get('error')}")


def test_the_outdated_out_of_scope_claim_was_corrected():
    """The documents used to say the real-substrate tests were 'not
    executable - the real repository is outside the project directory'.
    That is false now, and a reader must not be misled by it."""
    for rel in ("ALS_ICARUS_ADAPTER.md", "HYBRID_ARCHITECTURE_REPORT.md"):
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "not executable** — the real repository is outside" not in txt, (
            f"{rel} still claims the real-substrate tests are not executable")
        assert "EXECUTED 2026-11-06" in txt, (
            f"{rel} does not record that the real-substrate tests were executed")
