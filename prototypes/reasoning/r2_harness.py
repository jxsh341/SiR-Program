"""R2 harness: inference-free presentation, frozen answers, delayed labels.

THIS MODULE DOES NOT RUN R2. It implements the machinery that a separately
authorized execution would use. Local validation uses a null loop and synthetic
toy loops only; the production SiR loop is never invoked by the validation
suite.

THREE MECHANICAL BOUNDARIES

1. The adapter only maps symbols and checks for a native logical-problem
   interface. It does not infer, and if that interface is absent it records an
   expressiveness failure instead of inventing one.
2. The null control goes through THE SAME adapter and answer records as the
   production path. A control that reads evaluation labels is an error, not a
   clever result.
3. `run_inference` has no labels parameter. It writes answers_frozen.json and
   its digest before `evaluate_answers` can be called with the separate label
   file. Tampering with the frozen answers makes evaluation refuse.

No official results/r2_proofwriter directory is created here. Preparation and
validation artefacts belong in the caller's own validation directory.
"""
from __future__ import annotations

import ast
import builtins
import hashlib
import json
import math
import os
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SIR = Path(__file__).resolve().parents[2]
PREREGISTRATION = SIR / "docs/R2_PREREGISTRATION.md"
VALID_LABELS = ("True", "False", "Uncertain")


class HarnessError(RuntimeError):
    pass


class AdapterFailure(HarnessError):
    def __init__(self, reason: str, detail: str):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


