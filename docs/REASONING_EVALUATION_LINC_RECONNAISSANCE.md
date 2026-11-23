# Reasoning evaluation — LINC reconnaissance and the attribution boundary

Status: reconnaissance completed 2026-11-23. No experiment has been run, no dataset has been
downloaded into the project, and no SiR component has been modified. This document records
what the benchmarks actually are, the one hard constraint SiR currently has, and the staged
design that follows from it.

## 1. Provenance (G0)

| item | value |
|---|---|
| repository | `https://github.com/benlipkin/linc` |
| cloned commit | `718dfe8fae342028a837a96096e5e1e412ad4f2e` (2024-01-02) |
| local copy | `C:/Users/user/recon/linc` — **outside** the SiR repository, deliberately |
| paper | *LINC: A Neurosymbolic Approach for Logical Reasoning by Combining Language Models with First-Order Logic Provers*, Olausson, Gu, Lipkin, Zhang, Solar-Lezama, Tenenbaum, Levy; EMNLP 2023; arXiv 2310.15164 |
| paper copy | `C:/Users/user/Downloads/LINC.pdf`, 24 pages; extracted text `C:/Users/user/recon/linc/LINC_paper_text.txt` |
| licence | **no LICENSE file ships with the repo**; `setup.py` declares `license="MIT"`. Recorded as declared-MIT without a shipped licence text; local evaluation use only, no redistribution |
| dependencies of the original harness | torch 1.13.1, transformers 4.28.1, accelerate 0.13.2, datasets 2.6.1, openai 0.27.4, nltk 3.8.1, plus **Prover9** via `nltk.Prover9(10)` (10 s timeout) |
| note | the original harness is an LLM evaluation framework. It is a source of **datasets, protocol and baselines** for us, not a component to adopt |

## 2. What the two suites actually are

Both are open-world-assumption, three-way-label deduction tasks: **True / False / Uncertain**.
A malformed answer is an error, not a wrong label, in the original framework.

### ProofWriter (OWA portion)

| item | value |
|---|---|
| source dataset | HuggingFace `theoxo/proofwriter-deduction-balanced`, `test` split |
| reformatting | `theory` → premises, `question` → conclusion, `answer` → label; punctuation normalised |
| order | shuffled with **seed 7** |
| LINC evaluation subset | **360 samples**, balanced across proof depth **0–5 (50 each)** and across the three labels (**120 each; 20 per depth**) |
| premises per question | ~18.8 on average — far more than the few-shot prompt shows, so it is an out-of-distribution generalization test for the LLM parsers |

### FOLIO

| item | value |
|---|---|
| source dataset | HuggingFace `benlipkin/folio`, `validation` split |
| filtering | 204 samples → **182 evaluated**: 22 have FOL errors, detected by re-verifying every label with Prover9 and dropping failures |
| reformatting | premises and conclusions converted to NLTK FOL form; labels re-derived and checked |
| order | shuffled with **seed 7** |
| premises per question | ~5.3 on average |

### Protocol common to both in the LINC paper

