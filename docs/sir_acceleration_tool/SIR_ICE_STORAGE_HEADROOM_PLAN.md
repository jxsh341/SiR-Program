# THE STORAGE HEADROOM PLAN: WHAT CAN BE RECLAIMED, WHAT MUST NOT BE, AND WHAT THE RUN NEEDS

**Date:** 2026-12-03
**The kind of evidence this is:** ENGINEERING EVIDENCE. **This plan proposes; it does not delete.** Every reclaim action below requires the owner's decision, and nothing here has been removed.
**The scope:** the C: volume, which is **98.0% full**.

---

## 1. THE SITUATION IN ONE LINE

**9.48 GiB free of 474.7 GiB (2.0% free).** The requirement-derived margin for the run is **+7.86 GiB** and is met, but the 10× infrastructure policy margin is **not** met, and the headroom is thin enough that a single large allocation could stop the run.

**The first and most important finding: the run's own storage demand is negligible.** The 240-unit scope will consume **0.78 GiB** in total — 3.3 MiB per cell-run. **The disk pressure on this host has nothing to do with the experiment**, and no amount of acceleration or scheduling changes it.

**And the second: the safe reclaim alone fixes the margin.** Clearing the caches — **uv's 17.56 GiB unpacked-package archive**, the NVIDIA shader cache, the pip and npm caches, a failed model's incomplete downloads, the Ollama updater cache — returns **34.83 GiB**, taking the free space to **~44.4 GiB** and **bringing the 10× policy margin into compliance on its own.** Nothing else needs to be deleted.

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

**THE TWO MARGINS ARE SEPARATE AND STAY SEPARATE.** The 1.218 GiB requirement is derived from the actual execution scope — the remaining units, a worst-case rerun, and the overhead. The 10× figure is a separate infrastructure resilience target. **Reclaiming 34.83 GiB of safe caches takes the free space to ~44.4 GiB and brings the 10× policy margin into COMPLIANCE** — the requirement-derived margin is not the binding constraint and never was.

---

## 3. THE RECLAIMABLE CANDIDATES, MEASURED

### 3.1 SAFE — no decision needed beyond the owner's nod (34.83 GiB)

| the item | the size | what it is |
|---|---|---|
| **the uv cache's `archive-v0`** | **17.56 GiB** | `AppData\Local\uv\cache\archive-v0` — uv's **unpacked-package cache**, the single largest reclaim on the machine. Redownloadable. |
| **the pip cache** | **4.70 GiB** | downloaded wheels — redownloadable |
| **the npm cache** | **3.60 GiB** | `AppData\Local\npm-cache\_cacache` — redownloadable |
| **the HuggingFace INCOMPLETE downloads** | **2.58 GiB** | `models--unsloth--gemma-4-E2B-it-GGUF` — a download that **never finished**. Every byte is `.incomplete`: a partial transfer with no model behind it. |
| **the NVIDIA DXCache** | **2.00 GiB** | the driver's shader cache — regenerated on demand, and it is pure GPU-side scratch |
| **the Ollama updates cache** | **1.82 GiB** | updater packages, redownloadable |
| the pnpm store | 1.42 GiB | `AppData\Local\pnpm\store\v11` — redownloadable |
| the Hermes scratch | 0.19 GiB | the agent's own scratch — it prunes entries idle for 24 h by itself |
| the crash dumps | 0.17 GiB | diagnostic dumps from past crashes |
| the user Temp | 0.12 GiB | stale temp files |
| **the total** | **34.83 GiB** | |

**Every one of these is either a cache that redownloads itself, a partial download of a model that was never obtained, or a diagnostic artefact with no evidential value.** **None is part of the execution's evidence, and none is a bound file.**

**AND THIS ALONE FIXES THE 10× POLICY MARGIN, WITH ROOM TO SPARE.** Reclaiming the 34.83 GiB takes the free space from **9.61 GiB to ~44.4 GiB**, against the **12.18 GiB** the 10× policy margin requires. **No decision about Kali, the games, the drivers or the restore points is needed to bring the run's infrastructure into compliance.**

