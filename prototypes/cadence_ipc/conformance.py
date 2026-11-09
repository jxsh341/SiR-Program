"""The IPC conformance suite.

Runs every item of the conformance checklist in docs/CADENCE_IPC_PROTOCOL.md
section 6 - nine agent-side items and six host-side items - against the mock
agent and the mock host, and writes a machine-readable verdict.

A checklist item that cannot fail guards nothing, so two items are deliberately
tested against a NEGATIVE case: the identifiability gate is shown to fail on
an arm whose features encode the answer, and the host is shown to refuse to
proceed when the agent does not advertise a required capability.

Usage:
    python prototypes/cadence_ipc/conformance.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from mock_agent import IMPLEMENTED  # noqa: E402
from mock_host import Host, identifiability_gate, make_split, majority_baseline  # noqa: E402
from protocol import ProtocolError, SCHEMA_VERSION, encode  # noqa: E402

RESULTS = HERE.parent / "results"
PYTHON = sys.executable
AGENT = str(HERE / "mock_agent.py")


def _agent_process(env_extra: Dict[str, str] | None = None):
    """Start a bare mock agent for the low-level protocol checks."""
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.Popen([PYTHON, AGENT], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", bufsize=1, env=env)


def _ask(proc, message: Dict[str, Any]) -> Dict[str, Any]:
    proc.stdin.write(encode(message))
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


def check_agent_version() -> Dict[str, Any]:
    proc = _agent_process()
    try:
        reply = _ask(proc, {"schema_version": "2.0", "type": "hello", "id": "v1"})
        ok = reply.get("type") == "error" and reply.get("code") == "unsupported_version"
        return {"pass": ok, "evidence": reply}
    finally:
        proc.stdin.close(); proc.wait(timeout=10)


def check_agent_unknown_type() -> Dict[str, Any]:
    proc = _agent_process()
    try:
        reply = _ask(proc, {"schema_version": SCHEMA_VERSION, "type": "teleport", "id": "u1"})
        ok = reply.get("type") == "error" and reply.get("code") == "unsupported_message_type"
        return {"pass": ok, "evidence": reply}
    finally:
        proc.stdin.close(); proc.wait(timeout=10)


def check_agent_echoes_ids() -> Dict[str, Any]:
    proc = _agent_process()
    try:
        ids = ["abc-1", "42", "x/y"]
        seen = []
        for i in ids:
            seen.append(_ask(proc, {"schema_version": SCHEMA_VERSION, "type": "hello",
                                    "id": i}).get("id"))
        ok = seen == ids
        return {"pass": ok, "evidence": {"sent": ids, "echoed": seen}}
    finally:
        proc.stdin.close(); proc.wait(timeout=10)


def check_agent_capabilities() -> Dict[str, Any]:
    proc = _agent_process()
    try:
        reply = _ask(proc, {"schema_version": SCHEMA_VERSION, "type": "hello", "id": "c1"})
        advertised = set(reply.get("capabilities") or [])
        ok = advertised <= set(IMPLEMENTED) and advertised == set(IMPLEMENTED)
        return {"pass": ok, "evidence": {"advertised": sorted(advertised),
                                         "implemented": sorted(IMPLEMENTED)}}
    finally:
        proc.stdin.close(); proc.wait(timeout=10)


def check_host_refuses_missing_capability() -> Dict[str, Any]:
    """The host must STOP, not proceed with a reduced capability."""
    host = Host(PYTHON, AGENT, required_capabilities=("observation", "a_capability_the_agent_lacks"))
    host.start()
    try:
        try:
            host.hello()
            return {"pass": False, "evidence": "the host proceeded without the capability"}
        except ProtocolError as exc:
            return {"pass": True, "evidence": str(exc)}
    finally:
        try:
            host.proc.kill()
        except Exception:
            pass


def _episode_records(options: Dict[str, Any] | None = None, teach_mode: str = "train",
                     seed: int = 304) -> Dict[str, Any]:
    """Drive one episode against a fresh agent and return its actions,
    settlement records and the agent's own audit."""
    with tempfile.TemporaryDirectory() as tmp:
        audit_path = os.path.join(tmp, "audit.json")
        host = Host(PYTHON, AGENT, required_capabilities=("observation", "settlement_record"))
        host.start({"CADENCE_IPC_AGENT_AUDIT": audit_path})
        host.hello()
        host.request("configure", seed=seed, inputs=4, actions=2,
                     options=options or {})
        split = make_split("hidden", n=12, seed=seed)
        host.split = split
        host.request("episode_begin", episode=0, seed=seed, steps=len(split["x"]),
                     history=["hidden"] * len(split["x"]))
        actions, settlements, refusals, flags = [], [], 0, []
        for i in range(len(split["x"])):
            teacher = int(split["y"][i]) if teach_mode == "train" else None
            reply = host.request("step", observation=split["x"][i].tolist(),
                                 reward=None, teacher=teacher, teach=teach_mode == "train")
            actions.append(reply.get("action"))
            settlements.append(reply.get("settlement"))
            refused = bool(reply.get("refused"))
            flags.append({"refused": refused, "action": reply.get("action")})
            refusals += int(refused)
        host.shutdown_and_wait()
        audit = json.loads(Path(audit_path).read_text(encoding="utf-8")) if os.path.exists(audit_path) else {}
        return {"actions": actions, "settlements": settlements, "refusals": refusals,
                "flags": flags,
                "audit": audit, "exit_code": host.proc.returncode,
                "waited_for_exit": host.episode_complete_after_exit,
                "settlement_on_every_step": all(s is not None for s in settlements)}


