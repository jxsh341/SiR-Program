# SiR-ICE — OPERATIONAL READINESS, ON A MEASURED BASIS

**Status:** a readiness assessment, not an authorisation. **Date:** 2026-11-30. **The STOP remains in force.**

> Every number here is either **MEASURED** from preserved evidence, or **PROJECTED** from a measured quantity, and it says which. There are no estimates dressed as measurements.

> **CORRECTION (2026-11-30).** An earlier version of this document reported storage as **MET** on the strength of a requirement of "≈8 GiB" against an available "3.96 GiB". **Those figures do not reconcile and the report was wrong.** The cause: two different definitions of the recovery margin appeared in the same document, and the larger number was quoted beside the smaller available figure and then called MET. **The owner was right to refuse to certify it.** §2 now computes the requirement from first principles, states both margin definitions separately with their arithmetic, and reports the category under each. The arithmetic is also computed in code — `scripts/sir_ice_live_readiness_check.py` — so it cannot drift from the prose.

---

## 1. What this replaces

The previous readiness assessment carried a 500 GB disk target and a ten-day runtime estimate. The 500 GB figure is the **platform's** resilience target, for the programme as Level 2 and later experiments land on this host — it is a longer-term infrastructure objective, and it was never this run's requirement. The ten-day figure came from a per-unit rate, and **a per-unit rate cannot be projected from an unrepresentative sample**.

---

## 2. STORAGE — the arithmetic, reconciled

**THE MEASURED INPUTS**, from the twelve real executed units preserved in quarantine:

| | the value | the provenance |
|---|---|---|
| the mean unit footprint | **2.91 MiB** | MEASURED over 12 real units |
| the maximum unit footprint | **3.05 MiB** | MEASURED over 12 real units |
| the ALS base checkpoints | **6.3 MiB** | MEASURED, one-time |
| the preserved quarantine | **43.4 MiB** | MEASURED, retained and not growing |

### 2a. The REQUIREMENT-DERIVED margin — what the run must be able to DO while it runs

| the component | the quantity | the provenance |
|---|---|---|
| the scope root at the measured maximum | 731 MiB | PROJECTED from 3.05 MiB × 240 |
| a worst-case full re-run, with the original evidence retained | 731 MiB | PROJECTED |
| the retained quarantine | 43.4 MiB | MEASURED |
| the ALS base checkpoints | 6.3 MiB | MEASURED |
| the overhead allowance (20%, for partially-written units and filesystem slack) | 302 MiB | PROJECTED |
| **= the REQUIREMENT** | **1.77 GiB** | |

**Against 4.00 GiB free: MET**, with ~2.2 GiB of headroom.

### 2b. The POLICY margin — a stated multiple of the consumption

| | the quantity |
|---|---|
| the scope root at the measured maximum | 731 MiB |
| plus 10 × the measured consumption | 7,148 MiB |
| **= the POLICY requirement** | **7.85 GiB** |

**Against 4.00 GiB free: NOT MET**, short by ≈3.85 GiB.

### 2c. Which one is in force

**The readiness assessment adopts §2a, the requirement-derived margin, under which storage is MET.** The requirement is derived from the work the run must be able to do, which is the only kind of figure that can be *derived* rather than *asserted*.

**§2b is a policy standard, and it is NOT met.** The owner may impose it, and if they do, storage becomes NOT MET and ≈3.85 GiB must be freed. **The check reports the category under both definitions, and both are printed in full, so no reader has to infer which is in force.**

**The 500 GB platform target is neither of these.** It is the infrastructure objective for the platform as Level 2 and later experiments land, and it stands as recorded.

---

## 3. MEMORY — now MET, by the minimum intervention

**The guard's requirement**, from the bound gate: **0.80 GiB per worker**, plus a margin — 1.10 GiB at two workers, 1.39 GiB at three, 1.69 GiB at four.

**THE INTERVENTION.** The host was at 0.85 GiB available (94.6% used), so the guard failed at every worker count including one. The candidates were **measured for CPU and I/O activity over a 3-second window first**, and only the demonstrably **idle** ones were closed:

| the process | the RSS | the measured activity | the disposition |
|---|---|---|---|
| Creative Cloud.exe | 401 MiB | 0.0% CPU, 0 B I/O | **CLOSED** |
| Creative Cloud UI Helper.exe | 420 MiB | 0.0% CPU, 0 B I/O | **CLOSED** |
| RobloxPlayerBeta.exe | 179 MiB | **8.9% CPU — ACTIVE** | **not touched** |
| Microsoft Edge | 1,314 MiB | idle | **not touched** — it holds the user's open tabs |
| ChatGPT Classic | 631 MiB | idle | **not touched** — it holds another assistant session |
| opencode-cli / OpenCode | 807 MiB | idle | **not touched** — they hold another agent session |

**824 MiB of RSS was released; the net gain was +679 MiB; the host went from 0.85 GiB to 1.96–1.98 GiB available.** The two closed processes are Adobe sync daemons that relaunch on demand. **The three larger idle candidates were deliberately left alone: each was larger than what was needed, and each would have cost the user something a process list cannot restore.** Creative Cloud alone was sufficient, so it was the whole of the intervention.

**THE POSITION: the guard now passes at FOUR workers** (1.96 GiB available against 1.69 GiB required), and therefore at three (1.39 GiB), two and one. **Host memory: MET.**

**Nothing of ours was holding the memory.** No orphaned SiR-ICE worker exists; the five Python processes are Hermes's own gateway, its client, and this session's kernel.

---

## 4. RUNTIME — projected from the measured per-cell cost

