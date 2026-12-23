# SiR — WORK PACKAGE
## WP-GCD01: Goal-Directed Cognitive Discovery and Synthetic Substrate Research

**Programme:** SiR — Unified Cognitive Prototype  
**Research domain:** Hybrid Cognitive Architecture  
**Work package ID:** WP-GCD01  
**Status:** PROPOSED — AWAITING APPROVAL  
**Revision:** B — five acceptance amendments incorporated pre-approval (2026-12-23)  
**Priority:** Strategic Research  
**Relationship to NEXT-1:** Independent research workstream  
**Execution authority:** Not granted by this document

---

# 1. Strategic Purpose

WP-GCD01 establishes a new research direction for SiR focused on discovering, developing and validating mechanisms that directly contribute to the development of a Unified Cognitive Prototype.

Previous SiR experiments have established a foundation of evidence concerning substrate learning, state change, information transmission and retrieval.

However, the current research trajectory risks becoming overly dependent on extending mechanisms already explored.

This work package addresses that limitation by shifting the research question from:

*How can we improve the mechanisms SiR already possesses?*

to:

*What mechanisms, architectures and learning processes could enable SiR to acquire increasingly sophisticated cognitive capabilities?*

The work package introduces synthetic experience generation, synthetic cognitive environments and exploratory substrate architectures as instruments for scientific discovery.

The objective is to identify mechanisms that produce measurable improvements in actual cognitive capabilities.

---

# 2. Primary Research Objective

Discover and experimentally validate computational and architectural mechanisms capable of enabling the SiR hybrid system to:

1. Acquire information through experience.
2. Retain information across separated interactions.
3. Retrieve previously acquired information when relevant.
4. Apply retained information to unfamiliar problems.
5. Combine independently acquired information to solve novel tasks.
6. Improve performance through experience.
7. Adapt behaviour when environmental conditions change.

The central research objective is to establish whether these capabilities can be produced through combinations of learning mechanisms, memory architectures, synthetic experiences and alternative substrate configurations.

No capability will be considered demonstrated solely because its architectural components exist.

Functional performance must be measured.

---

# 3. Research Hypotheses

The work package investigates six primary hypotheses.

### H1 — Synthetic Experience Hypothesis

Artificially generated experiences can provide sufficiently diverse and structured learning opportunities to improve the acquisition of useful information.

### H2 — Persistent Memory Hypothesis

Appropriate memory mechanisms can enable information acquired during earlier interactions to remain accessible and useful during subsequent interactions.

### H3 — Transfer Hypothesis

Information acquired through one task can improve performance on a different task that requires the application of previously acquired knowledge.

### H4 — Compositional Learning Hypothesis

A system can combine independently acquired information to solve unfamiliar problems without having encountered the exact combination during training.

### H5 — Architectural Discovery Hypothesis

Alternative substrate architectures and learning mechanisms may produce substantially better functional performance than the existing architecture.

### H6 — Adaptive Learning Hypothesis

A system exposed to progressively changing environments can improve its performance without requiring complete reconstruction or retraining for every environmental change.

These hypotheses are independent research questions. Failure of one does not automatically invalidate the others.

---

# 4. Work Package Structure

WP-GCD01 consists of five research modules.

## Module 1 — Cognitive Capability Specification

**Objective:** Translate SiR's long-term ambition into measurable experimental capabilities.

Tasks:

- Define the target capabilities.
- Identify the minimum observable behaviour required to demonstrate each capability.
- Establish baseline performance.
- Define independent evaluation tasks.
- Separate architectural indicators from functional evidence.
- Establish failure criteria before experimentation.

Primary capabilities:

| Capability | Required evidence |
|---|---|
| Learning | Improved performance following experience |
| Retention | Previously acquired information remains accessible |
| Retrieval | Relevant information can be recovered when required |
| Transfer | Previously acquired knowledge improves performance on a different task |
| Composition | Previously learned elements can be combined to solve novel problems |
| Adaptation | Performance improves following environmental changes |
| Self-correction | The system changes an unsuccessful approach and improves subsequent performance |

**Deliverable D1:** Cognitive Capability Specification.

**Acceptance condition:** Every capability has an operational definition, baseline, evaluation method and predefined success criterion.

---

