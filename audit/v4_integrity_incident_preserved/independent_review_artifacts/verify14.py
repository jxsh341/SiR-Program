"""DECISIVE EMPIRICAL TEST: run the REAL frozen e2e arm code path with a fake
Icarus + fake ALS that satisfy the REAL coordinator interface, so no substrate
is loaded and nothing is acquired. Measures whether the e2e gate's
'plan_changed_after_perturbation' / 'obstacle_replanned' can ever be True for
the restored (episode 2) score the gate reads.
"""
import sys, json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(REPO/"src"))
from m1 import stage3_matrix_v2 as v2
from m1.environment import GridFetchEnv
from m1.ports import RetrievalResult

class FakeIcarus:
    def __init__(self, learning_enabled=True): self.learning_enabled = learning_enabled
    def retrieve_location(self, location_id, seed=0):
        return {"supported": True, "location_id": location_id, "readout_hz": 50.0,
                "retrieved": True, "association_registered": True, "associations": ["assoc_x"],
                "threshold_hz": 41.5, "innate_mn9_hz": 1.0, "classification": "correct_cue_retrieval"}
    def acquire_location(self, location_id, n_trials, seed_base, duration_ms=1000.0):
        return {"id": "assoc_x", "cue": [15957,16327], "footprint_sha256": "fp"*32,
                "n_edges": 1, "max_trial_spikes": 1000, "spike_budget_per_trial": 150000,
                "guard_fired": False, "location_id": location_id}
    def blank_trials(self, n, seeds, duration_ms=1000.0):
        return {"n_blanks": n, "trials": [], "weight_hash_first": "w", "weight_hash_last": "w",
                "weight_hash_unchanged": True, "max_spikes": 0}
    def present_cue(self, cue, seed=0, duration_ms=1000.0):
        return RetrievalResult(cue=cue, associations=[{"id":"assoc_x","value":"L_A"}],
                                confidence=1.0, source="fake")
    def probe(self, cue):
        return {"cue": cue, "readout_hz": 50.0, "retrieved": True, "n_associations": 1,
                "weight_hash": "w", "confidence": 1.0}
    def snapshot(self): return {"exported_state": {"fake": True}, "locations": {"assoc_x": "L_A"}}
    def restore(self, handle): return None

class FakeALS:
    def __init__(self, seed): self.seed = seed; self._s = {"sum": 0.0}
    def als_step(self, features):
        self._s["sum"] = float(sum(features or [0.0]))
        return {"state": self._s, "steps": 1, "frame": {"n": len(features or [])}}
    def capture(self): return {"fake": True}
    def restore(self, h): return None
    def inspect_state(self): return {"live_state": {"norm": 0.0, "steps": 0}}
    def probe(self, features): return {"fake": True}

def make_factories():
    return {"icarus": lambda learning_enabled=True: FakeIcarus(learning_enabled),
            "als": lambda seed: FakeALS(seed),
            "env": lambda seed, reveal, impossible=False: GridFetchEnv(
                seed=seed, reveal_resource_location=reveal, impossible=impossible,
                canonical_resource_location=v2.ACQUIRED_LOC)}

unit = {"kind":"task","family":"e2e","unit_id":"e2e-seed200","env_seed":200,
        "t2_env_seed":300,"als_seed":600000,"acq_seed_base":4100800,
        "acq_trial_seeds":[1],"probe_seed":4400000,"wrong_seed":4500000,
        "blank_seeds":[1],"seeds":[200,600000,4100800]}
plan = {"n_trials":20,"duration_ms":1000.0,"threshold_hz":41.5,"readout_body_id":10331,
        "acquired_location":"L_A","task":{"interrupt_after":v2.INTERRUPT_AFTER}}

print("=== AY. REAL e2e arm, FAKE Icarus + FAKE ALS (no substrate, no acquisition) ===")
try:
    status, out = v2.run_task_unit_v2(unit, make_factories(), plan, Path("/tmp/x"))
    print("  status:", status, " verdict:", out.get("verdict"))
    print("  endpoints:", json.dumps(out.get("endpoints"), indent=4))
    ep = out.get("episode") or {}
    print("  episode(2) key fields:")
    for k in ("objective_complete","plan_changed","obstacle_cell","replans",
              "n_obstacle_injections","n_perturbations","steps","journal_chain_valid"):
        print(f"     {k:24s} = {ep.get(k)!r}")
    eg = out.get("endpoints") or {}
    bad = [k for k,v in eg.items() if not v and k not in ("repeated_completed_actions",)]
    print("  FALSE gate endpoints:", bad)
except Exception:
    import traceback; traceback.print_exc()

print("\n=== AZ. Same, for e2e-icarus-only (the comparison arm) ===")
u2 = dict(unit); u2["family"] = "e2e-icarus-only"; u2["unit_id"] = "e2e-icarus-only-seed200"
try:
    status, out = v2.run_task_unit_v2(u2, make_factories(), plan, Path("/tmp/x"))
    print("  status:", status, " verdict:", out.get("verdict"))
    print("  endpoints:", json.dumps(out.get("endpoints"), indent=4))
except Exception:
    import traceback; traceback.print_exc()

print("\n=== BA. No substrate / no heavy module loaded ===")
print("  'fly' in sys.modules:", "fly" in sys.modules)
print("  'torch' in sys.modules:", "torch" in sys.modules)