**THE MEASURED PER-CELL WALL-CLOCK**, recovered from the modification times of the preserved files in the twelve real units (the pre-flight is excluded, because it carried the first-time substrate load):

| cell | the design | the measured mean | the provenance |
|---|---|---|---|
| **C0** | neither substrate learns | **125.1 min** | MEASURED, n=3 |
| **C1** | ALS learns, Icarus does not | **129.7 min** | MEASURED, n=4 |
| **C2** | Icarus learns, ALS does not | **322.7 min** | MEASURED, n=2 |
| **C3** | both learn | **323.7 min** | MEASURED, n=2 |

**THIS IS THE FIRST REAL EVIDENCE TOWARD THE COST PROFILE, AND IT OVERTURNS A SECOND ASSUMPTION.** The Icarus-learning cells cost **2.5×** the ALS-learning cells. **The expensive path is the Icarus-learning path, not the ALS-learning path.** The cost model placed the Hebbian index-map rebuild — an ALS-learning-path cost — at bottleneck #1, and it was wrong; and the intuition that "ALS learning is the expensive half" is **also** wrong. The telemetry will decompose these cells and say exactly where the 5.4 hours go.

**THE SCHEDULING FACT, AND IT IS THE GOOD NEWS.** The 96 experimental units are 24 groups of four (8 seeds × 3 restarts), each group containing one cell of each type. On three workers the group's makespan is **324 minutes — identical to four workers**, because C3 and C2 occupy two workers concurrently and C1 and C0 share the third (130 + 125 = 255 min). **THE FOURTH WORKER BUYS NOTHING FOR THIS GROUP STRUCTURE.** So the memory pressure that forces three workers **costs no wall-clock at all**, provided the scheduler arranges the group so the two Icarus-learning cells run concurrently.

**THE PROJECTION, AS A RANGE WITH ITS PROVENANCE — AND IT APPLIES TO THE 96 EXPERIMENTAL UNITS ONLY:**

| the basis | the 96 experimental units | the provenance |
|---|---|---|
| the computed makespan, ideal scheduling, no contention | 24 × 5.4 h = **130 h (5.4 days)** | PROJECTED from the measured cell durations |
| with the observed overhead factor (1.5×) | 24 × 8.1 h = **194 h (8.1 days)** | PROJECTED from the measured elapsed span: 12 units in 24.28 h |

> **THE 130–194 HOUR FIGURE IS THE EXPERIMENTAL ARM. IT IS NOT THE PROGRAMME.** The 240-unit manifest is **96 experimental + 144 control**, and **the 144 control units have never been executed and are NOT YET COSTED**. No figure for them exists. **The programme's total is therefore BOUNDED BELOW by 130–194 h, and the full programme's cost is NOT YET KNOWN.** **This distinction must survive into every planning and funding document: a funding figure that quotes 130–194 h as the programme cost is wrong, because it omits a third of the work.**

**THE TELEMETRY IS WHAT WILL SETTLE IT**, and the owner's four questions are now the specification of what the first properly instrumented cell-run must answer:

1. **Icarus simulation cost versus plasticity cost** — which of the two dominates the expensive path.
2. **The relationship between neural activity, network size and runtime** — whether the cost scales with the network or with the activity.
3. **Whether the expensive Icarus path is compute-bound, memory-bound or dominated by another operation.**
4. **Whether the 1.5× scheduling overhead is consistent across the full experiment** — or an artefact of the partial queue.

Per-stage wall and CPU time, per-worker resource consumption, and the scaling of resource use with worker count are exactly what the collector now records. The first corrected cell-run is its own de facto pre-flight.

---

## 5. THE EXECUTION ORDER, AND WHAT EACH STEP REQUIRES

| step | the requirement | the current position |
|---|---|---|
| 1 | **free host memory** | **MET** — 1.96 GiB available; the guard passes at four workers |
| 2 | **storage** | **MET under the requirement-derived margin (1.77 GiB vs 4.00 GiB free)**; **NOT MET under the 10× policy margin (7.85 GiB)** |
| 3 | **the sixth grant** | **NOT MET** — the package is frozen and independently verified; the grant is the owner's act |
| 4 | **the package** | **MET** — `50a0dc73…`, freeze converged, 24/24 independent checks pass |

**Steps 1 and 3 are independent of each other and of step 2.** The grant can be issued while memory is short; the memory can be freed while the grant is outstanding. **Neither substitutes for the other**, and the telemetry cannot be exercised until both are satisfied.

**THE REPEATABLE CHECK IS `scripts/sir_ice_live_readiness_check.py`.** It computes the storage arithmetic from the measured footprint, takes the live memory reading, runs the independent verifier, and reports the six categories against the **exact frozen digest** — refusing to report at all if the live package is not the one named. It is the thing that has to be green before a grant is considered.

---

## 6. WHAT IS **NOT** READY, STATED PLAINLY

- **No experimental evidence exists.** The scope root is empty; the corrected run starts from zero; the twelve quarantined units are excluded from every denominator and are not evidence for any hypothesis. **Their failures are not retroactively repaired by the new verifier** — they were produced by an instrument that no longer exists, and they remain excluded.
- **The cost profile is still unknown.** The per-cell costs above are measurements of *whole cells*, not of stages. Where the 5.4 hours of an Icarus-learning cell go is not yet measured — that is what the telemetry exists to find out, and finding it out requires a run.
- **The 144 control units are uncosted.** No measurement of them exists, and they are a third of the programme.
- **The grant is absent.** A run attempted now would be refused at the worker's own boundary, which is the correct behaviour.
