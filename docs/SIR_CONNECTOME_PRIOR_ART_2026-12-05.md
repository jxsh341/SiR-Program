# The Connectome-Substrate Prior Art (arXiv, October–November 2026) — what it establishes, what it corroborates here, and what it changes

**Date:** 2026-12-05
**Author:** the SiR programme, on the owner's instruction to examine three papers
**Status:** a prior-art assessment. **It creates no new evidence, executes nothing, and grants nothing.** Every number below is quoted from the three papers or from artefacts already in this repository, with the source named.

**Why this document exists.** Three papers published in the last ten weeks bear directly on this programme's substrate claims. **None of the three is cited anywhere in the `SIR program` repository or in `fly-cognition`.** The ICARUS repository does, however, carry a rigorous prior-art memo (`docs/PRIOR_ART_MEMO.md`, examined directly 2026-10-09, paper-level reading 2026-11-04) that examined three *prior projects* — repositories, and in two cases a preprint — directly. **So the correct statement is not "the programme has done no prior-art work". It is: the prior-art work was done against the repositories that existed then, and three papers have since appeared that were not in front of it, and one of them uses the same connectome dataset this programme's substrate is built from.**

---

## 1. The three papers

### 1.1 arXiv 2610.10014 — Cho, Kang & Kim (KAIST)

*"A Drosophila Whole-Connectome Network Can Learn Human-Designed Cognitive Tasks."* Submitted 2026-10-07. 14 pages, 4 figures. Code: `github.com/joonghui0926/drosophila-connectome-cognitive-tasks`.

The publicly released **MaleCNS v1.0** connectome is used as the **fixed recurrent topology** of an artificial network: 166,700 nodes, 25,582,938 directed edges, 124,177,617 synaptic contacts. The recurrence is a leaky *bounded* rate network, `h_{t+1} = (1-α)h_t + α·tanh(u_t + W_E h_t)`, with **one trainable scalar per retained edge** and fixed input, output and codebooks.

| task | anatomical graph | directed degree-preserving rewire |
|---|---|---|
| bounded addition (a+b ≤ 100, exact answers on held-out pairs) | **92.77%** | 67.93% |
| grounded relational language (strict paired endpoint, 4 interfaces) | **61.59%** | 44.17% |
| at the canonical interface, rank in a fixed 21-graph comparison | **1st** | — |
| sensory-shuffle intervention (48 groups) | 60.94% → **19.27%** | 41.80% → 13.02% |

**The substrate is not spiking.** The "neurons" are tanh units; the connectome supplies a *mask*, and the edge scalars are trained by gradient descent. **This paper therefore establishes a claim about topology as an inductive bias — not about a biological substrate computing.**

### 1.2 arXiv 2610.33881 — Minnick, Gonzalez-Ferrer, Geng, Eshraghian, Mostajo-Radji, Haussler & Teodorescu (UCSC)

*"Sensorimotor behavior from an untrained brain-and-nerve-cord connectome."* v1 2026-10-24, v2 2026-11-19 (text revised, figures re-set, **one control of the learning rule added**, errors of wording and reporting corrected, no conclusion changed). 44 pages with six figures plus the Supplementary Information (4 figures, 9 tables).

