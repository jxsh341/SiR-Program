"""A mock ALS-side host for IPC conformance testing.

It implements the host side of docs/CADENCE_IPC_PROTOCOL.md and the host-side
conformance checklist:

  * never sends a teacher containing the evaluated answer
  * computes its baseline from ITS OWN exact test split
  * runs the identifiability gate PER ARM, on that arm's own split
  * records the settlement record and the refusal flag for every step
  * waits for the agent process to exit before recording an episode
  * treats a refusal as data, not as a failure

It is a mock, not the ALS: no ALS source is imported, and the ALS tree outside
this directory is not touched. The purpose is to make the host's obligations
executable, so they can be tested before an ALS+Cadence arm is ever built.

The two arms exist so that the identifiability gate can be shown to BITE: the
`observable` arm encodes the answer in its features (the gate must fail), and
the `hidden` arm does not (the gate must pass). A gate that cannot fail
guards nothing.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocol import (  # noqa: E402
    ProtocolError, SCHEMA_VERSION, decode, encode, error_response,
)


def make_split(arm: str, n: int = 60, seed: int = 7) -> Dict[str, Any]:
    """A small split. In the `observable` arm the label is linearly decodable
    from the features; in the `hidden` arm it is not."""
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, 4))
    y = (rng.random(n) < 0.5).astype(int)
    if arm == "observable":
        x[:, 0] = y + 0.05 * rng.normal(size=n)
    elif arm == "hidden":
        x = rng.normal(size=(n, 4))
        y = (rng.random(n) < 0.5).astype(int)
    else:
        raise ValueError(f"unknown arm {arm!r}")
    return {"arm": arm, "x": x, "y": y,
            "train": np.arange(0, n // 2), "test": np.arange(n // 2, n)}


def majority_baseline(y: Sequence[int], indices: Sequence[int]) -> float:
    """The majority-class rate on THIS split's own indices."""
    counts = np.bincount(np.asarray(y)[list(indices)], minlength=2)
    return float(counts.max() / max(1, counts.sum()))


def linear_probe(x: np.ndarray, y: np.ndarray, train: np.ndarray,
                 test: np.ndarray) -> float:
    """A closed-form ridge probe: accuracy on the held-out indices."""
    xa = np.hstack([x[train], np.ones((len(train), 1))])
    xb = np.hstack([x[test], np.ones((len(test), 1))])
    lam = 1e-3
    w = np.linalg.solve(xa.T @ xa + lam * np.eye(xa.shape[1]), xa.T @ y[train])
    pred = (xb @ w >= 0.5).astype(int)
    return float((pred == y[test]).mean())


def identifiability_gate(split: Dict[str, Any], tolerance: float = 0.05) -> Dict[str, Any]:
    """Run the gate ON THIS ARM'S OWN SPLIT.

    A benchmark is identifiable when the label is not already trivially
    decodable from the arm's own features: the probe's held-out accuracy must
    not sit above the arm's own majority baseline by more than the tolerance.
    """
    train, test = split["train"], split["test"]
    baseline = majority_baseline(split["y"], test)
    probe = linear_probe(split["x"], split["y"], train, test)
    both_classes = len(set(np.asarray(split["y"])[test].tolist())) == 2
    identifiable = bool(both_classes and probe <= baseline + tolerance)
    return {"arm": split["arm"], "own_split_baseline": baseline,
            "own_split_probe_accuracy": probe,
            "both_classes_present": both_classes,
            "identifiable": identifiable,
            "reason": ("the label is linearly decodable from this arm's own features"
                       if not identifiable else
                       "the label is not trivially decodable from this arm's own features")}


class Host:
    """Drives an agent child process over the protocol."""

    def __init__(self, python: str, agent_script: str,
                 required_capabilities: Sequence[str] = ("observation", "settlement_record")):
        self.python = python
        self.agent_script = agent_script
        self.required = list(required_capabilities)
        self.proc: Optional[subprocess.Popen] = None
        self.counter = 0
        self.teacher_audit: List[Dict[str, Any]] = []
        self.records: List[Dict[str, Any]] = []
        self.agent_capabilities: List[str] = []
        self.episode_complete_after_exit = False

    def _next_id(self) -> str:
        self.counter += 1
        return str(self.counter)

    def start(self, env_extra: Optional[Dict[str, str]] = None) -> None:
        env = dict(os.environ)
        env.update(env_extra or {})
        self.proc = subprocess.Popen(
            [self.python, self.agent_script], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", bufsize=1, env=env)

    def send(self, message: Dict[str, Any]) -> Dict[str, Any]:
        assert self.proc is not None and self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(encode(message))
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise ProtocolError("internal", "the agent closed the pipe")
        return decode(line)

    def request(self, mtype: str, **fields: Any) -> Dict[str, Any]:
        message = {"schema_version": SCHEMA_VERSION, "type": mtype, "id": self._next_id()}
        message.update(fields)
        return self.send(message)

    # -- the handshake ------------------------------------------------------
    def hello(self) -> Dict[str, Any]:
        reply = self.request("hello", role="host", protocol="cadence-ipc/1.0",
                              capabilities=list(self.required))
        if reply.get("type") == "error":
            raise ProtocolError(reply.get("code", "internal"),
                                reply.get("message", "the agent refused the handshake"))
        self.agent_capabilities = list(reply.get("capabilities") or [])
        missing = [c for c in self.required if c not in self.agent_capabilities]
        if missing:
            # the host STOPS: it does not proceed with a reduced capability,
            # because that would silently change the experiment
            raise ProtocolError("bad_request",
                                f"the agent does not advertise {missing}; the experiment is "
                                f"not runnable")
        return reply

    # -- one episode --------------------------------------------------------
    def run_episode(self, split: Dict[str, Any], episode: int,
                    seed: int, query_index: int) -> Dict[str, Any]:
        """Run one episode. The teacher is sent on TRAINING steps only, and
        never carries the answer the episode is evaluated on."""
        x, y = split["x"], split["y"]
        self.request("episode_begin", episode=episode, seed=seed,
                     steps=int(len(x)), history=["hidden"] * int(len(x)))
        refused = 0
        for i in range(len(x)):
            observation = x[i].tolist()
            is_query = (i == query_index)
            teacher = None
            teach = False
            if not is_query and i in set(split["train"].tolist()):
                # a TRAINING label only: the label of this step's own
                # observation, which is never the evaluated answer
                teacher = int(y[i])
                teach = True
            self.teacher_audit.append({"episode": episode, "step": i,
                                       "teacher": teacher, "teach": teach,
                                       "query": is_query,
                                       "evaluated_answer": int(y[query_index])})
            reply = self.request("step", observation=observation, reward=None,
                                 teacher=teacher, teach=teach)
            settlement = reply.get("settlement")
            if settlement is None:
                raise ProtocolError("bad_request", "a step_result without a settlement record")
            if reply.get("refused"):
                refused += 1
            self.records.append({"episode": episode, "step": i,
                                 "refused": bool(reply.get("refused")),
                                 "settlement": settlement,
                                 "action": reply.get("action")})
        self.request("episode_end", episode=episode)
        return {"episode": episode, "steps": len(x), "refusals": refused}

    def shutdown_and_wait(self) -> int:
        """Shut the agent down, close the pipe, and WAIT for the child to exit
        before the episode is recorded complete."""
        assert self.proc is not None
        try:
            self.request("shutdown")
        except ProtocolError:
            pass
        if self.proc.stdin:
            self.proc.stdin.close()
        code = self.proc.wait(timeout=30)
        self.episode_complete_after_exit = True
        return code
