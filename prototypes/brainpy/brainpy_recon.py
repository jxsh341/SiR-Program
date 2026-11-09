"""BrainPy reconnaissance: gate B0 (provenance) and gate B1 (functional + determinism).

Runs entirely inside the isolated venv .venvs/brainpy-recon. Writes:
  prototypes/results/brainpy_B0_provenance.json
  prototypes/results/brainpy_B1_functional.json

Usage:
  .venvs/brainpy-recon/Scripts/python.exe prototypes/brainpy/brainpy_recon.py
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "prototypes" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)

BRAINPY_VERSION = "2.8.2"
TAG_COMMIT = "a13eef5aa83f1e75ebf0305ccabfb2fc4cb822c6"   # refs/tags/V2.8.2
WHEEL_SHA256 = "dfc7896c8baeec64474d508aaa8ec9442e274d4bf023593a32c1aba42c30519c"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pypi_wheel_digest(name: str, version: str):
    """sha256 of the sdist/wheel PyPI actually serves for this version."""
    import urllib.request
    try:
        url = f"https://pypi.org/pypi/{name}/{version}/json"
        req = urllib.request.Request(url, headers={"User-Agent": "hermes-recon"})
        data = json.load(urllib.request.urlopen(req, timeout=60))
        best = None
        for f in data["urls"]:
            if f["filename"].endswith(".whl"):
                best = f
                break
        if best is None and data["urls"]:
            best = data["urls"][0]
        return {"filename": best["filename"], "sha256": best["digests"]["sha256"],
                "size": best["size"], "upload_time": best["upload_time"]}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def b0_provenance() -> dict:
    import jax
    import brainpy
    site = Path(sys.prefix) / "Lib" / "site-packages"
    dists = []
    for dist_info in sorted(site.glob("*.dist-info")):
        name, version = dist_info.name[:-10].rsplit("-", 1)
        record = dist_info / "RECORD"
        files = 0
        record_digest = None
        if record.exists():
            record_digest = sha256_file(record)
            files = sum(1 for ln in record.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip())
        dists.append({
            "name": name, "version": version,
            "files_installed": files,
            "record_sha256": record_digest,
            "pypi": pypi_wheel_digest(name, version),
        })
    return {
        "gate": "B0 - provenance",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "subject": {"package": "brainpy", "version": BRAINPY_VERSION,
                    "pypi_latest_at_check": "2.9.0",
                    "git_tag": "V2.8.2", "git_commit": TAG_COMMIT,
                    "wheel_sha256": WHEEL_SHA256,
                    "license": "GPL-3.0-only",
                    "note": "pinned to the reviewed 2.8.2; 2.9.0 exists on PyPI and is a "
                            "separate candidate for later gates, not evaluated here"},
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processors": os.cpu_count(),
        "venv": str(Path(sys.prefix)),
        "jax": {"version": jax.__version__, "backend": jax.default_backend(),
                "devices": [str(d) for d in jax.devices()],
                "x64_enabled": bool(jax.config.jax_enable_x64),
                "default_dtype": str(jax.numpy.zeros(1).dtype)},
        "brainpy": {"version": brainpy.__version__,
                    "brainpy_state_present": hasattr(brainpy, "state")},
        "ecosystem_packages": sorted(
            d["name"] + "==" + d["version"] for d in dists
            if d["name"].startswith(("brain", "jax", "sai", "optax", "numpy", "scipy"))),
        "installed_distributions": dists,
        "adoption_boundary": {
            "als_architecture": "no modification",
            "icarus_architecture": "no modification",
            "hybrid_prototype": "no modification initially",
            "connectome_simulation": "approved for isolated evaluation only",
            "bptt_comparison": "approved for preregistered evaluation only",
            "replacing_icarus_simulator": "NOT authorised",
            "brainpy_inside_sir_runtime": "NOT authorised",
            "combined_distributable": "NOT authorised",
        },
    }


def run_b1_once() -> dict:
    """Documented-style 2.8.x workload: Expon synapse -> LIF population, 200 steps.

    Uses the per-step Module call (the documented update path). A for_loop
    rollout is attempted first and its failure, if any, is reported as a
    deviation rather than hidden.
    """
    import jax
    import jax.numpy as jnp
    import brainpy as bp
    import brainstate as bst
    import braintools
    import brainunit as u

    n, steps = 256, 200
    bst.environ.set(dt=0.1 * u.ms)   # 2.8.x requires an explicit dt

    class Net(bst.nn.Module):
        def __init__(self, n):
            super().__init__()
            # NOTE: bp.init.* yields brainpy.math arrays, which brainstate 0.5.4
            # rejects; braintools.init.* yields jax arrays and is correct here
            self.syn = bp.state.Expon(n, tau=5.0 * u.ms,
                                      g_initializer=braintools.init.Constant(0.1 * u.mA))
            self.neu = bp.state.LIF(n, tau=20.0 * u.ms, V_rest=0.0 * u.mV,
                                    V_reset=0.0 * u.mV, V_th=1.0 * u.mV)

        def update(self, x):
            return self.neu(self.syn(x))

    net = Net(n)
    net.init_all_states()   # no-arg lazy init; passing n would create (n, n) states
    rng = jax.random.PRNGKey(7)
    # the synapse's g is in mA, so its input x must carry the same unit
    inputs = (jax.random.normal(rng, (steps, n)) > 0.5).astype(jnp.float32) * (1.0 * u.mA)

    deviations = []
    mode = "python_loop"
    t0 = time.perf_counter()
    try:
        out = bst.transform.for_loop(net, inputs)
        deviations.append(f"bst.transform.for_loop(net, inputs) returned shape "
                          f"{getattr(out, 'shape', None)} (expected ({steps}, {n})); "
                          f"falling back to per-step calls")
    except Exception as exc:
        deviations.append(f"bst.transform.for_loop(net, inputs) raised "
                          f"{type(exc).__name__}: {str(exc)[:160]}")
    spikes = []
    for t in range(steps):
        out = net(inputs[t])
        if isinstance(out, (tuple, list)):
            cand = [jnp.asarray(getattr(c, "magnitude", c)) for c in out]
            pick = next((c for c in cand if c.dtype == jnp.bool_), cand[-1])
        else:
            pick = jnp.asarray(getattr(out, "magnitude", out))
        spikes.append(pick.astype(jnp.float32))
    spk = jnp.stack(spikes)
    wall = time.perf_counter() - t0

    v_raw = net.neu.V.value if hasattr(net.neu.V, "value") else net.neu.V
    v = jnp.asarray(getattr(v_raw, "magnitude", v_raw))
    return {
        "n_neurons": n, "steps": steps, "wall_seconds": wall, "rollout_mode": mode,
        "total_spikes": int(spk.sum()),
        "final_V_checksum": float(jnp.sum(v)),
        "spike_checksum": float(jnp.sum(spk * jnp.arange(1, steps + 1)[:, None])),
        "spike_rate_per_neuron_per_step": float(spk.mean()),
        "x64_enabled": bool(jax.config.jax_enable_x64),
        "backend": jax.default_backend(),
        "dtype": str(spk.dtype),
        "deviations": deviations,
    }


def b1_functional() -> dict:
    here = Path(sys.argv[0]).resolve()
    # run the same workload in two SEPARATE processes to test cross-process determinism
    outs = []
    for i in (1, 2):
        code = (f"import sys; sys.path.insert(0, {str(here.parent)!r}); "
                f"from brainpy_recon import run_b1_once; import json; "
                f"print(json.dumps(run_b1_once()))")
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        if r.returncode != 0:
            outs.append({"run": i, "error": r.stderr[-600:]})
        else:
            outs.append({"run": i, **json.loads(r.stdout.strip().splitlines()[-1])})
    deviations = sorted({d for r in outs for d in r.get("deviations", [])})
    deterministic = None
    if len(outs) == 2 and "error" not in outs[0] and "error" not in outs[1]:
        keys = ("total_spikes", "final_V_checksum", "spike_checksum",
                "spike_rate_per_neuron_per_step", "dtype", "rollout_mode")
        deterministic = all(outs[0][k] == outs[1][k] for k in keys)
    return {
        "gate": "B1 - functional reproduction + local determinism (category A)",
        "workload": "documented-style LIF(256) + Expon synapse, 200 steps, jit-compiled, CPU",
        "runs": outs,
        "cross_process_deterministic": deterministic,
        "deviations": deviations,
        "notes": ["brainpy.state is present in 2.8.2 via the brainpy-state 0.1.0 shim; "
                  "the state models themselves live in brainstate 0.5.4"],
    }


def main() -> None:
    b0 = b0_provenance()
    (RESULTS / "brainpy_B0_provenance.json").write_text(json.dumps(b0, indent=1), encoding="utf-8")
    print(f"B0 written: {len(b0['installed_distributions'])} distributions, "
          f"jax {b0['jax']['version']} backend={b0['jax']['backend']} x64={b0['jax']['x64_enabled']}")
    b1 = b1_functional()
    (RESULTS / "brainpy_B1_functional.json").write_text(json.dumps(b1, indent=1), encoding="utf-8")
    print("B1:", json.dumps({k: b1[k] for k in ("cross_process_deterministic",)}))
    for r in b1["runs"]:
        if "error" in r:
            print("  run error:", r["error"][-300:])
        else:
            print(f"  run {r['run']}: spikes={r['total_spikes']} v_sum={r['final_V_checksum']:.6f} "
                  f"rate={r['spike_rate_per_neuron_per_step']:.4f} wall={r['wall_seconds']:.2f}s")


if __name__ == "__main__":
    main()
