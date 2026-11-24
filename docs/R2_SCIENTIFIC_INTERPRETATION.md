# R2 scientific interpretation — a missing capability, not a failed proof attempt

Status: consolidated 2026-11-24 after the owner accepted the preregistered R2 result and
recommended an architectural investigation. This document interprets completed evidence;
it changes no result, protocol, adapter, threshold or frozen artefact.

Evidence of record: `results/r2_proofwriter/R2_REPORT.md`, `analysis.json`,
`artifact_manifest.json` sha256 `5c57adde3eedb07d77b1a39614375fda1db95154c51c3ef23e1454eab6ca9afb`.
R2 answers digest `ddb91cb3ff925507aa70807ad9846fb341babeec870c9b74346e994bbab3e02f`.

## 1. The result that must be preserved

R2 processed all 120 preregistered ProofWriter units. At each depth, all 60 units ended as
`no_native_premise_interface`: the existing `Coordinator` and `NativeALSWorkingMemory` had
no native interface that could accept first-order premises. There were no well-formed
ternary answers, no invalid outputs and no per-unit execution failures. The frozen rule
therefore returned **FEASIBILITY NOT DEMONSTRATED** because end-to-end completion was 0.0.

**This was not an experiment in which SiR attempted 120 deductions and answered all of them
incorrectly.** The formal accuracy field is 0.0 because accuracy was defined over the whole
population, but there were no answers to score. The substantive finding is expressiveness:
the present native loop cannot accept and operate on this logical problem representation.

R2 remains negative exactly as preregistered. No modified-adapter rerun, no reclassification
of adapter failures as reasoning errors, and no retrospective threshold change is permitted.

## 2. Capability position after V6 and R2

Claim classes: 1 experimentally demonstrated · 2 implemented, not experimentally
demonstrated · 3 partially demonstrated · 4 proposed · 5 not demonstrated · 6 negative /
rejected result. Layers: A real ALS substrate · I real Icarus substrate · C coordinator ·
S integrated system.

| capability or claim | class / layer | current position |
|---|---|---|
| ALS read-back follows experimentally installed content | **1 / A–S** | Demonstrated by V6, bounded to its tested checkpoint, codebook and configuration |
| General-purpose persistent memory | **5 / A–S** | Not established; V6 does not generalise beyond its 14-cell codebook |
| Deterministic benchmark-to-symbolic encoding | **1 / C** | R1 measured corpus-level translation fidelity; not independent proof of logical correctness |
| Native first-order inference in the existing loop | **6 / S** | R2: feasibility not demonstrated; 120/120 expressiveness failures |
| Multi-step environment planning | **2 / C** | The grid-specific planner is implemented; it is not logical inference over arbitrary premises |
| Native logical-inference mechanism (SLIC) | **4 / C–S** | Proposed for investigation; no implementation or capability exists |
| Substrate-emergent logical inference | **4 / A–I** | A research hypothesis, not an observed capability or an adopted design |
| General reasoning | **5 / S** | Not established |
| Level 2 — Unified Cognitive Prototype | **5 / S** | Not achieved |
| General intelligence | **5 / S** | Not established |

V6 and R2 are compatible. A mechanism can maintain and return experimentally installed
content without supplying variable binding, premise combination, inference rules or proof
search. Associative retrieval is not logical inference; multi-cue XOR binding is not
multi-step deduction; content-sensitive read-back is not general reasoning.

## 3. What R2 localises

The result does not prove that no future SiR substrate could ever support reasoning. It
localises the present limitation to the absence of a native logical-problem interface and
of the machinery such an interface would need: symbolic state, variable bindings, rule
application, recursion-safe premise combination, ternary judgments and inspectable proof
state.

That makes the next problem architectural. More benchmark instrumentation cannot supply
the missing capability. The proposed **SiR Logical Inference Capability (SLIC)** workstream
is documented separately in `docs/SLIC_ARCHITECTURE_INVESTIGATION.md`; it is an
investigation and recommendation, not an implemented mechanism or an owner authorization
to change the architecture.

## 4. Rules for future evidence

1. A new inference component must be identified by owner and evidence layer. A
   coordinator-owned symbolic reasoner is a native SiR component, but its success is not
   evidence that ALS or Icarus learned to reason.
2. An external theorem prover or language model may be an explicitly named external
   baseline or independent test oracle, never an unacknowledged SiR inference path.
3. Storage, decodability, consumer use and causal necessity remain separate claims. Putting
   a proof state into ALS does not show that ALS performed the proof.
4. Any later benchmark evaluation is a new preregistered experiment with a new result
   directory. R2 and its evidence remain untouched.
5. The next milestone is a native mechanism with independently checkable evidence of
   inference, not another benchmark score manufactured by a smarter adapter.
