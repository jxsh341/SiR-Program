"""READ-ONLY structural probe of the frozen e2e arm in stage3_matrix_v2.py.
No substrate is loaded: _run_episode / _t1_acquire_task / _retrieval_endpoint are
stubbed so we can observe exactly which kwargs each episode receives.
"""
import sys, json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(REPO/"src"))
from m1 import stage3_matrix_v2 as v2

CALLS = []

_real_run_episode = v2._run_episode
def fake_run_episode(env, wm, am, episode_id, reveal, **kw):
    CALLS.append({"episode_id": episode_id, "perturb": kw.get("perturb"),
                  "obstacle": kw.get("obstacle"),
                  "restore_from": "SET" if kw.get("restore_from") is not None else None,
                  "interrupt_after": kw.get("interrupt_after")})
    # mimic the real score dict's plan_changed semantics
    score = {
        "objective_complete": True, "reported_failure": False, "steps": 10,
        "state_hash": "h", "replans": 1, "plan_changed": False,
        "obstacle_cell": [2,2], "n_obstacle_injections": 1, "n_perturbations": 0,
        "journal_hash": "jh", "journal_chain_valid": True,
        "repeated_successful_actions": [], "learning_records": [],
        "journal_entries": [], "hashes": [],
    }
    class C:
        def checkpoint(self): return {"fake": True}
    return C(), score

v2._run_episode = fake_run_episode
v2._t1_acquire_task = lambda guarded, unit, plan: {"ok": True, "footprint_sha256": "fp",
                                                   "max_trial_spikes": 1, "spike_budget_per_trial": 150000,
                                                   "post": {"readout_hz": 50.0}, "post_blank": {"readout_hz": 50.0},
                                                   "wrong": {"readout_hz": 0.0}, "blanks": {"weight_hash_unchanged": True}}
v2._retrieval_endpoint = lambda guarded, probe_seed: {"retrieved": True,
                                                       "association_registered": True,
                                                       "sweep_has_true_location": True}
v2.V2GuardedIcarus = lambda am, n_trials=20: am

class FakeFactory:
    def __call__(self, *a, **k): return object()

unit = {"kind":"task","family":"e2e","unit_id":"e2e-seed200","env_seed":200,
        "t2_env_seed":300,"als_seed":600000,"acq_seed_base":4100800,
        "acq_trial_seeds":[1],"probe_seed":4400000,"wrong_seed":4500000,
        "blank_seeds":[1],"seeds":[200,600000,4100800]}
plan = {"n_trials":20,"duration_ms":1000.0,"threshold_hz":41.5,"readout_body_id":10331,
        "task":{"interrupt_after":5}}
factories = {"icarus": FakeFactory(), "als": FakeFactory(), "env": FakeFactory()}

status, out = v2.run_task_unit_v2(unit, factories, plan, Path("/tmp/nonexistent"))
print("=== AI. e2e ARM EPISODE CALL SEQUENCE (frozen machinery) ===")
for i,c in enumerate(CALLS,1):
    print(f"  episode {i}: {c}")
print("\n  final status:", status, " verdict:", out.get("verdict"))
print("  endpoints:", json.dumps(out.get("endpoints"), indent=2))
print()
print("  *** CRITICAL: episode 2 (the RESTORED one, whose score drives the endpoints)")
print("      receives perturb =", CALLS[1]["perturb"], "-> score['plan_changed'] is always False")
print("      -> endpoints['plan_changed_after_perturbation'] is ALWAYS False")
print("      -> for fam=='e2e', ok = all(...) over a set including that endpoint")
print("      -> the e2e arm can NEVER be 'ok'/COMPLETED, whatever the restore fix does.")