### 3.1a THE uv CACHE — WHAT MUST **NOT** BE DELETED FROM IT

**The uv cache holds more than a cache, and this was checked rather than assumed.** Its `environments-v2` holds **three managed virtual environments** and its `interpreter-v4` holds **eleven managed Python interpreters**. Both are currently **near-empty** (the interpreters live in `x86_64`), but **they are the registry of what uv has installed** — deleting them would break uv's management of the environments, not merely slow it down.

**THE RECOMMENDED ACTION IS PRECISE, NOT BLANKET:**

```
# SAFE: uv's unpacked-package cache (17.56 GiB)
rm -rf "/c/Users/user/AppData/Local/uv/cache/archive-v0/"*

# SAFE: the other uv download caches
rm -rf "/c/Users/user/AppData/Local/uv/cache/simple-v"*        "/c/Users/user/AppData/Local/uv/cache/wheels-v"*        "/c/Users/user/AppData/Local/uv/cache/sdists-v"*        "/c/Users/user/AppData/Local/uv/cache/git-v"*        "/c/Users/user/AppData/Local/uv/cache/builds-v"*

# MUST NOT BE DELETED:
#   .../uv/cache/environments-v2   (the managed virtual environments)
#   .../uv/cache/interpreter-v4    (the managed Python interpreters)
```

**And the same rule applies inside the Hermes tree.** `AppData\Local\hermes\cache\uv\archive-v0` is **1.40 GiB** and is safe by the same argument, **but `hermes\installs` (1.45 GiB), `hermes\tools` (2.91 GiB), `hermes\hermes-agent` (2.56 GiB) and `hermes\runtimes` (0.50 GiB) are the agent's own runtime and MUST NOT be touched.** The Hermes venv's own `pyvenv.cfg` points at a separate runtime directory (`.hermes-runtime\python\cpython-3.11-...`), so clearing the uv cache does not disturb the interpreter this session is running on — **but that was checked rather than assumed.**

### 3.2 NEEDS THE OWNER'S DECISION — potentially far larger (59.19 GiB measured)

| the item | the size | the question for the owner |
|---|---|---|
| **the Kali VirtualBox image** | **29.57 GiB** | `Downloads\kali-linux-2025.2-virtualbox-amd64` — **an install image, not an installed VM.** If Kali is not being used, this is the single biggest reclaim on the machine and it is a download, not a working environment. |
| the XboxGames folder | 9.99 GiB | installed games — reclaimable via the Xbox app, **not** by deleting files |
| the Asphalt 9 package | 9.55 GiB | a packaged app in `WindowsApps` — **must be removed through the Xbox/Microsoft app, not by deleting the folder** (the ACLs forbid it) |
| the `AppData/Local/Programs` tree | 14.01 GiB | installed applications: Ollama 3.29, Python 1.45, LM Studio 1.21, Antigravity IDE 1.03, VS Code 1.00, Opera GX 0.96, and more — **reclaimable by uninstalling, not by deleting** |
| the `AppData/Roaming` tree | 41.60 GiB | application data: **.minecraft 6.45**, MetaQuotes 4.45, Code 3.83, Google 2.66, Tracktion 1.71, kingsoft 1.64, EA 0.75 — **mostly game and app state, reclaimable by uninstalling** |
| the Desktop | 13.80 GiB | including a **Hermes backup from 2026-11-23** (a 0.56 GiB state.db and a 0.57 GiB git pack) and other working files |
| the Drivers folder | 4.59 GiB | OEM driver installers — usually safe once the machine is stable, but they are the recovery path if a driver fails |
| the Cymatics sample pack | 3.02 GiB | a creative asset, not a build artefact |
| the flutter SDK (at the volume root) | 2.47 GiB | a toolchain — reclaimable if Flutter work is done |
| the HuggingFace models (the COMPLETE ones) | 7.32 GiB | Llama-3.2-3B (2.10), Qwen3.5-2B (4.25), all-MiniLM-L6-v2 (0.91) — **redownloadable, but a large re-download** |
| the Downloads' media | ~6.94 GiB in 1,608 files | the videos and project files |
| the .cache tree | 11.20 GiB | the HuggingFace models above plus the caches |

