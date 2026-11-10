"""B3 shared task and IO contract - the foundation of the factorial comparison.

Pure NumPy only (no torch, no brainpy, no jax): this module is imported
identically by every arm, in every environment, so that the trial stream is
byte-identical across simulators and learning rules.

THE TASK - context-dependent delayed two-alternative forced choice (2AFC)

A context cue is presented, then a delay with no input, then a stimulus, then
a response window. The correct choice depends on the CONTEXT (the context
flips the stimulus-to-choice mapping), so the network must hold the context
across the delay. This is a working-memory task that a local associative
mechanism can plausibly solve and that a gradient-trained spiking network can
also solve, which is what makes the comparison meaningful.

Channels (4): [context_0, context_1, stimulus_0, stimulus_1].
Readouts (2): choice 0 and choice 1; behaviour = argmax of readout spike
counts inside the response window.

The contract is FROZEN. Changing any constant here changes the contract
digest, and the preregistration integrity verifier will refuse a run whose
digest does not match the frozen manifest.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

import numpy as np

# ---------------------------------------------------------------- constants
TASK_NAME = "b3-context-delayed-2afc"
TASK_VERSION = "1.0.0"

DT_MS = 0.1
CONTEXT_WINDOW = (0, 100)          # 10 ms
DELAY_WINDOW = (100, 500)           # 40 ms, no input
STIMULUS_WINDOW = (500, 700)        # 20 ms
RESPONSE_WINDOW = (700, 900)        # 20 ms
INTERTRIAL = (900, 1000)            # 10 ms
TOTAL_STEPS = 1000
N_INPUT_CHANNELS = 4
N_CHOICES = 2
BEHAVIOUR_RULE = "readout_membrane_at_response_end"

CONTEXT_RATE_HZ = 120.0             # per active context channel
STIMULUS_RATE_HZ = 200.0            # per active stimulus channel
NOISE_RATE_HZ = 2.0                 # Poisson background on every channel
INPUT_GAIN = 2000.0                 # spike current gain, applied identically by every arm
READOUT_GAIN = 50.0                 # hidden->readout weight gain (the readout accumulates
#                                     (1-beta)*gain per hidden spike, so without it the
#                                     readout never reaches threshold)
# (dt=0.1 ms, tau=20 ms -> (1-beta)=0.005, so one input spike contributes
#  only 0.005 of membrane drive; the gain is what makes the units fire)

HIDDEN_UNITS = 64                   # recurrent spiking layer

SPLIT_SEEDS: Dict[str, Tuple[int, int]] = {
    "train": (0, 1000),
    "validation": (1000, 1500),
    "test": (1500, 2000),
}
TEST_MAPPINGS = ("normal", "reversed")

INFORMATION_CONDITIONS = ("native", "matched")

ARMS = {
    "A": {"simulator": "torch_silif", "learning": "local_icarus_style"},
    "B": {"simulator": "torch_silif", "learning": "bptt_surrogate"},
    "C": {"simulator": "brainpy", "learning": "bptt_surrogate"},
    "D": {"simulator": "brainpy", "learning": "local_stdp_family"},
}

# the arms that may never see a target-derived signal under "native"
NATIVE_LOCAL_ARMS = ("A", "D")
# the arms that use a supervised loss under "native"
NATIVE_SUPERVISED_ARMS = ("B", "C")


# ---------------------------------------------------------------- structures
@dataclass
class Trial:
    seed: int
    split: str
    mapping: str
    context: int
    stimulus: int
    target: int
    inputs: np.ndarray            # (TOTAL_STEPS, 4) float32
    windows: Dict[str, Tuple[int, int]]

    def digest(self) -> str:
        h = hashlib.sha256()
        h.update(np.asarray(self.inputs, dtype=np.float32).tobytes())
        h.update(f"{self.seed}|{self.split}|{self.mapping}|{self.context}|"
                 f"{self.stimulus}|{self.target}".encode())
        return h.hexdigest()


WINDOWS = {
    "context": CONTEXT_WINDOW,
    "delay": DELAY_WINDOW,
    "stimulus": STIMULUS_WINDOW,
    "response": RESPONSE_WINDOW,
    "intertrial": INTERTRIAL,
}


def target_for(context: int, stimulus: int, mapping: str) -> int:
    """The context-dependent mapping. Reversed flips it, for the control probe."""
    base = stimulus if context == 0 else (1 - stimulus)
    if mapping == "reversed":
        return 1 - base
    if mapping != "normal":
        raise ValueError(f"unknown mapping {mapping!r}")
    return base


def _poisson(rng: np.random.Generator, n_steps: int, rate_hz: float,
             dt_ms: float) -> np.ndarray:
    """Poisson spike train for one channel. Rate is in Hz; dt in ms."""
    p = rate_hz * dt_ms / 1000.0
    return (rng.random(n_steps) < p).astype(np.float32)


def make_trial(seed: int, split: str = "train", mapping: str = "normal") -> Trial:
    """One trial. Deterministic in `seed` alone, identical in every environment."""
    rng = np.random.default_rng(seed)
    inputs = np.zeros((TOTAL_STEPS, N_INPUT_CHANNELS), dtype=np.float32)
    # background noise on every channel, everywhere
    for ch in range(N_INPUT_CHANNELS):
        inputs[:, ch] = _poisson(rng, TOTAL_STEPS, NOISE_RATE_HZ, DT_MS)
    context = int(rng.integers(0, N_CHOICES))
    stimulus = int(rng.integers(0, N_CHOICES))
    c0, c1 = CONTEXT_WINDOW
    s0, s1 = STIMULUS_WINDOW
    inputs[c0:c1, context] += _poisson(rng, c1 - c0, CONTEXT_RATE_HZ, DT_MS)
    inputs[s0:s1, stimulus] += _poisson(rng, s1 - s0, STIMULUS_RATE_HZ, DT_MS)
    # a spike train can fire more than once in a step: clip to binary
    inputs = np.clip(inputs, 0.0, 1.0).astype(np.float32)
    return Trial(seed=seed, split=split, mapping=mapping, context=context,
                 stimulus=stimulus, target=target_for(context, stimulus, mapping),
                 inputs=inputs, windows=dict(WINDOWS))


def split_seeds(split: str) -> List[int]:
    lo, hi = SPLIT_SEEDS[split]
    return list(range(lo, hi))


def build_split(split: str, mapping: str = "normal", limit: Optional[int] = None
                ) -> List[Trial]:
    seeds = split_seeds(split)
    if limit is not None:
        seeds = seeds[:limit]
    return [make_trial(s, split=split, mapping=mapping) for s in seeds]


# ------------------------------------------------------- information channel
def information_for(arm: str, condition: str, trial: Trial) -> Dict[str, object]:
    """Exactly what an arm is permitted to observe for one trial.

    native   : a local arm sees NO target-derived signal; a supervised arm sees
                the label (its loss needs it).
    matched  : EVERY arm sees the same target-derived scalar reward and never
                the label itself, so that no arm has strictly more information
                than another.
    """
    if condition not in INFORMATION_CONDITIONS:
        raise ValueError(f"unknown information condition {condition!r}")
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm!r}")
    local = ARMS[arm]["learning"].startswith("local")
    supervised = ARMS[arm]["learning"].startswith("bptt")
    if condition == "native":
        if local:
            return {"inputs": trial.inputs, "windows": trial.windows,
                    "label": None, "reward": None,
                    "note": "native local plasticity: no target-derived signal"}
        return {"inputs": trial.inputs, "windows": trial.windows,
                "label": trial.target, "reward": None,
                "note": "native supervision: the label for the supervised loss"}
    # matched: one scalar reward derived from the label, identical for all arms
    return {"inputs": trial.inputs, "windows": trial.windows,
            "label": None, "reward": 1.0,
            "note": "matched information: a scalar reward only, never the label"}


def information_violation(arm: str, condition: str, observed: Dict[str, object]
                          ) -> List[str]:
    """Contract check: what the arm was given must match the condition."""
    problems: List[str] = []
    if condition == "native" and arm in NATIVE_LOCAL_ARMS:
        if observed.get("label") is not None:
            problems.append(f"arm {arm} is native-local but received a label")
        if observed.get("reward") is not None:
            problems.append(f"arm {arm} is native-local but received a reward")
    if condition == "native" and arm in NATIVE_SUPERVISED_ARMS:
        if observed.get("label") is None:
            problems.append(f"arm {arm} is native-supervised but received no label")
    if condition == "matched":
        if observed.get("label") is not None:
            problems.append(f"arm {arm} is matched-information but received a label")
        if observed.get("reward") is None:
            problems.append(f"arm {arm} is matched-information but received no reward")
    return problems


# ------------------------------------------------------------------- digests
def contract_constants() -> Dict[str, object]:
    return {
        "task_name": TASK_NAME, "task_version": TASK_VERSION, "dt_ms": DT_MS,
        "windows": {k: list(v) for k, v in WINDOWS.items()},
        "total_steps": TOTAL_STEPS, "n_input_channels": N_INPUT_CHANNELS,
        "n_choices": N_CHOICES, "behaviour_rule": BEHAVIOUR_RULE, "context_rate_hz": CONTEXT_RATE_HZ,
        "stimulus_rate_hz": STIMULUS_RATE_HZ, "noise_rate_hz": NOISE_RATE_HZ, "input_gain": INPUT_GAIN, "readout_gain": READOUT_GAIN,
        "hidden_units": HIDDEN_UNITS,
        "split_seeds": {k: list(v) for k, v in SPLIT_SEEDS.items()},
        "test_mappings": list(TEST_MAPPINGS),
        "information_conditions": list(INFORMATION_CONDITIONS),
        "arms": ARMS,
    }


def contract_digest() -> str:
    """SHA-256 of the frozen constants AND this module's source."""
    h = hashlib.sha256()
    h.update(json.dumps(contract_constants(), sort_keys=True).encode())
    with open(__file__, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def split_digest(split: str, mapping: str = "normal", limit: Optional[int] = None
                 ) -> str:
    h = hashlib.sha256()
    for trial in build_split(split, mapping, limit):
        h.update(trial.digest().encode())
    return h.hexdigest()


if __name__ == "__main__":
    print(json.dumps({"contract_digest": contract_digest(),
                      "constants": contract_constants()}, indent=1))