class LabelAccessViolation(HarnessError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def atomic_write_text(path: Path, text: str) -> None:
    """Write a complete artefact atomically, so no half-answer file can exist."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def protocol_sha256() -> str:
    return sha256_file(PREREGISTRATION)


# ---------------------------------------------------------------------------
# Population preparation (labels are used HERE, never by run_inference)
# ---------------------------------------------------------------------------

def prepare_population(encoded_path: Path, depth_paths: Sequence[Path],
                       out_dir: Path) -> Dict[str, Any]:
    """Build a label-free population and a SEPARATE evaluation-label file.

    The source depth files carry labels, so this function is preparation only.
    `run_inference` consumes population.json, never evaluation_labels.json.
    """
    encoded = {r["id"]: r for r in
               (json.loads(line) for line in Path(encoded_path).read_text(encoding="utf-8").splitlines())}
    population: List[Dict[str, Any]] = []
    labels: List[Dict[str, Any]] = []
    for depth_path in depth_paths:
        for line in Path(depth_path).read_text(encoding="utf-8").splitlines():
            src = json.loads(line)
            e = encoded[src["id"]]
            if e["status"] != "complete":
                raise HarnessError(f"encoding exclusion in the R2 population: {src['id']}")
            population.append({
                "id": src["id"], "depth": src["depth"],
                "encoded_sha256": e["sha256"],
                "premises": [p["formula"] for p in e["premises"]],
                "conclusion": e["conclusion"]["formula"],
            })
            labels.append({"id": src["id"], "depth": src["depth"], "label": src["label"]})
    if len(population) != 120:
        raise HarnessError(f"the R2 population must contain 120 units, got {len(population)}")
    if len({u["id"] for u in population}) != len(population):
        raise HarnessError("duplicate sample identity in the R2 population")
    by_depth = Counter(u["depth"] for u in population)
    if by_depth != {0: 60, 1: 60}:
        raise HarnessError(f"the population must be 60 depth-0 and 60 depth-1: {by_depth}")
    label_counts = Counter((l["depth"], l["label"]) for l in labels)
    for depth in (0, 1):
        for label in VALID_LABELS:
            if label_counts[(depth, label)] != 20:
                raise HarnessError(f"unbalanced label population at depth {depth}: {label_counts}")
    pop_doc = {"schema": "r2-label-free-population-v1", "units": population}
    label_doc = {"schema": "r2-evaluation-labels-v1", "labels": labels}
    population_path = out_dir / "population.json"
    labels_path = out_dir / "evaluation_labels.json"
    atomic_write_text(population_path, json.dumps(pop_doc, indent=1, ensure_ascii=False) + "\n")
    atomic_write_text(labels_path, json.dumps(label_doc, indent=1, ensure_ascii=False) + "\n")
    return {
        "population_path": population_path,
        "labels_path": labels_path,
        "population_sha256": sha256_file(population_path),
        "labels_sha256": sha256_file(labels_path),
        "n_units": len(population),
        "by_depth": dict(sorted(by_depth.items())),
    }


# ---------------------------------------------------------------------------
# Label sequestration
# ---------------------------------------------------------------------------

@contextmanager
def labels_sequestered(label_paths: Iterable[Path]):
    """Refuse every open() of an evaluation-label file inside this context.

    This is deliberately an execution-time guard, not a comment promising that
    labels were not read. Any attempted access raises LabelAccessViolation and
    the run produces no frozen-answer artefact.
    """
    forbidden = {str(Path(p).resolve()).lower() for p in label_paths}
    original_open = builtins.open
    original_io_open = __import__("io").open

    def guarded_open(file, *args, **kwargs):
        candidate = str(Path(file).resolve()).lower() if isinstance(file, (str, os.PathLike)) else ""
        if candidate and candidate in forbidden:
            raise LabelAccessViolation(f"evaluation labels were accessed before answers were frozen: {file}")
        return original_open(file, *args, **kwargs)

    builtins.open = guarded_open
    __import__("io").open = guarded_open
    try:
        yield
    finally:
        builtins.open = original_open
        __import__("io").open = original_io_open


# ---------------------------------------------------------------------------
# Inference-free presentation
# ---------------------------------------------------------------------------

class NullLoop:
    """The null system: same presentation interface, but NO reasoning.

    It accepts the encoded problem and always returns Uncertain, regardless of
    its content. The full 120-unit control therefore exercises answer freezing,
    provenance and label joining, and must score exactly the majority/chance
    rate -- never above it. A separate no-interface fixture is used to test
    expressiveness failures; the production SiR loop is not invoked here.
    """

    def answer_logical_problem(self, problem: Mapping[str, Any]) -> str:
        return "Uncertain"


class InferenceFreePresentationAdapter:
    """Map symbols and check the native interface; never supply an answer."""

    def __init__(self, units: Sequence[Mapping[str, Any]]):
        predicates = sorted({n["pred"] for u in units
                             for f in list(u["premises"]) + [u["conclusion"]]
                             for n in _walk_formula(f) if n.get("node") == "atom"})
        constants = sorted({n["name"] for u in units
                            for f in list(u["premises"]) + [u["conclusion"]]
                            for n in _walk_formula(f) if n.get("node") == "const"})
        self.symbol_table = {
            "predicates": {name: f"P{i:04d}" for i, name in enumerate(predicates)},
            "constants": {name: f"C{i:04d}" for i, name in enumerate(constants)},
        }
        self.symbol_table_sha256 = sha256_bytes(canonical_json(self.symbol_table).encode("utf-8"))

    def present(self, unit: Mapping[str, Any], loop: Any) -> str:
        entry = getattr(loop, "answer_logical_problem", None)
        if not callable(entry):
            raise AdapterFailure(
                "no_native_premise_interface",
                f"{type(loop).__name__} exposes no answer_logical_problem(problem) "
                "entry point. The existing native interfaces accept numeric "
                "states or environment observations, not first-order premises; "
                "the adapter will not invent a reasoning pathway to bridge that gap.")
        native = {
            "symbol_table": self.symbol_table,
            "premises": unit["premises"],
            "conclusion": unit["conclusion"],
        }
        answer = entry(native)
        if answer not in VALID_LABELS:
            raise AdapterFailure("invalid_output",
                                 f"the loop returned {answer!r}, not one of {VALID_LABELS}")
        return answer

    def self_test(self) -> Dict[str, Any]:
        """AST checks for forbidden reasoning/label/prover operations.

        Docstrings are ignored, so the rules can be explained in comments
        without weakening the check. This is not a proof of correctness; it is
        a mechanical guard against the specific ways an adapter could cheat.
        """
        source = Path(__file__).read_text(encoding="utf-8")
        module_tree = ast.parse(source)
        adapter_node = next(n for n in module_tree.body
                            if isinstance(n, ast.ClassDef)
                            and n.name == "InferenceFreePresentationAdapter")
        # Only the adapter is inference-free by contract. Population
        # preparation and evaluation are ALLOWED to touch labels, at their
        # separate times, so scanning the whole module would be a false hole.
        tree = ast.parse(ast.get_source_segment(source, adapter_node))
        violations: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                modules = [a.name for a in node.names]
                if any(m.split(".")[0] in {"nltk", "transformers", "openai", "torch"} for m in modules):
                    violations.append(f"forbidden import at line {node.lineno}: {modules}")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in {"eval", "exec", "prove", "unify", "modus_ponens"}:
                    violations.append(f"forbidden call at line {node.lineno}: {node.func.id}")
            elif isinstance(node, ast.Attribute) and node.attr in {"label", "labels", "QDep"}:
                violations.append(f"label access at line {node.lineno}: {node.attr}")
            elif isinstance(node, ast.Name) and node.id in {"label", "labels", "QDep"}:
                violations.append(f"label name at line {node.lineno}: {node.id}")
        if violations:
            raise HarnessError("adapter self-test failed: " + "; ".join(violations))
        return {"passed": True, "checked_file": str(Path(__file__)),
                "sha256": sha256_file(Path(__file__))}


def _walk_formula(formula: Mapping[str, Any]):
    yield formula
    node = formula.get("node")
    if node == "not":
        yield from _walk_formula(formula["f"])
    elif node in {"and", "or", "implies", "iff", "xor"}:
        yield from _walk_formula(formula["left"])
        yield from _walk_formula(formula["right"])
    elif node in {"forall", "exists"}:
        yield from _walk_formula(formula["body"])


# ---------------------------------------------------------------------------
# Execution gate: validation is possible, experiment is never implicit
# ---------------------------------------------------------------------------

OFFICIAL_RESULTS_DIR = SIR / "results/r2_proofwriter"


def verify_execution_authorization(record_path: Path, population_path: Path,
                                   out_dir: Path) -> Dict[str, Any]:
    """Verify an external R2 grant before any experiment loop is called."""
    if Path(out_dir).resolve() != OFFICIAL_RESULTS_DIR.resolve():
        raise HarnessError(f"an R2 experiment must write to {OFFICIAL_RESULTS_DIR}")
    if OFFICIAL_RESULTS_DIR.exists():
        raise HarnessError("the official R2 result directory already exists; "
                           "a new experiment needs a new preregistration, not a re-run")
    if not Path(record_path).exists():
        raise HarnessError(f"REFUSED: no R2 execution authorization at {record_path}")
    record = json.loads(Path(record_path).read_text(encoding="utf-8"))
    if not record.get("authorized") or not record.get("execution_authorized"):
        raise HarnessError("REFUSED: the record does not authorize R2 execution")
    expected = {
        "protocol_sha256": protocol_sha256(),
        "population_sha256": sha256_file(population_path),
        "harness_sha256": sha256_file(Path(__file__)),
    }
    for field, value in expected.items():
        if record.get(field) != value:
            raise HarnessError(f"REFUSED: {field} does not match the artefact being run")
    if record.get("n_units") != 120:
        raise HarnessError("REFUSED: the authorized R2 scope is not 120 units")
    return record


def run_inference(population_path: Path, loop: Any, out_dir: Path,
                  *, mode: str, producer: str,
                  authorization_path: Optional[Path] = None) -> Dict[str, Any]:
    """Produce and freeze answers. There is deliberately no labels parameter.

    mode='validation' is for local controls and REFUSES the official result
    directory. mode='experiment' requires a valid external authorization and
    refuses to run without one, so a prepared harness is not an execution.
    """
    if mode == "validation":
        if Path(out_dir).resolve() == OFFICIAL_RESULTS_DIR.resolve():
            raise HarnessError("local validation may not write the official R2 result directory")
    elif mode == "experiment":
        if authorization_path is None:
            raise HarnessError("REFUSED: an R2 experiment needs an authorization record")
        verify_execution_authorization(authorization_path, population_path, out_dir)
    else:
        raise HarnessError(f"unknown inference mode {mode!r}")
    population = json.loads(population_path.read_text(encoding="utf-8"))
    units = population["units"]
    adapter = InferenceFreePresentationAdapter(units)
    records: List[Dict[str, Any]] = []
    for unit in units:
        record = {
            "id": unit["id"], "depth": unit["depth"],
            "encoded_sha256": unit["encoded_sha256"],
            "symbol_table_sha256": adapter.symbol_table_sha256,
            "producer": producer,
        }
        try:
            answer = adapter.present(unit, loop)
            record.update({"answer": answer, "valid": True,
                           "category": "answer", "reason": None})
        except AdapterFailure as exc:
            record.update({"answer": None, "valid": False,
                           "category": "adapter-failure" if exc.reason == "no_native_premise_interface"
                           else "invalid-output",
                           "reason": exc.reason, "detail": exc.detail})
        except LabelAccessViolation:
            # A cheating loop is not an execution failure to be averaged into
            # a result. Abort the whole run and leave NO frozen answers.
            raise
        except Exception as exc:
            record.update({"answer": None, "valid": False,
                           "category": "execution-failure",
                           "reason": type(exc).__name__, "detail": str(exc)[:500]})
        records.append(record)
    doc = {
        "schema": "r2-frozen-answers-v1",
        "protocol_sha256": protocol_sha256(),
        "population_sha256": sha256_file(population_path),
        "producer": producer,
        "n_units": len(records),
        "answers": records,
    }
    digest = sha256_bytes(canonical_json(doc).encode("utf-8"))
    doc["answers_digest"] = digest
    answers_path = out_dir / "answers_frozen.json"
    atomic_write_text(answers_path, json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    atomic_write_text(out_dir / "answers_frozen.sha256", sha256_file(answers_path) + "\n")
    return {"answers_path": answers_path, "answers_digest": digest,
            "file_sha256": sha256_file(answers_path), "n_units": len(records),
            "categories": dict(sorted(Counter(r["category"] for r in records).items()))}


# ---------------------------------------------------------------------------
# Evaluation, only after the answers are frozen and digest-verified
# ---------------------------------------------------------------------------

def _load_frozen_answers(path: Path) -> Dict[str, Any]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    digest = doc.get("answers_digest")
    body = {k: v for k, v in doc.items() if k != "answers_digest"}
    if sha256_bytes(canonical_json(body).encode("utf-8")) != digest:
        raise HarnessError("the frozen answers' internal digest does not match")
    sidecar = path.with_suffix(".sha256")
    if sidecar.exists() and sidecar.read_text().strip() != sha256_file(path):
        raise HarnessError("the frozen answers do not match their sidecar digest")
    return doc


def evaluate_answers(answers_path: Path, labels_path: Path,
                     out_path: Optional[Path] = None) -> Dict[str, Any]:
    """Join labels ONLY now, then compute the preregistered measurements."""
    doc = _load_frozen_answers(answers_path)
    answers = doc["answers"]
    labels = {r["id"]: r["label"] for r in
              json.loads(labels_path.read_text(encoding="utf-8"))["labels"]}
    if set(labels) != {r["id"] for r in answers}:
        raise HarnessError("the answer identities and label identities differ")

    def subset(depth: Optional[int]) -> List[Dict[str, Any]]:
        return [r for r in answers if depth is None or r["depth"] == depth]

    def measure(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(rows)
        valid = [r for r in rows if r["valid"]]
        correct = [r for r in valid if r["answer"] == labels[r["id"]]]
        majority_count = (Counter(labels[r["id"]] for r in rows).most_common(1)[0][1]
                          if rows else 0)
        majority = majority_count / n if n else 0.0
        accuracy = len(correct) / n if n else 0.0
        return {
            "n": n,
            "accuracy": accuracy,
            "exact_match_rate": len(correct) / n if n else 0.0,
            "n_correct": len(correct),
            "n_valid_answers": len(valid),
            "end_to_end_completion": len(valid) / n if n else 0.0,
            "invalid_outputs": sum(r["category"] == "invalid-output" for r in rows),
            "adapter_failures": sum(r["category"] == "adapter-failure" for r in rows),
            "execution_failures": sum(r["category"] == "execution-failure" for r in rows),
            "chance": 1.0 / 3.0,
            "majority": majority,
            "wilson_95": wilson_interval(len(correct), n),
            "p_one_sided_vs_majority": binomial_upper_tail(len(correct), n, majority),
            "above_majority": accuracy > majority,
            "categories": dict(sorted(Counter(r["category"] for r in rows).items())),
        }

    report = {
        "schema": "r2-evaluation-v1",
        "answers_digest": doc["answers_digest"],
        "answers_file_sha256": sha256_file(answers_path),
        "labels_file_sha256": sha256_file(labels_path),
        "depth_0": measure(subset(0)),
        "depth_1": measure(subset(1)),
        "aggregate": measure(subset(None)),
    }
    if out_path is not None:
        atomic_write_text(out_path, json.dumps(report, indent=1) + "\n")
    return report


def wilson_interval(successes: int, n: int, z: float = 1.959963984540054) -> List[float]:
    if n == 0:
        return [0.0, 1.0]
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def binomial_upper_tail(successes: int, n: int, p: float) -> float:
    """P(X >= successes) under Binomial(n, p), computed without libraries."""
    if n == 0:
        return 1.0
    if p <= 0:
        return 0.0 if successes > 0 else 1.0
    if p >= 1:
        return 1.0
    terms = [math.comb(n, k) * (p ** k) * ((1 - p) ** (n - k))
             for k in range(successes, n + 1)]
    return min(1.0, max(0.0, sum(terms)))


def null_control_verdict(report: Mapping[str, Any]) -> Dict[str, Any]:
    """A null control must not score above the majority baseline anywhere."""
    views = {name: report[name] for name in ("depth_0", "depth_1", "aggregate")}
    above = [name for name, m in views.items() if m["accuracy"] > m["majority"]]
    return {"passed": not above, "above_majority_views": above,
            "aggregate_accuracy": views["aggregate"]["accuracy"],
            "aggregate_majority": views["aggregate"]["majority"]}