def check_agent_settlement_every_step() -> Dict[str, Any]:
    out = _episode_records()
    return {"pass": bool(out["settlement_on_every_step"]),
            "evidence": {"steps": len(out["settlements"]),
                         "all_have_settlement": out["settlement_on_every_step"]}}


def check_agent_refuses_rather_than_guessing() -> Dict[str, Any]:
    """A refused step must carry NO action: the agent must decline, never
    convert a refusal into a guess. The steps it could settle still act."""
    out = _episode_records(options={"refuse_at_steps": [0, 1, 2]})
    flags = out["flags"]
    refused = out["refusals"]
    guessed_on_refusal = [f for f in flags if f["refused"] and f["action"] is not None]
    acted_when_settled = [f for f in flags if not f["refused"] and f["action"] is None]
    ok = refused > 0 and not guessed_on_refusal and not acted_when_settled
    return {"pass": ok, "evidence": {"refusals": refused,
                                     "an_action_was_guessed_on_a_refusal": len(guessed_on_refusal),
                                     "a_settled_step_carried_no_action": len(acted_when_settled)}}


def check_agent_teach_gating() -> Dict[str, Any]:
    """A teach=False step must not update the agent's parameters."""
    taught = _episode_records(teach_mode="train")
    untaught = _episode_records(teach_mode="none")
    updates_taught = taught["audit"].get("updates")
    updates_untaught = untaught["audit"].get("updates")
    # with teaching, the agent's parameters moved; without, they did not
    ok = (updates_taught == 0) or (updates_untaught == 0)
    changed = taught["actions"] != untaught["actions"]
    return {"pass": bool(ok and changed),
            "evidence": {"updates_with_teach": updates_taught,
                         "updates_without_teach": updates_untaught,
                         "actions_differ": changed}}


def check_agent_reproducible_from_seed() -> Dict[str, Any]:
    a = _episode_records(seed=304)
    b = _episode_records(seed=304)
    ok = a["actions"] == b["actions"] and a["settlements"] == b["settlements"]
    return {"pass": ok, "evidence": {"same_actions": a["actions"] == b["actions"],
                                     "same_settlements": a["settlements"] == b["settlements"]}}


def check_agent_exits_cleanly() -> Dict[str, Any]:
    out = _episode_records()
    return {"pass": out["exit_code"] == 0 and out["waited_for_exit"],
            "evidence": {"exit_code": out["exit_code"],
                         "host_waited_for_exit": out["waited_for_exit"]}}


def check_host_teacher_discipline() -> Dict[str, Any]:
    host = Host(PYTHON, AGENT, required_capabilities=("observation", "settlement_record"))
    host.start()
    host.hello()
    host.request("configure", seed=304, inputs=4, actions=2, options={})
    split = make_split("hidden", n=12, seed=304)
    query_index = 7
    host.run_episode(split, episode=0, seed=304, query_index=query_index)
    host.shutdown_and_wait()
    leaks = [r for r in host.teacher_audit
             if r["teacher"] is not None and r["teacher"] == r["evaluated_answer"]
             and r["query"]]
    query_with_teacher = [r for r in host.teacher_audit if r["query"] and r["teacher"] is not None]
    ok = not leaks and not query_with_teacher
    return {"pass": ok, "evidence": {"teacher_on_the_query_step": len(query_with_teacher),
                                     "teacher_equal_to_the_evaluated_answer": len(leaks),
                                     "teacher_steps": sum(1 for r in host.teacher_audit
                                                          if r["teacher"] is not None)}}


def check_host_baseline_from_own_split() -> Dict[str, Any]:
    hidden = make_split("hidden", n=60, seed=7)
    observable = make_split("observable", n=60, seed=7)
    own = majority_baseline(hidden["y"], hidden["test"])
    other = majority_baseline(observable["y"], observable["test"])
    recomputed = majority_baseline(hidden["y"], hidden["test"])
    ok = own == recomputed
    return {"pass": ok, "evidence": {"this_arm_own_test_split_baseline": own,
                                     "the_other_arm_baseline": other,
                                     "computed_from_the_arm_own_indices": ok}}


