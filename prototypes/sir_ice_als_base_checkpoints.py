
"""Produce the ALS's per-seed BASE checkpoints for the experiment's 12 seeds.

The preregistration binds "the ALS's **base** checkpoint for the seed; **the
pre-trained `checkpoint_reversed.pt` must never be used**". The ALS repository
holds base checkpoints for seeds 000 and 001 only, so the remaining ten must
be produced by the ALS's OWN base curriculum - the ALS's own runner, its own
config, its own code, unmodified.

The checkpoints are written to the HYBRID's results area, so the ALS
repository is never modified: it is read, never written.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

SIR = Path("C:/Users/user/SIR program")
ALS = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
OUT = SIR / "results/sir_ice_als_base_checkpoints"

sys.path.insert(0, str(ALS / "src"))

from artificial_system.experiments.runner import run_training_only  # noqa: E402


def main() -> int:
    seeds = list(range(12))
    OUT.mkdir(parents=True, exist_ok=True)
    # the run is executed with its working directory in the HYBRID, so the ALS
    # repository's results directory is untouched
    cwd = Path.cwd()
    os.chdir(SIR)
    try:
        t0 = time.time()
        produced = run_training_only(ALS / "configs/base.yaml",
                                     graph_source="small_world", seeds=seeds)
    finally:
        os.chdir(cwd)
    source_root = SIR / "results/base_train"
    manifest = {}
    for seed in seeds:
        source = source_root / f"seed_{seed:03d}" / "checkpoint.pt"
        if not source.exists():
            print(f"MISSING seed {seed}: {source} was not produced")
            continue
        target = OUT / f"seed_{seed:03d}.pt"
        shutil.copy2(source, target)
        manifest[f"seed_{seed:03d}"] = {
            "path": str(target),
            "bytes": target.stat().st_size,
        }
        print(f"  seed {seed:03d} -> {target.name}")
    (OUT / "BASE_CHECKPOINT_MANIFEST.json").write_text(
        json.dumps({"seeds": seeds, "checkpoints": manifest,
                    "source": "the ALS repository's own base curriculum "
                              "(scripts/train.py -> run_training_only)",
                    "als_repository_modified": False,
                    "elapsed_seconds": round(time.time() - t0, 1)},
                   indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"produced {len(manifest)} per-seed base checkpoints in "
          f"{round(time.time() - t0, 1)} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