The **BANC** connectome (one adult female's brain *and* ventral nerve cord) is turned into **172,433 leaky integrate-and-fire neurons with 11.75 million connections and 35.7 million synapses**, carrying **the published brain model's parameters at their published values — nothing fitted** — and is run inside the **NeuroMechFly** body under a fixed interface of two rules: odors and looming objects set sensory-neuron firing, and leg motor-neuron firing moves the legs.

- **Pathway tests outside the body, with the metric and threshold of every test written down before it ran.** A pathway conducts when it supplies about 2% or more of its target's input. Of the fifteen pathways tested, the ones that conduct are the ones above that threshold; the ones that fail trace to **what a wiring diagram leaves out** — an electrical synapse and ongoing activity.
- **In the body: 95% of 32 odor sources across nine arenas. The rewired twin — same in- and out-degree, same signs, shuffled partners — reaches 18%.** Leg commands replayed with the senses off reach **2%**.
- **Dopamine-gated weakening of the mushroom body's output synapses turns approach into avoidance**, and the learning is associative once one class of olfactory synapse is scaled.
- Seed-to-seed coefficient of variation **0** at the median of the 576 region cells.

### 1.3 arXiv 2611.09930 — Daniel F. Asis

*"Specific, cumulative and reversible odour learning in a whole-brain connectome model of Drosophila."* Submitted 2026-11-29 (the arXiv page's "submitted" date reads 29 Sep 2026 against a 2611 identifier — a metadata inconsistency worth knowing before citing). Code: `github.com/AllMites/neuroplasticfly`; archived at Zenodo `10.5281/zenodo.23017031`.

A whole-brain **leaky integrate-and-fire model of the FlyWire connectome**, in which **only** the Kenyon-cell → mushroom-body-output-neuron synapses are made plastic, under a rule in which dopamine weakens each synapse in proportion to how strongly its KC fired. Odours reach the KCs through the connectome's mapped olfactory wiring; punishment is delivered by driving the 12 PPL1 dopamine neurons at 100 Hz.

- Paired odour + punishment lowered the approach-MBON response to that odour from **11.3 Hz to 0.3 Hz, in all five noise replicates of one simulated brain**.
- Unpaired and never-paired odours, and controls with the rule **switched off or scrambled**, changed little.
- A second odour paired on the already-trained brain was learned at **85.5%** of the strength reached by a naive brain — specific *and* cumulative.
- **With a timing rule in which dopamine arriving before the odour strengthens a synapse, a simulated fly body unlearned and relearned in four of four cycles, where the first rule got stuck after one.** Backward pairing alone was too weak to reach behaviour.
- **Reward learning could not be tested**, because at the synaptic weight and synapse floor used there, sugar input does not recruit the reward dopamine neurons.
- The paper's own caveat: *"Learning depended on an authored plasticity rule, an injected punishment signal and other authored choices detailed in Methods; given these choices, the odour-specificity of learning followed from the structure of the connectome."*

---

## 2. The provenance: the same connectome dataset

**This is the single most consequential fact in this assessment.**

| | dataset | scale | what is learned |
|---|---|---|---|
| **This programme's substrate** (`fly-cognition` C-1) | **MaleCNS v0.9** (neuPrint run-007) | **40,290 neurons, 336,245 signed edges** | a local Hebbian rule on a spiking substrate |
| Cho, Kang & Kim | **MaleCNS v1.0** | 166,700 nodes, 25.6M edges | edge scalars, by gradient descent, in a rate network |
| Minnick et al. | BANC | 172,433 neurons, 35.7M synapses | nothing fitted; dopamine-gated weakening in the MB |
| Asis | FlyWire whole brain | — | dopamine-gated KC→MBON weakening |

`fly-cognition/baseline/FLY-BASE-001.yaml` records that `manc:v1.x` is the MaleCNS successor, with raw v1.0 data for run-005 preserved locally. **So the dataset the KAIST paper uses as its topology is the direct successor of the dataset this programme's substrate is cut from.** A reviewer who knows 2610.10014 will ask why the same anatomy, used as a topology mask with trainable edge scalars, can solve bounded addition and grounded language, while this programme's cut of it is used to study associative learning in gustatory circuitry.

**And the scale gap must be stated, not glossed.** This programme's substrate carries 40,290 neurons and 336,245 edges — about 24% of the neurons and **1.3% of the edges** of the MaleCNS graph the KAIST paper uses, and about 23% of the neurons and 0.9% of the synapses of the BANC model. **Any external corroboration below is corroboration of a mechanism and of a phenomenology, never of a scale.**

---

## 3. The corroboration: the taste pathway, cell for cell

Paper 2's taste pathway and this programme's own probe results agree on every qualitative point.

| | Paper 2 (UCSC, BANC, untuned) | This programme's ICARUS probes |
|---|---|---|
| sugar | drives MN9 (1.9 Hz at 200 Hz drive) | **81.3 Hz** sugar → MN9_L active (`docs/WP9_BEHAVIOURAL_BASELINE.md`) |
| bitter | suppresses it (to 0.76 / 0.02 Hz) | 81.3 Hz sugar → **0.0 with bitter** (same source) |
| **Ir94e** | **lowers the sugar-driven response to 0 Hz** | **82 → 2–8 Hz (mean 5.2)** (`results/phase2/WP0_BASELINE.md`) |
| water | essentially silent (2.6 / 2.4 Hz) | **no MN9_L expression, silent in 5/5** (`docs/FLY_LEARN_001_DECISIONS.md`) |
| the null | the rewired twin gives **0 Hz at every rate** | the zero-baseline / wrong-cue controls (`results/ica_m1/probes.jsonl`) |

**What this is, and what it is not.** The programme's `results/phase2/WP0_BASELINE.md` already annotates the Ir94e result "Confirms literature: IR94e GRNs drive mild feeding aversion". **That literature now exists as a 44-page UCSC paper with an added control**, and the programme's substrate reproduced the same phenomenology independently, on a different construction and a different scale. **This is external corroboration of the mechanism and the structure of claim C-3.** It is **not** corroboration of the **41.5 Hz** threshold, which is a property of this substrate's parameterisation and of the rate scale, and the papers' absolute rates (1.9 Hz against this programme's 81.3 Hz) show that the absolute number is not transferable between substrates.

---

## 4. The differentiation: what SiR adds, stated in one sentence

All three papers establish **within-substrate** capability: topology as an inductive bias (2610.10014), an untrained spiking connectome producing behaviour with a null twin (2610.33881), a spiking connectome carrying learning specificity given an authored rule (2611.09930). **None of them addresses substrate independence.** SiR's programme-level ambition is that the same computation is realised in *different* substrates — the ICARUS spiking substrate and the ALS's learned model — and that the two are equivalent. **That claim is neither pre-empted nor competed with by these papers, and it is not currently established by this programme either.** §11.4 of the consolidated dossier states the substrate claim at component level, and that is the correct scope.

**The likely reviewer question, and the answer to have ready.** *"Minnick et al. already showed a connectome substrate learns, and with a null twin; what does SiR add?"* — **SiR's contribution is not the substrate's capability, which the literature now supports, but the equivalence of a computation across two substrates, which the literature has not addressed.**

---

## 5. What the papers say about this programme's control design — and it is favourable

| the literature | this programme | verdict |
|---|---|---|
| degree-preserving rewire twin (both papers; 2610.33881 also preserves signs) | the six control arms: `shuffled_response`, `random_channel`, `stateless_substrate`, `pristine_restore`, `ideal_drive`, `misaligned_drive` | **the programme's controls are stronger in kind**: they vary the *substrate*, not only the wiring |
| "leg commands replayed with the senses off reach 2%" | the no-help episode; the readout-only control | same design, independently arrived at |
| "rule switched off or scrambled" (2611.09930) | the no-help control; GL-05's single-eta limitation | same design |
| thresholds and metrics **written down before the test ran** (2610.33881) | the authorisation, preregistration and freeze regime | **the programme's discipline is at published standard, and was earlier** |
| five noise replicates of one simulated brain (2611.09930) | the seed and independence discipline (`M1_STAGE3_SEED_AND_INDEPENDENCE_AUDIT.md`) | same design |

**The benchmark shape to report against.** 2610.33881: 95% against 18%. 2610.10014: 92.77 against 67.93, and 61.59 against 44.17. **The number a reviewer will compare is the gap to the null arm, not the arm's own score** — so the programme's own evidence tables should lead with the gap.

---

## 6. The finding: the learner factor and the substrate factor are not crossed

This is the part of the assessment that has programme consequences, and it is stated here with its scope, because **it is a prospective risk to the next stage of the programme, not a defect in what has been executed.**

**What the harness does.** `prototypes/sir_ice_harness.py` declares the 2×2 as `(als_learning, icarus_learning)` per cell — `C0 = (False, False)`, `C1 = (True, False)`, `C2 = (False, True)`, `C3 = (True, True)` — and each arm activates **its own substrate's own learning mechanism**:

- the ALS arm runs `train_als(...)` → `prototypes/sir_ice_learner.py` → `artificial_system.training.trainer`, which is **supervised cross-entropy with backprop and an optimiser step** (`loss.backward(); optimizer.step()`), over a `GraphTemporalModel` of graph encoder + pooling + temporal (SSM) model + head;
- the ICARUS arm runs `self.icarus.acquire(...)` → `fly/plasticity.py`'s local rule, `dw = eta·x_i·y_j`, with eligibility accumulated in `pending[abs_edge_index]`.

**So the two arms are not two instances of one thing called learning.** One is a global supervised optimiser over a whole model; the other is a local synaptic rule on a spiking substrate, with no optimiser and no global credit assignment. **The grid's `learner` factor therefore changes the class of learning mechanism, and it is perfectly confounded with the substrate.** No cell runs one mechanism on both substrates, and no cell runs either substrate under a second, independently authored mechanism.

**What that does and does not affect.**

- **The grid's primary quantity is sound.** `I = (C3 − C1) − (C2 − C0)` is an interaction between two mechanism×substrate pairs, and the analyser already enforces the discipline that a C3 accuracy is never a headline (the cue-identity confound is measured, reported, and the interaction is the reported quantity). **Nothing in this assessment disturbs that.**
- **The programme's existing claims are not disturbed either.** The substrate claim is component-level and rests on the ICARUS's own P2/P3/P4b/E1 evidence (C-5 … C-13), not on a C2 − C1 contrast.
- **What is not yet carried by this structure is the programme's stated ambition**, because "the same computation on two substrates" requires **one mechanism, two substrates**, and this grid has two mechanisms and two substrates.

**Why the literature says this is a large effect and not a theoretical nicety.** 2611.09930 reports the **same substrate, the same wiring and the same task**, and a **different authored rule** produced a qualitatively different outcome: the depression rule got stuck after one cycle, while a rule with a timing term gave reversals in four of four cycles. **The mechanism, not the substrate, made the difference.** And 2611.09930 says so in its own words: *"Learning depended on an authored plasticity rule… given these choices, the odour-specificity of learning followed from the structure of the connectome."*

**And this programme has already measured the same thing in its own substrate.** `fly-cognition` C-14 records reversal learning as a **negative result**, attributed at the edge level to a *potentiative-only* rule — every delta across the 25-edge carrier footprint was positive. But **the depression path exists in the code**: `fly/plasticity.py` applies, under `Semantics.V_SIGNED`, `new = np.clip(w0 + delta, -w_max, w_max)`, so a negative delta does depress a signed edge. **What failed was not the substrate's ability to depress; it was that the aversive co-presentation never produced a negative delta on the carrier.** And the substrate is already known to support removal by a different mechanism: graded unlearning (C-10, PASS 16/16) and rank-targeted forgetting (C-11).

**So the cheapest open question in the programme is: is C-14 a property of the authored rule, or of the substrate?** 2611.09930 answers it externally, in a different connectome, in the same direction — and the answer costs one well-bounded implementation.

**The proposed cell, and why one cell answers three questions.** Add a variant of the C2 arm in which **the ICARUS's substrate learns under a second, independently authored rule**: depression-capable, with an eligibility trace and a timing term, expressible in the existing `fly/plasticity.py` accumulator. That single cell would answer:

1. **Is C-14's reversal failure a rule property or a substrate property?** (It is the cheapest available test, and it is a question the programme has already framed.)
2. **What is the minimum additional mechanism a cross-substrate claim would require?** — because until one mechanism is demonstrated on both substrates, the substrate-independence ambition has no evidence in either direction.
3. **Does the ICARUS arm's P4 changed-contingency result change** when the mechanism is changed rather than the substrate?

**On the ALS side, the honest note.** The ALS's current learner is supervised backprop, not a local synaptic rule, so it is not immediately a candidate for the same rule as the ICARUS. **A common local three-factor rule would need to be implemented on the ALS's side before the crossing is possible**, and that is a larger piece of work than the ICARUS-side variant. The assessment therefore recommends the ICARUS-side variant first, and records the ALS-side crossing as the subsequent step, with the caveat that it is not yet scoped.

---

## 7. Actions taken and actions proposed

**Taken, in this assessment:**

| action | where |
|---|---|
| this document | `docs/SIR_CONNECTOME_PRIOR_ART_2026-12-05.md` |
| the dossier gains §11.7, which carries the citation and the one-sentence differentiation | `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` |
| the dossier's §16 gains a dated entry recording the consolidation | `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` |
| the ICARUS prior-art memo gains a dated addendum, because it is *"the basis for the positioning; the documents cite it"* and it was written before these three papers existed | `fly-cognition/docs/PRIOR_ART_MEMO.md` |
| the ICARUS evidence register gains C-28, the external corroboration of C-3 | `fly-cognition/docs/SIR_RESEARCH_DOSSIER_ICARUS_EVIDENCE_REGISTER.md` |

**Proposed, for the owner's decision — none of these is executed here:**

1. **Author the second-rule ICARUS cell** as a preregistered, separately authorised experiment. It is the cheapest test of C-14's interpretation and the first step toward the programme's stated ambition. It must not be added to the running execution as a fifth cell without a fresh authorisation: **a change to an authorisation-bound design is not authorised by the existing grant.**
2. **Report the gap to the null arm** in every evidence table, alongside the arm's own score, because that is the number the literature's reviewers compare.
3. **Cite the control-design parity** (§5 above) in the next external document, so the programme's controls are described as being at published standard rather than in need of defence.
4. **Scope the ALS-side common-rule implementation** before the next stage's design is frozen, because it is the larger of the two pieces of work.

---

## 8. Sources

- Cho, J., Kang, M., & Kim, D. (2026). *A Drosophila Whole-Connectome Network Can Learn Human-Designed Cognitive Tasks.* arXiv:2610.10014. https://arxiv.org/abs/2610.10014
- Minnick, J. R., Gonzalez-Ferrer, J., Geng, J., Eshraghian, J. K., Mostajo-Radji, M. A., Haussler, D., & Teodorescu, M. (2026). *Sensorimotor behavior from an untrained brain-and-nerve-cord connectome.* arXiv:2610.33881v2. https://arxiv.org/abs/2610.33881
- Asis, D. F. (2026). *Specific, cumulative and reversible odour learning in a whole-brain connectome model of Drosophila.* arXiv:2611.09930. https://arxiv.org/abs/2611.09930
- This repository: `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` (§11.4, §12.1, §16), `prototypes/sir_ice_harness.py` (the 2×2 and the learner wiring), `prototypes/sir_ice_analyser.py` (the interaction and the reporting rule), `docs/SIR_ICE_SUCCESSOR_DESIGN_DECISION.md` (§1.5, the cue-identity confound), `docs/SIR_G2_G3_LIMITATIONS_REGISTER.md` (GL-05).
- `fly-cognition`: `docs/PRIOR_ART_MEMO.md`, `docs/SIR_RESEARCH_DOSSIER_ICARUS_EVIDENCE_REGISTER.md` (C-1, C-3, C-10, C-11, C-14), `docs/WP9_BEHAVIOURAL_BASELINE.md`, `results/phase2/WP0_BASELINE.md`, `docs/FLY_LEARN_001_DECISIONS.md`, `docs/TECHNICAL_REPORT.md` §3, `fly/plasticity.py`, `baseline/FLY-BASE-001.yaml`.