## Module 2 — Synthetic Cognitive Environment Generation

**Objective:** Develop a system for generating artificial environments that require the target cognitive capabilities.

Rather than relying exclusively on manually constructed experimental tasks, SiR will investigate automated generation of diverse learning environments.

Research components:

### 2.1 Synthetic experience generation

Generate:
- Sequences of events.
- Relationships between objects.
- Changing environmental rules.
- Delayed information dependencies.
- Conflicting and incomplete information.
- Novel combinations of previously encountered concepts.

### 2.2 Synthetic environment generation

Generate environments requiring:
- Exploration.
- Information acquisition.
- Memory formation.
- Delayed retrieval.
- Multi-step problem solving.
- Adaptation to changing conditions.

### 2.3 Progressive difficulty generation

Investigate whether environments can automatically increase in difficulty based on demonstrated system performance.

The generator must avoid simply producing increasingly complicated versions of the same problem.

### 2.4 Independent evaluation generation

Develop evaluation environments that are not used during training.

This is essential to distinguish genuine generalisation from memorisation of the synthetic generator's patterns.

**Amendment A1 (Revision B):** evaluation tasks must come from an **independently developed generator or an independently authored source** — not merely unseen seeds, parameter settings or difficulty levels of the training generator. Environments drawn from the training generator's own distribution test only whether the system fits that generator's patterns, not whether it has acquired a transferable capability. The provenance of every evaluation environment is recorded before training begins.

**Deliverable D2:** Synthetic Cognitive Environment Generator.

**Acceptance condition:** The generator produces reproducible, configurable and independently evaluable environments with controlled difficulty and task variation. *(Amended, Revision B — A1:)* **every evaluation task presented to an experimental system originates from an independently developed generator or an independently authored source; held-out seeds of the training generator do not satisfy this condition, and evaluation provenance is recorded before training.**

---

## Module 3 — Synthetic Substrate and Architecture Discovery

**Objective:** Investigate whether alternative computational structures can produce better cognitive capabilities.

This module explores the generation and evaluation of alternative substrate configurations.

Candidate research directions:

### 3.1 Network topology exploration

Investigate:
- Hierarchical networks.
- Modular networks.
- Recurrent structures.
- Sparse and dense connectivity.
- Dynamically changing connections.
- Multiple interacting network modules.

### 3.2 Memory architecture exploration

Investigate:
- Persistent memory stores.
- Associative retrieval.
- Hierarchical memory.
- Episodic memory mechanisms.
- Context-dependent retrieval.
- Mechanisms for distinguishing relevant from irrelevant information.

### 3.3 Learning mechanism exploration

Investigate:
- Multiple interacting learning processes.
- Different eligibility and reinforcement mechanisms.
- Local and global learning signals.
- Experience-dependent structural changes.
- Mechanisms for retaining useful changes while limiting interference.

### 3.4 Architecture comparison

Candidate architectures will be evaluated using equivalent tasks, comparable computational budgets and consistent evaluation criteria.

**Amendment A4 (Revision B):** every candidate architecture is trained **and evaluated** under a **fixed computational budget defined in advance**. Resource consumption and performance are recorded per candidate under equivalent budgets, so that a comparison cannot be won by spending more computation. The budget is part of the protocol, fixed before any candidate is trained, and identical across candidates.

Additional substrate components will not automatically be considered beneficial.

The research must establish whether additional complexity produces measurable functional improvements.

**Deliverable D3:** Comparative Architecture and Substrate Evaluation.

**Acceptance condition:** At least one reproducible architecture comparison establishes which configurations improve, impair or leave target capabilities unchanged. *(Amended, Revision B — A4:)* **every candidate is trained and evaluated under the same pre-defined computational budget, with resource consumption and performance recorded per candidate.**

---

## Module 4 — Goal-Directed Cognitive Learning Experiments

**Objective:** Determine whether the mechanisms discovered in Modules 2 and 3 produce actual improvements in cognitive performance.

The initial experimental focus will be:

**Acquire → Retain → Retrieve → Transfer → Generalise.**

Proposed experimental sequence:

### Experiment G1 — Experience Acquisition

Determine whether the system can acquire useful information from synthetic experiences.