- Eight hand-picked FOLIO **training** examples serve as few-shot context for both suites
  (fixed indices in `eval/base.py`; ProofWriter has no ground-truth FOL, so FOLIO's are used).
- Reported accuracies use **K=10 majority voting**; per-depth ProofWriter accuracies are
  bootstrapped 10-way.
- LINC itself is an **LLM semantic parser + Prover9** pipeline. Its results are therefore,
  in our framing, an *assisted* condition by construction — useful as a comparison point,
  never as evidence about SiR's own reasoning.

## 3. The constraint that shapes everything: SiR has no natural-language front-end

A bounded search of the SiR repository on 2026-11-23 found **no component that maps English
premises into SiR's representations** — no tokenizer, language model, semantic parser or
prior reasoning benchmark harness. SiR's demonstrated competences are in grid-world tasks,
substrate state manipulation and, as of V6, content-sensitive read-back.

Consequently, "evaluate SiR on ProofWriter" cannot honestly mean scoring SiR on raw English
input today. Any design that quietly inserts a language model or Prover9 into the inference
path and then reports the number as SiR's would commit exactly the attribution error the
owner flagged. The evaluation must therefore be built so that **what produced each answer is
visible in the result itself**.

## 4. The attribution boundary (mandatory, applies to every arm)

| condition | what produces the answer | what it may be called |
|---|---|---|
| **SiR-only** | SiR's own mechanisms, given a benchmark-faithful **symbolic** encoding of the problem. No language model and no external prover anywhere in the inference path | evidence about SiR |
| **Assisted** | an explicitly named external component (an LLM parser, and/or Prover9) inside the loop, with its role recorded per answer | evidence about SiR-plus-that-component, never about SiR alone |
| **External baseline** | chance/majority-class, and literature numbers (LINC's GPT-3.5/GPT-4/StarCoder+ results) quoted **as literature**, with their own conditions | context, not a SiR measurement |

Additional rules:

- **Prover9 may validate an encoder's labels** (does our symbolic encoding of a sample still
  entail what the dataset says it entails?) but **must never decide an answer in the
  SiR-only arm**. Those are different uses and they are recorded separately.
- Every produced answer carries a provenance field naming the mechanism that produced it.
- No external library's outputs may be substituted into SiR benchmark receipts.

## 5. Staged design, with exit conditions

**R0 — dataset and environment provenance.** An isolated venv (the project interpreter is
untouched), pinned `datasets`/`nltk`, Prover9 installed and its version recorded; both
datasets pulled with their HuggingFace revisions and content digests recorded; the LINC
filtering reproduced (182 FOLIO samples; the seed-7 shuffles; the depth/label balance of the
360-sample ProofWriter subset). *Exit:* counts and label distributions match the paper, and
every sample's label re-verifies under Prover9 where FOL is available.

**R1 — benchmark-faithful symbolic encoding, validated.** A deterministic encoder from each
sample to a symbolic problem SiR can consume, with a digest over the encoder and the encoded
samples. *Exit:* on FOLIO, where ground-truth FOL exists, the encoder's encoding preserves
the Prover9-verified label on every one of the 182 samples; on ProofWriter, the encoding is
checked against the dataset's own answers, with any mismatch reported as an encoder defect,
not a SiR result.

**R2 — SiR-only capability probe at shallow depth (preregistered).** Depth 0 and depth 1
first, with machine-verifiable answers and chance and majority baselines computed on the same
samples. *Exit:* a preregistered accuracy statement with its interval, or a clearly reported
inability of the current mechanisms to express the task. **This is a capability probe, not a
leaderboard score**, and an all-chance outcome will be read as a task-feasibility finding
about the current encoding, not as a null result about SiR's reasoning.

**R3 — the ProofWriter depth ladder.** Depths 0–5 with the balanced 50-per-depth protocol,
reported per depth with intervals, against the same baselines.

**R4 — FOLIO.** The 182 verified samples, three-way labels, with Uncertain treated as a
first-class answer rather than a failure to answer.

**R5 — assisted and external comparison, separately labelled.** Only after SiR-only numbers
exist. An assisted arm may then be added if the owner approves the front-end, and LINC's
published numbers may be placed beside ours as literature context.

No stage begins before the previous stage's exit condition is met and recorded.

## 6. Decisions that belong to the owner, not to the implementer

1. Whether an **assisted** front-end may be built at all, and if so which external components
   are permitted in it. The SiR-only work in R0–R4 does not depend on this answer.
2. Whether the early probes should use the exact LINC 360-sample subset or a preregistered
   subset of it, and how many replicates per cell are wanted for the shallow probe.
3. What counts as success for the programme at R2 — a threshold to beat, or an honest
   feasibility statement either way. Our recommendation: the latter, fixed before the run.

## 7. Explicit non-goals for this phase

No modification of ALS, Icarus or the hybrid prototype during reconnaissance; no re-opening
of V6 or of the validation architecture; no leaderboard claim from an assisted arm; no new
component adopted into the production path without its own adoption decision.


---

## Addendum: R0 completed (2026-11-23) — measured, not assumed

An isolated environment was built at `C:/Users/user/recon/venv-linc` (CPython 3.11.9,
created with `uv venv --python 3.11`; packages installed with `uv pip` because the venv
carries no pip). The project interpreter was not touched. All artefacts live under
`C:/Users/user/recon`, outside the SiR repository.

**ProofWriter.** `theoxo/proofwriter-deduction-balanced` **is already the LINC evaluation
subset**: 360 test rows, exactly **120 True / 120 False / 120 Uncertain**, and **60 rows at
each depth 0–5 with 20 of each label at each depth**. The depth field is `QDep`. There is
therefore no sampling step to reproduce; the dataset is the subset.

*One correction to the paper's wording.* Section 3 describes the subset as "depth 0-5; 50
samples each", which is inconsistent with its own 360 total and with the 20-per-label-per-
depth figure it gives in the same paragraph. The dataset settles it: **60 per depth**
(6 × 60 = 360, and 3 labels × 20 × 6 depths = 360). We follow the dataset.

**FOLIO.** The exact 182-sample evaluation set was reconstructed **without Prover9**, from
Appendix C of the paper, which names the 22 excluded samples: unbalanced parentheses at lines
3, 109, 110, 111; label/FOL disagreement at 6, 28, 30, 48, 113, 115, 139, 140; premise/FOL
count mismatch at 10, 11, 12, 88, 106, 107, 108, 174, 175, 176. **The paper's sample numbers
are 1-based line indices** — verified because that convention reproduces all 10 count
mismatches and all 4 parenthesis defects, while the 0-based reading reproduces only 6 and 2.
After excluding those 22 lines, **no retained sample has unbalanced parentheses or a
premise/FOL count mismatch**. The kept 182 carry 65 Uncertain / 63 True / 54 False.

**Prover9 is not installed.** `nltk.Prover9` constructs, but any proof attempt raises
`LookupError` (no executable found). This did not block the FOLIO reconstruction, which was
verified by the stated defect properties instead. It **does** block independent re-derivation
of FOLIO labels from their FOL, and any LINC-style assisted arm; it is recorded as an open
environment dependency for R1 and R5, not worked around silently.

**Artefacts** (all in `C:/Users/user/recon/data/`):

| file | contents | sha256 (first 16) |
|---|---|---|
| `proofwriter_eval_360.jsonl` | the 360 evaluation samples, with `id`, premises, conclusion, label, `depth` | `a1a43e17742ebeb2` |
| `proofwriter_depth0.jsonl` | 60 rows, 20 per label — the R2 shallow-probe input | `197cf5085ea90f2b` |
| `proofwriter_depth1.jsonl` | 60 rows, 20 per label — the R2 shallow-probe input | `bcb984019038be4c` |
| `folio_eval_182.jsonl` | the exact 182-sample set, with source line numbers and FOL | `444d6305acfb74ba` |
| `proofwriter_test.jsonl`, `folio_validation.jsonl` | the unfiltered raw dumps, kept for provenance | in `R0_provenance.json` |
| `R0_provenance.json` | environment, columns, counts, digests | — |

**R0 exit condition:** dataset counts, depth and label balances match the evaluation design
and are written to disk with digests — **met**. The one deferred item is Prover9-based label
re-derivation (R0b), which is an environment installation task, not a scientific blocker for
the SiR-only ProofWriter probe, whose labels come with the dataset.
