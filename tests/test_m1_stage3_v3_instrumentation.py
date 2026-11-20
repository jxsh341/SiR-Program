"""v3 instrumentation tests — reference substrates only.

NO real-substrate acquisition, NO guarded trials, NO experiment execution:
episodes run on the reference in-repo adapters, as the existing scaffold tests do.
Covers C1 (full journal persistence + consistency checks) and C2 (route /
plan-at-injection observability) and the E-gate child record.
"""
from pathlib import Path

from src.m1 import stage3_matrix_v2 as v2
from src.m1.attempt_ledger import journal_block, verify_journal_block
from src.m1.environment import GridFetchEnv
from src.m1.reference import ReferenceAssociativeMemory, ReferenceWorkingMemory


class _RefAM(ReferenceAssociativeMemory):
    """Reference memory plus the location-retrieval API the coordinator probes."""

    def retrieve_location(self, location_id, seed=0):
        return {"location_id": location_id, "grn": 0.0, "cue_body_ids": [], "readout_hz": 0.0,
                "threshold_hz": 41.5, "retrieved": False, "classification": "not_retrieved",
                "association_registered": False, "mapping_id": "ref", "mapping_version": "1"}

    def acquire_location(self, location_id, n_trials=1, seed_base=0, duration_ms=1):
        return {"id": f"ref-{location_id}", "location_id": location_id,
                "footprint_sha256": "0" * 64, "n_trials": n_trials}


def _run_reference_episode(obstacle=False, perturb=False, seed=200):
    env = GridFetchEnv(seed=seed, reveal_resource_location=True)
    coord, score = v2._run_episode(env, ReferenceWorkingMemory(), ReferenceAssociativeMemory(),
                                   f"instr-seed{seed}", reveal=True,
                                   obstacle=obstacle, perturb=perturb)
    return coord, score


def test_obstacle_episode_c1_c2_instrumentation():
    coord, score = _run_reference_episode(obstacle=True)
    entries = score["journal_entries"]
    assert entries, "full decision trajectory must be recorded"
    assert verify_journal_block(journal_block(entries)), "journal chain must verify"
    inj = [e for e in entries if e.get("kind") == "obstacle_injected"]
    assert inj, "obstacle injection must be journalled"
    assert "route" in (inj[0].get("payload") or {}), "C2: injection-time route must be recorded"
    assert "plan_at_injection" in score and "plan_after_injection" in score, \
        "C2: plan active at injection must be recorded"
    checks = v2._consistency_checks_v3(score)
    assert checks["journal_chain_valid"] is True
    assert checks["obstacle_injection_recorded"] is True
    assert checks["plan_at_injection_recorded"] is True
    assert checks["plan_entries_cover_replans"] is True


def test_plain_episode_consistency_checks():
    coord, score = _run_reference_episode()
    checks = v2._consistency_checks_v3(score)
    assert checks["journal_chain_valid"] is True
    assert checks["plan_entries_cover_replans"] is True
    assert checks["obstacle_injection_recorded"] is True  # zero injections is consistent


def test_consistency_checks_detect_mismatch():
    score = {"journal_entries": [], "journal_chain_valid": True, "replans": 2,
             "n_obstacle_injections": 0, "plan_at_injection": None}
    assert v2._consistency_checks_v3(score)["plan_entries_cover_replans"] is False


def test_subsystem_journal_persists_full_trajectory():
    coord, score = _run_reference_episode()
    outcome = {"journal_entries": score["journal_entries"]}
    block = v2._subsystem_journal_v2(outcome, "instr.r0")
    assert block is not None
    assert verify_journal_block(block)
    assert block["entry_count"] == len(score["journal_entries"])


def test_task_unit_propagates_journal_and_checks(tmp_path):
    unit = {"family": "chain", "unit_id": "chain-seed200", "kind": "task",
            "env_seed": 200, "t2_env_seed": 600000, "als_seed": 4100800,
            "seeds": [200, 600000, 4100800], "acq_seed_base": 1, "probe_seed": 2}
    plan = {"n_trials": 1, "duration_ms": 1, "task": {"interrupt_after": 6}}
    factories = {
        "env": lambda **kw: GridFetchEnv(seed=kw["seed"],
                                         reveal_resource_location=kw.get("reveal", True),
                                         impossible=kw.get("impossible", False)),
        "icarus": lambda **kw: _RefAM(**kw),
        "als": lambda seed: ReferenceWorkingMemory(),
    }
    status, out = v2.run_task_unit_v2(unit, factories, plan, tmp_path)
    assert status in ("COMPLETED", "FAILED")
    assert out.get("journal_entries"), "C1: outcome must carry the full coordinator journal"
    assert verify_journal_block(journal_block(out["journal_entries"]))
    assert out.get("consistency_checks", {}).get("journal_chain_valid") is True


def test_e_gate_child_record_is_complete():
    src = Path(v2.__file__).read_text()
    assert "rc2.update(child)" in src, "resume-twin must store the child's full sub-flags"


# ---------------------------------------------------------------- V3-C1 ---

_REQUIRED_FIELDS = {
    "action_selected": {"action", "goal", "plan_id", "plan_hash", "reason"},
    "replan": {"prev_plan_hash", "new_plan_hash", "revision", "goal", "trigger"},
    "state_belief": {"step", "current_goal", "position", "inventory", "door_open",
                     "replans", "current_plan_id", "current_plan_hash",
                     "resource_position", "beliefs_tail"},
    "plan": {"plan_id", "revision", "goal", "n_steps", "plan_hash"},
}


