"""Reverse-apply hunk 1 (restore) only / hunk 2 (blank_trials) only / both,
using git apply, and compare sha256 with the V3 manifest pin.
"""
import subprocess, hashlib, re, shutil, json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
SCRATCH = Path("C:/Users/user/AppData/Local/hermes/cache/scratch/v4review/rev")
def sha(b): return hashlib.sha256(b).hexdigest()
m3 = json.loads((REPO/"results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json").read_text())
PIN = m3["pinned_file_sha256"]["src/m1/real_icarus.py"]
cur_bytes = (REPO/"src/m1/real_icarus.py").read_bytes()

d = (SCRATCH/"full.patch").read_text(encoding="utf-8")
parts = re.split(r'(?m)^(?=@@ )', d)
header, hunks = parts[0], parts[1:]
print("=== BI. hunks ===")
for i,h in enumerate(hunks,1):
    print(f"  hunk {i}:", [l for l in h.splitlines() if l.startswith('@@')][0])

def try_hunks(keep_idx, label):
    work = SCRATCH/("work_"+label.replace(" ","_").replace("/","_").replace("+","p"))
    if work.exists(): shutil.rmtree(work)
    (work/"src/m1").mkdir(parents=True)
    target = work/"src/m1/real_icarus.py"
    target.write_bytes(cur_bytes)
    patch = header + "".join(hunks[i-1] for i in keep_idx)
    pf = work/"p.patch"
    pf.write_text(patch, encoding="utf-8", newline="\n")
    r = subprocess.run(["git","apply","-R","--recount","-p1","--unsafe-paths",str(pf)],
                       cwd=str(work), capture_output=True, text=True)
    ok = r.returncode == 0
    h = sha(target.read_bytes()) if ok else None
    print(f"\n  {label}: rc={r.returncode} {r.stderr.strip()[:150]}")
    if ok:
        print(f"     reconstructed = {h}")
        print(f"     V3 pin        = {PIN}")
        print(f"     MATCH: {h==PIN}")
    return ok and h == PIN

print("\n=== BJ/BK/BL. reconstruction attempts ===")
m1 = try_hunks([1], "hunk1_restore")
m2 = try_hunks([1,2], "hunk1_and_2")
m3r = try_hunks([2], "hunk2_blank_trials")
print("\n=== BM. CONCLUSION ===")
print("  restore()-only delta reproduces the V3 pin:", m1)
print("  restore()+blank_trials delta reproduces it:", m2)
print("  blank_trials-only delta reproduces it:", m3r)
print("  current sha256:", sha(cur_bytes))
print("  V3 pin        :", PIN)