**Amendment A5 (Revision B):** the baseline for this experiment is **named in advance**: the same architecture, under the same learning conditions and the same computational budget, with **only the experience source changed** (synthetic versus manually constructed). This isolates the contribution of synthetic experience as the independent variable.

Measure:
- Learning performance.
- Learning efficiency.
- Retention immediately after acquisition.
- Generalisation to unseen examples.
- Performance against the named experience-source baseline. *(Amended, Revision B — A5.)*

### Experiment G2 — Delayed Retention

Determine whether previously acquired information remains useful after intervening interactions.

Measure:
- Retention over time and intervening tasks.
- Retrieval accuracy.
- Interference from unrelated experiences.
- Information loss.

### Experiment G3 — Cross-Task Transfer

Determine whether knowledge acquired in one task improves performance on another.

The evaluation task must require the application of previously acquired information rather than simple pattern recognition.

Measure:
- Baseline performance without prior experience.
- Performance following relevant experience.
- Performance following irrelevant experience.
- Transfer improvement.

### Experiment G4 — Compositional Generalisation

Determine whether the system can combine previously learned elements to solve unfamiliar problems.

**Amendment A2 (Revision B):** the combination hold-out must be **explicit and verifiably disjoint by construction**. The set of training combinations and the set of evaluation combinations are disjoint, the split is recorded before training begins, and evaluation combinations are never presented in any training episode. Dependence on memorised examples is assessed against this recorded split, not asserted.

Training must expose the system to individual elements without exposing it to the exact combinations used in evaluation.

Measure:
- Novel combination performance.
- Generalisation gap.
- Dependence on memorised examples, assessed against the recorded combination split. *(Amended, Revision B — A2.)*
- Performance against appropriate controls.

### Experiment G5 — Adaptive Learning

Determine whether the system can adapt when environmental rules change.

**Amendment A3 (Revision B):** delayed retention and retrieval probes are **interleaved throughout** the adaptation experiment. After each environmental change, previously acquired information is re-probed, so the experiment measures whether new learning damages earlier capability rather than only whether the system adapts.

Measure:
- Adaptation speed.
- Performance before and after environmental changes.
- Retention of previously acquired knowledge, measured by interleaved probes at every stage of adaptation. *(Amended, Revision B — A3.)*
- Interference and catastrophic forgetting.

### Experiment G6 — Self-Correction

Determine whether the system can recognise unsuccessful approaches and use feedback or experience to improve subsequent attempts.

**Amendment A3 (Revision B):** retention probes from G2 are **interleaved throughout** the self-correction experiment, so that strategy improvement is never measured at the cost of undetected loss of earlier capabilities.

Measure:
- Error detection.
- Strategy modification.
- Improvement over repeated attempts.
- Whether improvements persist in subsequent tasks.
- Retention of previously acquired capabilities across self-correction episodes. *(Amended, Revision B — A3.)*

**Deliverable D4:** Experimental Capability Evidence Package.

**Acceptance condition:** Results are reproducible, controls are valid, evaluation tasks are independent and success criteria are satisfied.

---

## Module 5 — Integration and Cognitive Capability Validation

**Objective:** Determine whether independently demonstrated capabilities can operate together within the SiR hybrid architecture.

The final research stage investigates interactions between:

- Learning mechanisms.
- Memory systems.
- Retrieval mechanisms.
- Reasoning and problem-solving components.
- Adaptive processes.
- Existing hybrid-agent components.

The central question is whether combining independently validated capabilities produces functional improvements beyond their isolated performance.

Integration must not be assumed to improve performance.

Potential problems include:
- Memory interference.
- Retrieval errors.
- Increased computational overhead.
- Conflicting learning signals.
- Degradation of previously acquired capabilities.
- Unstable interactions between components.

**Deliverable D5:** Integrated Cognitive Capability Assessment.

**Acceptance condition:** Integrated performance is independently evaluated against the corresponding isolated-component and baseline conditions.

---

# 5. Experimental Methodology

All experimental modules must follow a controlled research process.

### Stage 1 — Specification

Define:
- Research question.
- Hypothesis.
- Independent variables.
- Dependent variables.
- Baseline.
- Controls.
- Success criteria.
- Failure criteria.
- Evaluation dataset or environment.

### Stage 2 — Development

Develop only the components necessary to investigate the specified hypothesis.

