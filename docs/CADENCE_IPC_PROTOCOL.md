# CADENCE IPC PROTOCOL — v1.0

**Status:** specification only. No ALS+Cadence arm has been built; this exists
because the preregistration
(`requirements/CADENCE_BENCHMARK_PREREGISTRATION.md` §6) requires the interface
to be written **before** the integration is attempted.

**Why an interface at all.** The review's decision is that Cadence runs as an
independently executing research system: its own process, its own runtime, its
own dependencies, no source copied into the ALS or the Hybrid prototype, and
no combined distributable produced. If the two systems are ever coupled, they
are coupled through the interface below — a contract over **observable
behaviour**, not over internals.

**Licence hygiene.** This protocol is defined entirely in terms of what each
side can observe about the other: inputs, outputs, and the settlement record.
It does not describe Cadence's data structures, and nothing in the ALS or the
Hybrid prototype may import, adapt, translate or vendor Cadence source. The
Cadence side may be any implementation that satisfies this contract — including
a reimplementation from the paper — and the ALS side must not change because
Cadence's internals changed. Separate processes do not by themselves settle
copyleft obligations; licensing advice is required before any integrated
product is distributed.

---

## 1. Roles and transport

| role | who | responsibility |
|---|---|---|
| **host** | the ALS side (or the experiment orchestrator) | owns the task, the data, the seeds and the evaluation; sends observations; decides what an action means for the task |
| **agent** | the Cadence side | owns its brain, its learning and its state; receives observations, acts, reports whether its answer settled |

Two transports are permitted, and they must be behaviourally equivalent:

- **T1 — subprocess pipes.** The agent is launched as a child process; the host
  writes and reads line-delimited JSON on the child's stdin/stdout.
- **T2 — local socket.** The agent listens on `127.0.0.1` on an ephemeral port
  and prints the port on its first line of stdout; the host connects and
  exchanges the same line-delimited JSON.

**Framing.** One JSON object per line, UTF-8, `\n`-terminated. No embedded
newlines inside a message (serialise with compact separators). A message
larger than 1 MiB is a protocol error.

---

## 2. Message envelope

Every message carries:

```json
{"schema_version": "1.0", "type": "<message type>", "id": "<request id>"}
```

- `schema_version` is mandatory. The receiver rejects a message whose major
  version it does not implement (`code: "unsupported_version"`).
- `id` is a non-empty string, unique within a connection. A response echoes
  the `id` of its request.
- Unknown **fields** are ignored (forward compatibility). Unknown **message
  types** are an error (`code: "unsupported_message_type"`), never a silent
  no-op.

---

## 3. Message types

### 3.1 `hello` (host → agent)

```json
{"schema_version":"1.0","type":"hello","id":"1",
 "role":"host","protocol":"cadence-ipc/1.0",
 "capabilities":["observation","teacher","reward","settlement_record","episode_boundary"]}
```

The agent replies with its own `hello`, echoing the capabilities it actually
implements. If the host requires a capability the agent does not advertise, the
host **stops** and records the experiment as not runnable — it does not
proceed with a reduced capability, because that would silently change the
experiment.

### 3.2 `configure` (host → agent)

```json
{"schema_version":"1.0","type":"configure","id":"2",
 "seed": 304,
 "inputs": 28,
 "actions": 2,
 "options": { ... }}
```

`options` is the agent's own configuration namespace (for Cadence: the compose
options). It is opaque to the host. `seed` seeds the agent's randomness
deterministically, so that an episode is reproducible from its seed alone.

### 3.3 `episode_begin` (host → agent)

```json
{"schema_version":"1.0","type":"episode_begin","id":"3",
 "episode": 17, "seed": 304, "steps": 312, "history": ["sugar","bitter", ...]}
```

`history` is the agent's own ground truth about the episode, needed by the
Cadence-side recall machinery (which learns its own address map but needs to
know what happened). It is data about the episode, not an answer: **the label
the agent must produce is never included**.

### 3.4 `step` (host → agent)

```json
{"schema_version":"1.0","type":"step","id":"4",
 "observation": [0,1,0,0,0,0,0],
 "reward": null,
 "teacher": null,
 "teach": false}
```

- `observation`: the current input, in the agent's declared input format.
- `reward`: optional scalar for the agent's own TD learning.
- `teacher`: optional label for the *current* observation. The host sends a
  teacher only where the protocol declares one (in the upstream's recall
  instrument: only at the query, and only for training). **`teacher` must never
  carry the answer the episode is being evaluated on.**
- `teach`: whether the host intends the label to be taught (i.e. whether this
  step is a training step). A `true` step may update the agent's parameters; a
  `false` step must not.

The agent replies:

```json
{"schema_version":"1.0","type":"step_result","id":"4",
 "action": [0,1],
 "refused": false,
 "settlement": {
   "residual": 0.0031, "steps": 96, "budget": 1024, "tolerance": 0.003,
   "qualified": true, "row_qualified": true, "max_residual": 0.0044,
   "damping_halvings": 0, "stagnation_checks": 2}}
```

