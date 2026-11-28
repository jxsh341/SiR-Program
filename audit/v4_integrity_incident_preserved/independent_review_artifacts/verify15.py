"""DECISIVE: reconstruct the V3-pinned pre-R1 sources by reverting ONLY the R1
changes, and check the sha256 against the V3 manifest pins. If they match, then
between V3 and V4 ONLY the software fix differs — the protocol is unchanged.
"""
import json, hashlib
from pathlib import Path
REPO = Path("C:/Users/user/SIR program")
def sha(s): return hashlib.sha256(s.encode("utf-8")).hexdigest()

m3 = json.loads((REPO/"results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json").read_text())
pins3 = m3["pinned_file_sha256"]

# ---------- real_icarus.py: revert restore() to the pre-R1 body ----------
cur_ri = (REPO/"src/m1/real_icarus.py").read_text(encoding="utf-8")
NEW_RESTORE_BODY = '''        substrate = FlySubstrate.import_state(handle["exported_state"])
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
OLD_RESTORE_BODY = '''        substrate = FlySubstrate.import_state(handle["exported_state"])
        substrate.initialize()
        substrate.resume()
        if self.learning_enabled:
            substrate.learning.arm()
'''
assert NEW_RESTORE_BODY in cur_ri, "new restore body not found verbatim"
reverted = cur_ri.replace(NEW_RESTORE_BODY, OLD_RESTORE_BODY)
# also strip the R1 docstring block (everything between the old docstring end and the import)
import re
# find the R1 docstring and replace with the pre-R1 docstring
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
reverted2 = reverted.replace(NEW_DOC, OLD_DOC)
print("=== BB. Reconstruct pre-R1 real_icarus.py by reverting ONLY restore() ===")
print("  current sha256        :", sha(cur_ri))
print("  v3 manifest pin       :", pins3["src/m1/real_icarus.py"])
print("  reconstructed sha256  :", sha(reverted2))
print("  MATCH (=> only restore() changed):", sha(reverted2) == pins3["src/m1/real_icarus.py"])
if sha(reverted2) != pins3["src/m1/real_icarus.py"]:
    # try without docstring revert
    print("  (variant: body-only revert)      :", sha(reverted),
          "match:", sha(reverted) == pins3["src/m1/real_icarus.py"])

# ---------- stage3_matrix.py: revert classify_exception ----------
cur_sm = (REPO/"src/m1/stage3_matrix.py").read_text(encoding="utf-8")
NEW_CL = '''    if "stability guard fired" in str(exc):
        return "GUARD_FIRED"
    return "FAILED"'''
OLD_CL = '''    if "stability guard fired" in str(exc) or type(exc).__name__ == "LifecycleError":
        return "GUARD_FIRED"
    return "FAILED"'''
assert NEW_CL in cur_sm
reverted_sm = cur_sm.replace(NEW_CL, OLD_CL)
# also revert the R1 docstring addition
m = re.search(r'    """F2: map an unexpected runtime exception to the frozen failure taxonomy\.\n.*?\n    """\n', reverted_sm, re.S)
if m:
    old_doc = ('    """F2: map an unexpected runtime exception to the frozen failure taxonomy.\n'
               '    The Icarus stability guard RAISES LifecycleError(\'stability guard fired: ...\')\n'
               '    (fly/api.py:399) — that is GUARD_FIRED (precedence 1), never overridden."""\n')
    reverted_sm = reverted_sm[:m.start()] + old_doc + reverted_sm[m.end():]
print("\n=== BC. Reconstruct pre-R1 stage3_matrix.py by reverting ONLY classify_exception ===")
print("  current sha256       :", sha(cur_sm))
print("  v3 manifest pin      :", pins3["src/m1/stage3_matrix.py"])
print("  reconstructed sha256 :", sha(reverted_sm))
print("  MATCH (=> only the classifier changed):", sha(reverted_sm) == pins3["src/m1/stage3_matrix.py"])

print("\n=== BD. Control: files that must be UNCHANGED V3->V4 ===")
m4 = json.loads((REPO/"results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json").read_text())
pins4 = m4["pinned_file_sha256"]
for f in ["src/m1/stage3_matrix_v2.py","src/m1/coordinator.py","src/m1/attempt_ledger.py",
          "src/m1/environment.py","src/m1/evaluation.py","src/m1/planner.py","src/m1/scenario.py",
          "src/m1/location_mapping.py","src/m1/real_als.py","src/m1/stage3_lock.py",
          "src/m1/stage3_resume_v2.py","src/m1/state.py","src/m1/ports.py","src/m1/journal.py",
          "src/m1/experiment.py","src/m1/persistence.py","src/m1/reference.py","src/m1/real_probe.py",
          "src/m1/resume_worker.py","src/m1/__init__.py"]:
    a = pins3.get(f); b = pins4.get(f)
    print(f"  {f:34s} v3==v4 pin: {a==b}")

print("\n=== BE. Control: the two preflight-test files (authorized 3rd file) ===")
for f in ["tests/test_m1_stage3_v3_preflight.py"]:
    print(f"  {f}: v3 pin={pins3.get(f)[:16]} v4 pin={pins4.get(f)[:16]} same={pins3.get(f)==pins4.get(f)}")