### Stage 3 — Training

Expose candidate systems to the designated training experiences and environments.

### Stage 4 — Independent Evaluation

Evaluate using previously unseen tasks and conditions.

### Stage 5 — Replication

Repeat successful findings using independent seeds and controlled conditions.

### Stage 6 — Adjudication

Classify results as:

- PASS — predefined functional criterion satisfied.
- FAIL — predefined functional criterion not satisfied.
- INCONCLUSIVE — evidence insufficient to determine the outcome.

A successful engineering implementation is not equivalent to a successful scientific result.

---

# 6. Measurement Framework

The following measurements will form the initial evaluation framework.

| Measurement | Purpose |
|---|---|
| Task success rate | Functional performance |
| Learning efficiency | Improvement relative to experience or training budget |
| Retention accuracy | Persistence of acquired information |
| Retrieval accuracy | Correct recovery of relevant information |
| Transfer improvement | Benefit from previous learning on a different task |
| Novel-task performance | Generalisation beyond training |
| Adaptation speed | Ability to respond to changing conditions |
| Forgetting rate | Loss of previously acquired information |
| Interference | Negative effects between learning experiences |
| Computational cost | Resources required to achieve performance |

Where appropriate, results must include:
- Sample sizes.
- Baseline comparisons.
- Effect sizes.
- Confidence intervals.
- Statistical tests.
- Replication results.

No broad cognitive claims will be made from isolated positive measurements.

---

# 7. Research Integrity and Controls

The following requirements are mandatory.

1. Synthetic training and evaluation environments must be separated.
2. Evaluation tasks must not leak into training.
3. Baseline systems must receive equivalent evaluation opportunities.
4. Computational budgets must be recorded.
5. Failed experiments must remain in the research record.
6. Experimental criteria must be established before execution.
7. Results must distinguish memorisation from generalisation.
8. Additional architectural complexity must be justified by measurable benefits.
9. Successful findings must be independently reproducible.
10. Claims must remain within the demonstrated experimental scope.

### 7.1 Two distinct out-of-distribution requirements (added, Revision B)

**Generator-held-out evaluation** asks whether the system succeeds outside the distribution and patterns of its training generator.

**Compositional generalisation** asks whether the system can combine known elements in combinations it has never encountered.

These are **not interchangeable**. A system can pass one and fail the other, and satisfying one is never evidence of the other. They are therefore recorded as **independent acceptance criteria** with independent tests:

- Generator-held-out performance is established against an independently developed generator or an independently authored source (Amendment A1, §2.4).
- Compositional performance is established against a verifiably disjoint combination split (Amendment A2, G4).

Each experimental deliverable reports both results separately, and neither result may be substituted for the other in any claim.

Synthetic data cannot be treated as independent evidence of real-world capability merely because it produces favourable results.

Where possible, important findings must eventually be tested on independently constructed tasks and environments.

---

# 8. Relationship to Existing SiR Workstreams

WP-GCD01 is not a replacement for existing SiR development.

It establishes a separate discovery-oriented research programme.

| Workstream | Responsibility |
|---|---|
| SiR-ICE | Existing experimental evidence and substrate foundation |
| NEXT-1 | Hybrid-agent engineering and implementation |
| WP-GCD01 | Discovery of new cognitive mechanisms and architectures |
| Future integration work | Incorporation of independently validated discoveries |

NEXT-1 must not be treated as the only possible architecture for SiR's eventual cognitive system.

Likewise, WP-GCD01 must not modify previously established experimental evidence or retroactively reinterpret earlier results.

The two workstreams can exchange validated findings without becoming dependent on each other's execution schedules.

WP-GCD01 may consequently discover architectures that eventually replace, complement or substantially change the existing hybrid architecture; it is not constrained to extend it.

---

# 9. Expected Scientific Outcomes

WP-GCD01 is intended to produce one or more of the following outcomes:

**Outcome A — Improved Learning:** A reproducible mechanism that improves experience-dependent task performance.

**Outcome B — Persistent Memory:** A mechanism that enables useful information to survive intervening experiences and remain retrievable.

**Outcome C — Functional Transfer:** Evidence that knowledge acquired in one task improves performance on an unfamiliar task.

**Outcome D — Compositional Capability:** Evidence that previously acquired information can be combined to solve novel problems.

