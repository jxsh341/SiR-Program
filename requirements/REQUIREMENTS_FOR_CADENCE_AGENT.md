# REQUIREMENTS FOR A CADENCE AGENT — reconnaissance and integration brief

**Status:** reconnaissance complete; integration NOT yet started.
**Reference:** Bernhard Mueller, *Settling Brains with Attention: Deep Neural Networks
That Learn During Life* (paper version Cadence **0.91.0**, 29 October 2026).
**Library under study:** `cadence-net` **0.95.0**, repo `github.com/muellerberndt/cadence`,
commit `d4a2cd09513daf0e49364d5bfee4a56bdab84f31` (tag: merge of release-0.95),
cloned read-only to `third_party/cadence/` inside this project directory.
**Working name:** the **Cadence agent** (third subsystem, alongside ALS and Icarus).

---

## 0. Findings that constrain every later decision

| # | finding | consequence |
|---|---|---|
| **C-1** | **Cadence is GPLv3** (the `LICENSE` file is the GNU General Public License, Version 3, 29 June 2007; the classifier reads `OSI Approved :: GNU General Public License v3 (GPLv3)`) | A combined ALS+Cadence work distributed as one artefact inherits GPLv3 obligations. This is a **deliberate decision for the owning team**, not a technical detail. Running Cadence as a separate process for reconnaissance is not the same as linking it. **No derivative integration is authorised until this is settled.** |
| **C-2** | The **repo is 0.95.0; the paper describes 0.91.0** | The paper's `compose` call still works; its `live(observation)` call does not. Every equation must be verified against the 0.95.0 source before it is quoted as "what the code does". Section 2 lists the confirmed drifts, each reproduced by `prototypes/cadence_recon.py`. |
| **C-3** | The core is **numpy-only** (`dependencies = ["numpy>=1.26"]`; torch is an optional `accel` extra) | Cadence can run in the existing Hermes/SIR interpreter with `PYTHONPATH` alone — **no new environment, no install step, no dependency conflict with the ALS's own venv**. |
| **C-4** | The library ships **~45 benchmark suites** with declared protocols, founders and controls (`benchmarks/`: recall, attention, binding, reversal, retention, long_context, keydoor, rhythm, sequence, depth, learned_code, local_equilibrium, credit, extinction, grammar, chain, competing, arena_*, acquisition, …) | The independent benchmark the review asked for **already exists**, with protocols fixed in writing. We do not invent a benchmark and risk an unfair comparison; we run Cadence's own suites **and** an ALS–Icarus–Cadence task on the same footing. |
| **C-5** | Cadence's learning is **local and online**; there is no training phase and no backward pass | Cadence is a genuinely different paradigm from the ALS (BPTT) and from Icarus (local plasticity on spiking substrate). It is a real third architecture, not a variant of either. |
| **C-6** | Cadence's public surface is **sensorimotor** (`Brain.compose` → `step(observation, reward=, teacher=)` → action), not feature-level | Integration requires an explicit adapter; see §4. |

---

## 1. What Cadence is (paper Sections 2–3, to be verified against 0.95.0 source)

A Cadence brain is **one continuing network of regions joined by reciprocal synapses**.
It has no training phase: the brain that learns is the brain that acts.

### 1.1 Settling into one answer

Each neuron *i* holds a potential `v_i` and publishes `s_i = act(v_i)`, a rectified
sigmoid with unit slope, zero threshold and a leak of 0.1 below rest. One settling
sweep moves every potential a fraction `dt` toward its total drive:

```
v_i <- (1 - dt) * v_i + dt * ( sum_j W_ij s_j + c_i ),      0 < dt <= 1
```

The **fixed point of this equation is the answer**. It qualifies when the equations
hold to a declared tolerance within a declared sweep budget (default `3e-3` within
`1024` sweeps). **An answer that does not qualify is refused** — the brain says it
cannot settle, and the caller decides what the body does meanwhile. This "refusal" is
a first-class output and any adapter must carry it, not hide it.

### 1.2 Learning from a contrast (no backward pass)

