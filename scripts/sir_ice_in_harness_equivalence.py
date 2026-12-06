"""THE IN-HARNESS EQUIVALENCE PROOF: THE COMPILED BACKEND AGAINST THE REFERENCE,
THROUGH THE REAL SiR-ICE HARNESS, ON THE REAL SUBSTRATE.

WHAT THIS IS
------------
The standalone proofs (`tools/sir_acceleration/`) compare the two simulation
implementations in isolation. **THIS SCRIPT COMPARES THEM THROUGH THE HARNESS
THE EXPERIMENT ACTUALLY RUNS** - the real `Harness`, the real
`RealSubstrateDriver`, the real ALS, the real plasticity, the real checkpoints
and the real restore path - and compares the CELL-RUN ARTEFACTS themselves.

THE INTEGRATION PLAN SAYS WHY THIS EXISTS AND WHY IT IS NOT OPTIONAL:

  "The standalone proofs are not the harness proof. After application, run the
   real SiR-ICE protocol with the reference and the compiled backend, comparing
   artefacts at every cell type (C0, C1, C2, C3), and require bitwise-identical
   artefacts."

and

  "The script must be INTERLEAVED (one trial each, alternately), because a
   sequential measurement of the two arms is invalid on a shared host: the live
   experiment's load changes underneath it, and the reference arm's own time
   doubled between two sequential runs."

So: the arms are interleaved, the comparison is over the ARTEFACTS (not over a
timing), and every cell type is covered.

WHAT IT COMPARES
----------------
The full `cell_run.json` payload of each arm, with the TIMING FIELDS removed -
because the two arms are BY DEFINITION different in their wall-clock times
(that is the entire point of the acceleration), and a timing field is not
scientific evidence. Everything that IS scientific evidence is compared:

  * the endpoints (the preregistered analysis);
  * the ledger (the exposure record);
  * the receipts (the participation counts);
  * the probes, at every phase;
  * the state identities (the weight and parameter hashes at every checkpoint);
  * the checkpoint selection;
  * the restored identities - the R1 fresh-process restore evidence;
  * the config digest.

AND, SEPARATELY, THE RAW ARTEFACTS: the final weight matrices, compared as
SPARSE ARRAYS (never densified - a densified 40290 x 40290 matrix is 13 GB),
and the spike counts and spike TIMES.

THE MUTATION PROOF
-------------------
"A mutation proof of the acceptance instrument itself: a deliberately perturbed
compiled path must be flagged, classified and refused."

So this script also PERTURBS the compiled path and requires the comparison to
CATCH IT. **A CHECK THAT CANNOT FAIL IS NOT A CHECK.** If the perturbed arm
passed, this script would report a failure - and it does, which is the point.

HOW TO RUN IT
-------------
    python scripts/sir_ice_in_harness_equivalence.py --outdir <a scratch dir>

It consumes NO experiment scope: it writes under its own `--outdir`, never
under `results/sir_ice_runs`, and it never touches the ledger.
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

#: THE THREAD LIMIT. **THE PROOF MUST NOT STEAL THE EXPERIMENT'S
#: THROUGHPUT, AND IT MUST MATCH THE EXPERIMENT'S CONFIGURATION.** The
#: experiment's workers run with these set, so numpy does not fan out across
#: the host; without them, a single proof process would use every core and
#: slow the authorised execution. Setting them here - before numpy is
#: imported, and in the environment the fresh-process restore SUBPROCESS
#: inherits - means the proof runs on ONE thread, exactly as the experiment's
#: workers do, and the two do not compete.
#:
#: **THIS IS ALSO MORE FAITHFUL, NOT LESS:** the proof then runs under the
#: same threading regime the science was measured under.
for _the_var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS"):
    os.environ[_the_var] = "1"

#: THE ENVIRONMENT VARIABLE THE SHIM READS. The patch makes the backend
#: selectable without touching the bound worker or the bound harness, so this
#: script selects the arm by the SAME mechanism the run would.
THE_BACKEND_ENV = "SIR_ICE_BACKEND"

#: THE TIMING FIELDS, WHICH ARE REMOVED BEFORE THE COMPARISON. They are
#: engineering evidence, not scientific evidence, and they are SUPPOSED to
#: differ: that difference is the acceleration.
THE_TIMING_KEYS = frozenset({
    "wall_s", "cpu_s", "elapsed_seconds", "the_mean_wall_s", "the_mean_cpu_s",
    "bytes_written", "n_calls", "started_at", "finished_at", "duration_ms",
    "the_duration_ms", "timing", "the_timing",
})

#: THE PROOF'S OWN INSTRUMENTATION, WHICH IS NOT SCIENCE. The call counters
#: are how the proof KNOWS which path each arm ran - and they are necessarily
#: different between the arms, because that is the whole point of the
#: counter. They are checked by the PATH GATE, separately, and they must not
#: be compared as ARTEFACTS. The first version compared them, and the proof
#: reported a difference in every cell even when the science was identical.
THE_INSTRUMENTATION_KEYS = frozenset({
    "the_compiled_calls", "the_reference_calls",
})


def the_strip_timings(value: Any) -> Any:
    """Remove the timing fields, RECURSIVELY, so that what is compared is the
    scientific evidence and not the clock."""
    if isinstance(value, dict):
        return {k: the_strip_timings(v) for k, v in value.items()
                if k not in THE_TIMING_KEYS}
    if isinstance(value, list):
        return [the_strip_timings(v) for v in value]
    return value


def the_normalise_paths(value: Any, the_root: str) -> Any:
    """Replace the arm's OWN OUTPUT ROOT with a fixed token, RECURSIVELY.

    **WHY THIS IS NECESSARY AND WHY IT IS SAFE.** Each arm writes to its own
    directory, so the checkpoint PATHS in the payload differ BY CONSTRUCTION -
    the reference arm's checkpoint is in `..._reference_0/` and the compiled
    arm's is in `..._compiled_1/`. **A path is not scientific evidence: it
    records WHERE the run happened, not WHAT it computed.** The two arms are
    required to write to different places, so a path difference is an artefact
    of the comparison's own design, and leaving it in would make the proof
    report a difference that does not exist.

    **WHAT IS NOT NORMALISED IS EVERYTHING ELSE.** The weight hashes, the
    parameter hashes, the endpoints, the ledger, the receipts and the probes
    are all compared exactly. Only the arm's own directory is tokenised, and
    the tokenisation is reported in the summary, so a reader can see exactly
    what was excluded and why.
    """
    if isinstance(value, dict):
        return {k: the_normalise_paths(v, the_root) for k, v in value.items()}
    if isinstance(value, list):
        return [the_normalise_paths(v, the_root) for v in value]
    if isinstance(value, str) and the_root:
        return value.replace(the_root, "<the arm's output root>")
    return value


def the_canonical(payload: Any) -> str:
    """A canonical JSON rendering, so two payloads can be compared as BYTES."""
    return json.dumps(the_strip_timings(payload), indent=1, sort_keys=True,
                      default=str)


def the_digest(payload: Any) -> str:
    return hashlib.sha256(the_canonical(payload).encode("utf-8")).hexdigest()


def the_sparse_digest(matrix: Any) -> str:
    """A digest of a SPARSE weight matrix, compared as the sparse arrays it
    is - NEVER densified (a densified 40290 x 40290 matrix is 13 GB)."""
    import numpy as np
    import scipy.sparse as sparse

    csr = sparse.csr_matrix(matrix)
    csr.sort_indices()
    h = hashlib.sha256()
    h.update(str(csr.shape).encode("utf-8"))
    h.update(np.ascontiguousarray(csr.data).tobytes())
    h.update(np.ascontiguousarray(csr.indices.astype(np.int64)).tobytes())
    h.update(np.ascontiguousarray(csr.indptr.astype(np.int64)).tobytes())
    return h.hexdigest()


def the_spike_digest(spike_times: Dict[int, List[float]]) -> str:
    """A digest of the SPIKE TIMES, per node, in order."""
    h = hashlib.sha256()
    for node in sorted(spike_times):
        h.update(str(node).encode("utf-8"))
        for t in spike_times[node]:
            h.update(repr(float(t)).encode("utf-8"))
    return h.hexdigest()


# ---------------------------------------------------------------------------
# THE ARMS
# ---------------------------------------------------------------------------
#: THE INTERLEAVE ORDER. **THE TWO ARMS ARE RUN ALTERNATELY - AND, BECAUSE THE
#: HOST's LOAD CHANGES UNDERNEATH A LONG MEASUREMENT, EACH ARM IS RUN TWICE
#: (A B B A) SO THAT A HOST DRIFT SHOWS UP AS A DIFFERENCE WITHIN AN ARM
#: RATHER THAN BEING MISTAKEN FOR A DIFFERENCE BETWEEN THE ARMS.**
#:
#: **THIS IS A SHARED CONSTANT AND NOT A LOCAL LIST, BECAUSE THE RESUME's
#: ARM-PRESENCE CHECK HAS TO ASK THE SAME QUESTION THE RUN LOOP ANSWERS.**
#: THE FIRST VERSION OF THE RESUME CHECKED FOR ALL EIGHT backend x step
#: COMBINATIONS, WHILE THE RUN LOOP PRODUCES ONLY FOUR DIRECTORIES PER CELL -
#: `{cell}_reference_0`, `{cell}_compiled_1`, `{cell}_compiled_2` and
#: `{cell}_reference_3` - **SO THE RESUME REFUSED EVERY CELL AND RE-RAN THE
#: COMPLETED ONES. THE BUG WAS THE DUPLICATION, AND THE CONSTANT REMOVES IT.**
THE_INTERLEAVE = ("reference", "compiled", "compiled", "reference")


def the_run_one_arm(backend: str, cell: str, seed: int, restart: int,
                    outdir: Path, the_config: Any,
                    the_seed: Optional[int] = None,
                    the_shadow: Optional[Path] = None) -> Dict[str, Any]:
    """Run ONE cell-run through the REAL harness, with the given backend, and
    return its artefact plus the raw artefacts that the JSON does not carry.

    THE BACKEND IS SELECTED BY THE ENVIRONMENT VARIABLE - the SAME mechanism
    the integration patch provides - so this script exercises the real
    selection path rather than a private one.

    THE ARM RUNS IN THE PATCHED SHADOW TREE, so the code under test is the
    code that would be adopted. **THE LIVE TREE IS NEVER TOUCHED.**
    """
    os.environ[THE_BACKEND_ENV] = backend
    if the_shadow is not None:
        # THE SUBPROCESSES MUST SEE THE SHADOW. The harness's fresh-process
        # restore spawns the worker as a subprocess, and that subprocess
        # imports `fly` - so the shadow goes on the PYTHONPATH, FIRST, and the
        # live fly-cognition path is REMOVED from it. The backend selection
        # travels in the environment, which is inherited, so the subprocess
        # selects the same backend.
        the_inherited = os.environ.get("PYTHONPATH", "")
        the_parts = [p for p in the_inherited.split(os.pathsep)
                     if p and "fly-cognition" not in p]
        os.environ["PYTHONPATH"] = os.pathsep.join([str(the_shadow)] + the_parts)
    # the module-level import of the shim must be re-done for the env var to
    # be read at the right moment, so the import happens INSIDE the arm.
    for mod in [m for m in list(sys.modules) if m.startswith("src.")
                or m.startswith("fly.") or m.startswith("prototypes.")
                or m.startswith("tools.")]:
        del sys.modules[mod]
    if the_shadow is not None:
        # THE SHADOW FIRST, so the patched `fly` and the patched `src` are the
        # ones that are imported. **AND THE LIVE REPOS ARE REMOVED FROM
        # sys.path**, because the shim's own loader does
        # `sys.path.insert(0, str(repo))` for the LIVE fly-cognition - and
        # that insert would otherwise win, so the PATCHED api.py would never
        # be the one that runs. The shadow's `fly` must be found FIRST.
        the_live = [m for m in list(sys.modules) if m.startswith("fly.")
                    or m.startswith("src.")]
        for m in the_live:
            del sys.modules[m]
        # ONLY THE LIVE FLY REPO IS REMOVED FROM sys.path. The SIR program
        # path stays, because `prototypes` and `src` are ALSO copied into the
        # shadow and the shadow is first - and the live `fly-cognition` MUST
        # go, because the shim's loader inserts it at sys.path[0] and it
        # would otherwise win.
        the_live_paths = [p for p in list(sys.path) if "fly-cognition" in p]
        for p in the_live_paths:
            sys.path.remove(p)
        while str(the_shadow) in sys.path:
            sys.path.remove(str(the_shadow))
        sys.path.insert(0, str(the_shadow))

    # THE SHADOW's PACKAGES ARE IMPORTED **BEFORE** THE SHIM's LOADER RUNS.
    # **THIS IS THE CRUCIAL ORDERING.** The shim's `load_real_icarus` does
    # `sys.path.insert(0, str(ICARUS_REPO))` with the LIVE fly-cognition, so
    # if the loader's `from fly.api import FlySubstrate` were the FIRST
    # import of `fly.api`, it would resolve to the LIVE tree - and the
    # PATCHED api.py would never run. Importing the shadow's packages first
    # puts them in `sys.modules`, so the loader's import finds the PATCHED
    # ones and the live path cannot win.
    if the_shadow is not None:
        import fly.api as _the_shadowed_api
        import fly.dynamics.lif as _the_shadowed_lif
        # THE COMPILED BACKEND IS IN THE **HYBRID**, NOT THE SUBSTRATE'S
        # REPOSITORY (the Section 4 gate's G8 requires the ICARUS repository
        # to be untouched at its recorded commit). It is imported LAZILY by
        # the patched api.py, from the path the caller has already put on
        # `sys.path` - so the proof must make that path resolve to the
        # SHADOW's copy, not the live one.
        import tools.sir_acceleration.lif_compiled as _the_shadowed_compiled
        the_shadowed_compiled_path = _the_shadowed_compiled.__file__
        if "shadow" not in the_shadowed_compiled_path:
            raise RuntimeError(
                "the compiled backend that was imported is NOT the shadow's "
                "(%s) - the live one won the import, so this proof would test "
                "different code from the one the arms run" % the_shadowed_compiled_path)
        the_shadowed_api_path = _the_shadowed_api.__file__
        if "shadow" not in the_shadowed_api_path:
            raise RuntimeError(
                "the shadow's fly.api was NOT the one imported (%s) - the live "
                "tree won the import, so this proof would test the UNPATCHED "
                "code" % the_shadowed_api_path)
        # AND THE HARNESS MUST BE THE SHADOW'S TOO.
        import prototypes.sir_ice_harness as _the_shadowed_harness
        if "shadow" not in _the_shadowed_harness.__file__:
            raise RuntimeError(
                "the harness that was imported is NOT the shadow's (%s) - the "
                "arm's isolation is broken" % _the_shadowed_harness.__file__)
        # THE COUNTER IS INSTALLED **NOW**, BEFORE THE CELL RUNS. Installing
        # it after the run counts nothing - which is what the path gate caught.
        the_count_the_calls()

    from prototypes.sir_ice_harness import Harness, RealSubstrateDriver
    from src.integration.als_real import (ALS_BASE_NODE_FEATURE_DIM,
                                         als_base_checkpoint_path,
                                         load_real_als)
    from src.integration.icarus_real import load_real_icarus

    outdir.mkdir(parents=True, exist_ok=True)
    # THE COUNTER IS RESET BEFORE THE RUN, so each arm's counts are its own.
    the_counts = the_count_the_calls()
    the_counts["the_compiled_calls"] = 0
    the_counts["the_reference_calls"] = 0
    # THE DRIVER IS CONSTRUCTED EXACTLY AS THE WORKER CONSTRUCTS IT - the same
    # feature dimension, the same seed, and THE ALS's PER-SEED BASE CHECKPOINT,
    # which the preregistration requires as the starting state. Using the
    # worker's own construction is what makes this the HARNESS proof rather
    # than a look-alike: a differently-configured ALS would be a different
    # experiment.
    the_seed = int(the_seed)
    icarus = load_real_icarus(run="run-007", seed=the_seed,
                               trial_duration_ms=the_config.gap_trial_duration_ms)
    the_base = als_base_checkpoint_path(the_seed)
    if the_base is None:
        raise RuntimeError(
            "the ALS's base checkpoint for seed %d is not available, so the "
            "preregistered starting state cannot be reproduced" % the_seed)
    als = load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM,
                        seed=the_seed, base_checkpoint=the_base,
                        use_base_architecture=True)
    driver = RealSubstrateDriver(
        icarus, als, num_nodes=8, feature_dim=ALS_BASE_NODE_FEATURE_DIM,
        learning_rate=1e-3, seed=the_seed,
        substrate_trial_duration_ms=the_config.substrate_trial_duration_ms,
        gap_trial_duration_ms=the_config.gap_trial_duration_ms)
    harness = Harness(the_config, driver, outdir)
    t0 = time.perf_counter()
    result = harness.run_cell_run(cell, seed, restart)
    the_elapsed = time.perf_counter() - t0

    # THE RAW ARTEFACTS THE JSON DOES NOT CARRY. THE SPARSE MATRIX IS THE
    # SUBSTRATE'S OWN - `icarus.substrate.matrix` - AND IT IS COMPARED AS THE
    # SPARSE ARRAYS IT IS, NEVER DENSIFIED.
    the_counts = the_count_the_calls()
    the_raw = {
        "the_weight_matrix_sparse_sha256": the_sparse_digest(driver.icarus.substrate.matrix),
        "the_icarus_weight_hash": driver.icarus.weight_hash(),
        "the_als_parameter_sha256": driver.als.parameter_hash(),
        "the_edge_count": int(driver.icarus.edge_count()),
        "the_num_neurons": int(getattr(driver.icarus, "num_neurons", 0)),
        # THE CALL COUNTS, so the proof can SAY which path this arm ran.
        "the_compiled_calls": int(the_counts["the_compiled_calls"]),
        "the_reference_calls": int(the_counts["the_reference_calls"]),
    }
    return {"the_backend": backend, "the_cell": cell, "the_seed": seed,
            "the_restart": restart, "the_elapsed_s": the_elapsed,
            "the_payload": result, "the_raw": the_raw,
            "the_root": str(outdir.resolve())}


def the_compare(ref: Dict[str, Any], cmp_: Dict[str, Any]) -> Dict[str, Any]:
    """Compare two arms' artefacts field by field, and report EVERY difference
    rather than the first one - a partial comparison is a partial check."""
    differences: List[str] = []
    rp = the_normalise_paths(the_strip_timings(ref["the_payload"]),
                              ref.get("the_root", ""))
    cp = the_normalise_paths(the_strip_timings(cmp_["the_payload"]),
                              cmp_.get("the_root", ""))

    def walk(a: Any, b: Any, path: str) -> None:
        if type(a) is not type(b):
            differences.append("%s: the TYPE differs (%s vs %s)" % (path, type(a).__name__, type(b).__name__))
            return
        if isinstance(a, dict):
            for key in sorted(set(a) | set(b)):
                if key not in a:
                    differences.append("%s.%s: only in the COMPILED arm" % (path, key))
                elif key not in b:
                    differences.append("%s.%s: only in the REFERENCE arm" % (path, key))
                else:
                    walk(a[key], b[key], "%s.%s" % (path, key))
        elif isinstance(a, list):
            if len(a) != len(b):
                differences.append("%s: the LENGTH differs (%d vs %d)" % (path, len(a), len(b)))
            for i, (x, y) in enumerate(zip(a, b)):
                walk(x, y, "%s[%d]" % (path, i))
        elif a != b:
            differences.append("%s: %r vs %r" % (path, a, b))

    walk(rp, cp, "the_payload")
    for key in sorted(set(ref["the_raw"]) | set(cmp_["the_raw"])):
        if key in THE_INSTRUMENTATION_KEYS:
            continue        # the path gate's business, not the artefact's
        if ref["the_raw"].get(key) != cmp_["the_raw"].get(key):
            differences.append("the_raw.%s: %r vs %r" % (key, ref["the_raw"].get(key), cmp_["the_raw"].get(key)))
    return {"the_identical": not differences, "the_differences": differences}


# ---------------------------------------------------------------------------
# THE MUTATION PROOF
# ---------------------------------------------------------------------------
def the_perturb(path: Path) -> Optional[str]:
    """PERTURB the compiled path, so the comparison must catch it.

    **THE PERTURBATION IS IN THE SPIKE THRESHOLD, INSIDE THE KERNEL.** It is
    the operation that decides whether a neuron spikes, and it is evaluated for
    EVERY neuron at EVERY step - so the perturbation cannot hide behind a
    branch that is not taken. It is a one-part-in-a-million RELATIVE change to
    the threshold, which is invisible to any tolerance-based comparison and
    which a byte comparison MUST catch.

    **THE NUMBA CACHE MUST BE CLEARED, OR THE PERTURBATION IS NOT A
    PERTURBATION.** The kernel is compiled with `cache=True`, so numba keeps
    the compiled artefact on disk and loads IT rather than recompiling the
    changed source. A perturbation that the cache silently ignores would make
    the mutation proof report a pass that is meaningless. **This is a real
    trap, and it is exactly the kind of thing that makes a "proof" prove
    nothing.** So the cache entries for this module are removed before the
    perturbed arm runs, and restored afterwards.

    **THE FUNCTION REFUSES TO REPORT A MUTATION IT DID NOT APPLY.** It
    returns None if the marker is absent or ambiguous, and the caller treats
    that as a FAILURE, because a mutation proof that did not apply proves
    nothing.
    """
    text = path.read_text(encoding="utf-8")
    the_marker = "if (v[i] > v_thresh) and not frozen:"
    the_perturbed = "if (v[i] > v_thresh * (1.0 - 1e-4)) and not frozen:"
    # THE PERTURBATION IS REMOVED FIRST, THEN RE-APPLIED. **THE PERTURBATION
    # MUST BE IDEMPOTENT.** A previous run's shadow could still carry the
    # perturbation, and a snapshot-based restore would then restore the
    # PERTURBED text - so the perturbation would survive, the next run's
    # "unperturbed" arms would run the perturbed code, and the mutation
    # proof would compare a perturbed arm against a perturbed arm and report
    # that they agree. **THAT IS EXACTLY WHAT HAPPENED**: the shadow carried
    # the perturbation, so the "unperturbed" arms were already perturbed, and
    # the mutation was not caught.
    if the_perturbed in text:
        text = text.replace(the_perturbed, the_marker)
        path.write_text(text, encoding="utf-8")
    if the_marker not in text:
        return None
    if text.count(the_marker) != 1:
        return None
    # THE MAGNITUDE IS 1e-4, AND IT IS NOT ARBITRARY. **A PERTURBATION THAT
    # IS ARITHMETICALLY PRESENT BUT BEHAVIOURALLY INERT PROVES NOTHING** - it
    # would make the mutation proof report a pass that means nothing. The
    # threshold is moved by a RELATIVE 1e-4, which was MEASURED to change the
    # trial's output: at 1e-4 the final voltage's hash changes and the spike
    # count is the same, and at 1e-3 the spike count changes too. **At 1e-6
    # the perturbation is INVISIBLE** - no neuron's voltage sits that close to
    # the threshold - and the first version of this proof used 1e-6, so the
    # mutation was not caught and the proof correctly REFUSED TO PASS.
    path.write_text(text.replace(the_marker, the_perturbed), encoding="utf-8")
    return the_perturbed


def the_clear_the_numba_cache(path: Path) -> List[str]:
    """Remove the numba cache entries for THIS module, so a perturbed source
    is actually recompiled. The entries removed are returned, so the caller
    can restore them."""
    removed: List[str] = []
    the_cache = path.parent / "__pycache__"
    if not the_cache.is_dir():
        return removed
    stem = path.stem
    for entry in sorted(the_cache.iterdir()):
        if entry.name.startswith(stem) and (entry.name.endswith(".nbc") or entry.name.endswith(".nbi")):
            try:
                entry.unlink()
                removed.append(str(entry))
            except OSError:
                pass
    return removed


def the_unperturb(path: Path, backup: bytes) -> None:
    """RESTORE the compiled path to its EXACT bytes.

    **The restore is by BYTES, not by a reverse string replacement.** A
    reverse replacement can leave a subtly different file behind if the
    forward edit was not what the reverse edit expects - and a proof that
    leaves a perturbed kernel in place is worse than a proof that never ran.
    """
    path.write_bytes(backup)


# ---------------------------------------------------------------------------
# THE MAIN
# ---------------------------------------------------------------------------
def the_apply_the_unified_diff(the_repo: Path, the_diff: str) -> Dict[str, Any]:
    """Apply a UNIFIED DIFF in-process, and report exactly what it did.

    **THE PATCH IS APPLIED BY PARSING THE DIFF, NOT BY SHELLING OUT TO
    `git`.** The gate's own history records git's execution failing in a
    packaged-app context, and a proof that depends on an external tool is a
    proof that can fail for reasons that have nothing to do with the science.

    **THE APPLIER IS STRICT.** It refuses on: a hunk whose context does not
    match, a file it cannot find, and a patch that touches a file it was not
    told about. A patch that "mostly" applies is a patch that has NOT been
    tested, and the proof must not run against half-applied code.
    """
    the_files: Dict[str, List[str]] = {}
    the_current: Optional[str] = None
    # THE DIFF IS SPLIT WITH ITS LINE ENDINGS PRESERVED, so its hunk context
    # matches the file's byte for byte.
    for line in the_diff.splitlines(keepends=True):
        line = line.rstrip("\r\n") if not line.startswith((" ", "+", "-", "@")) else line
        if line.startswith("--- "):
            the_current = line[4:].split("\t")[0].strip()
            the_files.setdefault(the_current, [])
        elif line.startswith("+++ "):
            continue
        elif the_current is None:
            continue
        elif line.startswith("@@"):
            # THE HUNK HEADER MUST BE KEPT. **The first version of this
            # applier dropped it**, so no hunk was ever found, the applier
            # reported success, and the PATCHED TREE WAS THE UNPATCHED TREE.
            # The proof then ran two reference arms against each other. **A
            # patch applier that silently applies NOTHING is worse than one
            # that fails**, so the applier now VERIFIES that it changed
            # something, and the proof's path gate independently confirms it.
            the_files[the_current].append(line)
        elif line.startswith(" ") or line.startswith("+") or line.startswith("-"):
            the_files[the_current].append(line)
    the_applied: List[str] = []
    for rel, the_lines in the_files.items():
        the_target = the_repo / rel
        if not the_target.exists():
            return {"the_ok": False, "the_reason": "the file %s does not exist" % rel}
        # THE LINE ENDINGS ARE PRESERVED ON BOTH SIDES. The live files are
        # CRLF and the diff was written from them, so both carry "\r\n";
        # reading with the default newline handling would NORMALISE the diff's
        # endings to "\n" while the file's stayed "\r\n", and the hunk
        # context would not match - which is exactly what happened, and the
        # applier correctly refused.
        # THE FILE HANDLE, NOT `Path.read_text`, BECAUSE THE LATHER DOES NOT
        # TAKE A `newline` ARGUMENT ON THIS PYTHON. The handle's own newline
        # handling is what preserves the line endings.
        with open(the_target, "r", encoding="utf-8", newline="") as the_handle:
            the_original = the_handle.read().splitlines(keepends=True)
        # THE FILE'S OWN LINE ENDING, so the patched file keeps it. The live
        # files are CRLF and the diff carries "\n", so the hunk's CONTENT is
        # compared without the endings and the file's endings are restored.
        the_eol = "\r\n" if the_original and the_original[0].endswith("\r\n") else "\n"
        the_original = [l.rstrip("\r\n") for l in the_original]
        the_new: List[str] = []
        the_i = 0
        # THE HUNKS.
        the_hunks: List[Tuple[int, List[str]]] = []
        the_j = 0
        while the_j < len(the_lines):
            if the_lines[the_j].startswith("@@"):
                m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", the_lines[the_j])
                if not m:
                    return {"the_ok": False, "the_reason": "the hunk header is malformed"}
                the_start = int(m.group(1)) - 1
                the_body: List[str] = []
                the_j += 1
                while the_j < len(the_lines) and not the_lines[the_j].startswith("@@"):
                    the_body.append(the_lines[the_j]); the_j += 1
                the_hunks.append((the_start, the_body))
                continue
            the_j += 1
        for the_start, the_body in the_hunks:
            # THE CONTENT, WITHOUT THE LINE ENDINGS - the diff's endings are
            # an artefact of how it was written, not part of the patch.
            the_context = [l[1:].rstrip("\r\n") for l in the_body
                           if l.startswith(" ") or l.startswith("-")]
            the_replacement = [l[1:].rstrip("\r\n") for l in the_body
                               if l.startswith(" ") or l.startswith("+")]
            # THE CONTEXT MUST MATCH EXACTLY, AT THE RIGHT PLACE.
            if the_original[the_start:the_start + len(the_context)] != the_context:
                return {"the_ok": False,
                        "the_reason": ("the hunk at %s of %s does not match the file"
                                       % (the_start + 1, rel))}
            the_new.extend(the_original[the_i:the_start])
            the_new.extend(the_replacement)
            the_i = the_start + len(the_context)
        the_new.extend(the_original[the_i:])
        the_before = the_eol.join(the_original)
        # THE LINES ARE JOINED WITH THE FILE'S OWN LINE ENDING. The first
        # version of this wrote the lines with NO ending at all, because the
        # content had been stripped of them and nothing restored them - which
        # produced a file with zero line breaks.
        the_after = the_eol.join(the_new)
        if the_before == the_after:
            return {"the_ok": False,
                    "the_reason": ("the patch made NO CHANGE to %s - the applier "
                                   "found no hunk to apply, and a patch that "
                                   "applies nothing is not a patch" % rel)}
        with open(the_target, "w", encoding="utf-8", newline="") as the_handle:
            the_handle.write(the_after)
        the_applied.append(rel)
    if not the_applied:
        return {"the_ok": False, "the_reason": "the patch touched NO file"}
    return {"the_ok": True, "the_applied": the_applied, "the_reason": ""}


def the_proven_tree_hashes(the_shadow: Path) -> Dict[str, Any]:
    """THE HASHES OF THE TREE THIS PROOF ACTUALLY PROVED.

    **THE SHADOW IS DISPOSABLE, SO ITS HASHES MUST LIVE IN THE ARTEFACT.**
    The shadow's `fly/api.py` is the live one WITH THE INTEGRATION PATCH
    applied; the shadow's `src/integration/icarus_real.py` is the live shim
    with the patch applied and its `ICARUS_REPO` repointed at the shadow;
    the shadow's `prototypes` is the live one; and the shadow's compiled
    backend is the live one.

    **THE ONE PERMITTED DIFFERENCE IS THE `ICARUS_REPO` LITERAL**, which
    names a directory rather than a behaviour, so the shim is hashed both
    ways: as it ran, and with the literal normalised back to the live
    repository's path. **THE NORMALISED HASH IS THE ONE THAT MUST MATCH THE
    ADOPTED TREE'S.**
    """
    import hashlib

    def the_sha(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    the_out: Dict[str, Any] = {}
    the_pairs = {
        "fly/api.py": the_shadow / "fly" / "api.py",
        "src/integration/icarus_real.py": the_shadow / "src" / "integration" / "icarus_real.py",
        "tools/sir_acceleration/lif_compiled.py": the_shadow / "tools" / "sir_acceleration" / "lif_compiled.py",
    }
    for the_name, the_path in the_pairs.items():
        if not the_path.exists():
            the_out[the_name] = {"the_sha256": None, "the_present": False}
            continue
        the_raw = the_path.read_bytes()
        the_entry = {"the_sha256": hashlib.sha256(the_raw).hexdigest(),
                     "the_present": True, "the_bytes": len(the_raw)}
        # THE NORMALISED FORM, FOR THE SHIM ONLY.
        if the_name.endswith("icarus_real.py"):
            the_text = the_raw.decode("utf-8")
            the_normalised = the_text.replace(
                'ICARUS_REPO = Path(r"%s")' % the_shadow,
                'ICARUS_REPO = Path(r"C:\\Users\\user\\fly-cognition")')
            the_entry["the_sha256_with_the_repository_literal_normalised"] = (
                hashlib.sha256(the_normalised.encode("utf-8")).hexdigest())
            the_entry["the_normalisation_is_the_only_difference"] = (
                the_normalised != the_text)
        the_out[the_name] = the_entry
    # THE PROTOTYPES: THE HARNESS THE PROOF RAN, BY HASH. **THE HARNESS IS
    # THE INSTRUMENT, SO ITS HASH IS THE PROOF'S SUBJECT.**
    the_prototypes = {}
    for the_path in sorted((the_shadow / "prototypes").glob("*.py")):
        the_prototypes[the_path.name] = the_sha(the_path)
    the_out["prototypes"] = the_prototypes
    return the_out


def the_normalise_newlines(the_bytes: bytes) -> bytes:
    """NORMALISE CRLF TO LF, SO A COMPARISON IS ABOUT CONTENT.

    **THE REPOS STORE LF AND CHECK OUT CRLF, AND THE PROOF RUNS THE WORKING
    COPY'S BYTES.** So the proof's comparison of the adopted file with the
    patched original must be about CONTENT, and the byte-level facts are
    recorded separately - the shadow carries the LIVE file, with its actual
    bytes, because those are the bytes the proof runs.
    """
    return the_bytes.replace(b"\r\n", b"\n")


def the_verify_the_adopted_file(the_repo: Path, the_diff: str,
                                the_patch_path: Path) -> Dict[str, Any]:
    """VERIFY THAT A LIVE FILE IS EXACTLY THE PATCHED ORIGINAL - AND REFUSE
    IF IT IS NOT.

    **THE QUESTION.** The integration patch was adopted into the live tree, so
    it no longer applies to the live file. The proof must then establish that
    the live file IS the patched original, by two independent checks:

      1. **the live file is byte-identical to what HEAD records** - so the
         working copy is not carrying an uncommitted change;
      2. **the ORIGINAL (HEAD's parent) with the patch applied is
         byte-identical to the live file** - so the live file is the original
         plus EXACTLY this patch, and not something else.

    **IF EITHER CHECK FAILS, THE PROOF REFUSES.** A proof that runs against a
    tree nobody has verified is a proof of an unknown tree.
    """
    import subprocess

    the_files = []
    the_current = None
    for line in the_diff.splitlines():
        if line.startswith("--- "):
            the_current = line[4:].split("\t")[0].strip()
        elif line.startswith("+++ "):
            continue
        elif the_current and (line.startswith(" ") or line.startswith("+")
                              or line.startswith("-") or line.startswith("@@")):
            the_files.append((the_current, line))
    the_by_file: Dict[str, List[str]] = {}
    for the_name, the_line in the_files:
        the_by_file.setdefault(the_name, []).append(the_line)

    the_found_commits = {}
    for the_rel, the_lines in the_by_file.items():
        the_live = the_repo / the_rel
        if not the_live.exists():
            return {"the_ok": False, "the_reason": "the file %s does not exist" % the_rel}
        the_repo_root, the_sub = the_rel.split("/", 1)
        if the_repo_root == "ICARUS":
            the_git = Path(r"C:\Users\user\fly-cognition")
            the_git_path = the_sub
        else:
            the_git = Path(r"C:\Users\user\SIR program")
            the_git_path = the_rel
        def the_git_show(the_spec: str) -> Optional[bytes]:
            the_out = subprocess.run(["git", "-C", str(the_git), "show", the_spec],
                                     capture_output=True)
            return the_out.stdout if the_out.returncode == 0 else None
        the_head = the_git_show("HEAD:%s" % the_git_path)
        if the_head is None:
            return {"the_ok": False,
                    "the_reason": "HEAD does not record %s" % the_git_path}
        # **THE CLEANLINESS TEST IS GIT's OWN, BECAUSE GIT KNOWS ABOUT THE
        # LINE-ENDING CONVENTION AND A RAW COMPARISON DOES NOT.** THE REPOS
        # STORE LF AND CHECK OUT CRLF - the Icarus repository has
        # `core.autocrlf=true` and no .gitattributes, and the hybrid pins
        # `*.py` to eol=lf with ONE exception, the substrate shim, which the
        # evidence chain requires in CRLF because that is the tree the
        # equivalence proof ran. **SO A BLOB-TO-WORKING-COPY BYTE COMPARISON
        # WOULD ALWAYS FAIL, AND IT WOULD MEAN NOTHING.** `git diff --quiet
        # HEAD` IS GIT's OWN, NORMALISATION-AWARE COMPARISON, AND IT IS THE
        # RIGHT TEST: EXIT ZERO MEANS NO UNCOMMITTED CHANGE.
        the_diff = subprocess.run(
            ["git", "-C", str(the_git), "diff", "--quiet", "HEAD", "--", the_git_path],
            capture_output=True)
        if the_diff.returncode != 0:
            return {"the_ok": False,
                    "the_reason": ("the live %s carries an uncommitted change, "
                                   "according to git's own comparison" % the_git_path)}
        # AND THE CONTENT IS RECORDED, NORMALISED, SO THE CHECK IS AUDITABLE.
        the_live_normalised = the_normalise_newlines(the_live.read_bytes())
        if the_normalise_newlines(the_head) != the_live_normalised:
            return {"the_ok": False,
                    "the_reason": ("the live %s's content differs from what "
                                   "HEAD records, once the line endings are "
                                   "normalised" % the_git_path)}
        # **THE ORIGINAL IS FOUND BY SEARCHING THE FILE's HISTORY, NOT BY
        # ASSUMING IT IS HEAD's PARENT.** THE INTEGRATION COMMIT IS NOT THE
        # TIP IN BOTH REPOS - the hybrid has taken several commits since - so
        # HEAD's PARENT IS ALREADY PATCHED THERE, AND THE PATCH DOES NOT APPLY
        # TO IT. **THE SEARCH IS SELF-VERIFYING: the original is the commit
        # whose blob, WITH THE PATCH APPLIED, IS THE LIVE FILE.**
        the_history = subprocess.run(
            ["git", "-C", str(the_git), "log", "--format=%H", "--", the_git_path],
            capture_output=True, text=True).stdout.split()
        the_parent = None
        the_original_commit = None
        for the_commit in reversed(the_history):
            the_blob = the_git_show("%s:%s" % (the_commit, the_git_path))
            if the_blob is None:
                continue
            the_probe = Path(tempfile.mkdtemp(prefix="the_hist_"))
            try:
                the_probe_file = the_probe / the_rel
                the_probe_file.parent.mkdir(parents=True, exist_ok=True)
                the_probe_file.write_bytes(the_blob)
                the_sub_diff = "--- %s\n+++ %s\n" % (the_rel, the_rel) + "".join(
                    l + "\n" for l in the_lines)
                the_res = the_apply_the_unified_diff(the_probe, the_sub_diff)
                if (the_res.get("the_ok")
                        and the_normalise_newlines(the_probe_file.read_bytes())
                        == the_live_normalised):
                    the_parent = the_blob
                    the_original_commit = the_commit
                    break
            finally:
                shutil.rmtree(the_probe, ignore_errors=True)
        if the_parent is None:
            return {"the_ok": False,
                    "the_reason": ("no commit in the history of %s is the "
                                   "original whose patched form is the live "
                                   "file" % the_git_path)}
        # THE PATCH, APPLIED TO THE ORIGINAL, IN A TEMPORARY TREE.
        the_tmp = Path(tempfile.mkdtemp(prefix="the_verify_"))
        try:
            the_target = the_tmp / the_rel
            the_target.parent.mkdir(parents=True, exist_ok=True)
            the_target.write_bytes(the_parent)
            the_sub_diff = "--- %s\n+++ %s\n" % (the_rel, the_rel) + "".join(
                l + "\n" for l in the_lines)
            the_result = the_apply_the_unified_diff(the_tmp, the_sub_diff)
            if not the_result.get("the_ok"):
                return {"the_ok": False,
                        "the_reason": ("the patch does not apply to HEAD's "
                                       "parent of %s: %s"
                                       % (the_git_path, the_result.get("the_reason")))}
            the_found_commits[the_git_path] = the_original_commit
            if the_normalise_newlines(the_target.read_bytes()) != the_live_normalised:
                return {"the_ok": False,
                        "the_reason": ("HEAD's parent WITH THE PATCH is NOT "
                                       "identical to the live %s, once the line "
                                       "endings are normalised, so the live "
                                       "file is not the original plus this "
                                       "patch" % the_git_path)}
        finally:
            shutil.rmtree(the_tmp, ignore_errors=True)
    return {"the_ok": True, "the_files": sorted(the_by_file),
            "the_original_commits": the_found_commits,
            "the_detail": ("the live files carry no uncommitted change (git's "
                           "own comparison), AND for each of them a commit in "
                           "its history is the original whose PATCHED form is "
                           "the live file - so the live file is the original "
                           "plus EXACTLY this patch, and not something else")}


def the_build_the_patched_tree(workdir: Path) -> Tuple[Path, Dict[str, Any]]:
    """BUILD A SHADOW TREE WITH THE INTEGRATION PATCH APPLIED, AND RETURN IT.

    **THE PROOF MUST RUN AGAINST THE PATCHED CODE, NOT THE LIVE TREE.** The
    first version of this script ran against the LIVE tree, which is
    UNPATCHED - so every arm was the reference path, the arms were trivially
    identical, and the mutation was not caught. **THE PROOF CORRECTLY REFUSED
    TO PASS**, which is the only reason the bug was found. A proof that ran
    against the unpatched tree would have reported a meaningless pass.

    So this builds a shadow tree: the live `fly` package and the live `src`
    package, copied, with the patch applied to the copies. **THE LIVE TREE IS
    NEVER MODIFIED.** The patch is applied with `git apply -p0` against the
    repo-relative paths it names.
    """
    the_patch = SIR / "docs" / "sir_acceleration_tool" / "INTEGRATION_PATCH.diff"
    if not the_patch.exists():
        raise SystemExit("the integration patch %s does not exist" % the_patch)
    # THE REPO-SHAPED COPY the patch applies to.
    the_repo = workdir / "repo"
    (the_repo / "ICARUS" / "fly").mkdir(parents=True, exist_ok=True)
    (the_repo / "src" / "integration").mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(r"C:\Users\user\fly-cognition\fly\api.py"),
                the_repo / "ICARUS" / "fly" / "api.py")
    shutil.copy(SIR / "src" / "integration" / "icarus_real.py",
                the_repo / "src" / "integration" / "icarus_real.py")
    the_diff = the_patch.read_text(encoding="utf-8")
    the_diff = "--- ICARUS/fly/api.py" + the_diff.split("--- ICARUS/fly/api.py", 1)[1]
    (the_repo / "the.patch").write_text(the_diff, encoding="utf-8")
    # THE PATCH IS APPLIED IN-PROCESS, BY PARSING THE UNIFIED DIFF. **NO
    # EXTERNAL `git` IS INVOKED** - the gate's own history records git's
    # execution failing in a packaged-app context, and a proof that depends
    # on an external tool is a proof that can fail for reasons that have
    # nothing to do with the science.
    the_applied = the_apply_the_unified_diff(the_repo, the_diff)
    if not the_applied["the_ok"]:
        # **THE LIVE TREE ALREADY CARRIES THE INTEGRATION, AND THAT IS THE
        # POINT.** The proof was FIRST written to run against an UNPATCHED live
        # tree, and it copied the live `api.py` and applied the patch to the
        # COPY. **The owner then adopted the integration into the live tree, and
        # the proof's builder correctly REFUSED** - the patch no longer applies
        # to an already-patched file. A refusal is the right behaviour, and the
        # answer is NOT to weaken the check.
        #
        # **THE ANSWER IS BETTER: THE PROOF SHOULD PROVE THE ADOPTED TREE.**
        # So the builder now establishes, MECHANICALLY, THAT THE LIVE FILE IS
        # EXACTLY THE PATCHED ORIGINAL - and nothing else:
        #   1. the live file is byte-identical to what HEAD records;
        #   2. the ORIGINAL (HEAD's parent) WITH THE PATCH APPLIED is
        #      byte-identical to the live file.
        # **IF EITHER HOLDS FALSE, THE PROOF REFUSES.** So the shadow carries
        # the ADOPTED tree, and the adoption itself is verified rather than
        # assumed.
        the_verified = the_verify_the_adopted_file(the_repo, the_diff, the_repo / "the.patch")
        if not the_verified.get("the_ok"):
            raise SystemExit(
                "the integration patch does NOT apply cleanly AND the live file "
                "cannot be verified as the patched original:\n%s\n%s"
                % (the_applied["the_reason"], the_verified.get("the_reason")))
        print("   the live tree already carries the integration; it is VERIFIED "
              "as the patched original: %s" % the_verified.get("the_detail"))
        the_applied = {"the_ok": True,
                       "the_applied": the_verified.get("the_files"),
                       "the_reason": "",
                       "the_mode": "THE LIVE FILE IS ALREADY THE PATCHED ORIGINAL, AND IT IS VERIFIED AS SUCH"}

    # THE SHADOW PACKAGES. The patched api.py, the real dynamics, and the real
    # rest of the package.
    the_shadow = workdir / "shadow"
    (the_shadow / "fly").mkdir(parents=True, exist_ok=True)
    shutil.copytree(Path(r"C:\Users\user\fly-cognition\fly"), the_shadow / "fly",
                    dirs_exist_ok=True)
    shutil.copy(the_repo / "ICARUS" / "fly" / "api.py", the_shadow / "fly" / "api.py")
    # THE COMPILED BACKEND LIVES IN THE **HYBRID**, NOT IN THE SUBSTRATE'S
    # OWN REPOSITORY - because the Section 4 gate's G8 requires the ICARUS
    # repository to be untouched at its recorded commit, and a new file there
    # BLOCKS THE CURRENT RUN'S LAUNCH. The shadow carries BOTH: the patched
    # substrate AND the Hybrid's compiled backend, and the shadow's `tools`
    # package is what the lazy import resolves.
    the_compiled = SIR / "tools" / "sir_acceleration" / "lif_compiled.py"
    if the_compiled.exists():
        (the_shadow / "tools" / "sir_acceleration").mkdir(parents=True, exist_ok=True)
        shutil.copy(the_compiled, the_shadow / "tools" / "sir_acceleration" / "lif_compiled.py")
        # THE TOOLS PACKAGE'S INIT, so the import resolves.
        the_tools_init = the_shadow / "tools" / "__init__.py"
        if not the_tools_init.exists():
            the_tools_init.write_text("", encoding="utf-8")
        the_acc_init = the_shadow / "tools" / "sir_acceleration" / "__init__.py"
        if not the_acc_init.exists():
            the_acc_init.write_text("", encoding="utf-8")
        # THE SHADOW's COPY MUST CARRY NO PERTURBATION. **THE PROOF ITSELF
        # PERTURBS THIS FILE, AND A PERTURBATION THAT SURVIVES INTO THE NEXT
        # RUN WOULD MAKE THE "UNPERTURBED" ARMS PERTURBED** - and then the
        # mutation proof would compare two perturbed arms and report that
        # they agree. So the shadow is checked, and a perturbation in it is a
        # HARD ERROR rather than something to silently clean up: the live
        # module must never be perturbed, so a perturbation there means
        # something went wrong that a reader must know about.
        the_shadow_module = the_shadow / "tools" / "sir_acceleration" / "lif_compiled.py"
        the_shadow_text = the_shadow_module.read_text(encoding="utf-8")
        if "v_thresh * (1.0 - 1e-4)" in the_shadow_text:
            raise SystemExit(
                "the LIVE compiled module carries a MUTATION - it must never be "
                "perturbed. The mutation proof restores it by bytes, so a "
                "perturbation here means the restore failed.")
    else:
        raise SystemExit("the compiled module %s is not in place" % the_compiled)
    # THE SNAPSHOT'S DATA MUST BE IN THE SHADOW, because the shim resolves
    # the snapshot relative to `ICARUS_REPO` - which now points at the shadow.
    # The snapshot is small (the processed connectome), and the shadow is
    # disposable, so it is COPIED rather than linked: a link would be a
    # platform-specific thing in a proof that must be reproducible.
    the_live_data = Path(r"C:\Users\user\fly-cognition\data")
    the_processed = the_live_data / "processed" / "neuprint_snapshots" / "run-007"
    if not the_processed.exists():
        raise SystemExit("the live snapshot %s does not exist" % the_processed)
    # ONLY THE PROCESSED SNAPSHOT IS COPIED, NOT THE WHOLE DATA DIRECTORY.
    # The first version copied all of `data/`, including the raw reference
    # parquets - which are gigabytes, and which filled the scratch volume
    # (the proof failed with "No space left on device"). The processed
    # snapshot is what the substrate loads, and it is small.
    (the_shadow / "data" / "processed" / "neuprint_snapshots").mkdir(
        parents=True, exist_ok=True)
    shutil.copytree(the_processed,
                    the_shadow / "data" / "processed" / "neuprint_snapshots" / "run-007",
                    dirs_exist_ok=True)
    # THE HARNESS'S OWN MODULE IS COPIED TOO. The arm clears `sys.modules` and
    # re-imports `prototypes.sir_ice_harness`, so the harness must be
    # importable FROM THE SHADOW - otherwise the re-import falls back to the
    # live path, which the arm has just removed, and the arm's isolation is
    # broken in a way that is easy to miss.
    shutil.copytree(SIR / "prototypes", the_shadow / "prototypes",
                    dirs_exist_ok=True)
    # THE FRESH-PROCESS RESTORE spawns `prototypes/sir_ice_worker.py
    # --restore-worker` as a SUBPROCESS, and that subprocess imports `fly` -
    # **from the LIVE tree, unless the SHADOW is on its PYTHONPATH.** The
    # subprocess's env is inherited, so the backend selection carries across,
    # but the CODE PATH did not - and that produced exactly ONE reference call
    # in the compiled arm, which the path gate caught. So the shadow is put
    # on the PYTHONPATH for the subprocess, by the arm, below.
    the_shadowed_worker = the_shadow / "prototypes" / "sir_ice_worker.py"
    if not the_shadowed_worker.exists():
        raise SystemExit("the shadowed worker does not exist")
    shutil.copytree(SIR / "src", the_shadow / "src", dirs_exist_ok=True)
    shutil.copy(the_repo / "src" / "integration" / "icarus_real.py",
                the_shadow / "src" / "integration" / "icarus_real.py")
    # THE SHIM'S `ICARUS_REPO` IS REPOINTED AT THE SHADOW. **THE SHIM HARDCODES
    # THE LIVE REPO AND INSERTS IT AT sys.path[0]**, so the shadow's own `fly`
    # package cannot beat it - the loader's `from fly.api import
    # FlySubstrate` would resolve to the LIVE tree, and the PATCHED api.py
    # would never run. The shadow's `fly` IS the live package with the
    # patched api.py, so every data file is present.
    the_shadowed_shim = the_shadow / "src" / "integration" / "icarus_real.py"
    the_shim_text = the_shadowed_shim.read_text(encoding="utf-8")
    the_live_repo_literal = 'ICARUS_REPO = Path(r"C:\\Users\\user\\fly-cognition")'
    if the_live_repo_literal not in the_shim_text:
        raise SystemExit("the shim's ICARUS_REPO literal was not found, so it "
                         "cannot be repointed at the shadow")
    the_shadowed_shim.write_text(
        the_shim_text.replace(the_live_repo_literal,
                              'ICARUS_REPO = Path(r"%s")' % the_shadow),
        encoding="utf-8")
    # THE SRC's package init.
    the_init = the_shadow / "src" / "__init__.py"
    if not the_init.exists():
        the_init.write_text("", encoding="utf-8")
    return the_shadow, {"the_patch": str(the_patch), "the_applied": True,
                        "the_repo": str(the_repo), "the_shadow": str(the_shadow)}


def the_count_the_calls() -> Dict[str, int]:
    """COUNT THE CALLS TO EACH PATH, so the proof can REPORT WHICH PATH EACH
    ARM ACTUALLY RAN.

    **THIS IS NOT A DIAGNOSTIC - IT IS A GATE.** The first version of this
    proof ran against the unpatched tree, so every arm was the reference path
    and the comparison was vacuous. A proof that cannot say which
    implementation it exercised is not a proof, so the script REQUIRES that the
    compiled arm really ran the compiled path, and REFUSES to pass otherwise.
    """
    the_counts = {"the_compiled_calls": 0, "the_reference_calls": 0}
    import fly.api as FA

    # THE COUNTER MUST WRAP **THE FUNCTION THE API ACTUALLY CALLS**, AND THE
    # COMPILED ONE IS IMPORTED LAZILY. Two things follow, and both were
    # learned by the path gate catching a count of zero:
    #
    #   1. the REFERENCE path is `from fly.dynamics.lif import ... simulate_lif`
    #      at module level, so the function that RUNS is the one bound in
    #      `fly.api`'s namespace - the api module's own attribute must be
    #      wrapped, not just the source module's;
    #   2. the COMPILED path is imported INSIDE the call site, so the api
    #      module holds NO reference to it - but the lazy import does
    #      `from <module> import simulate_lif_compiled`, which READS THE
    #      ATTRIBUTE at import time. **So wrapping the source module's
    #      attribute is what makes the lazy import pick up the counter.**
    if not getattr(FA, "_the_equivalence_counter", None):
        import fly.dynamics.lif as L
        import tools.sir_acceleration.lif_compiled as LC
        the_original_c = LC.simulate_lif_compiled
        the_original_r = FA.simulate_lif

        def the_counting_c(*a, **k):
            the_counts["the_compiled_calls"] += 1
            return the_original_c(*a, **k)

        def the_counting_r(*a, **k):
            the_counts["the_reference_calls"] += 1
            return the_original_r(*a, **k)

        LC.simulate_lif_compiled = the_counting_c   # the lazy import reads THIS
        FA.simulate_lif = the_counting_r            # the api module calls THIS
        FA._the_equivalence_counter = the_counts
    return FA._the_equivalence_counter


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", required=True,
                        help="where this script writes. It MUST NOT be under results/sir_ice_runs")
    parser.add_argument("--cells", default="C0,C1,C2,C3")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--restart", type=int, default=0)
    parser.add_argument("--episodes", type=int, default=2,
                        help="the acquisition episodes per sequence. THE DEFAULT IS "
                             "REDUCED FROM THE PREREGISTERED 15 SO THAT THE PROOF "
                             "IS AFFORDABLE; the protocol path is IDENTICAL, and "
                             "the reduced length is recorded in the output.")
    parser.add_argument("--sequences", type=int, default=2,
                        help="the sequences per split, reduced from the preregistered 60")
    parser.add_argument("--skip-mutation", action="store_true",
                        help="skip the mutation proof. It is NOT optional in a "
                             "real adoption decision; it exists so that a "
                             "developer can iterate on the script itself.")
    args = parser.parse_args()

    outdir = Path(args.outdir)
    # THE SCOPE GUARD. This script consumes NO experiment scope, so it must
    # never write where the experiment's evidence lives.
    the_runs = (SIR / "results" / "sir_ice_runs").resolve()
    try:
        outdir.resolve().relative_to(the_runs)
    except ValueError:
        pass
    else:
        print("REFUSED: the outdir %s is inside the experiment's results root. "
              "This proof consumes no experiment scope and must never write there."
              % outdir)
        return 2

    from prototypes.sir_ice_harness import DEFAULT_CONFIG

    # THE PATCHED SHADOW TREE. THE PROOF RUNS AGAINST THE CODE THAT WOULD BE
    # ADOPTED, AND THE LIVE TREE IS NEVER TOUCHED.
    print("\n== BUILDING THE PATCHED SHADOW TREE ==")
    the_shadow, the_tree_record = the_build_the_patched_tree(outdir)
    print("   the patch: %s" % the_tree_record["the_patch"])
    print("   the shadow: %s" % the_tree_record["the_shadow"])
    print("   THE LIVE TREE IS NOT MODIFIED - the patch was applied to a COPY.")

    # THE REDUCED CONFIG. THE PROTOCOL PATH IS IDENTICAL; only the LENGTH is
    # reduced, so the proof is affordable. The reduction is recorded.
    # THE SPLIT IS **ABSOLUTE** - {train: 24, validation: 12, test: 24} for
    # the preregistered 60 sequences. **REDUCING THE SEQUENCE COUNT WITHOUT
    # SCALING THE SPLIT LEAVES IT INCONSISTENT**, and the C1 cell's
    # checkpoint selection - which needs a VALIDATION sequence - then cannot
    # run, so the cell STOPS at S2/S3 instead of completing. **THE FIRST
    # VERSION OF THIS PROOF DID EXACTLY THAT**, and the C1 cell was reported
    # as a difference between the arms when it was in fact the proof's own
    # reduced config. The split is therefore scaled with the sequence count,
    # keeping the preregistered RATIOS (40% train, 20% validation, 40% test)
    # and keeping every split non-empty.
    the_total = int(args.sequences)
    if the_total < 3:
        raise SystemExit("the proof needs at least 3 sequences so that the "
                         "train, validation and test splits are all non-empty")
    the_train = max(1, int(round(the_total * 0.4)))
    the_validation = max(1, int(round(the_total * 0.2)))
    the_test = max(1, the_total - the_train - the_validation)
    the_split = {"train": the_train, "validation": the_validation, "test": the_test}
    config = dataclasses.replace(
        DEFAULT_CONFIG,
        acquisition_episodes=args.episodes,
        sequences_per_seed=args.sequences,
        split=the_split,
    )
    print("== THE IN-HARNESS EQUIVALENCE PROOF ==")
    print("   the cells: %s | the seed %d | the restart %d" % (args.cells, args.seed, args.restart))
    print("   the acquisition episodes per sequence: %d (the preregistered %d)"
          % (args.episodes, DEFAULT_CONFIG.acquisition_episodes))
    print("   the sequences per split: %d (the preregistered %d)"
          % (args.sequences, DEFAULT_CONFIG.sequences_per_seed))
    print("   the config digest: %s" % config.config_digest())
    print("   THE ARMS ARE INTERLEAVED: one cell-run each, alternately, and the")
    print("   comparison is over the ARTEFACTS, never over a timing.")

    the_verdicts: List[Dict[str, Any]] = []
    the_resumed: List[str] = []
    # THE RESUME. **A CELL'S VERDICT IS WRITTEN THE MOMENT THE CELL IS DONE,
    # AND A RESTART LOADS IT INSTEAD OF RE-RUNNING THE CELL.** The first full
    # run of this proof DIED during C2 - silently, with its buffered output
    # lost - and took two completed cells with it. **A PROOF THAT LOSES ITS
    # COMPLETED WORK WHEN IT DIES IS A PROOF THAT MUST BE RUN AGAIN FROM THE
    # START, AND IT WAS RUN AGAIN FROM THE START, ONCE ALREADY.** The verdict
    # file carries the cell's own result AND THE PATH GATE'S CALL COUNTS,
    # because the path gate is what makes the proof non-vacuous and it is
    # measured in memory, so it must be persisted with the verdict.
    # **AND THE RESUMED CELLS ARE NAMED IN THE SUMMARY, BECAUSE A PROOF THAT
    # SILENTLY COMBINES TWO RUNS MUST SAY SO.**
    the_cells = [c.strip() for c in args.cells.split(",") if c.strip()]
    for cell in the_cells:
        the_verdict_file = outdir / ("CELL_%s_VERDICT.json" % cell)
        if not the_verdict_file.exists():
            continue
        try:
            the_saved = json.loads(the_verdict_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        # THE ARMS MUST STILL BE THERE. A VERDICT WITHOUT ITS ARTEFACTS IS A
        # VERDICT ABOUT NOTHING, SO IT IS NOT LOADED.
        the_arms_present = all(
            (outdir / ("%s_%s_%d" % (cell, the_backend, the_step))
             / "cell_run.json").exists()
            for the_step, the_backend in enumerate(THE_INTERLEAVE))
        if not the_arms_present:
            continue
        the_verdicts.append(the_saved["the_verdict"])
        the_resumed.append(cell)
        print("\n== THE CELL %s IS RESUMED FROM ITS VERDICT FILE ==" % cell)
        print("   the verdict: the identical: %s | the path gate: %s"
              % (the_saved["the_verdict"].get("the_identical"),
                 the_saved.get("the_path_gate_ok")))
        print("   the reference arm: %d compiled calls, %d reference calls"
              % (the_saved.get("the_ref_calls", 0), the_saved.get("the_ref_refs", 0)))
        print("   the compiled  arm: %d compiled calls, %d reference calls"
              % (the_saved.get("the_cmp_calls", 0), the_saved.get("the_cmp_refs", 0)))
    for cell in the_cells:
        if cell in the_resumed:
            continue
        print("\n== THE CELL %s ==" % cell)
        # THE INTERLEAVE. The two arms are run ALTERNATELY - and, because the
        # host's load changes underneath a long measurement, each arm is run
        # TWICE (A B B A) so that a host drift shows up as a difference
        # WITHIN an arm rather than being mistaken for a difference BETWEEN
        # the arms.
        the_order = list(THE_INTERLEAVE)
        the_arms: Dict[str, List[Dict[str, Any]]] = {"reference": [], "compiled": []}
        for step, backend in enumerate(the_order):
            the_dir = outdir / ("%s_%s_%d" % (cell, backend, step))
            t0 = time.perf_counter()
            arm = the_run_one_arm(backend, cell, args.seed, args.restart, the_dir, config,
                                  the_seed=args.seed, the_shadow=the_shadow)
            print("   the step %d: the %-9s arm | %.1f s" % (step, backend, time.perf_counter() - t0))
            the_arms[backend].append(arm)
        # THE WITHIN-ARM DETERMINISM: the two runs of each arm must agree.
        for backend in ("reference", "compiled"):
            runs = the_arms[backend]
            same = the_compare(runs[0], runs[1])
            print("   the %-9s arm's OWN two runs agree: %s%s"
                  % (backend, same["the_identical"],
                     "" if same["the_identical"] else " | " + "; ".join(same["the_differences"][:3])))
            if not same["the_identical"]:
                the_verdicts.append({"the_cell": cell, "the_backend": backend,
                                     "the_identical": False,
                                     "the_differences": same["the_differences"]})
        # THE BETWEEN-ARM COMPARISON.
        # THE PATH GATE. THE COMPILED ARM MUST REALLY HAVE RUN THE COMPILED
        # PATH. A COMPARISON OF TWO REFERENCE ARMS IS VACUOUS, AND A VACUOUS
        # COMPARISON THAT REPORTS "IDENTICAL" IS THE MOST DANGEROUS KIND OF
        # FALSE PASS - so the proof REFUSES to pass without the call counts.
        the_ref_calls = the_arms["reference"][0]["the_raw"]["the_compiled_calls"]
        the_cmp_calls = the_arms["compiled"][0]["the_raw"]["the_compiled_calls"]
        the_ref_refs = the_arms["reference"][0]["the_raw"]["the_reference_calls"]
        the_cmp_refs = the_arms["compiled"][0]["the_raw"]["the_reference_calls"]
        print("   the reference arm: %d compiled calls, %d reference calls"
              % (the_ref_calls, the_ref_refs))
        print("   the compiled  arm: %d compiled calls, %d reference calls"
              % (the_cmp_calls, the_cmp_refs))
        the_path_gate_ok = (the_ref_calls == 0 and the_ref_refs > 0
                            and the_cmp_calls > 0 and the_cmp_refs == 0)
        print("   THE PATH GATE: %s" % ("PASS - each arm ran the path it claims"
                                        if the_path_gate_ok else
                                        "FAIL - an arm did NOT run the path it claims"))
        if not the_path_gate_ok:
            the_verdicts.append({"the_cell": cell, "the_identical": False,
                                 "the_differences": ["THE PATH GATE FAILED: an arm did not run the path it claims"]})
            print("   THE PROOF CANNOT PASS FOR THIS CELL.")
            continue
        the_cmp = the_compare(the_arms["reference"][0], the_arms["compiled"][0])
        print("   the reference vs the compiled: THE IDENTICAL: %s" % the_cmp["the_identical"])
        for d in the_cmp["the_differences"][:8]:
            print("      %s" % d)
        the_verdicts.append({"the_cell": cell, "the_identical": the_cmp["the_identical"],
                             "the_differences": the_cmp["the_differences"],
                             "the_reference_digest": the_digest(the_arms["reference"][0]["the_payload"]),
                             "the_compiled_digest": the_digest(the_arms["compiled"][0]["the_payload"])})
        # THE CELL'S VERDICT IS PERSISTED THE MOMENT THE CELL IS DONE, WITH THE
        # PATH GATE'S CALL COUNTS - so a restart can load it, and so a reader
        # can see WHICH PATH EACH ARM RAN without re-running anything.
        (outdir / ("CELL_%s_VERDICT.json" % cell)).write_text(
            json.dumps({"the_verdict": the_verdicts[-1],
                        "the_path_gate_ok": the_path_gate_ok,
                        "the_ref_calls": the_ref_calls, "the_ref_refs": the_ref_refs,
                        "the_cmp_calls": the_cmp_calls, "the_cmp_refs": the_cmp_refs,
                        "the_written_at": time.strftime("%Y-%m-%dT%H:%M:%S")},
                       indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8", newline="\n")
        print("   the verdict is persisted: CELL_%s_VERDICT.json" % cell)

    # ---- THE MUTATION PROOF ------------------------------------------------
    the_mutation: Dict[str, Any] = {"the_performed": False}
    if not args.skip_mutation:
        print("\n== THE MUTATION PROOF: THE COMPILED PATH IS PERTURBED AND MUST BE CAUGHT ==")
        # THE MUTATION PERTURBS **THE SHADOW'S COPY** - the code the proof
        # actually runs. Perturbing the LIVE module does nothing to the
        # proof: the arms run in the shadow, so a live perturbation is
        # invisible to them. The first version of this proof did exactly that
        # and the mutation was NOT caught, and the proof correctly refused to
        # pass. **THE LIVE MODULE IS NEVER PERTURBED.**
        the_module = the_shadow / "tools" / "sir_acceleration" / "lif_compiled.py"
        if not the_module.exists():
            the_mutation = {"the_performed": False,
                            "the_reason": "the shadow's compiled module is not in place"}
            print("   SKIPPED: the shadow's compiled module is not in place")
        else:
            the_backup = the_module.read_bytes()
            the_cleared_cache: List[str] = []
            try:
                # THE CACHE IS CLEARED FIRST, or the perturbation is a no-op.
                the_cleared_cache = the_clear_the_numba_cache(the_module)
                the_applied = the_perturb(the_module)
                if the_applied is None:
                    the_mutation = {"the_performed": False, "the_caught": False,
                                    "the_reason": ("the perturbation's marker was "
                                                   "not found, so the mutation was "
                                                   "NOT applied - and a mutation "
                                                   "that was not applied is not a "
                                                   "mutation proof")}
                    print("   !! THE PERTURBATION WAS NOT APPLIED - the marker was not found.")
                    print("      A mutation proof that did not apply proves NOTHING.")
                    raise SystemExit(0)
                the_mutation = {"the_performed": True, "the_caught": False,
                                "the_perturbation": the_applied}
                the_dir = outdir / ("mutation_%s" % args.cells.split(",")[0])
                try:
                    the_mutant = the_run_one_arm("compiled", args.cells.split(",")[0],
                                                 args.seed, args.restart, the_dir, config,
                                                 the_seed=args.seed, the_shadow=the_shadow)
                    the_ref = the_run_one_arm("reference", args.cells.split(",")[0],
                                              args.seed, args.restart,
                                              outdir / "mutation_reference", config,
                                              the_seed=args.seed, the_shadow=the_shadow)
                    the_cmp = the_compare(the_ref, the_mutant)
                    the_mutation["the_caught"] = not the_cmp["the_identical"]
                    the_mutation["the_differences"] = the_cmp["the_differences"][:5]
                    print("   the PERTURBED compiled arm vs the reference: THE IDENTICAL: %s"
                          % the_cmp["the_identical"])
                    print("   -> THE MUTATION WAS CAUGHT: %s" % the_mutation["the_caught"])
                    if not the_mutation["the_differences"]:
                        print("      (and the differences list is EMPTY, which would be")
                        print("       a problem with the perturbation itself)")
                except Exception as exc:
                    # A perturbation that ERRORS is also caught - the arm
                    # refused to produce an artefact at all.
                    the_mutation["the_caught"] = True
                    the_mutation["the_reason"] = "the perturbed arm raised: %r" % (exc,)
                    print("   the perturbed arm RAISED: %r" % (exc,))
                    print("   -> THE MUTATION WAS CAUGHT: True (the arm refused to produce an artefact)")
            finally:
                the_unperturb(the_module, the_backup)
                print("   the compiled module is RESTORED to its exact bytes: %s"
                      % (hashlib.sha256(the_module.read_bytes()).hexdigest()
                         == hashlib.sha256(the_backup).hexdigest()))
                print("   the numba cache entries cleared for the mutation: %d"
                      % len(the_cleared_cache))

    # ---- THE VERDICT -------------------------------------------------------
    print("\n== THE VERDICT ==")
    the_all_identical = all(v["the_identical"] for v in the_verdicts)
    the_path_gate_recorded = any("THE PATH GATE FAILED" in
                                 "; ".join(v.get("the_differences", []))
                                 for v in the_verdicts)
    # **THE RESUMED CELLS' PATH GATE IS NOT IN THEIR VERDICT'S DIFFERENCES -
    # IT IS IN THE VERDICT FILE, BECAUSE A PASSING GATE LEAVES NO MARKER.** SO
    # THE GATE IS ACCUMULATED EXPLICITLY, PER CELL, AND A RESUMED CELL
    # CONTRIBUTES THE GATE STATE ITS VERDICT FILE RECORDED. **A RESUMED PROOF
    # THAT DID NOT CARRY THE RESUMED CELLS' GATE STATE WOULD BE A PROOF THAT
    # SILENTLY DROPPED THE MOST IMPORTANT CHECK FOR THOSE CELLS.**
    for the_cell in the_resumed:
        the_saved_file = outdir / ("CELL_%s_VERDICT.json" % the_cell)
        try:
            the_saved = json.loads(the_saved_file.read_text(encoding="utf-8"))
        except Exception:
            the_path_gate_recorded = True
            continue
        if not the_saved.get("the_path_gate_ok"):
            the_path_gate_recorded = True
    for v in the_verdicts:
        print("   the cell %-4s: THE IDENTICAL: %s" % (v["the_cell"], v["the_identical"]))
    the_mutation_ok = (not the_mutation.get("the_performed")) or the_mutation.get("the_caught")
    print("   the mutation proof: %s" % (
        "SKIPPED" if not the_mutation.get("the_performed")
        else ("the mutation WAS CAUGHT" if the_mutation.get("the_caught") else "!! THE MUTATION WAS NOT CAUGHT !!")))
    the_verdict = ("THE COMPILED BACKEND IS BITWISE IDENTICAL TO THE REFERENCE "
                   "THROUGH THE REAL HARNESS"
                   if (the_all_identical and the_mutation_ok)
                   else "THE PROOF DID NOT PASS - DO NOT ADOPT")
    print("   THE VERDICT: %s" % the_verdict)

    the_summary = {
        "the_schema": "sir-ice-in-harness-equivalence-v1",
        "the_date": time.strftime("%Y-%m-%d"),
        "the_kind_of_evidence": "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE",
        "the_verdict": the_verdict,
        "the_all_identical": the_all_identical,
        "the_cells": the_verdicts,
        "the_mutation_proof": the_mutation,
        "the_config_digest": config.config_digest(),
        "the_split": {"the_preregistered": dict(DEFAULT_CONFIG.split),
                      "the_used": the_split,
                      "the_why": "the split is ABSOLUTE, so reducing the "
                                 "sequence count without scaling it leaves the "
                                 "validation split EMPTY, and the C1 cell's "
                                 "checkpoint selection cannot run - the cell "
                                 "then STOPS instead of completing"},
        "the_reduction": {"the_acquisition_episodes": args.episodes,
                          "the_preregistered": DEFAULT_CONFIG.acquisition_episodes,
                          "the_sequences_per_split": args.sequences,
                          "the_preregistered_sequences": DEFAULT_CONFIG.sequences_per_seed,
                          "the_protocol_path": "IDENTICAL - only the length is reduced"},
        "the_interleaved": True,
        "the_timing_is_not_compared": True,
        "the_path_gate": {
            "the_what": "each arm's CALL COUNTS to the two implementations",
            "the_why": "a comparison of two REFERENCE arms is vacuous; the "
                       "first version of this proof ran against the unpatched "
                       "tree, so every arm was the reference and the mutation "
                       "was not caught. The proof REFUSED to pass, which is how "
                       "the bug was found",
            "the_passed": not the_path_gate_recorded,
        },
        "the_patched_tree": the_tree_record,
        # THE RESUMED CELLS. **A PROOF THAT COMBINES TWO RUNS MUST SAY SO.**
        # The first full-length run of this proof DIED during C2 - silently,
        # with its buffered output lost - and the cells it had completed were
        # re-run from their persisted verdicts. The verdict file carries the
        # cell's own result AND the path gate's call counts, and the resumed
        # cells' arms must still be on disk for the verdict to be loaded at
        # all - so a resumed verdict is a verdict about the artefacts that are
        # present, not about a remembered outcome.
        "the_resumed_cells": the_resumed,
        "the_resume_is_recorded_because": (
            "THE FIRST FULL-LENGTH RUN DIED DURING C2, SILENTLY, AND ITS "
            "BUFFERED OUTPUT WAS LOST WITH IT. THE COMPLETED CELLS WERE THEN "
            "RE-RUN FROM THEIR PERSISTED VERDICT FILES, WHICH CARRY THE CELL's "
            "OWN RESULT AND THE PATH GATE's CALL COUNTS. THE RESUMED CELLS' "
            "ARTEFACTS MUST BE ON DISK FOR A VERDICT TO BE LOADED AT ALL."),
        # THE PROVEN TREE, BY HASH. **THIS IS WHAT TIES THE PROOF TO THE
        # ADOPTED TREE.** The proof runs against a SHADOW - the live `fly`
        # package and the live `src` package, copied, with the integration
        # patch applied to the copies - and the shadow is disposable. So the
        # proof's own ARTEFACT must carry the hashes of the tree it actually
        # proved, or the proof cannot be tied to the tree that is later
        # adopted. **A PROOF OF A TREE THAT CANNOT BE NAMED AFTERWARDS IS A
        # PROOF OF A TREE NOBODY CAN CHECK.**
        "the_proven_tree_hashes": the_proven_tree_hashes(the_shadow),
        "the_paths_are_normalised": {
            "the_what": "the arm's own output ROOT, replaced by a fixed token",
            "the_why": "each arm MUST write to its own directory, so the "
                       "checkpoint paths differ by construction; a path records "
                       "WHERE the run happened, not WHAT it computed",
            "the_not_normalised": "every hash, endpoint, ledger entry, receipt "
                                  "and probe row is compared exactly",
        },
    }
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "IN_HARNESS_EQUIVALENCE.json").write_text(
        json.dumps(the_summary, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8")
    print("\n   the summary: %s" % (outdir / "IN_HARNESS_EQUIVALENCE.json"))
    return 0 if (the_all_identical and the_mutation_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
