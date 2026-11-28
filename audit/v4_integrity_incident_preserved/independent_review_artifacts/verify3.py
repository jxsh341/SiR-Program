import json, hashlib, sys
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))
pre4 = load(REPO/"results/m1_stage3_v4/preregistration.json")
pre3 = load(REPO/"results/m1_stage3_v3/preregistration.json")
sd4  = load(REPO/"results/m1_stage3_v4/seed_manifest.json")
sd3  = load(REPO/"results/m1_stage3_v3/seed_manifest.json")

print("=== M. instrumentation diff v4 vs v3 ===")
i4, i3 = pre4["instrumentation"], pre3["instrumentation"]
for k in sorted(set(i4)|set(i3)):
    same = i4.get(k)==i3.get(k)
    print(f"  {k}: identical={same}")
    if not same:
        print("     v4:", json.dumps(i4.get(k))[:400])
        print("     v3:", json.dumps(i3.get(k))[:400])

print("\n=== N. seed_reuse_rule + allocation_schema ===")
print("  v4 seed_reuse_rule:", json.dumps(sd4.get("seed_reuse_rule"))[:600])
print("  v4 allocation_schema.required_by_v4:", json.dumps(sd4["allocation_schema"].get("required_by_v4"))[:600])
print("  v4 allocation_schema.note:", json.dumps(sd4["allocation_schema"].get("note"))[:600])
print("  v3 allocation_schema.required_by_v3:", json.dumps(sd3["allocation_schema"].get("required_by_v3"))[:600])
print("\n  v4 top keys:", sorted(sd4.keys()))
print("  v4 new_units (seed manifest):", json.dumps(sd4.get("new_units"))[:500])
print("  v4 carry_forward_units:", json.dumps(sd4.get("carry_forward_units"))[:400])
print("  v4 preserved_exclusions:", json.dumps(sd4.get("preserved_exclusions"))[:400])

print("\n=== O. V3 LEDGER VALIDATION (attempts.jsonl) ===")
lines = (REPO/"results/m1_stage3_v3/execution/attempts.jsonl").read_text(encoding="utf-8").splitlines()
recs = [json.loads(l) for l in lines if l.strip()]
print("  lines:", len(lines), " parsed:", len(recs))
evs = [r.get("event") for r in recs]
from collections import Counter
print("  event counts:", dict(Counter(evs)))
# final statuses
finals = {}
for r in recs:
    if r.get("event")=="attempt_end":
        finals.setdefault(r.get("unit_id"), set()).add(r.get("status"))
    if r.get("event")=="attempt_excluded":
        finals.setdefault(r.get("unit_id"), set()).add(r.get("status"))
print("  units with a terminal record:", len(finals))
print("  status histogram over terminal records:",
      dict(Counter(s for v in finals.values() for s in v)))
print("  any unit with >1 distinct terminal status:",
      {k:v for k,v in finals.items() if len(v)>1})
fams = {}
for r in recs:
    if r.get("event") in ("attempt_end","attempt_excluded"):
        fams.setdefault(r.get("family"), Counter())[r.get("status")] += 1
print("  family->status:", {k:dict(v) for k,v in fams.items()})

# use the actual ledger module to validate
print("\n=== P. AttemptLedger.load() on v3 (read-only) ===")
sys.path.insert(0, str(REPO/"src"))
try:
    from m1 import attempt_ledger
    import inspect
    print("  attempt_ledger members:", [n for n in dir(attempt_ledger) if not n.startswith("_")][:30])
    L = attempt_ledger.AttemptLedger
    print("  AttemptLedger sig:", inspect.signature(L.__init__))
    lf = L(REPO/"results/m1_stage3_v3/execution/attempts.jsonl")
    loaded = lf.load()
    print("  load() ->", type(loaded), str(loaded)[:300])
except Exception as e:
    import traceback; traceback.print_exc()

print("\n=== Q. V3 units.json final statuses vs V4 scope ===")
u3 = load(REPO/"results/m1_stage3_v3/execution/units.json")["units"]
print("  n units in units.json:", len(u3))
from collections import Counter
st = Counter()
for k,v in u3.items():
    st[(v.get("family"), v.get("final_status") or v.get("status"))]+=1
print("  (family,status):", dict(st))
v3_ids = set(u3)
pre4 = pre4
new = set(pre4["scope"]["new_units"]); cf=set(pre4["scope"]["carry_forward_units"]); ex=set(pre4["scope"]["preserved_exclusions"])
print("\n  new ⊆ v3 unit ids:", new<=v3_ids)
print("  cf  ⊆ v3 unit ids:", cf<=v3_ids)
print("  ex  ⊆ v3 unit ids:", ex<=v3_ids)
print("  new|cf|ex == v3 ids:", (new|cf|ex)==v3_ids)
for fam in ["e2e","e2e-icarus-only","e2e-als-only","e2e-stateless","restart-from-scratch","resume-twin"]:
    ids = sorted(i for i in v3_ids if i.rsplit('-seed',1)[0]==fam)
    sts = {i:(u3[i].get('final_status') or u3[i].get('status')) for i in ids}
    print(f"  {fam:22s} n={len(ids)} statuses={set(sts.values())}")
