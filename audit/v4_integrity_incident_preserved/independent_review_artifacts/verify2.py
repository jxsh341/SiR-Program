import json, hashlib, sys
from pathlib import Path

REPO = Path("C:/Users/user/SIR program")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))

pre4 = load(REPO/"results/m1_stage3_v4/preregistration.json")
pre3 = load(REPO/"results/m1_stage3_v3/preregistration.json")
pre2 = load(REPO/"results/m1_stage3_v2/preregistration.json")
sd4  = load(REPO/"results/m1_stage3_v4/seed_manifest.json")
sd3  = load(REPO/"results/m1_stage3_v3/seed_manifest.json")

print("=== G. PREREG FIELD-BY-FIELD: V4 vs V3 ===")
for key in ["criteria","statistics","end_to_end","failure_taxonomy","location_mapping",
            "execution_restrictions","instrumentation","environment_fingerprint",
            "substrate_baselines","canonical_cells" ]:
    a = pre4.get(key); b = pre3.get(key)
    print(f"  {key:28s} identical={a==b}")
print("  location_mapping keys v4:", sorted(pre4["location_mapping"].keys()))
# location_mapping may have been restructured; compare sub-fields
print("\n  -- location_mapping detail --")
lm4, lm3 = pre4["location_mapping"], pre3["location_mapping"]
for k in sorted(set(lm4)|set(lm3)):
    if k == "acquisition": continue
    print(f"    {k:28s} v4==v3: {lm4.get(k)==lm3.get(k)}  (v4={lm4.get(k)!r} v3={lm3.get(k)!r})"[:150])
a4, a3 = lm4["acquisition"], lm3["acquisition"]
for k in sorted(set(a4)|set(a3)):
    print(f"    acquisition.{k:18s} v4==v3: {a4.get(k)==a3.get(k)}"[:150])

print("\n=== H. CRITERIA detail diff (A-E) ===")
for c in ["A","B","C","D","E"]:
    same = pre4["criteria"].get(c) == pre3["criteria"].get(c)
    print(f"  criterion {c}: identical={same}")
    if not same:
        for k in set(pre4["criteria"][c])|set(pre3["criteria"][c]):
            if pre4["criteria"][c].get(k)!=pre3["criteria"][c].get(k):
                print(f"     DIFF {k}: v4={pre4['criteria'][c].get(k)!r} v3={pre3['criteria'][c].get(k)!r}")
print("  criteria also vs V2:")
for c in ["A","B","C","D","E"]:
    print(f"    criterion {c}: v4==v2: {pre4['criteria'].get(c)==pre2['criteria'].get(c)}")

print("\n=== I. THRESHOLD / GUARD / READOUT ===")
print("  v4 threshold_hz:", pre4["location_mapping"]["retrieval_threshold_hz"],
      " readout:", pre4["location_mapping"]["readout_body_id"],
      " guard:", pre4["location_mapping"]["acquisition"]["guard"]["max_spikes_per_trial"])
print("  v3 threshold_hz:", pre3["location_mapping"]["retrieval_threshold_hz"],
      " readout:", pre3["location_mapping"]["readout_body_id"],
      " guard:", pre3["location_mapping"]["acquisition"]["guard"]["max_spikes_per_trial"])
print("  v2 threshold_hz:", pre2["location_mapping"]["retrieval_threshold_hz"],
      " readout:", pre2["location_mapping"]["readout_body_id"],
      " guard:", pre2["location_mapping"]["acquisition"]["guard"]["max_spikes_per_trial"])

print("\n=== J. SCOPE SETS ===")
sc = pre4["scope"]
new = set(sc["new_units"]); cf = set(sc["carry_forward_units"]); ex = set(sc["preserved_exclusions"])
print("  n new:", len(new), " n carry:", len(cf), " n excl:", len(ex))
print("  overlap new&cf:", new&cf, " new&ex:", new&ex, " cf&ex:", cf&ex)
print("  new fams:", sorted({u.rsplit('-seed',1)[0] for u in new}))
print("  cf fams:", sorted({u.rsplit('-seed',1)[0] for u in cf}))
print("  ex fams:", sorted({u.rsplit('-seed',1)[0] for u in ex}))
print("  new seeds:", sorted({u.rsplit('-seed',1)[1] for u in new}))
print("  union size:", len(new|cf|ex))

# V3 actual units
units3 = load(REPO/"results/m1_stage3_v3/execution/units.json")
print("\n=== K. V3 UNITS.JSON structure ===")
if isinstance(units3, dict):
    print("  top keys:", list(units3.keys())[:10])
    for k in list(units3.keys())[:3]:
        print("   ", k, "->", str(units3[k])[:200])
elif isinstance(units3, list):
    print("  list len:", len(units3)); print("  sample:", json.dumps(units3[0])[:400])

print("\n=== L. SEED MANIFEST: V4 vs V3 verbatim reuse ===")
def flatten(o, pre=""):
    out={}
    if isinstance(o, dict):
        for k,v in o.items(): out.update(flatten(v, pre+"/"+str(k)))
    elif isinstance(o, list):
        for i,v in enumerate(o): out.update(flatten(v, pre+f"[{i}]"))
    else: out[pre]=o
    return out
f4, f3 = flatten(sd4), flatten(sd3)
common = set(f4)&set(f3)
diff = {k:(f3[k],f4[k]) for k in common if f3[k]!=f4[k]}
print("  common flattened keys:", len(common), " differing:", len(diff))
for k,(v3,v4) in list(diff.items())[:40]:
    print(f"    {k}: v3={v3!r} v4={v4!r}")
print("\n  v4-only keys (sample):", sorted(set(f4)-set(f3))[:40])
print("\n  v3-only keys (sample):", sorted(set(f3)-set(f4))[:40])