Learning compares **two nearby equilibria**. From the free state `s0`, two nudged
phases settle again with a small extra drive `±β ω (y - p)` on the motor neurons
(`p` = softmax of motor activations, `y` = target, `ω` = weight). The nudge travels
back over the reciprocal synapses, and every synapse changes from its own two ends:

```
ΔW_ij = η * ( s_i^+ s_j^+ - s_i^- s_j^- ) / (2β)
Δb_i  = η * ( s_i^+ - s_i^- ) / (2β)                 β = 0.1, nudged phases capped at 12 sweeps
```

This is two-phase contrastive Hebbian learning / equilibrium propagation with the
centred estimator. Under idealised conditions it follows the backpropagation gradient
**without any backward computation graph**. The local learning rule is the *only*
mechanism; nothing is trained offline.

### 1.3 Depth: the apical compartment

Top-down input `u` lands on an apical compartment and is bounded to a share `f` of the
bottom-up drive `b`, by divisive normalisation (Eq. 3 in the paper). A region therefore
cannot be captured by the echo of the answer above it, and credit shrinks about `f` per
level. **This is the architectural feature that lets depth pay** (§7.1 of the paper:
four regions 0.86 vs 0.89 for a two-layer backprop net).

### 1.4 Reward, credit and arousal

- **Reward**: a critic reads the association region and forms a TD error
  `δ = r + γ V(s') - V(s)`; each synapse keeps an eligibility trace
  `e_ij <- γλ e_ij + Δa_ij`, and `W_ij <- W_ij + η δ e_ij`.
- **Arousal**: `a <- 0.9 a + 0.1 (ξ + ω)`. The creature is aroused when `a >= 0.2`
  (and throughout its first 100 decisions). `ξ` = surprise from the critic's error;
  `ω` = the largest of three clipped shortfalls of the recent reward rate.
  **A calm creature changes no synapse, no record and no code unit.**
  The paper reports the **shortfall term is decisive**: removing it prevented rule
  reversal in all 30 lives; removing surprise permitted it in all 30.

### 1.5 The memory systems (Table 2 of the paper)

| system | holds | written when | read | status |
|---|---|---|---|---|
| Working trace | the last interpretation | every moment | by context neurons in the next settle | default |
| Plastic synapses | slowly learned relations | aroused learning moments | in every settle | default |
| Associative store | place records | aroused moments | into the motor drive | default |
| Episodic memory | place + context records with replay | an outcome is known | a vote in the choice | option |
| **Recall memory** | one slot per moment: key, event, successor | every accepted moment | **by heads before the settle, held through it** | option |
| **Position term** | a learned term per age bucket | with lessons | added to every slot's logit | with recall |
| **Learned code** | a code of meaning | aroused moments | by cortex and memory | option |

### 1.6 The recall head — the part most relevant to SiR

A slot holds a key `K_i`, the event `V_i`, its **successor** `N_i`, and an age `τ_i`;
a stream keeps the most recent `C = 64` slots. Before the next settle, each head forms
a query and a position term from the present moment and the previous interpretation:

```
q_t^h = heard(x_t) + x_t W_x^h + c_{t-1} W_c^h + b^h
p_{t,i}^h = softmax_i( q·K_i / T - ρ τ_i + a_t^h[ν(τ_i)] )        T = 0.25, ρ = 0.25
```

and drives two read regions at `α p_i V_i` and `α p_i N_i`, **held as sources while the
brain settles**. The position term `a_t^h[ν(τ_i)]` is a learned number per age bucket
(exact ages below `P = 32`, one bucket per doubling above) **read from the present
moment** — so a cue can choose how far back its head looks ("first" vs "now"). The
address map and position map learn by a local "address lesson": the lesson's nudge
moves the association region between the two nudged phases, and that movement, read
back through the read synapses, scores each slot and forms a target attention.

**Reading the slot's successor at write time is what makes one read an induction head** —
a transformer needs two layers for that; Cadence needs one.

**This is the property the ALS does not have.** The ALS's discrete working-memory
buffer (Stage 11-B) is a **fixed-position** buffer: it writes stimulus[t] at position t
and reads position t-2. It cannot learn *which* slot to read, and it has no notion of
"when did this happen" that a query can select on.