**Outcome E — Improved Architecture:** Identification of a substrate configuration that produces superior functional results under controlled comparisons.

**Outcome F — Negative Architectural Findings:** Identification of approaches that fail to improve capability, preventing further investment in ineffective mechanisms.

A negative result is a valid research outcome.

The work package does not assume that every proposed capability will be achieved.

---

# 10. Milestones and Deliverables

| Milestone | Deliverable | Completion condition |
|---|---|---|
| M1 | D1 — Capability Specification | Target capabilities operationally defined |
| M2 | D2 — Synthetic Environment Generator | Reproducible environment generation, with evaluation provenance satisfying Amendment A1 |
| M3 | D3 — Architecture Evaluation | Comparative architectural evidence under the Amendment A4 budget discipline |
| M4 | D4 — Capability Experiments | Independent experimental results satisfying the A2 and A3 controls |
| M5 | D5 — Integration Assessment | Integrated capability evaluation |

Milestones are evidence-dependent rather than calendar-dependent.

A module cannot be declared complete merely because its software has been implemented.

---

# 11. Definition of Success

WP-GCD01 will be considered scientifically successful if it produces reproducible evidence of at least one previously unestablished functional capability that advances SiR towards its Unified Cognitive Prototype objective.

The strongest result would be a system that:

1. Learns useful information through experience.
2. Retains that information across separated tasks.
3. Retrieves it when relevant.
4. Applies it to an unfamiliar problem.
5. Demonstrates measurable improvement over an appropriate baseline.

This would represent a meaningful advance beyond simply demonstrating substrate modification, state persistence or information transmission.

The ultimate objective is not to produce a larger or more complicated hybrid architecture.

It is to produce a system with demonstrably greater cognitive capability.

---

# 12. Initial Research Priority

The recommended starting point is a combined investigation of:

**Persistent Learning + Delayed Retrieval + Cross-Task Transfer.**

These three capabilities form a particularly valuable initial research target because they establish whether information acquired through experience can become useful beyond the original learning situation.

Synthetic cognitive environments should be developed around this objective first.

Alternative architectures should be evaluated against the same functional requirements rather than being developed without a measurable purpose.

This provides an initial scientific direction without restricting later discovery.

---

# 13. Governance and Authorization

**Current status:** PROPOSED.

This document establishes research direction only.

It does not authorize:
- Repository modifications.
- Changes to NEXT-1.
- New experimental executions.
- Changes to existing experimental protocols.
- Modifications to SiR-ICE evidence.
- Computational resource expenditure.
- Integration into production systems.

Each experimental module requires its own specification, acceptance criteria, resource assessment and explicit execution authorization.

Previously established experimental records remain unchanged.

---

# 14. Amendment Record — Revision B (2026-12-23)

This revision incorporates five acceptance amendments adopted by the programme owner before approval, together with one preserved distinction. No experimental authorization follows from this revision, and the governance conditions of §13 are unchanged.

| ID | Amendment | Lands in |
|---|---|---|
| A1 | Evaluation tasks must come from an independently developed generator or an independently authored source, not merely unseen seeds of the training generator; evaluation provenance recorded before training | §2.4, D2 |
| A2 | Explicit, verifiably disjoint combination hold-out during training; evaluation only on combinations never presented in training; split recorded before training | G4, §7.1 |
| A3 | Delayed retention and retrieval probes interleaved throughout adaptation and self-correction, measuring whether new learning damages previously acquired information | G5, G6 |
| A4 | Fixed pre-defined computational budget per candidate architecture, covering training and evaluation, with resource consumption recorded per candidate | §3.4, D3 |
| A5 | Named baseline isolating the contribution of synthetic experience: same architecture, learning conditions and computational budget, only the experience source changed | G1 |
| — | Preserved distinction: generator-held-out evaluation and compositional generalisation are independent acceptance criteria with independent tests; neither substitutes for the other | §7.1 |

---

## Final Research Principle

SiR must not be limited to reproducing and extending the capabilities already observed in its existing experiments.

WP-GCD01 establishes a deliberate mechanism for exploring new architectures, learning processes and cognitive capabilities.

**The guiding objective is to discover what SiR needs to become, not merely to improve what SiR already is.**
