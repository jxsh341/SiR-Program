import json, hashlib, sys
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(REPO/"src"))
from m1 import stage3_matrix_v2 as v2

def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))
pre4 = load(REPO/"results/m1_stage3_v4/preregistration.json")
sd4  = load(REPO/"results/m1_stage3_v4/seed_manifest.json")
pre3 = load(REPO/"results/m1_stage3_v3/preregistration.json")
sd3  = load(REPO/"results/m1_stage3_v3/seed_manifest.json")

print("=== R. V4 CONSTRUCTED UNITS vs V3 CONSTRUCTED UNITS (same 10 ids) ===")
u4 = v2.build_plan_v3(pre4, sd4)  # ensure plan builds
ns = {"__file__": str(REPO/"src/m1/stage3_matrix_v4.py"), "__name__": "rp"}
exec(compile((REPO/"src/m1/stage3_matrix_v4.py").read_text(encoding="utf-8"), "v4", "exec"), ns)
v4_units = ns["build_units_v4"](pre4, sd4)
v3_units = v2.build_units_v3(pre3, sd3)
m3 = {u["unit_id"]: u for u in v3_units}
all_same = True
for u in v4_units:
    ref = m3.get(u["unit_id"])
    same = ref == u
    all_same = all_same and same
    print(f"  {u['unit_id']:24s} identical_to_v3_record={same}")
    if not same:
        for k in set(u)|set(ref):
            if u.get(k)!=ref.get(k): print("     DIFF",k,"v4=",u.get(k),"v3=",ref.get(k))
print("  ALL 10 V4 UNIT RECORDS BYTE-EQUAL TO V3 RECORDS:", all_same)

print("\n=== S. SEED ALLOCATIONS (stage3_allocations) IDENTICAL v3 vs v4 ===")
a3, a4 = sd3["stage3_allocations"], sd4["stage3_allocations"]
print("  identical:", a3==a4)
print("  env_seeds:", a4["env_seeds"])
print("  t2_env_seeds:", a4["t2_env_seeds"])
print("  als_torch_seeds:", a4["als_torch_seeds"])
print("  retrieval_probe_seeds:", a4["retrieval_probe_seeds"])
print("  wrongcue_probe_seeds:", a4["wrongcue_probe_seeds"])
print("  n task_unit_acquisition_bases:", len(a4["task_unit_acquisition_bases"]),
      " n task_unit_blanks:", len(a4["task_unit_blanks"]))

print("\n=== T. PLAN-LEVEL PARAMETERS: v4 plan vs v3 plan (protocol fields) ===")
p4 = v2.build_plan_v3(pre4, sd4); p3 = v2.build_plan_v3(pre3, sd3)
for k in ["protocol_id","protocol_version","acquired_location","n_trials","duration_ms",
          "threshold_hz","readout_body_id"]:
    print(f"  {k:20s} v4={p4.get(k)!r}  v3={p3.get(k)!r}  same={p4.get(k)==p3.get(k)}")
for k in ["env_seeds","t2_env_seeds","als_seeds","probe_seeds","wrong_seeds","task_acq","blanks","interrupt_after"]:
    print(f"  task.{k:15s} same={p4['task'].get(k)==p3['task'].get(k)}")
print("  task.families v4:", p4["task"]["families"], " v3:", p3["task"]["families"])

print("\n=== U. CARRY-FORWARD / EXCLUDED FAMILIES CANNOT ENTER V4 PLAN ===")
# simulate: add a carry-forward family to the prereg's unit_families
import copy
for extra in ["e2e-als-only", "e2e-stateless", "restart-from-scratch", "resume-twin", "acq-rep", "t1t2"]:
    p = copy.deepcopy(pre4)
    p["unit_families"] = p["unit_families"] + [{"family": extra, "criteria": "X", "purpose": "test"}]
    try:
        ns["build_units_v4"](p, sd4)
        print(f"  !! {extra}: ACCEPTED (BAD)")
    except Exception as e:
        print(f"  {extra:22s}: REFUSED -> {type(e).__name__}: {str(e)[:110]}")

print("\n=== V. SAME TEST, but ALSO re-listed in prereg scope.new_units (attacker tries to widen) ===")
for extra in ["e2e-als-only", "resume-twin"]:
    p = copy.deepcopy(pre4)
    p["unit_families"] = p["unit_families"] + [{"family": extra, "criteria": "X", "purpose": "test"}]
    p["scope"]["new_units"] = p["scope"]["new_units"] + [f"{extra}-seed200"]
    try:
        ns["build_units_v4"](p, sd4)
        print(f"  !! {extra}: ACCEPTED (BAD)")
    except Exception as e:
        print(f"  {extra:22s}: REFUSED -> {type(e).__name__}: {str(e)[:130]}")

print("\n=== W. plan['units'] is the V4 10-unit list passed to execute_v2 ===")
plan = v2.build_plan_v3(pre4, sd4); plan["units"] = ns["build_units_v4"](pre4, sd4)
print("  plan['units'] n =", len(plan["units"]))
print("  ids:", sorted(u["unit_id"] for u in plan["units"]))
print("  all kind=task:", all(u["kind"]=="task" for u in plan["units"]))
print("  families:", sorted({u["family"] for u in plan["units"]}))
