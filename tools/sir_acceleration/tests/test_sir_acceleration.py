"""THE TOOL'S OWN TESTS, INCLUDING THE MUTATION PROOF.

A CHECK THAT CANNOT FAIL IS NOT A CHECK. The equivalence harness is the
instrument that decides whether the accelerated path may be trusted, so its
own mutation test is part of it: the harness is shown a DELIBERATELY
PERTURBED compiled path, and it must FLAG it, classify the mismatch, and
refuse to pass. A harness that passes a perturbation is decoration.

These tests are offline: they touch no bound file and no live experiment.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import sir_acceleration as sa


# ---------------------------------------------------------------- the registry
def test_the_registry_resolves_both_backends_and_refuses_an_unknown_one():
    assert sa.the_backend("reference").the_name == "the reference (SciPy)"
    assert sa.the_backend("compiled").the_name == "the compiled (numba)"
    with pytest.raises(KeyError):
        sa.the_backend("no such backend")


def test_every_backend_declares_its_numerics():
    declared = sa.the_registered_numerics()
    assert set(declared) == {"reference", "compiled"}
    for name, nums in declared.items():
        assert nums["the_dtype"] == "float64"
        assert nums["the_reduction_order"]
        assert nums["the_determinism"]
        assert "numpy generator" in nums["the_random_stream"].lower()
    # THE COMPILED BACKEND MUST DECLARE THE REFERENCE'S REDUCTION ORDER -
    # that is the whole reason it can be bitwise identical.
    assert "sequential" in declared["compiled"]["the_reduction_order"]
    assert "reference" in declared["compiled"]["the_random_stream"].lower()


def test_the_tolerance_is_pre_registered_and_not_empty():
    tol = sa.THE_PRE_REGISTERED_TOLERANCE
    assert tol
    for key in ("the_rule", "the_weights", "the_spike_counts", "the_endpoints",
                "the_classification"):
        assert key in tol and tol[key]


# ------------------------------------------------------------- the classifier
def test_the_classifier_says_behavioural_when_the_weights_differ():
    a = dict(weight_hash="a", n_spikes=10, spike_counts={1: 1})
    b = dict(weight_hash="b", n_spikes=10, spike_counts={1: 1})
    assert "BEHAVIOURAL" in sa.the_classify(a, b)


def test_the_classifier_says_boundary_amplified_when_only_the_spikes_differ():
    a = dict(weight_hash="a", n_spikes=10, spike_counts={1: 1})
    b = dict(weight_hash="a", n_spikes=11, spike_counts={1: 1})
    assert "BOUNDARY-AMPLIFIED" in sa.the_classify(a, b)


def test_the_classifier_returns_none_when_nothing_differs():
    a = dict(weight_hash="a", n_spikes=10, spike_counts={1: 1})
    assert sa.the_classify(a, dict(a)) is None


# ------------------------------------------------------------- the cost profile
def _a_synthetic_telemetry():
    return {
        "the_stages": {
            "acquisition": {"wall_s": 600.0},
            "substrate_trial": {"wall_s": 400.0},   # NESTED inside acquisition
            "als_forward": {"wall_s": 100.0},       # NESTED inside acquisition
            "probe": {"wall_s": 60.0},
        }
    }


def test_the_cell_cost_is_the_top_level_sum_and_not_the_raw_sum():
    tel = _a_synthetic_telemetry()
    corrected = sa.the_cell_minutes(tel)
    raw = sa.the_raw_minutes(tel)
    assert corrected == pytest.approx(11.0)          # 600 + 60, in minutes
    assert raw == pytest.approx(19.333333, rel=1e-6)  # the nested stages added again
    assert raw > corrected                             # the double-counting is VISIBLE


def test_the_cost_profile_comparison_reports_the_provenance_and_the_factor():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "telemetry.json"
        p.write_text(json.dumps(_a_synthetic_telemetry()), encoding="utf-8")
        out = sa.the_cost_profile_comparison([str(p)])
    assert out["the_rows"]
    row = out["the_rows"][0]
    assert row["the_double_counting_factor"] > 1.7
    assert "the_top_level_stages" in out["the_definitions"]


# ------------------------------------------------------------------- the dossier
def _an_equivalence(ok=True):
    return {"the_verdict": "EQUIVALENT - bitwise identical" if ok else "NOT EQUIVALENT"}


def test_the_dossier_refuses_authority_when_the_acceptance_is_not_revalidated():
    d = sa.build_the_promotion_dossier(_an_equivalence(), {}, False, True, [])
    assert d["the_authority"].startswith("THROUGHPUT ONLY")


def test_the_dossier_refuses_authority_when_the_mutation_proof_fails():
    d = sa.build_the_promotion_dossier(_an_equivalence(), {}, True, False, [])
    assert d["the_authority"].startswith("THROUGHPUT ONLY")


def test_the_dossier_refuses_authority_when_the_equivalence_failed():
    d = sa.build_the_promotion_dossier(_an_equivalence(False), {}, True, True, [])
    assert d["the_authority"].startswith("THROUGHPUT ONLY")


def test_the_dossier_refuses_authority_while_a_named_gap_remains():
    d = sa.build_the_promotion_dossier(_an_equivalence(), {}, True, True,
                                       ["the plasticity's hot path is not compiled"])
    assert d["the_authority"].startswith("THROUGHPUT ONLY")
    assert d["the_named_gaps"]


def test_the_dossier_grants_authority_only_when_every_gate_passes():
    d = sa.build_the_promotion_dossier(_an_equivalence(), {}, True, True, [])
    assert d["the_authority"] == "AUTHORITATIVE"
    assert d["the_content_hash"]


# ------------------------------------------------------------- the ledger entries
def test_the_ledger_entries_carry_each_units_artefact_digest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        scope = Path(d) / "results" / "sir_ice_runs"
        cell = scope / "seed00_restart0" / "C0"
        cell.mkdir(parents=True)
        (cell / "COMPLETED").write_text("x", encoding="utf-8")
        (cell / "cell_run.json").write_text(json.dumps({"status": "COMPLETE"}), encoding="utf-8")
        entries = sa.the_ledger_entries(scope)
    assert len(entries) == 1
    e = entries[0]
    assert e["kind"] == "a cell-run completed"
    assert len(e["the_artefact_sha256"]) == 64
    assert e["the_status"] == "COMPLETE"


def test_the_compiled_plasticity_is_bitwise_identical_to_the_reference():
    """THE COMPILED PLASTICITY'S PROOF, IN THE TOOL'S OWN TEST SUITE.

    The reference's `apply` builds a dictionary of one (row, col) -> position
    key for EVERY nonzero in the matrix, on every learning trial. The
    compiled version looks the one edge it needs up by binary search over the
    COO's sorted (row, col) pairs. On a REAL pending state, the two must
    produce the same matrix, byte for byte."""
    import copy
    import scipy.sparse as sparse
    from fly.plasticity import eligible_pairs, Semantics
    from fly.dynamics.lif import LIFParams

    base = r"C:\Users\user\fly-cognition\data\processed\neuprint_snapshots\run-007"
    matrix = sparse.load_npz(base + r"\connectivity_matrix_signed.npz").tocsr()
    node_ids = np.load(base + r"\connectivity_nodes.npy").tolist()
    idx_of = {n: i for i, n in enumerate(node_ids)}
    rates = {n: 1.0 for n in node_ids}
    pairs = list(eligible_pairs(matrix, node_ids, idx_of, node_ids[:8], rates, 1))
    assert pairs, "the test needs a non-empty eligible set"

    class the_rule:
        pass

    rule = the_rule()
    rule.config = type("cfg", (), {"semantics": Semantics.V_MAG, "eta": 0.01,
                                   "w_max": 1.0})()
    rule._pending = {}
    for pre, post, x, y in pairs:
        rule._pending[(pre, post)] = rule._pending.get((pre, post), 0.0) + 0.01 * x * y
    pending = dict(rule._pending)

    import sir_acceleration as sa
    ref_rule = the_rule()
    ref_rule.config = rule.config
    ref_rule._pending = dict(pending)
    ref_rule.apply = lambda w: _the_reference_apply(w, ref_rule)
    out_ref = ref_rule.apply(matrix)

    cmp_rule = the_rule()
    cmp_rule.config = rule.config
    cmp_rule._pending = dict(pending)
    out_cmp = sa.the_compiled_apply(matrix, cmp_rule)

    assert np.array_equal(out_ref.data.tobytes(), out_cmp.data.tobytes())
    assert np.array_equal(out_ref.indices.tobytes(), out_cmp.indices.tobytes())
    assert np.array_equal(out_ref.indptr.tobytes(), out_cmp.indptr.tobytes())
    assert out_ref.shape == out_cmp.shape
    assert out_ref.nnz == out_cmp.nnz


def _the_reference_apply(weight, rule):
    """The REFERENCE's own `apply`, verbatim in behaviour, for the test."""
    import numpy as np
    import scipy.sparse as sparse
    from fly.plasticity import Semantics
    coo = weight.tocoo(copy=True)
    pos_of = {(int(r), int(c)): k for k, (r, c) in enumerate(zip(coo.row, coo.col))}
    new_data = coo.data.copy()
    cfg = rule.config
    for (row, col), delta in rule._pending.items():
        pos = pos_of.get((row, col))
        if pos is None:
            continue
        w0 = float(coo.data[pos])
        if cfg.semantics is Semantics.V_MAG:
            new = np.sign(w0) * min(abs(w0) + delta, cfg.w_max)
        elif cfg.semantics is Semantics.V_SIGNED:
            new = np.clip(w0 + delta, -cfg.w_max, cfg.w_max)
        else:
            if w0 == 0.0:
                new = 0.0
            else:
                new = w0 + delta
                if w0 < 0 and new > 0:
                    new = 0.0
                elif w0 > 0 and new < 0:
                    new = 0.0
                new = float(np.clip(new, -cfg.w_max, cfg.w_max))
        new_data[pos] = float(new)
    rule._pending.clear()
    return sparse.coo_matrix((new_data, (coo.row, coo.col)), shape=coo.shape).tocsr()


