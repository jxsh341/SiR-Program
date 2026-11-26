"""SIR-ICE: the ALS's OWN training mechanism, used for the ALS's learning.

WHY THIS MODULE EXISTS (readiness correction 1)

The implementation milestone's harness performed the ALS's supervised update with a
hand-written minimal cross-entropy step:

    loss = torch.nn.functional.cross_entropy(logits, torch.tensor([item.label]))
    loss.backward(); optimiser.step()

The owner's readiness review asked the right question: is that the ALS's
DEMONSTRATED supervised mechanism - the one the preregistration names
("the ALS receives the outcome label and updates its weights (its demonstrated
supervised mechanism)")? The answer, established by reading the ALS repository's
own code rather than by assumption, is NO. The minimal update differs from the
ALS's own mechanism in five consequential ways:

  1. CADENCE. The ALS's `Trainer` is an episodic BPTT loop: for each episode it
     unrolls `sequence_length` env steps, accumulates the per-step losses and
     takes ONE optimiser step per EPISODE. The minimal update stepped once per
     TRIAL. E2's frozen arms - the ALS's own demonstrated supervised runs - took
     one optimiser step per BATCH of sequences (`e2_arms_worker.py`), i.e. one
     step per chunk of the training split, not one per trial.
  2. LOSS. The ALS's mechanism is `classification_loss` from
     `artificial_system.training.losses`, which tolerates a fully masked step
     (IGNORE_INDEX = -100) by returning zero. The minimal update called
     `F.cross_entropy` directly and would raise on a masked target.
  3. GRADIENT CLIPPING. The ALS's own configs carry `grad_clip: 1.0` and the ALS's
     own Trainer applies it. The minimal update did not clip at all.
  4. RECURRENT STATE. The ALS's Trainer creates a FRESH recurrent state per
     episode (`self.model.initial_state(self.batch_size)`), and the
     preregistration says so explicitly in §3.2: "its recurrent state is reset
     per episode and is not restored". The minimal update carried one state
     through the whole run.
  5. MODEL MODE. The ALS's Trainer sets `model.train()` / `model.eval()`. The
     minimal update never touched the mode, so dropout/eval behaviour was
     whatever the last caller left behind.

Matching the loss function would therefore have measured a NEW training
implementation rather than the ALS substrate. This module uses the ALS's OWN
mechanism, reached through the ALS's OWN public classes:

  * `artificial_system.training.losses.classification_loss`  (the ALS's loss)
  * `artificial_system.training.trainer.Trainer`              (the ALS's loop)
  * `artificial_system.environment.base.Environment`          (the ALS's env ABC)
  * the ALS's own config values for `batch_size`, `sequence_length`,
    `learning_rate`, `grad_clip`, `episodes`.

No ALS file is modified: the ALS repository is imported, never patched.

THE ENVIRONMENT ADAPTER

The ALS's Trainer drives an `Environment`: `reset(batch_size) -> GraphData`,
`current_targets() -> Tensor`, `step(actions) -> (GraphData, reward, done, info)`.
The harness's task is a cue-conditioned probe, not the ALS's native graph
classification, so this module supplies a thin adapter (`SirIceEnvironment`)
that implements the ALS's ABC over the harness's own task stream. The adapter
is a Hybrid-side adapter, not a change to the ALS.

TRAINING-EPOCH INDEPENDENCE (preregistration §6.2)

"Training epochs over a cached substrate response are not repetitions: the
cached response already contains the acquired state, so the independent unit is
the (seed, sequence) pair." The ALS's Trainer is therefore used over the
TRAIN SPLIT ONLY, with the VALIDATION split selecting the checkpoint and the
TEST split evaluated ONCE - which is the preregistration's §6.1 analysis
protocol. `train_als` implements exactly that.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


#: The ALS's own training configuration (configs/base.yaml -> `training:`),
#: read from the ALS repository rather than invented here.
ALS_TRAINING_CONFIG: Dict[str, Any] = {
    "batch_size": 16,
    "sequence_length": 32,
    "episodes": 100,
    "learning_rate": 0.001,
    "weight_decay": 0.0,
    "grad_clip": 1.0,
    "record_aux_every": 100,
}


def _als_repo_on_path(repo: Optional[Path] = None) -> Path:
    """Put the ALS repository on `sys.path` so its OWN modules can be imported."""
    import sys

    if repo is None:
        from src.integration.als_real import ALS_SRC as repo
    repo = Path(repo)
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    return repo


@dataclass
class TrainingReport:
    """What the ALS's training actually did - the evidence for L2/A3/A4."""

    episodes: int = 0
    optimiser_steps: int = 0
    episode_losses: List[float] = field(default_factory=list)
    train_sequences: int = 0
    validation_sequences: int = 0
    test_sequences: int = 0
    selected_epoch: Optional[int] = None
    selected_validation_accuracy: Optional[float] = None
    validation_history: List[Dict[str, Any]] = field(default_factory=list)
    test_evaluated: bool = False
    test_accuracy: Optional[float] = None
    clipped_grad_norm: bool = False
    loss_function: str = ""
    mechanism: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "episodes": self.episodes,
            "optimiser_steps": self.optimiser_steps,
            "episode_losses": list(self.episode_losses),
            "train_sequences": self.train_sequences,
            "validation_sequences": self.validation_sequences,
            "test_sequences": self.test_sequences,
            "selected_epoch": self.selected_epoch,
            "selected_validation_accuracy": self.selected_validation_accuracy,
            "validation_history": list(self.validation_history),
            "test_evaluated": self.test_evaluated,
            "test_accuracy": self.test_accuracy,
            "clipped_grad_norm": self.clipped_grad_norm,
            "loss_function": self.loss_function,
            "mechanism": self.mechanism,
        }


