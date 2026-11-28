"""AST-level proof: the e2e arm's `plan_changed_after_perturbation` endpoint
reads the score of the RESTORED episode, which never receives perturb=True.
Also checks executability preconditions (Icarus snapshot, ALS checkpoint).
"""
import ast, sys, json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
src = (REPO/"src/m1/stage3_matrix_v2.py").read_text(encoding="utf-8")
tree = ast.parse(src)

def lineno(n): return getattr(n, "lineno", "?")

# ---- locate run_task_unit_v2 ----
fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name=="run_task_unit_v2")
print("=== AJ. AST: run_task_unit_v2 calls to _run_episode ===")
for node in ast.walk(fn):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id=="_run_episode":
        kws = {k.arg: ast.dump(k.value, annotate_fields=False)[:60] for k in node.keywords}
        perturb = [k for k in node.keywords if k.arg=="perturb"]
        restore = [k for k in node.keywords if k.arg=="restore_from"]
        print(f"  line {lineno(node)}: kwargs={sorted(kws.keys())}")
        print(f"     perturb passed? {bool(perturb)}   restore_from passed? {bool(restore)}")

# ---- which score drives the endpoints? ----
print("\n=== AK. AST: which variable supplies the endpoint values? ===")
# find the assignment `endpoints = {...}`
for node in ast.walk(fn):
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id=="endpoints" for t in node.targets):
        print(f"  endpoints assigned at line {lineno(node)}")
        d = node.value
        for k, v in zip(d.keys, d.values):
            srcv = ast.unparse(v)
            print(f"    {k.value:34s} <- {srcv}")
        # which name is the score var?
        for v in d.values:
            for sub in ast.walk(v):
                if isinstance(sub, ast.Name) and sub.id in ("score","part"):
                    print(f"       -> references '{sub.id}'")
        print("  endpoint 'plan_changed_after_perturbation' source:",
              [ast.unparse(v) for k,v in zip(d.keys,d.values) if k.value=="plan_changed_after_perturbation"])

# ---- is `part` (episode 1 score) used anywhere after? ----
print("\n=== AL. AST: is episode-1's score variable ('part') used after its assignment? ===")
uses = []
for node in ast.walk(fn):
    if isinstance(node, ast.Name) and node.id=="part" and isinstance(node.ctx, ast.Load):
        uses.append(lineno(node))
print("  'part' load-use lines:", uses or "NONE — episode 1's score is discarded")

# ---- _run_episode: how plan_changed is computed ----
fe = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name=="_run_episode")
print("\n=== AM. AST: _run_episode's plan_changed computation ===")
for node in ast.walk(fe):
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id in ("pre_plan","post_plan","perturbed","score"):
                print(f"  line {lineno(node)}: {t.id} = {ast.unparse(node.value)[:100]}")
    if isinstance(node, ast.If):
        s = ast.unparse(node.test)
        if "perturb" in s:
            print(f"  line {lineno(node)}: if {s[:90]}")
            for sub in ast.walk(node):
                if isinstance(sub, ast.Assign):
                    for t in sub.targets:
                        if isinstance(t, ast.Name) and t.id in ("pre_plan","post_plan","perturbed"):
                            print(f"       line {lineno(sub)}: {t.id} = {ast.unparse(sub.value)[:70]}")

print("\n=== AN. EXECUTABILITY PRECONDITIONS (read-only existence checks) ===")
import importlib.util
spec = importlib.util.spec_from_file_location("ri", REPO/"src/m1/real_icarus.py")
# avoid importing (heavy); parse constants instead
ri = (REPO/"src/m1/real_icarus.py").read_text(encoding="utf-8")
for line in ri.splitlines():
    if line.startswith("ICARUS_REPO") or line.startswith("DEFAULT_RUN"):
        print("  ", line)
snap = Path("C:/Users/user/fly-cognition/data/processed/neuprint_snapshots")
print("  Icarus snapshot dir exists:", snap.exists())
if snap.exists():
    for d in sorted(snap.iterdir()):
        m = d/"connectivity_matrix_signed.npz"
        print(f"    run={d.name} matrix_exists={m.exists()}")
als_ckpt = REPO/"results/base/seed_000/checkpoint.pt"
print("  ALS checkpoint exists:", als_ckpt.exists(), als_ckpt)
print("  python3.11 hermes venv has torch/scipy:")
import subprocess
py = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"
p = subprocess.run([py,"-c","import torch,scipy,numpy;print('torch',torch.__version__,'scipy',scipy.__version__,'numpy',numpy.__version__)"],
                   capture_output=True, text=True)
print("   ", (p.stdout or p.stderr).strip()[:200])
print("\n=== AO. RESUME-TWIN: child process import path (why E failed differently) ===")
rs = (REPO/"src/m1/stage3_resume_v2.py").read_text(encoding="utf-8")
print("  stage3_resume_v2 inserts Icarus repo into sys.path:", "ICARUS_REPO" in rs or "sys.path.insert" in rs)
print("  real_icarus.restore() does 'from fly.api import FlySubstrate' WITHOUT sys.path insert:",
      "from fly.api import FlySubstrate" in ri)
print("  real_icarus._load() DOES insert repo into sys.path:", "if str(self.repo) not in sys.path" in ri)