---

## 2. Confirmed API drift (paper 0.91.0 → repo 0.95.0)

The paper's quickstart **does not run** against 0.95.0. Confirmed by execution:

| paper's form | 0.95.0 reality |
|---|---|
| `Brain.compose(inputs=7, actions=4, modules=(48,24), arousal=True, memory_choice=True, recall=True, recall_heads=2, learned_code=16)` | **Still accepted** - the paper's compose call runs unmodified. `compose` also gained `backend` and `observers`; the current example form is `Brain.compose(2, 2, modules=(8,), observers=(), backend="cpu", seed=7)` |
| `brain.live(observation)` | **Broken as written**: `brain.live` requires a **batch** - `ValueError: observations must be a nonempty finite batch; use [observation] for one`. The current single-life call is `brain.step(...)` |
| — | `brain.step(observation, reward=, done=, teacher=)` is the current single-life call; `teacher=` teaches the label for the current observation |
| — | `brain.last_settlement` exposes the free answer's qualification: `residual`, `steps`, `budget`, `tolerance`, `qualified`, `row_qualified`, `max_residual`, `damping_halvings`, `stagnation_checks` |

**Verified by execution in this environment:** `Brain.compose(2, 2, modules=(8,),
observers=(), backend="cpu", seed=7)` + `brain.step(obs, teacher=target)` runs;
`brain.last_settlement` returns the settlement record above.

**All of the above is reproduced mechanically by `prototypes/cadence_recon.py`**, which records the version, the commit, the signatures, the smoke run and the API drift to `prototypes/results/cadence_recon.json`.

**A naive smoke test is NOT evidence of anything.** A 40-moment teacher-taught
inverted-cue run scored 21/40 (chance). That says nothing about Cadence — it says the
protocol was naive (one tiny brain, lessons on every moment, no arousal warm-up, no
founder protocol). Cadence's own benchmark suites declare their protocols, founders
and controls; **we run those, not a home-made protocol.**

---

## 3. What Cadence would contribute to SiR — the three candidate properties

The review's question: *does Cadence contribute a learning or memory property that
neither ALS nor the existing hybrid provides?*

| # | property | ALS (today) | Icarus (today) | Cadence would add |
|---|---|---|---|---|
| **P-1** | **Learned retrieval** | Fixed-position slot buffer (Stage 11-B); LMU integrates a continuous signal | none — its retention is a physical property of the substrate | A **query- and position-conditioned** read over slots, with the maps learned online. The ALS's 2-back buffer cannot learn *which* slot to read. |
| **P-2** | **Learning without backpropagation** | BPTT through GNN+SSM | local plasticity on spiking substrate (measured inert in the hard-task family — see the skill's null-result list) | A **settling + two-phase contrast** rule with an equilibrium certificate. The unique candidate for a *provably stable* learned system here. |
| **P-3** | **Equilibrium / refusal** | logits, always answers | continuous state, no answer concept | The brain **refuses to answer** when it cannot settle. This is a capability the other two systems simply do not have, and it is the kind of thing SiR's "reliable understanding of the capabilities it already has" needs. |

**P-1 is the strongest candidate and the one that maps onto the existing programme**,
because it is the same axis the E2 experiment already measured: *can a system use
information retained across a delay to solve a task its current input cannot solve?*
Icarus's answer was yes, but through a **physical** persistent state with a measured
asymmetric code. Cadence's answer would be yes through a **learned** retrieval with a
learned position term — a mechanistically different route to the same capability, and
therefore a genuine comparison rather than a repetition.

---

## 4. The integration problem, stated as questions (not yet solved)

The ALS↔Icarus integration used a one-way shared-state bus with an explicit
`activity_features` port. Cadence is a different shape:

1. **What is the boundary object?** Cadence's output is an **action** (softmax over
   motor neurons) and its settled state is a vector `c_t` (the association region's
   interpretation). The ALS consumes **node features on a graph**. There is no natural
   node-level correspondence in Cadence. Candidate boundary objects: (a) Cadence's
   settled `c_t` as a *global* feature injected into the ALS's readout; (b) Cadence's
   **recall read** as the memory channel that plays Icarus's role in E2-A; (c) Cadence
   as the *learner* for the whole hybrid, replacing BPTT.