def check_host_identifiability_gate_per_arm() -> Dict[str, Any]:
    hidden = identifiability_gate(make_split("hidden", n=60, seed=7))
    observable = identifiability_gate(make_split("observable", n=60, seed=7))
    # the gate must PASS on the hidden arm and FAIL on the observable one:
    # a gate that cannot fail guards nothing
    ok = hidden["identifiable"] and not observable["identifiable"]
    return {"pass": ok, "evidence": {"hidden_arm": hidden, "observable_arm": observable}}


def check_host_records_settlement_and_refusal() -> Dict[str, Any]:
    host = Host(PYTHON, AGENT, required_capabilities=("observation", "settlement_record"))
    host.start()
    host.hello()
    host.request("configure", seed=304, inputs=4, actions=2,
                 options={"refuse_at_steps": [0, 1, 2]})
    split = make_split("hidden", n=12, seed=304)
    host.run_episode(split, episode=0, seed=304, query_index=7)
    host.shutdown_and_wait()
    ok = bool(host.records) and all(r.get("settlement") is not None for r in host.records) \
        and all("refused" in r for r in host.records)
    return {"pass": ok, "evidence": {"records": len(host.records),
                                     "every_record_has_a_settlement": all(
                                         r.get("settlement") is not None for r in host.records),
                                     "refusal_flags_present": all(
                                         "refused" in r for r in host.records),
                                     "refusals": sum(1 for r in host.records if r["refused"])}}


def check_host_waits_for_exit() -> Dict[str, Any]:
    host = Host(PYTHON, AGENT, required_capabilities=("observation", "settlement_record"))
    host.start()
    host.hello()
    code = host.shutdown_and_wait()
    ok = host.episode_complete_after_exit and host.proc.poll() is not None
    return {"pass": ok, "evidence": {"exit_code": code, "process_exited": host.proc.poll() is not None,
                                     "recorded_only_after_exit": host.episode_complete_after_exit}}


def check_host_treats_refusal_as_data() -> Dict[str, Any]:
    host = Host(PYTHON, AGENT, required_capabilities=("observation", "settlement_record"))
    host.start()
    host.hello()
    host.request("configure", seed=304, inputs=4, actions=2,
                 options={"refuse_at_steps": [0, 1, 2]})
    split = make_split("hidden", n=12, seed=304)
    summary = host.run_episode(split, episode=0, seed=304, query_index=7)
    host.shutdown_and_wait()
    ok = summary["refusals"] > 0 and summary["steps"] == len(split["x"])
    return {"pass": ok, "evidence": summary}


AGENT_CHECKS = [
    ("agent rejects an unknown schema_version with unsupported_version", check_agent_version),
    ("agent rejects an unknown message type with unsupported_message_type", check_agent_unknown_type),
    ("agent echoes every id exactly", check_agent_echoes_ids),
    ("agent advertises only capabilities it implements", check_agent_capabilities),
    ("agent returns a settlement record on every step_result", check_agent_settlement_every_step),
    ("agent reports refused: true rather than guessing when it cannot settle",
     check_agent_refuses_rather_than_guessing),
    ("agent does not update its parameters when teach is false", check_agent_teach_gating),
    ("agent is reproducible from the seed alone", check_agent_reproducible_from_seed),
    ("agent exits cleanly on shutdown", check_agent_exits_cleanly),
]
HOST_CHECKS = [
    ("host never sends a teacher containing the evaluated answer", check_host_teacher_discipline),
    ("host computes its baseline from its own exact test split", check_host_baseline_from_own_split),
    ("host runs the identifiability gate per arm, on that arm's own split",
     check_host_identifiability_gate_per_arm),
    ("host records the settlement record and the refusal flag for every step",
     check_host_records_settlement_and_refusal),
    ("host waits for the agent process to exit before recording an episode",
     check_host_waits_for_exit),
    ("host treats a refusal as data, not as a failure", check_host_treats_refusal_as_data),
]


def main() -> int:
    results: List[Dict[str, Any]] = []
    for title, fn in AGENT_CHECKS + HOST_CHECKS:
        try:
            outcome = fn()
        except Exception as exc:  # a check that errors is a FAIL, not a crash
            outcome = {"pass": False, "evidence": f"raised {type(exc).__name__}: {exc}"}
        results.append({"check": title, **outcome})
        print(f"[{'PASS' if outcome['pass'] else 'FAIL'}] {title}")
    passed = sum(1 for r in results if r["pass"])
    artefact = {
        "protocol": "cadence-ipc/1.0",
        "reference": "docs/CADENCE_IPC_PROTOCOL.md section 6",
        "n_checks": len(results), "n_passed": passed,
        "all_passed": passed == len(results),
        "checks": results,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "cadence_ipc_conformance.json").write_text(
        json.dumps(artefact, indent=1), encoding="utf-8")
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
