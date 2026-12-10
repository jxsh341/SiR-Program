# SiR Development Charter — Three Parallel Workstreams

**Adopted:** 2026-12-10. **Authoritative scientific baseline:** commit `82bf570` (SiR-ICE consolidated interpretation, Branch 5 Level 2 evidence-gap assessment, shared derived metrics, and their independent verifier).

**Status:** governance document. It creates no authorization, moves no bound digest and edits no frozen artefact.

## 1. Why the work is being split

SiR-ICE is finished as an experiment. Its corrected results are: interaction **I = +0.2899** (Holm-adjusted p **0.078125**, not family-wise significant); corrected R3 gap **+0.1337** with **8/24** joint-condition units passing; seeds above baseline **2/0/2/5 of 12** against a required **10/12**. Its job was to produce a reconciled, provenance-preserving evidence set with the authorization mechanism closed, and it did: **240 valid units**, a **127-entry** ledger with an intact chain, **48/48** bound files verified, package digest `c3aef3b8…`, and an independent verifier that confirms the two reports and their shared numerical source agree.

Extracting further claims from that evidence set is now prohibited by evidence, not merely by preference: the interaction's Holm-adjusted p is **0.078125**, and the seeds-above-baseline counts are **C0 2/12, C1 0/12, C2 2/12, C3 5/12** against a required **10/12**. **The next experiment must answer a question SiR-ICE could not.**

Splitting the programme into three workstreams prevents the most common failure mode in research organisations: an engineering result quietly becoming a scientific claim, or a scientific aspiration quietly becoming a fundraising claim.

## 2. The three workstreams

| Workstream | Objective | Immediate deliverable | What it must never do |
|---|---|---|---|
| **Scientific** | Design and execute **NEXT-1**, the channel-attribution experiment that removes the measured shortcuts | `docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md` (design only, unauthorized) | Execute without a new preregistration, package, independent review, separate grant and green audit; change any frozen SiR-ICE artefact; re-interpret a quarantined result |
| **Engineering** | Preserve and extend the acceleration infrastructure, and keep its evidence in its own file | `docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md` | Present throughput, equivalence or cost results as evidence about cognition; move a bound file without a rebuild and a grant |
| **Commercial** | Prepare Theta Orbital's fundraising case around demonstrated technology and research milestones | `docs/SIR_FUNDRAISING_EVIDENCE_BASE_2026-12-10.md` | Claim Level 2, general cognition, AGI, general reasoning, general/episodic memory, a validated trust policy or human-equivalent performance; present a projection as a measurement |

## 3. Non-interference rules

1. **Claims do not cross workstreams.** A scientific claim may not be sourced to an engineering artefact, and a commercial claim may not be sourced to an aspiration. Every external statement maps to exactly one repository artefact and one commit.
2. **The scientific baseline is frozen.** `82bf570` is the reference for all scientific statements. New results do not amend it; they supersede it only through a new closed experiment with its own record.
3. **The Level 2 statement is fixed.** **SiR is at Level 1 — Experimental Integration. No Branch 5 / Level 2 requirement is satisfied.** No artefact, deck or conversation may imply otherwise.
4. **Acceleration is engineering evidence.** Equivalence, speedup, throughput and cost are properties of the implementation. They make the next experiments affordable; they say nothing about what the system learns, remembers or reasons about.
5. **One verifier per claim set.** The scientific reports are checked by `scripts/sir_ice_verify_consolidated_reports.py`. The engineering evidence and the fundraising evidence base carry their own verification, so a claim cannot be true in one file and false in another.
6. **The evidence is provenance-preserving in all three workstreams.** Where a source is superseded, it stays identifiable; where a control fails, the failure is disclosed rather than reweighted.

## 4. Dependency order for the scientific workstream

| Order | Work | Status |
|---|---|---|
| 0 | L1-based primary recomputation and disclosure | **Complete** (`82bf570`) |
| 1 | **NEXT-1** — channel attribution without the measured shortcuts | **Specified, unauthorized** |
| 2 | G2/G3 acquisition programme | Design exists; needs authorization, not a new design |
| 3 | Persistent episodic memory beyond the journal | Blocked on the architectural ruling |
| 4 | Reasoning generalization with independent certificates | Design open |
| 5 | Validated trust policy under a corruption battery | Design open |
| 6 | Full mid-episode state recovery | Implementation stage required first |
| 7 | Out-of-regime integrated capability evaluation | Deliberately last |

**NEXT-1 is blocking.** While the content ablation is unresolved, larger memory or reasoning experiments would inherit the same attribution ambiguity. This is the owner's stated sequencing, and it is also the cheapest order: it prevents an expensive integrated run from being spent on a known measurement confound.

## 5. Governance note: the register entry

The owner's declaration — `82bf570` as the authoritative SiR-ICE scientific reporting baseline, and this three-workstream separation — is **not** written into `docs/SIR_DECISIONS_REGISTER.md` by this charter.

**The reason is the programme's own evidence rule.** The register is one of the **48 authorization-bound files**, so writing to it moves the package digest and invalidates the package's authorization anchor. The programme's rule is that a change to an authorization-bound digest is a **STOP** until the package is rebuilt, independently reviewed and granted. SiR-ICE's own reconciliation followed exactly that path: the register was written **after** the execution, and the package was re-frozen to `c3aef3b8…` afterwards.

**Therefore: this charter records the decision in an unbound document, and the register entry is prepared but not applied.** Applying it requires either (a) an owner authorization to rebuild and re-freeze the package for a register-only entry, or (b) the decision to fold the entry into the NEXT-1 package rebuild, which is required anyway. **Option (b) is the cheaper and cleaner path**, and it is the recommendation.

## 6. What the commercial workstream may and may not say

**May say, with citations:**

- SiR is an **experimental integrated architecture** running on two **real neural substrates** — a spiking artificial CNS and a fly cortex model.
- It has completed a **240-unit controlled experimental campaign** with four learning conditions, **six control arms**, preregistered statistics, digest-bound packages, independent verification and an append-only audit ledger.
- It has **demonstrated substrate-level learning-state changes** (24/24 units wherever each mechanism was enabled), **retrieval-related behaviour** in a subset of joint-condition units (8/24), and a **positive but not family-wise significant** interaction (+0.2899, CI [+0.1632, +0.4149], Holm p 0.078125).
- It has **quantified its own capability gaps** — the seeds-above-baseline counts above — and a **dependency-ordered research programme** to close them.
- Its acceleration work is a **bitwise-verified equivalence** with measured speedups, making larger experiments affordable.

**May not say:** that SiR is cognitive in general, that it has achieved Level 2, that it reasons generally or remembers like a person, that its interaction is statistically conclusive, that any control has been passed where the record shows otherwise, or that a cost projection is a measured programme speedup.

**Positioning:** *an experimental integrated architecture with demonstrated substrate-level learning, state changes, retrieval-related behaviour and a growing experimental infrastructure — not a proven general cognitive system.* That sentence is defensible in full, and it is the strongest sentence that is true.
