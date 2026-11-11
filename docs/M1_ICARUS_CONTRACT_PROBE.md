# M1 Icarus Contract Probe — protocol, results and verdict

**Status:** PREREGISTERED (protocol committed before the run) · then RESULTS appended
**Owner:** Hybrid Integration Prototype agent
**Scope:** the REAL Icarus substrate, through the delivered `fly/api.py` v1.1.0

---

## 0. Why this probe exists

The M1 acceptance criteria have passed on the REFERENCE substrate. This probe
asks one bounded question about the real substrate:

> Can the coordinator's associative-memory contract be driven end-to-end on
> Icarus — `acquire` → `present_cue` → a behavioural change measured by
> Icarus's own frozen criterion?

It does **not** ask whether Icarus can perform M1 integrated memory. A
successful probe establishes a *bounded Icarus capability*. Integrated memory
still requires that the association contributes causally to task completion.

## 1. Preregistered configuration

Written and committed before the run. Nothing below was changed after
observing a result.

| item | value | provenance |
|---|---|---|
| substrate | `run-007` snapshot (`connectivity_matrix_signed.npz`) | Icarus `data/processed/neuprint_snapshots/run-007` — the only snapshot containing the cue, sugar and bitter populations **and** MN9_L |
| cue population | GNG521 = bodies `[15957, 16327]` | `src/integration/icarus_real.py: CUE_GRNS`; the cue used by WP2's P2 acquisition |
| cue rate | 200 Hz | Icarus `fly/api.py: acquire()` default |
| drive population | `sugar_R` = 17 bodies | Icarus `data/processed/neuprint_snapshots/wp6c_grn_seeds.json` |
| drive rate | 200 Hz | Icarus `fly/api.py: acquire()` default |
| acquisition trials | 20 | Icarus `fly/api.py: acquire()` default (`n_trials=20`) |
| acquisition seed base | 3 300 000 | Icarus `fly/api.py: acquire()` default (`seed_base=3_300_000`); trial seeds are `seed_base + t` |
| trial duration | 1000 ms | Icarus `fly/api.py: acquire()` default |
| readout neuron | MN9_L = 10331 | the proboscis actuator traced by WP2 |
| retrieval threshold | **41.5 Hz** | `fly/api.py: RETRIEVAL_HZ` — frozen, used across all Phase 4–7 verdicts |
| stability guard | max 150 000 spikes/trial; weight ratio ≤ 5.0; weight floor 0.20 | `fly/plasticity.py: StabilityThresholds` (150 000 = 4× the signed-run maximum) |
| environment | Icarus's own venv (`C:/Users/user/fly-cognition/.venv`, numpy 1.26.4) | the substrate's supported environment; the Hermes venv (numpy 2.x) fails inside `scipy.sparse` under memory pressure |

The stimulus parameters are **Icarus's own defaults for `acquire()`**, not
parameters chosen by Hybrid. Hybrid supplies only *which bodies* are the cue
and the drive.

## 2. Preregistered decision criteria

The probe is a sequence of five measurements. Each is scored independently.

| # | measurement | criterion | failure class if unmet |
|---|---|---|---|
| 1 | **Acquisition** | `acquire()` returns an `id`, a `footprint_sha256`, `n_edges > 0`, and the substrate's `weight_hash` differs from the pre-acquisition `weight_hash` | acquisition failure |
| 2 | **Stability** | no `LifecycleError` is raised by the guard during acquisition or during any probe | stability failure |
| 3 | **Cue-only retrieval** | `present_cue(cue)` returns `readout_hz >= 41.5` (`retrieved == True`) with **no drive stimulus** | retrieval failure |
| 4 | **Behavioural outcome** | `readout_hz(after acquisition) > readout_hz(before acquisition)` | behavioural threshold failure |
| 5 | **Retention** | after 5 intervening **blank** trials (no ports — so no plasticity can fire), the `weight_hash` is unchanged **and** `present_cue` still returns `retrieved == True` | retention failure |

**Verdict rules (preregistered):**

- **PASS** — criteria 1–5 all hold.
- **FAIL** — any criterion fails, classified by the failure class above.
- **INCONCLUSIVE** — the run did not complete (exception outside the guard,
  crash, timeout) or a measurement is missing.

`present_cue` is Icarus's own non-plastic probe (`self.step`, no learning), so
measurement 3 is a cue-only retrieval measurement by construction.

## 3. Sample size — and why this run is n = 1

WP2's P2 confirm (8/8) and P3 (16/16) are Icarus's protocols for *its* tasks;
there is **no preregistration document for this Hybrid contract probe**. The
run that was already underway when the qualification phase opened is a single
repetition (n = 1) with Icarus's default acquisition parameters.

Per the Stage 1 assignment, this document therefore **stops before expanding
the run**. A proposed multi-repetition protocol is in §6 and is **not executed
without review**. No threshold, stimulus parameter or scoring rule is tuned
after observing a result.

## 4. Prior attempts (recorded, not results)

