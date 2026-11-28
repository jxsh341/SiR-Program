"""Reverse-apply ONLY the restore() hunk of the git diff to the CURRENT
real_icarus.py and compare the sha256 with the V3 manifest pin. Proves the
V3->V4 delta in that file is exactly the restore() change.
Read-only: operates on SCRATCH copies.
"""
import subprocess, hashlib, re, shutil
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
SCRATCH = Path("C:/Users/user/AppData/Local/hermes/cache/scratch/v4review/rev")
SCRATCH.mkdir(parents=True, exist_ok=True)
def sha(b): return hashlib.sha256(b).hexdigest()

m3 = __import__("json").loads((REPO/"results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json").read_text())
PIN = m3["pinned_file_sha256"]["src/m1/real_icarus.py"]
cur_bytes = (REPO/"src/m1/real_icarus.py").read_bytes()

# 1. get the git diff
d = subprocess.run(["git","diff","--","src/m1/real_icarus.py"], cwd=str(REPO),
                   capture_output=True, text=True).stdout
# 2. split into hunks; keep ONLY the first hunk (restore())
parts = re.split(r'(?m)^(?=@@ )', d)
header = parts[0]
hunks = parts[1:]
print("=== BI. git diff hunks in real_icarus.py ===")
for i,h in enumerate(hunks,1):
    first = [l for l in h.splitlines() if l.startswith("@@")][0]
    added = [l for l in h.splitlines() if l.startswith("+") and not l.startswith("+++")]
    print(f"  hunk {i}: {first}  (+{len(added)} lines)")

def try_hunks(keep_idx, label):
    # build a patch with only the selected hunks, reverse-apply to a scratch copy
    work = SCRATCH/"work"
    if work.exists(): shutil.rmtree(work)
    work.mkdir(parents=True)
    (work/"src/m1").mkdir(parents=True)
    target = work/"src/m1/real_icarus.py"
    target.write_bytes(cur_bytes)
    patch = header + "".join(hunks[i-1] for i in keep_idx)
    # make the patch applicable: rewrite ---/+++ paths to the scratch tree
    patch = re.sub(r'(?m)^--- a/src/m1/real_icarus\.py$', '--- a/src/m1/real_icarus.py', patch)
    patch = re.sub(r'(?m)^\+\+\+ b/src/m1/real_icarus\.py$', '+++ b/src/m1/real_icarus.py', patch)
    pf = work/"p.patch"
    pf.write_text(patch, encoding="utf-8", newline="\n")
    r = subprocess.run(["git","apply","-R","--recount","-p1",str(pf)], cwd=str(work),
                       capture_output=True, text=True)
    ok = r.returncode == 0
    h = sha(target.read_bytes()) if ok else None
    print(f"\n  {label}: reverse-apply rc={r.returncode} {r.stderr.strip()[:120]}")
    if ok:
        print(f"     reconstructed sha256 = {h}")
        print(f"     V3 manifest pin       = {PIN}")
        print(f"     MATCH: {h == PIN}")
    return ok and h == PIN

print("\n=== BJ. Reverse-apply only hunk 1 (restore()) ===")
m1 = try_hunks([1], "hunk1 only (restore())")
print("\n=== BK. Reverse-apply hunk 1 (restore) AND hunk 2 (blank_trials) ===")
m2 = try_hunks([1,2], "hunk1+2 (restore + blank_trials)")
print("\n=== BL. Reverse-apply hunk 2 only (blank_trials) ===")
m3r = try_hunks([2], "hunk2 only (blank_trials)")

print("\n=== BM. CONCLUSION ===")
print("  restore()-only delta reproduces the V3 pin:", m1)
print("  restore()+blank_trials delta reproduces it:", m2)
print("  blank_trials-only delta reproduces it:", m3r)
print("""
  If restore()-only reproduces the V3 pin exactly, then the ENTIRE V3->V4
  difference in src/m1/real_icarus.py is the phase-aware restore() — the
  protocol (acquisition path, thresholds, cues, drive, guard) is unchanged.
""")
