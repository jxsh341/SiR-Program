import json, hashlib, sys
from pathlib import Path

REPO = Path("C:/Users/user/SIR program")
PY = sys.executable

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))

# --- load runner module (safe: only definitions, main guarded) ---
runner_src = (REPO / "src/m1/stage3_matrix_v4.py").read_text(encoding="utf-8")
ns = {"__file__": str(REPO / "src/m1/stage3_matrix_v4.py"), "__name__": "runner_probe"}
exec(compile(runner_src, "stage3_matrix_v4.py", "exec"), ns)
CIT = ns["V3_EVIDENCE_CITATIONS"]

man = load(REPO / "results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json")
seeds = load(REPO / "results/m1_stage3_v4/seed_manifest.json")
pre = load(REPO / "results/m1_stage3_v4/preregistration.json")

print("=== A. V3 EXEC EVIDENCE: runner citations vs computed ===")
for k, v in CIT.items():
    actual = sha(REPO / k)
    print(f"  {'MATCH  ' if actual == v else 'MISMATCH'} {k}")
    if actual != v:
        print(f"     expected={v}\n     actual  ={actual}")

print("\n=== B. citation sets agree across package ===")
print("  manifest == runner:", man.get("v3_evidence_citations") == CIT)
sf = seeds.get("v3_evidence_citations", {}).get("files", {})
print("  seed_manifest == runner:", sf == CIT)
for k, v in sf.items():
    print(f"    {'MATCH  ' if sha(REPO/k)==v else 'MISMATCH'} {k}")

print("\n=== C. V4 package own hashes vs manifest pins ===")
pins = man["pinned_file_sha256"]
for f in ["results/m1_stage3_v4/preregistration.json", "results/m1_stage3_v4/seed_manifest.json",
          "results/m1_stage3_v4/validation_report.json", "src/m1/stage3_matrix_v4.py",
          "src/m1/stage3_matrix_v2.py", "src/m1/coordinator.py", "src/m1/real_icarus.py",
          "src/m1/stage3_matrix.py", "tests/test_m1_stage3_v3_preflight.py",
          "tests/test_m1_stage3_v4_runner.py"]:
    actual = sha(REPO / f)
    exp = pins.get(f)
    print(f"  {'MATCH  ' if actual == exp else 'MISMATCH'} {f}  {actual[:16]}")
print("  n_pinned_files in manifest:", man.get("n_pinned_files"), "actual pins:", len(pins))
bad = [f for f, e in pins.items() if not (REPO / f).exists() or sha(REPO / f) != e]
print("  pinned files failing:", bad)

print("\n=== D. V3 prereg + seed manifest still match THEIR manifest pins ===")
man3 = load(REPO / "results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json")
pins3 = man3["pinned_file_sha256"]
for f in ["results/m1_stage3_v3/preregistration.json", "results/m1_stage3_v3/seed_manifest.json"]:
    actual = sha(REPO / f)
    exp = pins3.get(f)
    print(f"  {'MATCH  ' if actual == exp else 'MISMATCH'} {f}")
bad3 = [f for f, e in pins3.items() if not (REPO / f).exists() or sha(REPO / f) != e]
print("  v3 pinned mismatches:", bad3)

print("\n=== E. V1 / V2 packages intact ===")
for tag, d in (("v1", "results/m1_stage3"), ("v2", "results/m1_stage3_v2")):
    m = load(REPO / d / "FROZEN_PROTOCOL_MANIFEST.json")
    badx = [f for f, e in m.get("pinned_file_sha256", {}).items()
            if not (REPO / f).exists() or sha(REPO / f) != e]
    print(f"  {tag}: pinned={len(m.get('pinned_file_sha256',{}))} mismatches={badx}")

print("\n=== F. NO new V3 or V4 execution dir ===")
for d in ["results/m1_stage3_v3/execution", "results/m1_stage3_v4/execution",
          "results/m1_stage3_v3/execution_v4", "results/m1_stage3_v4/execution_v3"]:
    print(f"  {d}: exists={(REPO/d).exists()}")
print("  v4 pkg dir listing:", sorted(p.name for p in (REPO/'results/m1_stage3_v4').iterdir()))
print("  any dir under results/ matching stage3_v4*:",
      sorted(p.name for p in (REPO/'results').iterdir() if 'v4' in p.name))