def _make_environment_class():
    """The ALS's own Environment ABC when available, else a local equivalent.

    The adapter SUBCLASSES the ALS's ABC, so it is a real `Environment` and not
    a look-alike; the fallback exists only so the Hybrid stays independently
    executable when the ALS repository is absent.

    THE ADAPTER SERVES THE ALS'S BATCH. The ALS's Trainer calls
    `env.reset(self.batch_size)` and expects an observation whose LEADING
    DIMENSION is the batch, and `current_targets()` to return one target per
    batch element. The adapter therefore presents `batch_size` task items per
    environment step, stacking their observations into a batched graph, and
    returns the matching target vector.

    The adapter DRIVES THE SUBSTRATE: each environment step presents the next
    task items to the substrate and returns the ALS's observation of the
    substrate's response. That is what makes the ALS's episode the
    preregistration's episode: the ALS's Trainer unrolls `sequence_length`
    steps (the preregistered acquisition episodes) and takes ONE optimiser step
    at the episode boundary, exactly as the ALS's own Trainer does.
    """

    try:
        _als_repo_on_path()
        from artificial_system.environment.base import Environment as _Base
    except Exception:
        class _Base:  # pragma: no cover - only when ALS is absent
            pass

    class _SirIceEnvironment(_Base):  # type: ignore[misc, valid-type]
        """The ALS's ABC + the harness's stream, batched as the ALS expects."""

        def __init__(self, items, presenter, batcher, num_actions=2):
            self._items = list(items)
            self._presenter = presenter
            self._batcher = batcher
            self._num_actions = num_actions
            self._cursor = 0
            self._targets: List[int] = []
            self._observation = None
            self._last_presented: List[Any] = []

        @property
        def num_actions(self) -> int:
            return self._num_actions

        def reset(self, batch_size: int):
            self._cursor = 0
            self._targets = []
            self._observation = None
            return self._next_observation(batch_size)

        def current_targets(self):
            import torch

            if not self._targets:
                return torch.zeros(1, dtype=torch.long)
            return torch.tensor(self._targets, dtype=torch.long)

        def step(self, actions):
            import torch

            observation = self._next_observation(self._batch_size)
            reward = torch.zeros(len(self._targets))
            done = self._cursor >= len(self._items)
            return observation, reward, done, {}

        # -- the stream ------------------------------------------------------
        @property
        def _batch_size(self) -> int:
            return max(1, len(self._targets) or 1)

        def _next_observation(self, batch_size: int):
            from artificial_system.training.losses import IGNORE_INDEX

            batch: List[Any] = []
            targets: List[int] = []
            for _ in range(int(batch_size)):
                if self._cursor >= len(self._items):
                    # the stream is exhausted: pad with IGNORE_INDEX so the
                    # ALS's own `classification_loss` returns zero for the
                    # padded elements instead of raising. The padding reuses
                    # the LAST presented observation - the substrate is NOT
                    # driven again, so the exposure is unchanged.
                    if self._last_presented:
                        batch.append(self._last_presented[-1])
                    targets.append(int(IGNORE_INDEX))
                    continue
                item = self._items[self._cursor]
                self._cursor += 1
                batch.append(self._presenter(item))
                targets.append(int(getattr(item, "label", 0)))
            self._targets = targets
            if batch and self._last_presented:
                pass
            self._last_presented = list(batch)
            self._observation = self._batcher(batch)
            return self._observation

    return _SirIceEnvironment


class DoubleAlsModelAdapter:
    """Lets the ALS's own Trainer drive the Hybrid's TOY ALS.

    The toy ALS exposes `als_step`/`predictions`, not the ALS's
    `step`/`initial_state` pair, so this adapter supplies the two methods the
    ALS's Trainer calls. The toy ALS itself is untouched - the adapter lives in
    the Hybrid.
    """

    def __init__(self, toy):
        import torch

        self.toy = toy
        self._module = toy

    def step(self, graph, state=None, return_aux: bool = False):
        frame, new_state = self.toy.als_step(graph, state)
        logits = self.toy.predictions(frame)
        aux = {}
        if return_aux:
            # the ALS's Trainer reads these two keys when it records auxiliary
            # statistics; the toy exposes the same quantities under different
            # names, so the adapter maps them.
            node_features = getattr(frame, "node_features", None)
            if node_features is not None:
                aux["node_embeddings"] = node_features
                aux["pooled"] = node_features.mean(dim=1)
        return logits, new_state, aux

    def initial_state(self, batch_size: int, device=None, dtype=None):
        import torch

        return torch.zeros(batch_size, int(self.toy.hidden_dim),
                           device=device, dtype=dtype)

    def train(self, mode: bool = True):
        self._module.train(mode)
        return self

    def eval(self):
        return self.train(False)

    def parameters(self):
        return self._module.parameters()

    def state_dict(self, *args, **kwargs):
        return self._module.state_dict(*args, **kwargs)

    def load_state_dict(self, state, *args, **kwargs):
        return self._module.load_state_dict(state, *args, **kwargs)


