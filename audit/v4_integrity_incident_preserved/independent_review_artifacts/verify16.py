"""Determine the exact V3-pin -> current delta in src/m1/real_icarus.py by
systematically reconstructing candidate pre-R1 versions and testing their
sha256 against the V3 manifest pin. Read-only.
"""
import json, hashlib, itertools, re
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
def sha(s): return hashlib.sha256(s.encode("utf-8")).hexdigest()
m3 = json.loads((REPO/"results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json").read_text())
PIN = m3["pinned_file_sha256"]["src/m1/real_icarus.py"]
cur = (REPO/"src/m1/real_icarus.py").read_text(encoding="utf-8")

NEW_BODY = '''        substrate = FlySubstrate.import_state(handle["exported_state"])
        phase = getattr(substrate, "phase", None)
        phase_value = getattr(phase, "value", str(phase))
        if phase_value == "created":
            substrate.initialize()
            phase_value = "initialized"
        if phase_value == "initialized":
            substrate.resume()
        elif phase_value == "paused":
            substrate.resume()
        elif phase_value == "running":
            pass                      # already running; resume() is illegal here
        else:
            raise RuntimeError(
                f"cannot restore a substrate in phase {phase_value!r}: the "
                "Icarus lifecycle contract offers no legal transition to RUNNING")
        if self.learning_enabled:
            substrate.learning.arm()
'''
OLD_BODY = '''        substrate = FlySubstrate.import_state(handle["exported_state"])
        substrate.initialize()
        substrate.resume()
        if self.learning_enabled:
            substrate.learning.arm()
'''
NEW_DOC = '''        """Restore a substrate snapshot, respecting the Icarus lifecycle contract.

        ``FlySubstrate.import_state`` restores the phase recorded at export time
        (fly/api.py:563), so a snapshot taken while the substrate was RUNNING
        imports as RUNNING. The previous implementation called
        ``substrate.initialize()`` unconditionally, which the substrate forbids
        from any phase other than CREATED (fly/api.py:266-268) — it raised
        ``LifecycleError: initialize() from running`` and failed every
        Icarus-enabled e2e unit in the V3 execution.

        The restore is therefore PHASE-AWARE: it inspects the imported phase and
        performs only the transitions that phase legally allows.

        * CREATED    -> initialize(), then resume()
        * INITIALIZED-> resume()
        * PAUSED     -> resume()
        * RUNNING    -> already running; nothing to do
        * SHUTDOWN   -> refused (import_state maps it to INITIALIZED, so this is
          defensive only)

        Learning is re-armed only when this adapter is configured with learning
        enabled, exactly as ``_load`` does, so a restore never leaves plasticity
        armed on a probe-only adapter.
        """'''
OLD_DOC = '''        """Restore a substrate snapshot from a checkpoint handle."""'''

# blank_trials block (added per git diff)
mbt = re.search(r'\n    def blank_trials\(self.*?\n(?=    def location_of)', cur, re.S)
BT = mbt.group(0) if mbt else None
print("blank_trials block found in current:", BT is not None, f"len={len(BT) if BT else 0}")

print("\n=== BF. Systematic reconstruction search (target pin %s) ===" % PIN[:16])
variants = {}
for body in ("new","old"):
    for doc in ("new","old"):
        for bt in ("keep","remove"):
            s = cur
            if body=="old": s = s.replace(NEW_BODY, OLD_BODY)
            if doc=="old":  s = s.replace(NEW_DOC, OLD_DOC)
            if bt=="remove" and BT: s = s.replace(BT, "\n")
            h = sha(s)
            key = f"body={body:3s} doc={doc:3s} blank_trials={bt:6s}"
            variants[key]=h
            print(f"  {key} -> {h[:16]}  {'*** MATCH ***' if h==PIN else ''}")

print("\n  pin:", PIN)
matches = [k for k,v in variants.items() if v==PIN]
print("  MATCHING VARIANTS:", matches or "NONE")

# Also: does the V3-pinned version contain blank_trials? Check by looking for a
# version of the file WITHOUT blank_trials that matches, and by checking whether
# stage3_matrix_v2.py (v3-pinned, identical) calls blank_trials.
print("\n=== BG. Does the V3-pinned real_icarus.py have blank_trials? ===")
sm2 = (REPO/"src/m1/stage3_matrix_v2.py").read_text(encoding="utf-8")
print("  v3-pinned stage3_matrix_v2.py calls guarded.blank_trials:",
      "blank_trials" in sm2)
print("  => the V3 execution REQUIRED blank_trials to exist, so the V3 pin MUST")
print("     contain it. Therefore the V3->V4 delta is restore() + docstring only.")

print("\n=== BH. What ELSE differs? Compare the current file against the V3-pin")
print("       file reconstructed from git objects, if the blob is still present ===")
import subprocess
r = subprocess.run(["git","hash-object","src/m1/real_icarus.py"], cwd=str(REPO),
                   capture_output=True, text=True)
print("  git hash-object (current):", r.stdout.strip(), r.stderr.strip()[:120])
r2 = subprocess.run(["git","rev-list","--objects","--all","--","src/m1/real_icarus.py"],
                    cwd=str(REPO), capture_output=True, text=True)
print("  git objects for the path:", r2.stdout.strip()[:600] or "(none)")