---

## 4. THE ~161 GiB THAT IS NOT ATTRIBUTED — AND WHY THAT MATTERS

**A full `du` sweep of the user's trees accounts for 248 GiB. Adding `C:\Windows` (39.9 GiB, measured properly with PowerShell) and the pagefile (15.6 GiB) brings the accounted total to ~304 GiB. The volume reports 465.1 GiB used. The difference is ~161 GiB.**

**A MEASUREMENT CAVEAT ON THE SWEEP ITSELF, which cuts both ways.** The sweep's `AppData/Local` total of 118.3 GiB includes an entry called **`Application Data`**, which is a **Windows reparse point** that points back at `AppData/Local` itself — so the sweep counted the whole tree through the loop and reported it as a child. The 25 largest genuine children sum to **107.3 GiB**, so the sweep's AppData/Local figure is **inflated by ~11 GiB** and the true unattributed gap is **~173 GiB**, not ~161 GiB. Either way the conclusion is unchanged: **a large quantity sits behind the permission boundary, and the safe reclaim is independent of it.**

**The likely explanation is the System Volume Information (the restore points and shadow copies), which needs elevation to measure. Four independent routes were tried and all four were denied:**

| the route | the result |
|---|---|
| `vssadmin list shadowstorage` | **"You don't have the correct permissions to run this command."** |
| `fsutil volume diskfree C:` | **"Error 5: Access is denied."** |
| `Get-ChildItem C:\System Volume Information` | **"Access to the path is denied."** |
| `Get-ComputerRestorePoint` / `Get-CimInstance Win32_ShadowCopy` | **"Access denied"** / **"Initialization failure"** |
| `DISM /AnalyzeComponentStore` | **"Error: 740 — Elevated permissions are required."** |

**The tool that would answer this exactly is available and refused. This is the owner's to answer with an elevated shell:**

```
vssadmin list shadowstorage
vssadmin list shadows
```

**If the restore points hold ~161 GiB, deleting the older ones is the largest reclaim on the machine** — and it is also the most consequential, because restore points are the machine's rollback safety net. **The plan identifies the lever; it does not pull it.**

**And the honest observation: the safe reclaim alone is sufficient.** §3.1's 34.83 GiB takes the free space to ~44.4 GiB and **brings the 10× policy margin into compliance on its own.** The restore points, the Kali image and the games are all available as additional headroom, but **none of them is needed to make the run's infrastructure compliant.**

**This also explains what the owner observed earlier:** the drive has been at ~98% throughout, so clearing 4 GB was returning a few GiB into a 9 GiB hole. The caches are where the space went, not the experiment.

---

## 5. THE RECOMMENDED ORDER

**STEP 1 — the safe reclaim, now (34.83 GiB).** The **uv cache's unpacked-package archive (17.56 GiB)**, the pip and npm caches, the **incomplete HuggingFace downloads**, the NVIDIA DXCache, the Ollama updates cache, the pnpm store, the crash dumps and the stale temp files. This takes the free space from **9.61 GiB to ~44.4 GiB** and **brings the 10× policy margin into compliance on its own** — which is the whole requirement, and it needs no decision about anything else.

**STEP 2 — answer the restore-point question (potentially ~161 GiB).** One elevated command answers it. If the answer is yes, the owner's decision is about how much rollback safety to keep — a far better trade than deleting a Kali image. **Note that step 1 already satisfies the margin, so step 2 is headroom, not necessity.**

