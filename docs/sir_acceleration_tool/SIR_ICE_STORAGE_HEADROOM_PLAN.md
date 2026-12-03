# THE STORAGE HEADROOM PLAN: WHAT CAN BE RECLAIMED, WHAT MUST NOT BE, AND WHAT THE RUN NEEDS

**Date:** 2026-12-03
**The kind of evidence this is:** ENGINEERING EVIDENCE. **This plan proposes; it does not delete.** Every reclaim action below requires the owner's decision, and nothing here has been removed.
**The scope:** the C: volume, which is **98.0% full**.

---

## 1. THE SITUATION IN ONE LINE

**9.48 GiB free of 474.7 GiB (2.0% free).** The requirement-derived margin for the run is **+7.86 GiB** and is met, but the 10× infrastructure policy margin is **not** met, and the headroom is thin enough that a single large allocation could stop the run.

**The first and most important finding: the run's own storage demand is negligible.** The 240-unit scope will consume **0.78 GiB** in total — 3.3 MiB per cell-run. **The disk pressure on this host has nothing to do with the experiment**, and no amount of acceleration or scheduling changes it.

---

## 2. WHAT THE RUN ACTUALLY NEEDS — COMPUTED IN CODE

| the item | the value |
|---|---|
| the measured per-unit size | **3.3 MiB** |
| the scope now (62 units) | 0.202 GiB |
| **the projected scope at 240 units** | **0.78 GiB** |
| the remaining units | 178 |
| the requirement (a worst-case rerun + the 10% overhead) | **1.218 GiB** |
| the free space | 9.48 GiB |
| **the requirement-derived margin** | **+7.86 GiB — MET** |
| **the 10× policy margin** (12.18 GiB required) | **NOT MET** |

**THE TWO MARGINS ARE SEPARATE AND STAY SEPARATE.** The 1.218 GiB requirement is derived from the actual execution scope — the remaining units, a worst-case rerun, and the overhead. The 10× figure is a separate infrastructure resilience target. **Reclaiming 5.87 GiB of safe caches would take the free space to ~15.4 GiB and bring the 10× policy margin within reach** — the requirement-derived margin is not the binding constraint and never was.

---

## 3. THE RECLAIMABLE CANDIDATES, MEASURED

### 3.1 SAFE — no decision needed beyond the owner's nod (5.87 GiB)

| the item | the size | what it is |
|---|---|---|
| **the pip cache** | **4.61 GiB** | downloaded wheels — redownloadable, and this host's pip cache is the single largest safe item |
| **the uv cache** | **0.77 GiB** | the same, for the uv installer |
| the crash dumps | 0.17 GiB | diagnostic dumps from past crashes |
| the Hermes scratch | 0.19 GiB | the agent's own scratch — it prunes entries idle for 24 h by itself |
| the user Temp | 0.12 GiB | stale temp files |
| the Windows Temp | 0.00 GiB | already empty |

**Every one of these is either a cache that redownloads itself or a diagnostic artefact with no evidential value.** **None is part of the execution's evidence, and none is a bound file.**

### 3.2 NEEDS THE OWNER'S DECISION — potentially far larger (59.19 GiB measured)

| the item | the size | the question for the owner |
|---|---|---|
| **the Kali VirtualBox image** | **29.57 GiB** | `Downloads\kali-linux-2025.2-virtualbox-amd64` — **an install image, not an installed VM.** If Kali is not being used, this is the single biggest reclaim on the machine and it is a download, not a working environment. |
| the XboxGames folder | 9.99 GiB | installed games — reclaimable via the Xbox app, **not** by deleting files |
| the Asphalt 9 package | 9.55 GiB | a packaged app in `WindowsApps` — **must be removed through the Xbox/Microsoft app, not by deleting the folder** (the ACLs forbid it) |
| the Drivers folder | 4.59 GiB | OEM driver installers — usually safe once the machine is stable, but they are the recovery path if a driver fails |
| the Cymatics sample pack | 3.02 GiB | a creative asset, not a build artefact |
| the flutter SDK (at the volume root) | 2.47 GiB | a toolchain — reclaimable if Flutter work is done |
| the Downloads' media | ~6.94 GiB in 1,608 files | the videos and project files |

---

## 4. THE ~350 GiB THAT IS NOT ATTRIBUTED — AND WHY THAT MATTERS

**The measured trees account for ~113 GiB. The volume reports 465 GiB used. The difference is ~350 GiB.**

**The likely explanation is the System Volume Information (the restore points), which needs elevation to measure.** The evidence:

- `vssadmin list shadowstorage` returns **"You don't have the correct permissions"** — the tool that would answer this question exactly is available and refused.
- `fsutil volume diskfree C:` returns **"Access is denied."**
- `C:\System Volume Information` is **permission denied** on access.
- The Windows component store (`WinSxS`) is hardlinked, so a naive scan double-counts it — **but it cannot account for 350 GiB** on a machine with a 474 GiB volume.

**This is the single most important thing in the plan, and it is a question for the owner to answer with an elevated shell:**

```
vssadmin list shadowstorage
vssadmin list shadows
```

**If the restore points hold ~350 GiB, deleting the older ones is by far the largest reclaim available** — and it is also the most consequential, because restore points are the machine's rollback safety net. **The decision is the owner's; this plan identifies the lever, it does not pull it.**

**This also explains something the owner observed:** "I've cleared up 4 GB of storage" earlier, and "I've freed up as much memory as I can" — the drive has been at ~98% throughout, so those reclaim actions were returning a few GiB into a 9 GiB hole.

---

## 5. THE RECOMMENDED ORDER

**STEP 1 — the safe reclaim, now (5.87 GiB).** The pip and uv caches, the crash dumps, the stale temp files. This brings the free space to roughly **15.4 GiB** and **brings the 10× policy margin within reach** for the run's actual requirement.

**STEP 2 — answer the restore-point question (potentially ~350 GiB).** One elevated command answers it. If the answer is yes, the owner's decision is about how much rollback safety to keep — a far better trade than deleting a Kali image.

**STEP 3 — the Kali install image (29.57 GiB).** If Kali is not in use, this is a download rather than an environment, and it is the largest single item under the user's control.

**STEP 4 — the games, through their own apps (19.5 GiB).** The Xbox app and the Microsoft Store, not the filesystem.

**WHAT MUST NOT BE TOUCHED:**

- **`C:\Users\user\SIR program\results\`** — the execution's evidence. It is 0.202 GiB and **costs nothing**; deleting it would destroy the run's record for no space gain.
- **The bound files** — their digests are in the seal.
- **`C:\Users\user\AppData\Local\hermes\`** beyond the scratch directory — the Hermes runtime and its cron jobs.
- **The `C:\Drivers` folder before the machine is confirmed stable** — it is the recovery path.
- **Anything under `C:\Program Files\WindowsApps`** by direct deletion — the ACLs forbid it and the packages must be removed through their apps.

---

## 6. WHAT THIS PLAN DOES NOT DO

- **It does not reclaim anything.** Every action is proposed. **The reclaim is the owner's to authorise.**
- **It does not attribute the ~350 GiB.** It identifies where the answer is (the System Volume Information) and the exact command that returns it, and it says plainly that the measurement requires elevation.
- **It does not change the run's requirement.** The requirement-derived margin is met and is unaffected by anything here — the run needs 0.78 GiB in total, and the disk's fullness is a host condition, not a run condition.
