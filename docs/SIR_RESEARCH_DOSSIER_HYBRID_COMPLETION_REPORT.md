# SiR Research Dossier — Hybrid Completion Report (WP3 dossier)

**Authority honored:** read-only research, documentation and evidence collection. No source code
modified; ALS and Icarus repositories untouched; no experiments executed; the frozen Stage 3 v2
package untouched; **the active Stage 3 v2 execution outputs (execution dir, attempt ledger) were
not inspected or altered, and no v2 outcome is assumed or reported**; no Level 2, AGI, frontier or
transformer-superiority claim is made.

## Deliverables

1. `docs/SIR_RESEARCH_DOSSIER_ARCHITECTURE.md` — vision/motivation (hypothesis vs established),
   three-codebase architecture with Mermaid diagram, nine-stage cognitive loop (implemented vs
   conceptual), conceptual differentiation (no demonstrated-advantage claim).
2. `docs/SIR_RESEARCH_DOSSIER_INTEGRATION_EVIDENCE.md` — M1 history and the five separate evidence
   layers (reference / real ALS / real Icarus / coordinator / integrated), Stage 1 & 2, and the
   v1→v2 Stage 3 design evolution with v1 kept as historical evidence and v2 outcome not inferred.
3. `docs/SIR_RESEARCH_DOSSIER_ROADMAP.md` — limitations table (demonstrated / partial / unproven),
   maturity levels with current confirmed level, conditional roadmap keyed to the WP7 decision tree.
4. `docs/SIR_RESEARCH_DOSSIER_HYBRID_EVIDENCE_REGISTER.md` — 18 classified claims with
   commit / artefact / validation references (classes 1–6).
5. `docs/SIR_RESEARCH_DOSSIER_HYBRID_COMPLETION_REPORT.md` — this file.

## Source material consulted (all read-only)

Repo docs: `SIR_M1_ARCHITECTURE.md`, `M1_IMPLEMENTATION_STATUS.md`, `M1_STAGE1_COMPLETION_REPORT.md`,
`M1_STAGE2_PROGRESS_REPORT.md`, `M1_ICARUS_CONTRACT_PROBE.md`, `M1_STAGE3_BASELINE_AUDIT.md`,
`M1_STAGE3_EXECUTION_COMPLETION_REPORT.md` (v1 verdict), the Gate 2 review/remediation chain
(`M1_STAGE3_GATE2_*`), the v2 review/remediation/final-review trio, WP7 docs, WP5_G1 freeze record;
frozen v2 package `results/m1_stage3_v2/{preregistration,seed_manifest,FROZEN_PROTOCOL_MANIFEST,
validation_report}.json`; source: `src/m1/*`, `src/integration/*`, `src/m1/coordinator.py`
docstring; git history (`7d4541b`…`ec136e1`); substrate READMEs (`fly-cognition/README.md`,
`Artificial Learning System/artificial_cns/README.md`) and their cognitive-readiness audits.

## Strongest established findings

- The Hybrid coordinator loop is correct and its controls discriminate — **on the reference
  substrate only** (A–E PASS, controls fail as designed).
- Real Icarus demonstrates a **bounded** associative acquire/retain capability in the characterized
  regime — component-level **n=1** (probe PASS, preregistered `7d4541b`).
- Real ALS is integrated as a read-only-inspected working-state port (Stage 2, verdict B); its
  progress signal is a proven **correlate, not a cause**.
- The Gate 2 execution infrastructure (lock / authorization / fail-closed ledger / hash-chained
  journals) is adversarially reviewed and test-backed; the v2 package passed final independent
  review (READY TO AUTHORIZE) with all V2-F1…F8 remediated and verified by non-experimental tests.
- v1 Stage 3 real-substrate execution is complete, verifiable, and **negative** (NOT QUALIFIED) —
  preserved as historical evidence with diagnosed root causes RC1/RC2/RC3.

## Unresolved questions / missing evidence for the final consolidated dossier

- **Stage 3 v2 outcome** — execution active; the single biggest missing input. To be audited per WP7
  (checklist + frozen statistics + per-criterion adjudication) after completion, without inspecting
  live outputs beforehand.
- Icarus **n=8 replication** of the contract probe (raw JSONs unrecoverable; authorization
  unresolved) — needed before any replicated-acquisition claim.
- Whether ALS/Icarus contribute **causally** in the loop (criterion A/D/E on real substrates) —
  exactly what v2 tests.
- Persistent episodic/semantic memory beyond the coordinator journal; general reasoning; Level 2
  evidence — all not demonstrated.
- The recorded environment deviation (Hybrid venv numpy 2.4.3/torch CPU vs Icarus venv numpy 1.26.4)
  and the E2E composite formula — flagged in WP7's ambiguity register with owner adjudications.

## Bottom line

SiR is at **Level 1 (Experimental Integration), demonstrated with explicit limitations**, with a
frozen, independently reviewed Stage 3 v2 experiment actively testing real-substrate M1
qualification. No M1 acceptance, Level 2, AGI or frontier claim is made; those await the v2
evidence and the WP7 audit.
