import json
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
recs = [json.loads(l) for l in (REPO/"results/m1_stage3_v3/execution/attempts.jsonl").read_text().splitlines() if l.strip()]
print("=== AB. V3 e2e UNIT OUTCOMES (how far did they get before dying?) ===")
for r in recs:
    if r.get("event")=="attempt_end" and r.get("unit_id") in ("e2e-seed200","e2e-icarus-only-seed200"):
        o = r.get("outcome") or {}
        print(f"\n  {r['unit_id']}: status={r['status']}")
        print("    error:", o.get("error"))
        print("    outcome keys:", sorted(o.keys()))
        j = r.get("journal") or {}
        print("    journal entry_count:", j.get("entry_count"), " complete:", j.get("complete"))
        ents = j.get("entries") or []
        kinds = [e.get("kind") for e in ents]
        from collections import Counter
        print("    journal kinds:", dict(Counter(kinds)))
        print("    last 6 kinds:", kinds[-6:])
    if r.get("event")=="attempt_begin" and r.get("unit_id") in ("e2e-seed200",):
        print(f"\n  attempt_begin {r['unit_id']}: adapter={r.get('adapter_instance_id')} seeds={r.get('seeds')}")

print("\n=== AC. V3 e2e-als-only / stateless units DID complete (no restore path) ===")
for r in recs:
    if r.get("event")=="attempt_end" and r.get("unit_id") in ("e2e-als-only-seed200","e2e-stateless-seed200","restart-from-scratch-seed200"):
        o = r.get("outcome") or {}
        print(f"  {r['unit_id']}: status={r['status']} verdict={o.get('verdict')}")

print("\n=== AD. Does the v3 e2e arm's FIRST (pre-restore) episode succeed? ===")
# The e2e arm does episode1 (interrupt_after) -> checkpoint -> episode2 (restore_from).
# If the failure were in episode1, the journal would show no 'checkpoint'/'restore' markers.
for r in recs:
    if r.get("event")=="attempt_end" and r.get("unit_id")=="e2e-seed200":
        j = r.get("journal") or {}
        for e in (j.get("entries") or []):
            pl = e.get("payload") or {}
            s = json.dumps(pl)[:200]
            if e.get("kind") in ("attempt_exception","attempt_end","episode_end","stop_and_report","learning"):
                print(f"   seq={e.get('seq')} kind={e.get('kind')} actor={e.get('actor')} :: {s}")