| attempt | configuration | outcome | class |
|---|---|---|---|
| A | cue = the whole `sugar_R` population (17 bodies), no drive | `LifecycleError: stability guard fired: max_spikes_per_trial exceeded: 163356 > 150000` | **stability failure** — the stimulus was outside the characterized envelope (the guard is set at 4× the signed-run maximum) |
| B | cue = `sugar_R` under the Hermes venv (numpy 2.4.3) | `numpy._core._exceptions._ArrayMemoryError: Unable to allocate 2.57 MiB for an array with shape (336245,)` inside `scipy.sparse` | **inconclusive (environment)** — a numpy/scipy version interaction in the Hybrid venv, not a substrate result; rerun in Icarus's own venv |
| C | corrected configuration (§1) | see §5 | see §5 |

Attempt A is the reason the cue is the characterized GNG521 population and the
sugar population is the **drive**: the stimulus was brought back inside the
characterized operating point rather than broadened.

## 5. Results

**Run:** `python -m src.m1.real_probe` in Icarus's own venv
(`C:/Users/user/fly-cognition/.venv`, numpy 1.26.4), after the preregistration
commit `7d4541b`. n = 1 repetition, elapsed 274.8 s.
Artefacts: `prototypes/results/m1_real_icarus_probe.json`,
`prototypes/results/m1_real_icarus_probe.log`.

| measurement | value |
|---|---|
| pre-acquisition cue-only readout | **0.0 Hz** |
| acquisition | `assoc_43313db60de5`, footprint sha256 registered, **25 edges**, weight hash changed |
| post-acquisition cue-only readout | **83.0 Hz**, `retrieved=True` (threshold 41.5 Hz) |
| 5 blank (no-port) trials | weight hash **unchanged**; readout still **83.0 Hz**, `retrieved=True` |
| stability guard | never fired |

| criterion | met |
|---|---|
| 1 acquisition | yes (id + footprint + n_edges=25 + weight hash moved) |
| 2 stability | yes |
| 3 cue-only retrieval | yes (83.0 ≥ 41.5 Hz, no drive stimulus) |
| 4 behavioural change | yes (83.0 > 0.0) |
| 5 retention | yes (retrieval held at 83.0 Hz; weights unchanged across the blank trials) |

**VERDICT: PASS** — n = 1.

**What this establishes (bounded):** the delivered v1.1.0 contract works
end-to-end on the real substrate for the characterized cue — acquire registers
a 25-edge footprint, cue-only presentation drives the frozen MN9_L readout from
0.0 to 83.0 Hz (2× the 41.5 Hz threshold), and the association survives five
intervening no-stimulus trials with the weight matrix bit-identical.

**What this does NOT establish:** integrated M1 memory; learnability of
arbitrary task symbols as cues; retention beyond the 5 blank trials; any ALS
contribution; any multi-repetition rate claim (n = 1, and the n = 8 protocol in
§6 is proposed for review, not executed).

## 6. Proposed multi-repetition protocol — FOR REVIEW, NOT EXECUTED

**Objective.** Estimate the rate at which the contract probe succeeds on the
real substrate, with an interval that is honest about a bounded capability.

**Design.** n = 8 independent repetitions. Each repetition builds a **fresh**
substrate from the `run-007` snapshot (no weight carry-over between
repetitions) and runs §2's five measurements with acquisition seed base
`3_300_000 + k × 10_000` for repetition `k = 0..7` (so the trial seeds never
repeat across repetitions).

**Decision rule.** A criterion is *supported* if it holds in ≥ 7/8 repetitions
(the convention WP2's P2 confirm used: 8/8 required, and 7/8 would be
reported as partial). The probe is *supported* only if criteria 1–5 hold in
≥ 7/8 repetitions; otherwise it is reported as FAIL with the per-criterion
counts, and as INCONCLUSIVE if any repetition is incomplete.

**Cost.** Each repetition is ≈ 25 trials × ≈ 90 s of simulation. n = 8 is
≈ 5 h of background compute. It should be run as a background job, not
inline.

**Why this is proposed and not run.** The Stage 1 assignment states: if the
experiment does not have a preregistered sample size or sufficiently explicit
decision criteria, stop before expanding the run and produce a proposed
protocol for review. No sample size for this probe existed; one is proposed
here, for the coordinator of the project to approve or amend.

## 7. Artefacts

| artefact | path |
|---|---|
| machine-readable result | `prototypes/results/m1_real_icarus_probe.json` |
| run log | `prototypes/results/m1_real_icarus_probe.log` |
| probe code | `src/m1/real_probe.py` |
| port code | `src/m1/real_icarus.py` |

## 8. What this probe cannot establish

- It cannot establish **integrated M1 memory**: that needs the association to
  contribute causally to task completion (criterion A on the real substrate).
- It cannot establish that **arbitrary task content** can be encoded as a
  neural cue. The cue here is a fixed, characterized population. The
  task-level mapping from a grid location to a neural cue population is the
  open scientific question (WP2 P1 NEGATIVE-ACQUISITION, reversal NEGATIVE).
- It cannot establish **retention beyond the 5-trial blank interval** tested,
  or across processes, or across Icarus's own checkpoint/restore boundary.
- It cannot establish that ALS contributes anything. ALS is not involved in
  this probe.
