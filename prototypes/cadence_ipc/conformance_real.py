"""Real-participant IPC conformance: the protocol against an actual Cadence brain.

The mock conformance suite (conformance.py) establishes that the PROTOCOL and
the tested mock participants behave as specified. It does not establish that
Cadence's actual `step` and `settlement` semantics satisfy the protocol - that
is what this suite does.

Exit condition (from the programme's remaining sequence): **Cadence's actual
step and settlement semantics satisfy the protocol.** A check that cannot fail
guards nothing, so two items are tested negatively: a malformed message must
be answered with the specified error code, and a step the solver cannot
qualify must be reported as a refusal with NO action.

Usage:
    python prototypes/cadence_ipc/conformance_real.py \
        --cadence-src C:/Users/user/SIR\\ program/third_party/cadence-repro/src \
        --cadence-commit 3aa93ad39ddd1cdba546d6fbadc21eedbb905b37
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from protocol import ProtocolError, SCHEMA_VERSION, decode, encode  # noqa: E402

RESULTS = HERE.parent / "results"
AGENT = str(HERE / "cadence_agent.py")
PYTHON = sys.executable
UPSTREAM_THREADS = {"MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
PROTOCOL_SETTLEMENT_FIELDS = ("residual", "steps", "budget", "tolerance",
                               "qualified", "row_qualified", "max_residual",
                               "damping_halvings", "stagnation_checks")


def start_agent(cadence_src: str, audit_path: str):
    env = dict(os.environ)
    env["PYTHONPATH"] = cadence_src
    env.pop("PYTHONHOME", None)
    env.update(UPSTREAM_THREADS)
    env["CADENCE_IPC_AGENT_AUDIT"] = audit_path
    proc = subprocess.Popen([PYTHON, AGENT], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", bufsize=1, env=env)
    return proc


def ask(proc, message: Dict[str, Any]) -> Dict[str, Any]:
    proc.stdin.write(encode(message))
    proc.stdin.flush()
    line = proc.stdout.readline()
    if not line:
        raise ProtocolError("internal", "the agent closed the pipe")
    return decode(line)


def episode(cadence_src: str, teach: bool = True, steps: int = 6,
            inputs: int = 4, actions: int = 2, seed: int = 304,
            settle_fail: bool = False) -> Dict[str, Any]:
    """Drive one episode through the real agent and collect what came back."""
    with tempfile.TemporaryDirectory() as tmp:
        audit_path = os.path.join(tmp, "audit.json")
        proc = start_agent(cadence_src, audit_path)
        try:
            hello = ask(proc, {"schema_version": SCHEMA_VERSION, "type": "hello",
                               "id": "h1", "role": "host",
                               "protocol": "cadence-ipc/1.0",
                               "capabilities": ["observation", "settlement_record"]})
            options: Dict[str, Any] = {}
            if settle_fail:
                # one free step is not enough to settle this graph, so the
                # solver raises: "brain did not settle within 1 steps ...
                # no action issued" - exactly the protocol's refusal case
                options = {"learning": {"free_steps": 1}}
            ask(proc, {"schema_version": SCHEMA_VERSION, "type": "configure",
                       "id": "c1", "seed": seed, "inputs": inputs,
                       "actions": actions, "options": options})
            ask(proc, {"schema_version": SCHEMA_VERSION, "type": "episode_begin",
                       "id": "e1", "episode": 0, "seed": seed, "steps": steps,
                       "history": ["hidden"] * steps})
            results = []
            for i in range(steps):
                observation = [0.25 * ((i + j) % 4) for j in range(inputs)]
                reply = ask(proc, {"schema_version": SCHEMA_VERSION, "type": "step",
                                   "id": f"s{i}", "observation": observation,
                                   "reward": 1.0 if teach else None,
                                   "teacher": 1 if teach else None,
                                   "teach": teach})
                results.append(reply)
            ask(proc, {"schema_version": SCHEMA_VERSION, "type": "episode_end",
                       "id": "x1", "episode": 0})
            ask(proc, {"schema_version": SCHEMA_VERSION, "type": "shutdown", "id": "z1"})
            proc.stdin.close()
            code = proc.wait(timeout=30)
            audit = json.loads(Path(audit_path).read_text(encoding="utf-8")) \
                if os.path.exists(audit_path) else {}
            return {"hello": hello, "results": results, "exit_code": code,
                    "audit": audit.get("audit", [])}
        finally:
            if proc.poll() is None:
                proc.kill()


def check_version(cadence_src: str) -> Dict[str, Any]:
    proc = start_agent(cadence_src, os.devnull)
    try:
        reply = ask(proc, {"schema_version": "2.0", "type": "hello", "id": "v1"})
        ok = reply.get("type") == "error" and reply.get("code") == "unsupported_version"
        return {"pass": ok, "evidence": reply}
    finally:
        proc.kill()


def check_unknown_type(cadence_src: str) -> Dict[str, Any]:
    proc = start_agent(cadence_src, os.devnull)
    try:
        reply = ask(proc, {"schema_version": SCHEMA_VERSION, "type": "teleport", "id": "u1"})
        ok = reply.get("type") == "error" and reply.get("code") == "unsupported_message_type"
        return {"pass": ok, "evidence": reply}
    finally:
        proc.kill()


def check_ids(cadence_src: str) -> Dict[str, Any]:
    proc = start_agent(cadence_src, os.devnull)
    try:
        ids = ["real-1", "42"]
        seen = [ask(proc, {"schema_version": SCHEMA_VERSION, "type": "hello",
                           "id": i}).get("id") for i in ids]
        return {"pass": seen == ids, "evidence": {"sent": ids, "echoed": seen}}
    finally:
        proc.kill()


def check_capabilities(cadence_src: str) -> Dict[str, Any]:
    out = episode(cadence_src, teach=False, steps=1)
    advertised = out["hello"].get("capabilities") or []
    expected = ["observation", "teacher", "reward", "settlement_record",
                "episode_boundary"]
    return {"pass": sorted(advertised) == sorted(expected),
            "evidence": {"advertised": advertised, "expected": expected}}


def check_settlement_fields(cadence_src: str) -> Dict[str, Any]:
    out = episode(cadence_src, teach=True, steps=3)
    missing = []
    for reply in out["results"]:
        settlement = reply.get("settlement") or {}
        for field in PROTOCOL_SETTLEMENT_FIELDS:
            if field not in settlement:
                missing.append(field)
    return {"pass": bool(out["results"]) and not missing,
            "evidence": {"steps": len(out["results"]),
                         "missing_fields": sorted(set(missing)),
                         "a_settlement": (out["results"][0].get("settlement")
                                          if out["results"] else None)}}


def check_teach_gating(cadence_src: str) -> Dict[str, Any]:
    """A non-teaching step must forward neither a teacher nor a reward."""
    out = episode(cadence_src, teach=False, steps=4)
    audit = out["audit"]
    forwarded = [a for a in audit
                 if a.get("teacher_passed") or a.get("reward_passed")]
    return {"pass": bool(audit) and not forwarded,
            "evidence": {"steps_audited": len(audit),
                         "steps_that_forwarded_a_teacher_or_reward": len(forwarded)}}


def check_refusal_carries_no_action(cadence_src: str) -> Dict[str, Any]:
    """A step the solver cannot qualify is a refusal, not a guess."""
    out = episode(cadence_src, teach=False, steps=3, settle_fail=True)
    refused = [r for r in out["results"] if r.get("refused")]
    with_action = [r for r in refused if r.get("action") is not None]
    return {"pass": bool(refused) and not with_action,
            "evidence": {"refusals": len(refused),
                         "refusals_that_still_carried_an_action": len(with_action),
                         "a_refusal": refused[0] if refused else None}}


def check_reproducible(cadence_src: str) -> Dict[str, Any]:
    a = episode(cadence_src, teach=True, steps=4)
    b = episode(cadence_src, teach=True, steps=4)
    def signature(out):
        return [(r.get("action"), json.dumps(r.get("settlement"), sort_keys=True))
                for r in out["results"]]
    return {"pass": signature(a) == signature(b),
            "evidence": {"same_actions_and_settlements": signature(a) == signature(b)}}


def check_exits_cleanly(cadence_src: str) -> Dict[str, Any]:
    out = episode(cadence_src, teach=False, steps=2)
    return {"pass": out["exit_code"] == 0,
            "evidence": {"exit_code": out["exit_code"]}}


CHECKS = [
    ("the real agent rejects an unknown schema_version with unsupported_version", check_version),
    ("the real agent rejects an unknown message type with unsupported_message_type", check_unknown_type),
    ("the real agent echoes every id exactly", check_ids),
    ("the real agent advertises the capabilities it implements", check_capabilities),
    ("the real agent returns a settlement record with every protocol field", check_settlement_fields),
    ("the real agent forwards neither teacher nor reward on a non-teaching step", check_teach_gating),
    ("the real agent reports an unqualifiable step as a refusal with no action", check_refusal_carries_no_action),
    ("the real agent is reproducible from the seed alone", check_reproducible),
    ("the real agent exits cleanly on shutdown", check_exits_cleanly),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cadence-src", required=True)
    ap.add_argument("--cadence-commit", default="unknown")
    ap.add_argument("--label", default="real")
    args = ap.parse_args()

    results: List[Dict[str, Any]] = []
    for title, fn in CHECKS:
        try:
            outcome = fn(args.cadence_src)
        except Exception as exc:
            outcome = {"pass": False, "evidence": f"raised {type(exc).__name__}: {exc}"}
        results.append({"check": title, **outcome})
        print(f"[{'PASS' if outcome['pass'] else 'FAIL'}] {title}")
        if not outcome["pass"]:
            print("   ", json.dumps(outcome["evidence"])[:300])
    passed = sum(1 for r in results if r["pass"])
    artefact = {
        "protocol": "cadence-ipc/1.0",
        "reference": "docs/CADENCE_IPC_PROTOCOL.md section 6",
        "participant": "a REAL Cadence brain, driven through the public API only",
        "cadence_commit": args.cadence_commit,
        "cadence_src": args.cadence_src,
        "python": sys.version.split()[0],
        "n_checks": len(results), "n_passed": passed,
        "all_passed": passed == len(results),
        "checks": results,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"cadence_ipc_conformance_{args.label}.json"
    out.write_text(json.dumps(artefact, indent=1), encoding="utf-8")
    print(f"\n{passed}/{len(results)} real-participant checks passed\nwritten: {out}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
