"""
Shared state, memory coordination, and learning-update coordination for the
ALS <-> Icarus adapter.

This module answers the four "shared state" questions concretely, and
implements the structural (not procedural) prevention of conflicting
learning updates.

1. SHOULD ICARUS PROVIDE NEURAL ACTIVITY PATTERNS TO ALS?
   Optional, on by default. The adapter encodes per-neuron activity into
   per-node ALS features. It is a CHANNEL, not a takeover: ALS keeps its
   own representation and receives the activity alongside it.

2. SHOULD ALS PROVIDE CONTEXTUAL INFORMATION TO ICARUS?
   Optional, on by default. The adapter encodes ALS's continuous context
   into a per-neuron drive current.

3. SHOULD BOTH MAINTAIN INDEPENDENT MEMORIES?
   YES, and this module enforces it. `SharedStateBus` is a one-way
   broadcast: substrates READ from it, they are never WRITTEN to by it.
   The bus holds only explicitly published signals and never touches
   ALS's continuous state or Icarus's spiking state.

4. HOW DO WE PREVENT CONFLICTING UPDATES?
   Two layers:
     - `OwnershipRegistry` (construction time): every parameter has
       exactly ONE owner. Registering the same parameter under two
       owners raises `LearningConflictError`. This makes a conflict
       impossible to express, not merely unlikely.
     - `UpdateArbiter` (step time): local plasticity (Icarus) and global
       gradients (ALS) are submitted separately and applied in a fixed
       order, and a local update aimed at an ALS-owned parameter raises
       rather than silently overwriting the global update.

5. HOW DO WE DISTINGUISH TEMPORARY ACTIVATION FROM PERSISTENT KNOWLEDGE?
   `ConsolidationPolicy` + `MemoryLedger`.
   A shared signal is `transient` by default: it is visible for the rest
   of the current bin and then it is gone. It becomes `persistent` only
   when the policy fires - which requires the signal to be CONSISTENT
   across `min_consecutive` bins (and, optionally, to coincide with a
   supervision signal). Only then is it written to the ledger, and only
   then does it count as knowledge.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import torch
from torch import Tensor

from .protocols import SharedSignal


class LearningConflictError(RuntimeError):
    """Raised when two update paths claim the same parameter."""


class ConsolidationError(RuntimeError):
    """Raised when a consolidation rule is violated."""


# ============================================================
# Shared state bus
# ============================================================
@dataclass
class SharedStateBus:
    """One-way broadcast channel between ALS and Icarus.

    Substrates READ signals from the bus. Nothing is ever written back
    into a substrate's own state - that is what keeps the two internal
    memories independent.

    Transient signals live for exactly one bin: publishing a new value
    under the same name REPLACES the old one, and at the end of a bin
    every transient signal is dropped. Persistent signals (knowledge)
    survive until explicitly cleared.
    """
    _signals: Dict[str, SharedSignal] = field(default_factory=dict)
    _persistent: Dict[str, SharedSignal] = field(default_factory=dict)
    step_index: int = 0

    def publish(self, signal: SharedSignal) -> None:
        """Publish a signal. Persistent signals go to the persistent map;
        transient signals overwrite any previous transient value."""
        if signal.lifetime == 'persistent':
            self._persistent[signal.name] = signal
        else:
            self._signals[signal.name] = signal

    def read(self, name: str) -> Optional[SharedSignal]:
        """Read a signal by name. Transient shadows persistent."""
        if name in self._signals:
            return self._signals[name]
        return self._persistent.get(name)

    def transient_view(self) -> Dict[str, Tensor]:
        """Activation only - what is live right now."""
        return {k: v.value for k, v in self._signals.items()}

    def persistent_view(self) -> Dict[str, Tensor]:
        """Knowledge only - what has been consolidated."""
        return {k: v.value for k, v in self._persistent.items()}

    def all_view(self) -> Dict[str, Tensor]:
        view = dict(self.persistent_view())
        view.update(self.transient_view())
        return view

    def end_bin(self, n: int = 1) -> None:
        """Drop every transient signal. Persistent knowledge survives.

        `n` is how many Icarus bins elapsed - the bus counts BINS, so a
        single adapter step that spans ten bins advances the counter by
        ten, not by one.
        """
        self._signals.clear()
        self.step_index += int(n)

    def clear(self) -> None:
        """Forget everything, activation AND knowledge."""
        self._signals.clear()
        self._persistent.clear()
        self.step_index = 0

    def __len__(self) -> int:
        return len(self._signals) + len(self._persistent)


# ============================================================
# Consolidation: activation -> knowledge
# ============================================================
@dataclass
class ConsolidationPolicy:
    """When does a transient activation become persistent knowledge?

    Requirements (all must hold):
      1. the signal must have been CONSISTENT for `min_consecutive`
         consecutive bins (measured by cosine similarity of the values);
      2. if `require_supervision` is set, the bin must also carry a
         supervision signal;
      3. if `min_confidence` is set, the signal's own confidence must be
         at least that high.

    Consistency is tracked per signal name inside the policy, so the
    policy is the thing that distinguishes a repeated activation (noise
    or a transient drive) from a stable piece of knowledge.

    It fires ONCE per consensus episode: a signal that stays consistent
    does not re-consolidate on every subsequent bin (that would flood the
    ledger with duplicates). If the signal breaks and re-establishes, it
    can consolidate again - which is a genuine new consolidation event,
    because the knowledge changed.

    CONSENSUS IS NOT CORRECTNESS
    -----------------------------
    A signal can be consistently wrong, and repeated agreement can
    reinforce an error. So the policy also tracks CONTRADICTIONS: when an
    incoming value disagrees with the already-consolidated knowledge
    beyond `contradiction_threshold`, the knowledge is flagged as
    contradicted rather than silently overwritten. The flag is recorded
    on the persistent signal and in the ledger.
    """
    min_consecutive: int = 3
    min_agreement: float = 0.9
    require_supervision: bool = False
    min_confidence: float = 0.0
    contradiction_threshold: float = 0.5

    _streaks: Dict[str, int] = field(default_factory=dict)
    _fired: Dict[str, bool] = field(default_factory=dict)
    _last_value: Dict[str, Tensor] = field(default_factory=dict)
    _contradictions: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)

    def observe(self, name: str, value: Tensor,
                supervised: bool = False,
                confidence: float = 1.0,
                provenance: str = '') -> bool:
        """Record this bin's value. Return True if the signal should be
        consolidated into persistent knowledge NOW."""
        if name in self._last_value:
            prev = self._last_value[name]
            agree = _cosine_similarity(prev, value)
            if agree >= self.min_agreement:
                self._streaks[name] = self._streaks.get(name, 0) + 1
            else:
                # the consensus broke: restart the episode
                self._streaks[name] = 1
                self._fired[name] = False
        else:
            self._streaks[name] = 1
            self._fired[name] = False
        self._last_value[name] = value.detach().clone()

        if self._streaks[name] < self.min_consecutive:
            return False
        if self._fired.get(name, False):
            return False
        if self.require_supervision and not supervised:
            # stay armed: a later supervised bin can still fire
            return False
        if confidence < self.min_confidence:
            return False
        self._fired[name] = True
        return True

    def note_contradiction(self, name: str, new_value: Tensor,
                           reference: Tensor, step_index: int,
                           provenance: str = '') -> bool:
        """Record that an incoming value disagrees with the consolidated
        knowledge. Returns True if this counts as a contradiction."""
        similarity = _cosine_similarity(reference, new_value)
        if similarity >= self.contradiction_threshold:
            return False
        entry = {'step_index': step_index, 'similarity': similarity,
                 'provenance': provenance}
        self._contradictions.setdefault(name, []).append(entry)
        return True

    def contradictions(self, name: str) -> List[Dict[str, Any]]:
        return list(self._contradictions.get(name, []))

    def contradiction_count(self, name: str) -> int:
        return len(self._contradictions.get(name, []))

    def streak(self, name: str) -> int:
        return self._streaks.get(name, 0)

    def fired(self, name: str) -> bool:
        return self._fired.get(name, False)

    def reset(self) -> None:
        self._streaks.clear()
        self._fired.clear()
        self._last_value.clear()
        self._contradictions.clear()


def _cosine_similarity(a: Tensor, b: Tensor) -> float:
    a = a.detach().flatten().float()
    b = b.detach().flatten().float()
    denom = a.norm() * b.norm()
    if float(denom) < 1e-12:
        return 0.0
    return float(torch.dot(a, b) / denom)


@dataclass
class MemoryLedger:
    """The record of what became knowledge, and WHY.

    This is the explicit separation between "activation" and "knowledge":
    the ledger only ever contains consolidated (persistent) signals.

    The reviewer's qualification: "The ledger should also distinguish
    between what was consolidated and why it was considered reliable."
    So each entry records:
      - what      : the signal name, shape and norm
      - why       : the evidence that justified the promotion (the
                    agreement streak, the observed agreement, whether it
                    was supervised, the producer's confidence, the
                    provenance)
      - when      : the step index
      - conflicts : any contradictions recorded against it since
    """
    entries: List[Dict[str, Any]] = field(default_factory=list)
    _contradicted: Set[str] = field(default_factory=set)

    def record(self, name: str, value: Tensor, origin: str,
               step_index: int, streak: int,
               agreement: float = 1.0,
               supervised: bool = False,
               confidence: float = 1.0,
               provenance: str = '',
               reason: str = '') -> None:
        was_contradicted = name in self._contradicted
        self.entries.append({
            'name': name,
            'origin': origin,
            'step_index': step_index,
            'streak': streak,
            'agreement': float(agreement),
            'supervised': bool(supervised),
            'confidence': float(confidence),
            'provenance': provenance,
            'reason': reason or (
                f'consistent for {streak} bins '
                f'(agreement {agreement:.3f})'
                + (', supervised' if supervised else ', unsupervised')
                + f', confidence {confidence:.3f}'),
            'shape': tuple(value.shape),
            'norm': float(value.detach().float().norm()),
            'contradictions': [],
            # A re-consolidation of a signal that was previously
            # contradicted does NOT clear the flag: consensus is not
            # correctness, and a fresh agreement must not quietly bury a
            # contradiction. The flag survives until explicitly cleared.
            'contradicted': was_contradicted,
        })

    def note_contradiction(self, name: str, similarity: float,
                           step_index: int, provenance: str = '') -> None:
        """Flag `name` as contradicted and attach the evidence.

        The flag is per-NAME, not per-entry: a later re-consolidation of
        the same signal does not erase the fact that it was contested.
        """
        self._contradicted.add(name)
        for entry in reversed(self.entries):
            if entry['name'] == name:
                entry['contradictions'].append({
                    'step_index': step_index, 'similarity': similarity,
                    'provenance': provenance})
                entry['contradicted'] = True
                return
        # contradicted before it was ever consolidated - keep the record
        self.entries.append({
            'name': name, 'origin': 'adapter', 'step_index': step_index,
            'streak': 0, 'agreement': 0.0, 'supervised': False,
            'confidence': 0.0, 'provenance': provenance,
            'reason': 'contradicted before consolidation',
            'shape': (), 'norm': 0.0,
            'contradictions': [{'step_index': step_index,
                                 'similarity': similarity,
                                 'provenance': provenance}],
            'contradicted': True,
        })

    def clear_contradiction(self, name: str) -> None:
        """Explicitly resolve a contradiction (e.g. after adjudication).

        This clears the CURRENT flag. The historical evidence stays in the
        entries - an audit trail must not be erased by resolving a
        dispute.
        """
        self._contradicted.discard(name)
        for entry in self.entries:
            if entry['name'] == name:
                entry['contradicted'] = False

    def names(self) -> List[str]:
        return [e['name'] for e in self.entries]

    def entries_for(self, name: str) -> List[Dict[str, Any]]:
        return [e for e in self.entries if e['name'] == name]

    def is_contradicted(self, name: str) -> bool:
        """Is this signal CURRENTLY contested?

        This is the live flag, not the history: a contradiction that has
        been explicitly adjudicated is no longer contested, even though
        the evidence of it remains in the ledger.
        """
        return name in self._contradicted

    def has_contradiction_history(self, name: str) -> bool:
        """Was this signal EVER contested? (survives adjudication)"""
        return any(e['contradictions'] for e in self.entries_for(name))

    def contradicted_names(self) -> List[str]:
        return sorted(self._contradicted)

    def reasons(self) -> Dict[str, str]:
        """name -> why it was considered reliable (most recent entry)."""
        out: Dict[str, str] = {}
        for entry in self.entries:
            out[entry['name']] = entry['reason']
        return out

    def __len__(self) -> int:
        return len(self.entries)


# ============================================================
# Learning coordination
# ============================================================
class ParameterOwner:
    """Who is allowed to update a parameter."""
    ALS_GLOBAL = 'als_global'        # trained by BPTT through ALS
    ICARUS_LOCAL = 'icarus_local'    # trained by Icarus local plasticity
    FROZEN = 'frozen'                # not trained at all

    ALL = (ALS_GLOBAL, ICARUS_LOCAL, FROZEN)


@dataclass
class OwnershipRegistry:
    """Every parameter has exactly one owner.

    Registering the same parameter under two different owners raises
    `LearningConflictError` at construction time, so a conflicting-update
    scenario cannot be set up at all - it is not a runtime check that
    might be skipped.
    """
    _owners: Dict[int, Tuple[str, str]] = field(default_factory=dict)

    def register(self, name: str, param: Tensor, owner: str) -> None:
        if owner not in ParameterOwner.ALL:
            raise ValueError(
                f"unknown owner {owner!r}; expected one of "
                f"{ParameterOwner.ALL}")
        key = id(param)
        if key in self._owners:
            existing_name, existing_owner = self._owners[key]
            if existing_owner != owner:
                raise LearningConflictError(
                    f"parameter {name!r} is already owned by "
                    f"{existing_owner!r} (as {existing_name!r}); cannot also "
                    f"claim it for {owner!r}. Every parameter must have "
                    f"exactly one update path.")
            return
        self._owners[key] = (name, owner)

    def register_module(self, module, owner: str,
                        prefix: str = '') -> int:
        """Register every parameter of a module under one owner."""
        n = 0
        for pname, param in module.named_parameters():
            self.register(f"{prefix}{pname}", param, owner)
            n += 1
        return n

    def owner_of(self, param: Tensor) -> Optional[str]:
        entry = self._owners.get(id(param))
        return entry[1] if entry else None

    def name_of(self, param: Tensor) -> Optional[str]:
        entry = self._owners.get(id(param))
        return entry[0] if entry else None

    def assert_disjoint(self, params_a, params_b) -> None:
        """Raise if any tensor appears in both collections."""
        ids_b = {id(p) for p in params_b}
        for p in params_a:
            if id(p) in ids_b:
                raise LearningConflictError(
                    f"parameter {self.name_of(p) or '<unnamed>'} appears in "
                    f"both update paths")

    def counts(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for _, owner in self._owners.values():
            out[owner] = out.get(owner, 0) + 1
        return out


@dataclass
class UpdateArbiter:
    """Applies local plasticity and global updates without letting them
    fight.

    Order is fixed: GLOBAL first, then LOCAL. Rationale: the global
    (BPTT) update is computed from the current forward pass and should be
    the basis of the weights; a local update is then applied ON TOP, and
    only to parameters it owns. A local update aimed at an ALS-owned
    parameter raises instead of silently clobbering the global update.
    """
    registry: OwnershipRegistry
    local_updates: Dict[int, Tensor] = field(default_factory=dict)
    local_names: Dict[int, str] = field(default_factory=dict)
    applied_global: List[str] = field(default_factory=list)
    applied_local: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)

    def submit_local_update(self, name: str, param: Tensor,
                            delta: Tensor) -> None:
        """Queue a local plasticity update for a parameter."""
        owner = self.registry.owner_of(param)
        if owner is None:
            raise LearningConflictError(
                f"local update for unregistered parameter {name!r}; "
                f"register it with an owner first")
        if owner != ParameterOwner.ICARUS_LOCAL:
            self.conflicts.append(name)
            raise LearningConflictError(
                f"local plasticity update for {name!r} is not allowed: the "
                f"parameter is owned by {owner!r}. Local plasticity may only "
                f"touch Icarus-owned parameters.")
        self.local_updates[id(param)] = delta.detach().clone()
        self.local_names[id(param)] = name

    def apply_global(self, named_parameters) -> None:
        """Record that a global (BPTT) step has been applied."""
        self.applied_global = [n for n, _ in named_parameters]

    def apply_local(self, named_parameters) -> List[str]:
        """Apply the queued local updates to the owned parameters.

        `named_parameters` is an iterable of (name, parameter) pairs -
        normally `model.named_parameters()` for the Icarus substrate.
        Returns the list of parameter names that were changed.
        """
        changed: List[str] = []
        for pname, param in named_parameters:
            key = id(param)
            if key in self.local_updates:
                with torch.no_grad():
                    param.add_(self.local_updates[key])
                changed.append(pname)
        self.applied_local = changed
        self.local_updates.clear()
        self.local_names.clear()
        return changed

    def reset(self) -> None:
        self.local_updates.clear()
        self.local_names.clear()
        self.applied_global.clear()
        self.applied_local.clear()
        self.conflicts.clear()