**STEP 3 — the Kali install image (29.57 GiB).** If Kali is not in use, this is a download rather than an environment, and it is the largest single item under the user's control.

**STEP 4 — the games, through their own apps (19.5 GiB).** The Xbox app and the Microsoft Store, not the filesystem.

**THE RECLAIM COMMANDS (for the owner to run, or to authorise):**

```bash
# THE SAFE SET - 34.83 GiB

# uv's unpacked-package cache - the largest single reclaim (17.56 GiB)
rm -rf "/c/Users/user/AppData/Local/uv/cache/archive-v0/"*
rm -rf "/c/Users/user/AppData/Local/uv/cache/simple-v"* \
       "/c/Users/user/AppData/Local/uv/cache/wheels-v"* \
       "/c/Users/user/AppData/Local/uv/cache/sdists-v"* \
       "/c/Users/user/AppData/Local/uv/cache/git-v"* \
       "/c/Users/user/AppData/Local/uv/cache/builds-v"*
# NOT: .../uv/cache/environments-v2  .../uv/cache/interpreter-v4

# the Python package caches
rm -rf "/c/Users/user/AppData/Local/pip/cache/"*
rm -rf "/c/Users/user/AppData/Local/npm-cache/_cacache/"*
rm -rf "/c/Users/user/AppData/Local/pnpm/store/"*

# the failed model download
rm -rf "/c/Users/user/.cache/huggingface/hub/models--unsloth--gemma-4-E2B-it-GGUF/"

# the GPU shader cache and the updater packages
rm -rf "/c/Users/user/AppData/Local/NVIDIA/DXCache/"*
rm -rf "/c/Users/user/AppData/Local/Ollama/updates_v2/"*

# the diagnostics and the stale temp files
rm -rf "/c/Users/user/AppData/Local/CrashDumps/"*
```

**Three cautions on the executable form.**

1. **The HuggingFace path is the INCOMPLETE model only.** The complete models (Llama-3.2-3B 2.10, Qwen3.5-2B 4.25, all-MiniLM 0.91 — **7.32 GiB**) are **not** in this list, because a re-download is real bandwidth and the owner may want them.
2. **The uv cache is not a blanket delete.** `environments-v2` and `interpreter-v4` must survive (§3.1a).
3. **The NVIDIA DXCache regenerates** on the next GPU use, so clearing it buys space that slowly returns — worth doing once, not repeatedly. The uv and pip caches also refill, but far more slowly.

**The correct way to clear the uv cache, if the owner prefers the tool's own command:** `uv cache clean` — it removes the download caches and leaves the managed environments and interpreters alone. **The explicit `rm` lines above are given because they are auditable, and because they name exactly what is removed.**

**WHAT MUST NOT BE TOUCHED:**

- **`C:\Users\user\SIR program\results\`** — the execution's evidence. It is 0.202 GiB and **costs nothing**; deleting it would destroy the run's record for no space gain.
- **The bound files** — their digests are in the seal.
- **`C:\Users\user\AppData\Local\hermes\`** beyond the scratch directory — the Hermes runtime and its cron jobs.
- **The `C:\Drivers` folder before the machine is confirmed stable** — it is the recovery path.
- **Anything under `C:\Program Files\WindowsApps`** by direct deletion — the ACLs forbid it and the packages must be removed through their apps.

---

## 6. WHAT THIS PLAN DOES NOT DO

- **It does not reclaim anything.** Every action is proposed. **The reclaim is the owner's to authorise.**
- **It does not attribute the ~161 GiB.** It identifies where the answer is (the System Volume Information) and the exact command that returns it, and it says plainly that the measurement requires elevation — five separate routes were tried and all five were denied.
- **It does not change the run's requirement.** The requirement-derived margin is met and is unaffected by anything here — the run needs 0.78 GiB in total, and the disk's fullness is a host condition, not a run condition.