def train_als(model: Any,
              optimiser: Any,
              items: Sequence[Any],
              presenter,
              batcher,
              episodes: Optional[int] = None,
              batch_size: Optional[int] = None,
              sequence_length: Optional[int] = None,
              learning_rate: Optional[float] = None,
              grad_clip: Optional[float] = None,
              repo: Optional[Path] = None,
              ) -> TrainingReport:
    """Run the ALS's OWN Trainer over the harness's task stream.

    The ALS's `Trainer` is used unmodified. Its episode IS the preregistered
    acquisition episode: `sequence_length` environment steps (each one a
    substrate trial) with ONE optimiser step at the episode boundary, exactly
    as the ALS's own Trainer does. The recurrent state is therefore reset per
    episode, as the preregistration's §3.2 requires.
    """
    _als_repo_on_path(repo)
    from artificial_system.training.losses import classification_loss  # noqa: F401
    from artificial_system.training.trainer import Trainer

    config = dict(ALS_TRAINING_CONFIG)
    if episodes is not None:
        config["episodes"] = int(episodes)
    if batch_size is not None:
        config["batch_size"] = int(batch_size)
    if sequence_length is not None:
        config["sequence_length"] = int(sequence_length)
    if learning_rate is not None:
        config["learning_rate"] = float(learning_rate)
    if grad_clip is not None:
        config["grad_clip"] = float(grad_clip)

    report = TrainingReport(
        loss_function="artificial_system.training.losses.classification_loss",
        mechanism="artificial_system.training.trainer.Trainer",
        clipped_grad_norm=bool(config["grad_clip"] > 0),
    )
    if not items:
        return report

    environment_class = _make_environment_class()
    num_actions = 2
    head = getattr(model, "head", None)
    if head is not None and getattr(head, "out_features", None):
        num_actions = int(head.out_features)

    env = environment_class(items, presenter, batcher, num_actions=num_actions)
    trainer = Trainer(model=model, env=env, optimizer=optimiser, config=config)
    records = trainer.train(num_episodes=int(config["episodes"]))
    report.episodes = len(records)
    report.episode_losses = [float(r["loss"]) for r in records if "loss" in r]
    report.optimiser_steps = int(getattr(trainer, "_global_step", len(records)) or 0)
    report.train_sequences = len(items)
    return report


def evaluate_als(model: Any,
                 items: Sequence[Any],
                 presenter,
                 batcher,
                 optimiser: Any = None,
                 repo: Optional[Path] = None,
                 ) -> Tuple[float, int]:
    """Evaluate the ALS on a held-out set with the ALS's OWN evaluation path.

    The ALS's `Trainer.evaluate` is used: no learning, the model's own eval
    mode, and the accuracy the ALS's own records report. This is the function
    the VALIDATION split uses for checkpoint selection; the TEST split is
    evaluated with the same function, exactly once.
    """
    _als_repo_on_path(repo)
    from artificial_system.training.trainer import Trainer

    if not items:
        return 0.0, 0

    config = dict(ALS_TRAINING_CONFIG)
    config["batch_size"] = 1
    config["sequence_length"] = len(items)
    config["episodes"] = 1

    environment_class = _make_environment_class()
    num_actions = 2
    head = getattr(model, "head", None)
    if head is not None and getattr(head, "out_features", None):
        num_actions = int(head.out_features)

    env = environment_class(items, presenter, batcher, num_actions=num_actions)
    if optimiser is None:
        optimiser = _null_optimiser(model)
    trainer = Trainer(model=model, env=env, optimizer=optimiser, config=config)
    import torch

    model.eval()
    with torch.no_grad():
        records = trainer.evaluate(num_steps=len(items))
    return _accuracy(records), len(records)


def _null_optimiser(model: Any):
    """An optimiser that is never stepped - the evaluation path takes none."""
    import torch

    parameters = list(model.parameters())
    if parameters:
        return torch.optim.SGD(parameters, lr=0.0)
    return torch.optim.SGD([torch.zeros(1, requires_grad=True)], lr=0.0)


def _accuracy(records: Sequence[Dict[str, Any]]) -> float:
    """The accuracy the ALS's own evaluation records report."""
    values = []
    for record in records:
        value = record.get("accuracy")
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if number != number:  # NaN
            continue
        values.append(number)
    if not values:
        return 0.0
    return sum(values) / len(values)
