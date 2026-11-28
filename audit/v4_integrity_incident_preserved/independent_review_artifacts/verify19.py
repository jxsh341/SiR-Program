"""Apply the reverse patch using pure Python (no git subprocess): reconstruct the
pre-R1 file by applying the reverse of a unified diff hunk.
"""
import hashlib, re, json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
SCRATCH = Path("C:/Users/user/AppData/Local/hermes/cache/scratch/v4review/rev")
def sha(b): return hashlib.sha256(b).hexdigest()
m3 = json.loads((REPO/"results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json").read_text())
PIN = m3["pinned_file_sha256"]["src/m1/real_icarus.py"]
cur = (REPO/"src/m1/real_icarus.py").read_text(encoding="utf-8")

d = (SCRATCH/"full.patch").read_text(encoding="utf-8")
parts = re.split(r'(?m)^(?=@@ )', d)
hunks = parts[1:]

def parse_hunk(h):
    lines = h.splitlines()
    hdr = lines[0]
    m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', hdr)
    old_start = int(m.group(1)); old_count = int(m.group(2) or 1)
    new_start = int(m.group(3)); new_count = int(m.group(4) or 1)
    old_lines, new_lines = [], []
    for l in lines[1:]:
        if l.startswith("-"): old_lines.append(l[1:])
        elif l.startswith("+"): new_lines.append(l[1:])
        elif l.startswith(" "): old_lines.append(l[1:]); new_lines.append(l[1:])
        elif l == "\\ No newline at end of file": pass
        else: break
    return old_start, old_lines, new_lines

def reverse_one(cur_text, hunk):
    """Reverse-apply hunk: replace new_lines block with old_lines block."""
    old_start, old_lines, new_lines = parse_hunk(hunk)
    cur_lines = cur_text.splitlines(keepends=True)
    # locate the new block: search for the exact sequence of new_lines
    target = [l + "\n" for l in new_lines]
    n = len(target)
    idx = None
    for i in range(len(cur_lines)-n+1):
        if cur_lines[i:i+n] == target:
            idx = i; break
    if idx is None:
        # try without trailing-newline normalization
        target2 = [l.rstrip("\n") for l in new_lines]
        for i in range(len(cur_lines)-n+1):
            if [x.rstrip("\n") for x in cur_lines[i:i+n]] == target2:
                idx = i; break
    if idx is None:
        return None, "new-block not found"
    repl = [l + "\n" for l in old_lines]
    out = cur_lines[:idx] + repl + cur_lines[idx+n:]
    return "".join(out), f"replaced lines {idx+1}..{idx+n}"

print("=== BN. Pure-Python reverse-patch reconstruction ===")
res = {}
for label, idxs in (("hunk1_restore_only",[1]), ("hunk1_and_2",[1,2]), ("hunk2_blank_trials_only",[2])):
    t = cur
    ok = True
    for i in idxs:
        t, msg = reverse_one(t, hunks[i-1])
        if t is None:
            ok = False; print(f"  {label}: FAILED at hunk {i}: {msg}"); break
    if not ok:
        res[label] = None; continue
    h = sha(t.encode("utf-8"))
    res[label] = h
    print(f"\n  {label}:")
    print(f"     reconstructed = {h}")
    print(f"     V3 manifest pin = {PIN}")
    print(f"     MATCH: {h == PIN}")

print("\n=== BO. CONCLUSION ===")
for k,v in res.items():
    print(f"  {k}: {'MATCHES the V3 pin' if v==PIN else 'does not match'}")
print("\n  current sha256:", sha(cur.encode('utf-8')))
print("  V3 pin        :", PIN)