2. **Which direction?** The E2-A lesson was that the *receiver* (ALS) must not have
   its own access to the history, or the substrate becomes redundant. Any Cadence
   adapter must face the same gate.
3. **Who holds the state?** Icarus holds physical state across intervals; Cadence holds
   slot state across *moments*. These are different lifetimes and must not be conflated.
4. **What is the training signal?** Cadence learns from `teacher=`/`reward=` during
   life; the ALS learns by BPTT. Coupling them means one system teaches the other, and
   the licence question (C-1) governs whether they may share a process at all.
5. **What does "the same task" mean across a sensorimotor brain and a graph classifier?**
   The comparison must be on a task both can express, with an identifiability gate run
   **for each arm separately on the arms' own split** (the rule that caught the E2-B
   gate bug).

---

## 5. The authorised comparison

The review authorised Cadence reconnaissance and independent benchmark preparation,
with the comparison:

| arm | meaning |
|---|---|
| 1 | **ALS independently** |
| 2 | **Cadence independently** |
| 3 | **ALS + Icarus** (the E2-R reference, already established) |
| 4 | **ALS + Cadence** |

**ALS + Icarus + Cadence is postponed** until 1–4 justify it.

**Preconditions before arm 4 is built:**

- [ ] **C-1 resolved** by the owning team (GPLv3 consequence of a combined work).
- [ ] **Cadence version pinned** to `0.95.0` / `d4a2cd0` and recorded with the results.
- [ ] **Task expressed for all four arms**, with the **identifiability gate run per arm
      on that arm's own split**, and the majority-class baseline computed from the exact
      test split for each arm.
- [ ] **Baseline suites run first**: Cadence's own declared suites (at minimum `recall`,
      `attention`, `reversal`, `retention`, `keydoor`, `long_context`, `depth`,
      `local_equilibrium`) to establish Cadence's own competence under its own
      protocol — before it is ever put in a hybrid. A hybrid arm that beats a broken
      baseline is not evidence.
- [ ] **Paired protocol**: same data, same seeds, validation-selected checkpoint, test
      evaluated once; ≥8 seeds for a Holm-corrected family of 4 (the sign-test floor is
      `2/2^n`: 5 seeds can never reject at α=0.05).
- [ ] **The E2-A confound avoided**: the receiver must not have its own route to the
      history, and the channel must be read at a step a concurrent drive cannot mask.

---

## 6. Concrete next steps (in order)

1. **Run Cadence's own benchmark suites** on this machine, unmodified, to establish
   its independent competence and to verify the library reproduces its published
   numbers here. This is the "Cadence independently" arm's foundation and the
   independent benchmark preparation the review asked for.
2. **Re-express the E2-A delayed-match task in Cadence's sensorimotor idiom** (a cue,
   a delay of moments, a query, an answer), and check the task is identifiable for
   Cadence *in Cadence's terms* before any comparison.
3. **Build the ALS↔Cadence adapter** behind a Protocol, one-way, with explicit
   transient/persistent lifetimes (the pattern proven by the ALS↔Icarus bus).
4. **Run the four arms** on the one task, paired, ≥8 seeds, with per-class splits and
   the three-way identifiability gate.
5. **Report the result as a comparison of mechanisms**, not of scores: what each arm
   *can do* that the others cannot, and where each fails.

**Nothing in this document authorises changing the ALS or Icarus to accommodate
Cadence.** The E2-R architecture is frozen; a Cadence arm is an addition, and the
comparison's integrity depends on the existing arms remaining untouched.

---

## 7. Artefacts

| path | what |
|---|---|
| `third_party/cadence/` | the upstream clone, read-only, commit `d4a2cd0`, version 0.95.0 |
| `requirements/REQUIREMENTS_FOR_CADENCE_AGENT.md` | this document |
| `prototypes/cadence_recon.py` | the reconnaissance probe: version, API signatures, smoke run, benchmark-suite inventory |
| `prototypes/results/cadence_recon.json` | its recorded output |