- `action`: the agent's action distribution or chosen action, in the format the
  agent declared in `hello`.
- `refused`: `true` when the agent declined to act (Cadence's refusal: it could
  not settle). **A refusal is a legitimate answer and must be carried through
  the experiment as one** — it is never silently converted into a guess.
- `settlement`: the equilibrium certificate. It is *observable behaviour*, not
  internals, and it is what makes property **P-3** (refusal / "I do not know")
  usable by the host. A host that does not need it may ignore the field, but
  must not ask the agent to omit it.

### 3.5 `episode_end` (host → agent)

```json
{"schema_version":"1.0","type":"episode_end","id":"5","episode":17}
```

### 3.6 `shutdown` (host → agent)

```json
{"schema_version":"1.0","type":"shutdown","id":"6"}
```

The agent replies and exits. The host must close the pipe and **wait for the
child to exit** before recording the episode complete.

### 3.7 `error` (either direction)

```json
{"schema_version":"1.0","type":"error","id":"7",
 "code": "not_settled", "message": "…", "fatal": false}
```

Codes: `unsupported_version`, `unsupported_message_type`, `bad_request`,
`not_settled` (a free action that could not qualify — **not fatal**; the
agent continues with its state intact), `internal`.

---

## 4. What may cross the boundary

| permitted | forbidden |
|---|---|
| task observations | weights, parameters, gradients |
| the requested answer (a teacher's label, where the protocol declares one) | internal state arrays, membrane potentials, traces |
| the settlement record (residual, steps, budget, tolerance, qualification) | Cadence source code, or any derivative of it |
| episode boundaries, seeds, episode indices | the ALS's internals in the other direction, except the observation and the teacher |
| refusal flags | any hidden channel that bypasses the messages above |

The protocol carries **no** mechanism for the two systems to share a model.
The hybrid's computation happens on the host side, over the observations and
the answers the agent returns.

---

## 5. Determinism

1. The host sends observations in a fixed order for a given seed; the agent
   must not reorder, drop or duplicate them.
2. The agent's randomness is seeded from `configure.seed` and, per episode,
   from `episode_begin.seed`. Two runs with the same seed and the same
   observation sequence must produce the same actions and the same settlement
   records.
3. The interface must not change the *timing* of what either side computes: the
   host must not interleave its own work into the agent's decision points in a
   way that changes the agent's result.
4. **Consequence for the hybrid arm:** the host's own computation must be
   reproducible from the same seed alone, or the arm's result is not
   attributable to the architecture.

---

## 6. Conformance checklist

Either side can be tested independently against a mock of the other.

**Agent conformance**

- [ ] rejects an unknown `schema_version` with `unsupported_version`;
- [ ] rejects an unknown message type with `unsupported_message_type`;
- [ ] echoes every `id` exactly;
- [ ] advertises only capabilities it implements;
- [ ] returns a `settlement` record on every `step_result`;
- [ ] reports `refused: true` rather than guessing when it cannot settle;
- [ ] does not update its parameters when `teach` is `false`;
- [ ] is reproducible from the seed alone (same actions and settlement records
      across two runs);
- [ ] exits cleanly on `shutdown`.

**Host conformance**

- [ ] never sends a teacher containing the evaluated answer;
- [ ] computes its baseline from **its own** exact test split;
- [ ] runs the identifiability gate **per arm, on that arm's own split**;
- [ ] records the settlement record and the refusal flag for every step;
- [ ] waits for the agent process to exit before recording an episode;
- [ ] treats a refusal as data, not as a failure.

---

## 7. Status

| item | state |
|---|---|
| specification | **written (this document)** |
| protocol implementation | **written** — `prototypes/cadence_ipc/protocol.py` (envelope, the twelve message types, the error codes, newline-delimited JSON framing) |
| mock agent / mock host | **written** — `prototypes/cadence_ipc/mock_agent.py`, `prototypes/cadence_ipc/mock_host.py` |
| conformance tests | **written — 15/15 pass** — `prototypes/cadence_ipc/conformance.py`, verdict in `prototypes/results/cadence_ipc_conformance.json` |
| **real-participant conformance** | **written — 9/9 pass against an actual Cadence brain** — `prototypes/cadence_ipc/conformance_real.py` + `cadence_agent.py`, verdict in `prototypes/results/cadence_ipc_conformance_real.json` |
| ALS+Cadence arm | **not built** — blocked on the authorisation decision, which follows Cadence G1, G2 and the controlled diagnosis of the reversal divergence |

Two checklist items are deliberately tested against a negative case, because a
check that cannot fail guards nothing: the identifiability gate must **fail**
on an arm whose features encode the answer and pass on one whose features do
not, and the host must **stop** when the agent does not advertise a required
capability rather than proceed with a reduced one.

Building the arm requires, in order: G1 (reproduction) → G2 (independent
competence) → the IPC conformance tests → the arm. Skipping a step is not
available: an arm built on an unreproduced baseline proves nothing.
