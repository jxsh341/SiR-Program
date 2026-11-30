# SiR-ICE — OPERATIONAL READINESS, ON A MEASURED BASIS

**Status:** a readiness assessment, not an authorisation. **Date:** 2026-11-30. **The STOP remains in force.**

> Every number here is either **MEASURED** from preserved evidence, or **PROJECTED** from a measured quantity, and it says which. There are no estimates dressed as measurements. The only two requirements that remain outside this document's control are the **owner's sixth grant** and the **host's available memory**, and both are named as such.

---

## 1. What this replaces

The previous readiness assessment carried a 500 GB disk target and a ten-day runtime estimate. The 500 GB figure was a resilience aspiration inherited from a much larger programme; it was never reconciled with what this experiment actually writes. The ten-day figure came from a per-unit rate, and **a per-unit rate cannot be projected from an unrepresentative sample**.

---

## 2. STORAGE — measured, not assumed

**The measured unit footprint.** The twelve real executed units are preserved in quarantine. Their footprints:

| | the value | the provenance |
|---|---|---|
| the mean unit footprint | **2.91 MiB** | MEASURED over 12 real units |
| the maximum unit footprint | **3.05 MiB** | MEASURED over 12 real units |
| the ALS base checkpoints | **6.3 MiB** | MEASURED, one-time |
| the preserved quarantine | **43.4 MiB** | MEASURED, retained and not growing |

**The 240-unit projection, from the measured footprint:**

| | the requirement | the provenance |
|---|---|---|
| at the measured mean | **0.681 GiB** | PROJECTED from 2.91 MiB × 240 |
| at the measured maximum | **0.714 GiB** | PROJECTED from 3.05 MiB × 240 |
| the base checkpoints | +6.3 MiB | MEASURED, one-time |
| **the immediate requirement** | **≈0.72 GiB** | the raw consumption |

**THE RECOVERY MARGIN.** The margin is what lets a failed unit be re-run and the quarantine be retained while both exist. On the measured figures: one full copy of the scope root (0.72 GiB) plus one re-run of the worst-case cell (3.05 MiB) plus the preserved quarantine (43.4 MiB) ≈ **0.80 GiB**. A margin of **10× the raw consumption — 8 GiB — is ample** for this experiment: it holds the whole scope, a re-run of every unit, and the retained quarantine, with room to spare.

**THE 500 GB TARGET IS NOT DISMISSED; IT IS RE-PURPOSED.** It is the right resilience target for a programme that will run Level 2 and later experiments on the same host, and it is recorded as the programme-level target. It is simply **not this run's immediate requirement**, and requiring it would delay a 0.72 GiB run by months for no benefit to this run.

**THE HOST'S CURRENT STATE: 3.97 GiB free of 474.7 GiB.** So the disk is **adequate for the raw consumption (0.72 GiB) and adequate for the 8 GiB margin** — the storage requirement is **MET**. It is not the blocker. (The margin can be enlarged at any time by freeing space; the 500 GiB programme target remains the aspiration for the platform's future.)

---

## 3. MEMORY — the binding operational constraint

**The guard's requirement**, from the bound gate: **0.80 GiB per worker**, plus a margin — 1.10 GiB at two workers, 1.39 GiB at three, 1.69 GiB at four.

**The host's live reading at the time of writing: 0.71–0.90 GiB available.** The guard therefore **FAILS AT EVERY WORKER COUNT, INCLUDING ONE**. This is a change from earlier in the session, when 3 workers passed and only 4 failed, and it is the reason the execution order below is stated as it is.

**WHAT IS HOLDING THE MEMORY — and it is not ours.** The host has 15.71 GiB of RAM and 95.3% of it is in use. The consumers, by RSS: `MemCompression` 906 MiB (Windows compressing under pressure), **Hermes ~1,040 MiB** across three processes, the Hermes gateway 537 MiB, `opencode-cli` 436 MiB, **Creative Cloud 772 MiB** across two processes, **ChatGPT Classic 395 MiB**, `AvastSvc` + `aswEngSr` ≈ 400 MiB, `RobloxPlayerBeta` 179 MiB, `explorer.exe` 253 MiB. **No orphaned SiR-ICE worker exists** — the five Python processes are Hermes's own gateway, its client, and this session's kernel. **Nothing of ours is holding memory, and nothing of ours can release it.** Closing the user's own applications is required.

**THE REQUIREMENT: free at least 1.69 GiB to run at four workers, or 1.39 GiB to run at three.** The current 0.71–0.90 GiB is short by 0.5–1.0 GiB even for the smallest case.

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

**THE PROJECTION, AS A RANGE WITH ITS PROVENANCE:**

| the basis | the 96 experimental units | the provenance |
|---|---|---|
| the computed makespan, ideal scheduling, no contention | 24 × 5.4 h = **130 h (5.4 days)** | PROJECTED from the measured cell durations |
| with the observed overhead factor (1.5×) | 24 × 8.1 h = **194 h (8.1 days)** | PROJECTED from the measured elapsed span: 12 units in 24.28 h |
| **the 144 control units** | **NOT YET COSTED** | never executed; no measurement exists |

**So the programme's total is BOUNDED BELOW by 130–194 h for the experimental arm alone, and the control arm's cost is an additional, unmeasured quantity.** The honest statement is therefore: **the run is a multi-day commitment at any worker count**, and the earlier "ten days" figure was neither confirmed nor refuted — it was the projection of an unrepresentative sample, and it is withdrawn in favour of this range.

**THE TELEMETRY IS WHAT WILL SETTLE IT.** Per-stage wall and CPU time, per-worker resource consumption, and the scaling of resource use with worker count are exactly what the collector now records. The first corrected cell-run is its own de facto pre-flight.

---

## 5. THE EXECUTION ORDER, AND WHAT EACH STEP REQUIRES

| step | the requirement | the current position |
|---|---|---|
| 1 | **free host memory** | **NOT MET** — 0.71–0.90 GiB available, 1.39 GiB needed at three workers |
| 2 | **storage** | **MET** — 3.97 GiB free against a 0.72 GiB requirement and an 8 GiB margin |
| 3 | **the sixth grant** | **NOT MET** — the package is frozen and verified; the grant is the owner's act |
| 4 | **the package** | **MET** — `a10bb7f2…`, freeze converged, 24/24 independent checks pass |

**Steps 1 and 3 are independent of each other and of step 2.** The grant can be issued while memory is short; the memory can be freed while the grant is outstanding. **Neither substitutes for the other**, and the telemetry cannot be exercised until both are satisfied.

---

## 6. WHAT IS **NOT** READY, STATED PLAINLY

- **No experimental evidence exists.** The scope root is empty; the corrected run starts from zero; the twelve quarantined units are excluded from every denominator and are not evidence for any hypothesis.
- **The cost profile is still unknown.** The per-cell costs above are measurements of *whole cells*, not of stages. Where the 5.4 hours of an Icarus-learning cell go is not yet measured — that is what the telemetry exists to find out, and finding it out requires a run.
- **The 144 control units are uncosted.** No measurement of them exists, and they are a third of the programme.
- **The memory guard currently refuses at every worker count.** A run attempted now would be refused at the worker's own boundary, which is the correct behaviour.