# ---------------------------------------------------------------- THE MUTATION PROOF
def test_the_mutation_proof_the_harness_flags_a_perturbed_compiled_path():
    """THE MUTATION PROOF. The harness is shown a DELIBERATELY PERTURBED
    compiled path - one that differs in the last bits - and it must FLAG it,
    classify the mismatch, and refuse to pass.

    A harness that passes a perturbation is decoration, and the promotion
    dossier's authority gate would then be meaningless.
    """
    import fly.api as fly_api

    original = sa.THE_BACKENDS["compiled"].simulate_lif

    def the_perturbed(*args, **kwargs):
        import dataclasses
        run = original(*args, **kwargs)
        # A ONE-BIT-SCALE PERTURBATION of the final voltage. `LIFRun` is a
        # FROZEN dataclass, so a new one is constructed - the perturbation
        # must go through the same immutable contract as everything else.
        v = run.v_final_mV.copy()
        # THE NEXT REPRESENTABLE FLOAT64 - THE TRUE ONE-BIT PERTURBATION.
        # `v[0] + 1e-15` WOULD BE A NO-OP AT -52.0: the ULP of 52.0 is
        # 7.1e-15, so the addition vanishes in the rounding and the
        # perturbation never happens. **A MUTATION THAT CANNOT MOVE THE
        # FIGURE IS NOT A MUTATION.**
        v[0] = np.nextafter(v[0], np.inf)
        assert v[0] != run.v_final_mV[0], "the perturbation must actually perturb"
        return dataclasses.replace(run, v_final_mV=v)

    try:
        sa.THE_BACKENDS["compiled"].simulate_lif = the_perturbed
        result = sa.run_the_paired_protocol(the_trials=2, the_stimulated=16,
                                            the_log=lambda _m: None)
    finally:
        sa.THE_BACKENDS["compiled"].simulate_lif = original

    # THE HARNESS MUST DETECT THE PERTURBATION. A difference in the final
    # voltage with no behavioural consequence is BENIGN - so the verdict is
    # not 'identical', the difference is CLASSIFIED, and it is recorded.
    assert result.the_verdict != "EQUIVALENT - bitwise identical", \
        "THE MUTATION PROOF FAILED: the harness passed a perturbed compiled path."
    assert result.the_mismatch_class is not None
    assert "BENIGN" in result.the_mismatch_class
    assert result.the_weight_hashes_match
    assert result.the_spike_counts_match


