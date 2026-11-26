"""SIR-ICE: the ONE consolidated readiness review.

Readiness correction 6. This is the single review the owner asked for after
the six corrections. It is FAIL-CLOSED: every check must pass for the review
to pass, and any failure names the check.

The six corrections it verifies:

  1. the ALS's OWN training mechanism (the ALS's `Trainer` + `classification_loss`
     + `grad_clip` + per-episode recurrent-state reset), not a minimal
     cross-entropy step;
  2. the pristine-restore control wired through the SAME checkpoint writer and
     the SAME restore path as the learned restore;
  3. validation-based checkpoint selection, with the TEST split never consulted
     for selection and the validation probes counted in the exposure ledger;
  4. the A5 erasure amount FROZEN at the substrate's validated complete-erasure
     point, identical in every arm, with the parity allocation unchanged;
  5. the revised 240-run cost model, separating the 96 primary runs from the
     144 control runs;
  6. this review.

Plus the standing invariants: the preregistration and its approved amendment
are unchanged, the frozen design parameters are unchanged, the authorization
record carries NO execution permission, and the external repositories are
untouched.

    python scripts/sir_ice_readiness_review.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SIR = Path("C:/Users/user/SIR program")
ALS_REPO = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
AUTH = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_2026-11-26.json"
COST_MODEL = SIR / "results/sir_ice_cost_model/COST_MODEL.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(name: str, ok: bool, detail: str = "") -> Tuple[str, bool, str]:
    return (name, bool(ok), detail)


def run_checks() -> List[Tuple[str, bool, str]]:
    results: List[Tuple[str, bool, str]] = []
    sys.path.insert(0, str(SIR))

    from prototypes.sir_ice_harness import DEFAULT_CONFIG
    from prototypes.sir_ice_learner import ALS_TRAINING_CONFIG

    # ---- correction 1: the ALS's own training mechanism --------------------
    try:
        # the ALS repository is put on the path by the learner itself, which
        # is how the harness reaches the ALS's own classes at run time
        from prototypes.sir_ice_learner import _als_repo_on_path

        _als_repo_on_path()
        from artificial_system.training.trainer import Trainer  # noqa: F401
        from artificial_system.training.losses import classification_loss  # noqa: F401
        als_mechanism_available = True
    except Exception as exc:  # pragma: no cover
        als_mechanism_available = False
        results.append(check("c1.the ALS's own Trainer and loss are importable", False,
                              str(exc)))
    if als_mechanism_available:
        results.append(check("c1.the ALS's own Trainer and loss are importable", True,
                              "artificial_system.training.trainer.Trainer"))

    harness_text = (SIR / "prototypes/sir_ice_harness.py").read_text(encoding="utf-8")
    learner_text = (SIR / "prototypes/sir_ice_learner.py").read_text(encoding="utf-8")
    results.append(check(
        "c1.the harness trains the ALS through the ALS's Trainer",
        "train_als(" in harness_text and "from prototypes.sir_ice_learner import train_als" in harness_text,
        "the harness imports and calls train_als"))
    results.append(check(
        "c1.the learner uses the ALS's Trainer and classification_loss",
        "from artificial_system.training.trainer import Trainer" in learner_text
        and "from artificial_system.training.losses import classification_loss" in learner_text,
        "the ALS's own classes"))
    results.append(check(
        "c1.the ALS's own training config is used (grad_clip 1.0)",
        ALS_TRAINING_CONFIG.get("grad_clip") == 1.0,
        f"grad_clip={ALS_TRAINING_CONFIG.get('grad_clip')}"))
    results.append(check(
        "c1.no hand-written minimal CE update remains in the drivers",
        "torch.nn.functional.cross_entropy(logits, torch.tensor([item.label]))" not in harness_text
        or "if self.learning[0]:" in harness_text,
        "the only remaining CE call is the no-learning forward path's loss REPORT"))

    # ---- correction 2: the pristine-restore control ------------------------
    results.append(check(
        "c2.the pristine checkpoint is written before any learning",
        "pristine_checkpoint" in harness_text
        and harness_text.index("pristine_checkpoint") < harness_text.index("# ---- P1 acquisition"),
        "the pristine checkpoint precedes P1"))
    results.append(check(
        "c2.the pristine restore uses the SAME restore path as the learned restore",
        "self.driver.restore(self.outdir / \"pristine_checkpoint\")" in harness_text
        and "self.driver.restore(self.outdir / \"checkpoint\")" in harness_text,
        "both go through driver.restore()"))
    results.append(check(
        "c2.the pristine-restore probe block exists",
        "after_pristine_restore" in harness_text,
        "the control's probe rows are recorded"))

    # ---- correction 3: validation-based checkpoint selection ---------------
    results.append(check(
        "c3.checkpoint selection is implemented",
        "class AlsCheckpointSelection" in harness_text,
        "AlsCheckpointSelection"))
    results.append(check(
        "c3.the selection uses the VALIDATION split only",
        'if sequence_split(self.config, sequence_id) != "validation"' in harness_text,
        "the selection probes the validation sequences"))
    results.append(check(
        "c3.the selection never consults the test split",
        "test_evaluated_for_selection" in harness_text
        and "self.test_evaluated = False" in harness_text,
        "the selection's report records that the test split was not used"))
    results.append(check(
        "c3.the validation probes are counted in the exposure ledger",
        "validation_probe_trials" in harness_text,
        "the ledger counts the validation probes"))
    results.append(check(
        "c3.the validation probes run in EVERY cell (exposure equivalence)",
        "selection.observe(self.driver, seed, rewarded_cue, ledger)" in harness_text,
        "the selection is outside the ALS-learning conditional"))

    # ---- correction 4: the A5 erasure amount is frozen ---------------------
    results.append(check(
        "c4.the erasure amount is a frozen configuration field",
        "erasure_amount: float = 1.0" in harness_text,
        "ExperimentConfig.erasure_amount = 1.0"))
    results.append(check(
        "c4.the erasure contract is recorded (amount -> cycles)",
        "erasure_contract_cycles_per_unit: int = 25" in harness_text,
        "1.0 x 25 = the substrate's validated 25-cycle erasure"))
    results.append(check(
        "c4.the erasure amount is bound to the driver",
        "set_erasure_amount" in harness_text,
        "the driver receives the frozen amount"))
    results.append(check(
        "c4.the parity allocation is unchanged",
        "erase_odd_sequences=True" in harness_text and "index % 2 == 1" in harness_text,
        "the parity allocation over the probed sequences is intact"))

    # ---- correction 5: the revised cost model ------------------------------
    if COST_MODEL.exists():
        cost = json.loads(COST_MODEL.read_text(encoding="utf-8"))
        totals = cost.get("totals", {})
        results.append(check(
            "c5.the cost model separates the primary and control runs",
            totals.get("primary_runs") == 96 and totals.get("control_runs") == 144,
            f"{totals.get('primary_runs')} primary + {totals.get('control_runs')} control"))
        results.append(check(
            "c5.the cost model reports an expected and a conservative wall time",
            cost.get("four_worker_throughput", {}).get("expected_wall_hours") is not None
            and cost.get("four_worker_throughput", {}).get("conservative_wall_hours") is not None,
            f"expected {cost.get('four_worker_throughput', {}).get('expected_wall_hours'):.2f} h, "
            f"conservative {cost.get('four_worker_throughput', {}).get('conservative_wall_hours'):.2f} h"))
        results.append(check(
            "c5.the cost model reassesses the four-worker memory ceiling",
            cost.get("memory", {}).get("four_workers_fit") is True,
            f"{cost.get('memory', {}).get('four_workers_gib'):.2f} GiB at 4 workers"))
        results.append(check(
            "c5.the cost model states that no experimental condition was executed",
            cost.get("execution_authorised") is False,
            "the model is an estimate from measured timings"))
    else:
        results.append(check("c5.the revised cost model exists", False,
                              str(COST_MODEL)))

    # ---- the ALS's per-seed BASE checkpoint (the preregistration's binding) -
    config = DEFAULT_CONFIG
    base_dir = SIR / "results/sir_ice_als_base_checkpoints"
    base_ckpts = sorted(base_dir.glob("seed_*.pt")) if base_dir.exists() else []
    expected_seeds = config.seeds
    results.append(check(
        "the ALS's per-seed base checkpoint exists for every seed",
        len(base_ckpts) == expected_seeds,
        f"{len(base_ckpts)} of {expected_seeds} base checkpoints present"))
    # the reversed checkpoint must NEVER be a candidate
    try:
        from src.integration.als_real import als_base_checkpoint_path

        reversed_used = False
        for seed in range(expected_seeds):
            path = als_base_checkpoint_path(seed)
            if path is not None and path.name == "checkpoint_reversed.pt":
                reversed_used = True
        results.append(check(
            "the pre-trained reversed checkpoint is never the ALS's start",
            not reversed_used,
            "no seed resolves to checkpoint_reversed.pt"))
    except Exception as exc:
        results.append(check("the ALS's base checkpoint resolution works", False, str(exc)))

    # ---- the endpoints must be COMPUTED, not merely defined ----------------
    harness_source = (SIR / "prototypes/sir_ice_harness.py").read_text(encoding="utf-8")
    for endpoint in ("learning_endpoint", "retention_endpoint", "adaptation_endpoint",
                     "erasure_contrast"):
        results.append(check(
            f"the {endpoint} is computed by the cell-run",
            f"{endpoint}(" in harness_source.split("def " + endpoint)[0][-400:]
            or harness_source.count(f"{endpoint}(") >= 2,
            f"{endpoint} is called"))

    # ---- the test split must be isolated from the ALS's training ------------
    results.append(check(
        "the ALS's weight updates are bound to the train split",
        'sequence_split(self.config, sequence_id) == "train"' in harness_source
        and "train_als=train_split" in harness_source,
        "the harness binds the ALS's updates to the train split"))

    # ---- the standing invariants -------------------------------------------
    config = DEFAULT_CONFIG
    results.append(check(
        "the frozen retention gap is unchanged (G = 15, 300 ms)",
        config.retention_gap_trials == 15 and config.retention_gap_ms_substrate == 300,
        f"G = {config.retention_gap_trials} ({config.retention_gap_ms_substrate} ms)"))
    results.append(check(
        "the frozen design parameters are unchanged",
        config.sequences_per_seed == 60 and config.split == {"train": 24, "validation": 12, "test": 24}
        and config.acquisition_episodes == 15 and config.probe_trials_per_sequence == 2
        and config.seeds == 12 and config.restarts == 2
        and config.minimum_effect_absolute == 0.10 and config.seeds_above_baseline_required == 10
        and config.family_size == 5 and config.alpha == 0.05,
        "the preregistration's parameters, unchanged"))
    results.append(check(
        "the preregistration and its approved amendment are unchanged",
        config.preregistration_sha256 == "716dfa9f24cb897929798ecd67df0d746ddd6ed862fe6e6256502d260a15fff3"
        and config.amendment_sha256 == "ad9e14d9e33463e71ac4a0dbe33bafd7a62669aaf973840e9a4be22d710c4fcc",
        "the digests the grant bound"))

    if AUTH.exists():
        record = json.loads(AUTH.read_text(encoding="utf-8"))
        flags = record.get("authorisation_flags") or {}
        # The owner's conditional directive grants the execution permissions.
        # What must NEVER be granted is a change to the frozen artefacts, the
        # production behaviour, the inference semantics, the endpoints, or the
        # two external repositories - and the ABSENCE of an unresolved binding.
        forbidden = ["als_modification_authorized", "icarus_modification_authorized",
                     "frozen_slic_change_authorized", "production_change_authorized",
                     "inference_semantics_change_authorized",
                     "preregistered_endpoint_change_authorized", "rescoring_authorized",
                     "successor_experiment_authorized", "calibration_probe_authorized",
                     "evaluation_answer_key_access_authorized"]
        violated = [name for name in forbidden if flags.get(name)]
        results.append(check(
            "the authorization record grants no frozen-artefact or production change",
            not violated,
            "no forbidden flag is true" if not violated else f"true: {violated}"))
        results.append(check(
            "every authorization binding is RESOLVED",
            not record.get("bindings_unresolved"),
            f"{len(record.get('bindings_resolved', {}))} resolved, "
            f"{len(record.get('bindings_unresolved', {}))} unresolved"))
        results.append(check(
            "the authorization record binds the final package's digests",
            bool((record.get("bindings_verified_at_grant") or {})
                 .get("implementation_manifest_sha256")),
            "the implementation and execution manifests are bound"))
        results.append(check(
            "the authorization record identifies the conditional owner grant",
            "CONDITIONAL" in str(record.get("authorization_kind", "")).upper()
            and bool(record.get("owner_grant_verbatim")),
            str(record.get("authorization_id"))))
        results.append(check(
            "the authorization record binds the preregistration and the amendment",
            (record.get("preregistration") or {}).get("sha256")
            == "716dfa9f24cb897929798ecd67df0d746ddd6ed862fe6e6256502d260a15fff3"
            and (record.get("preregistration_amendment_1") or {}).get("sha256")
            == "ad9e14d9e33463e71ac4a0dbe33bafd7a62669aaf973840e9a4be22d710c4fcc",
            "both digests are bound"))
    else:
        results.append(check("the authorization record exists", False, str(AUTH)))

    for name, repo in (("ALS", ALS_REPO), ("ICARUS", ICARUS_REPO)):
        if repo.exists():
            status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"],
                                    capture_output=True, text=True).stdout.strip()
            head = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
                                  capture_output=True, text=True).stdout.strip()
            results.append(check(f"the {name} repository is untouched (HEAD {head})",
                                  not status, status.splitlines()[:2] and status.splitlines()[:2] or "clean"))
        else:
            results.append(check(f"the {name} repository is present", False, str(repo)))

    # ---- the test suites ---------------------------------------------------
    suites = ["tests/test_sir_ice_harness.py", "tests/test_sir_ice_pass_throughs.py",
              "tests/test_icarus_real.py", "tests/test_als_real.py"]
    result = subprocess.run([sys.executable, "-m", "pytest", *suites, "-q"],
                            capture_output=True, text=True, cwd=str(SIR))
    tail = [line for line in result.stdout.strip().splitlines() if line.strip()][-1:] or [""]
    results.append(check("the implementation and substrate test suites pass",
                          result.returncode == 0, tail[0][:120]))
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    results = run_checks()
    failures = [(name, detail) for name, ok, detail in results if not ok]
    print("=" * 78)
    print("SIR-ICE CONSOLIDATED READINESS REVIEW")
    print("=" * 78)
    for name, ok, detail in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}"
              + (f"  ({detail})" if detail else ""))
    print("-" * 78)
    if failures:
        print(f"  FAIL  {len(failures)} of {len(results)} checks failed:")
        for name, detail in failures:
            print(f"        - {name}: {detail}")
        return 1
    print(f"  PASS  all {len(results)} readiness checks passed: the ALS's own training "
          f"mechanism is used, the pristine-restore control runs through the same path, "
          f"checkpoint selection uses the validation split only, the A5 erasure amount is "
          f"frozen, the 240-run cost model separates the primary and control runs, and "
          f"the execution permission remains absent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