def _payload(e):
    p = e.get("payload")
    return p if isinstance(p, dict) else {}


def test_v3c1_new_event_kinds_present_and_schema_valid():
    coord, score = _run_reference_episode()
    entries = score["journal_entries"]
    kinds = {e.get("kind") for e in entries}
    assert {"action_selected", "state_belief", "plan"} <= kinds
    for e in entries:
        if e.get("kind") in _REQUIRED_FIELDS:
            missing = _REQUIRED_FIELDS[e["kind"]] - set(_payload(e))
            assert not missing, f"{e['kind']} missing fields {missing}"


def test_v3c1_action_selected_at_selection_point_in_order():
    coord, score = _run_reference_episode()
    entries = score["journal_entries"]
    sel = [e for e in entries if e["kind"] == "action_selected"]
    res = [e for e in entries if e["kind"] == "action_result"]
    assert sel and len(sel) == len(res)
    for s, r in zip(sel, res):
        assert s["seq"] < r["seq"], "action_selected must precede its action_result"
        assert _payload(s)["action"]["op"] == _payload(r)["action"]["op"]
        assert _payload(s)["reason"], "decision rationale required"
        assert _payload(s)["plan_id"] and len(_payload(s)["plan_hash"]) == 64


def test_v3c1_state_belief_at_decision_boundary():
    coord, score = _run_reference_episode()
    entries = score["journal_entries"]
    per = [e for e in entries if e["kind"] == "perception"]
    bel = [e for e in entries if e["kind"] == "state_belief"]
    sel = [e for e in entries if e["kind"] == "action_selected"]
    assert len(bel) == len(per) == len(sel), "one state_belief per step, at the boundary"
    for p, b, s in zip(per, bel, sel):
        assert p["seq"] < b["seq"] < s["seq"], \
            "perception -> state_belief -> action_selected ordering"
        pl = _payload(b)
        assert pl["current_goal"] and isinstance(pl["replans"], int)
        if pl["current_plan_id"] is not None:
            assert len(pl["current_plan_hash"]) == 64


def test_v3c1_replan_event_hashes_match_actual_plans():
    """Drive the coordinator directly: inject the obstacle at the exact target of
    the plan's next pending move, so execution genuinely hits it (BLOCKED -> replan)."""
    from src.m1.coordinator import Coordinator, LoopConfig
    from src.m1.environment import MOVES

    env = GridFetchEnv(seed=200, reveal_resource_location=True)
    coord = Coordinator(env=env, working_memory=ReferenceWorkingMemory(),
                        associative_memory=ReferenceAssociativeMemory(),
                        config=LoopConfig(max_steps=200), episode_id="v3c1-replan",
                        reveal_resource_location=True)
    target = None
    while target is None and env.step < 200 and not env.reported_failure and not env.objective_complete:
        coord.step_once()
        plan = coord.state.current_plan
        if plan is None:
            continue
        for s in plan.steps:
            if getattr(s, "status", "pending") == "done" or s.action["op"] not in MOVES:
                continue
            dx, dy = MOVES[s.action["op"]]
            t = (env.agent[0] + dx, env.agent[1] + dy)
            if env.inject_obstacle(t):  # first injectable pending move target
                target = t
                break
    assert target is not None, "test setup: need an injectable pending move target"
    coord.journal.append("environment", "obstacle_injected", at=list(target),
                         route=[list(target)])
    while env.step < 200 and not env.objective_complete and not env.reported_failure:
        coord.step_once()
    score = {"journal_entries": coord.journal.as_dicts(),
             "journal_chain_valid": coord.journal.verify_chain(),
             "replans": coord.state.replans, "n_obstacle_injections": 1,
             "plan_at_injection": None}
    entries = score["journal_entries"]
    plans = {e["seq"]: _payload(e) for e in entries if e["kind"] == "plan"}
    plan_hashes = {p["plan_hash"] for p in plans.values()}
    replans = [e for e in entries if e["kind"] == "replan"]
    assert score["replans"] >= 1, "obstacle on the executed route must force a replan"
    assert len(replans) == score["replans"]
    for r in replans:
        pl = _payload(r)
        assert pl["prev_plan_hash"] in plan_hashes, "prev hash must be a real plan"
        assert pl["new_plan_hash"] in plan_hashes, "new hash must be a real plan"
        prev_plan = next(p for p in plans.values() if p["plan_hash"] == pl["prev_plan_hash"])
        new_plan = next(p for p in plans.values() if p["plan_hash"] == pl["new_plan_hash"])
        assert prev_plan["revision"] < new_plan["revision"] == pl["revision"]
        assert prev_plan["plan_hash"] != new_plan["plan_hash"]
        # the replan entry follows the new plan entry it references
        new_seq = next(s for s, p in plans.items() if p["plan_hash"] == pl["new_plan_hash"])
        assert new_seq < r["seq"]
    assert all(v2._consistency_checks_v3(score).values())


def test_v3c1_consistency_checks_still_pass():
    for obstacle in (False, True):
        coord, score = _run_reference_episode(obstacle=obstacle)
        checks = v2._consistency_checks_v3(score)
        assert all(checks.values()), f"all consistency checks must pass (obstacle={obstacle}): {checks}"
        assert verify_journal_block(journal_block(score["journal_entries"]))