def test_the_mutation_proof_the_harness_flags_a_perturbed_spike_count():
    """THE SECOND MUTATION: a BEHAVIOURAL perturbation. The spike counts are
    changed, so the harness must report NOT EQUIVALENT and record the
    fallback - this is the difference the dossier's authority gate exists to
    catch."""
    import dataclasses
    original = sa.THE_BACKENDS["compiled"].simulate_lif

    def the_perturbed(*args, **kwargs):
        run = original(*args, **kwargs)
        times = {k: list(v) for k, v in run.spike_times.items()}
        for k in times:
            if times[k]:
                times[k] = times[k][:-1]
                break
        return dataclasses.replace(run, spike_times=times)

    try:
        sa.THE_BACKENDS["compiled"].simulate_lif = the_perturbed
        result = sa.run_the_paired_protocol(the_trials=2, the_stimulated=16,
                                            the_log=lambda _m: None)
    finally:
        sa.THE_BACKENDS["compiled"].simulate_lif = original

    assert result.the_verdict == "NOT EQUIVALENT", \
        "THE MUTATION PROOF FAILED: the harness passed a behaviourally perturbed path."
    assert result.the_fallback_recorded is True
    assert result.the_mismatch_class is not None
    assert "BOUNDARY-AMPLIFIED" in result.the_mismatch_class


def test_the_mutation_proof_the_harness_accepts_the_unperturbed_path():
    """THE CONTROL: the same harness, unperturbed, must PASS - otherwise the
    mutation proof would pass for the wrong reason (a harness that fails
    everything is not a harness)."""
    result = sa.run_the_paired_protocol(the_trials=2, the_stimulated=16,
                                        the_log=lambda _m: None)
    assert result.the_verdict == "EQUIVALENT - bitwise identical"
    assert result.the_weight_hashes_match
    assert result.the_spike_counts_match
    assert result.the_final_weights_match
    assert result.the_mismatch_class is None
    assert result.the_fallback_recorded is False
