"""Run a test against a MUTANT module (a scratch copy of the real one).

Used by ``scripts/mutation_check_verifier_contract.py``. The mutant is
injected into ``sys.modules`` under the production module name BEFORE the
test file is imported, so the test exercises the MUTANT through the
production import path -- a mutant that cannot be reached is not a test
of anything.

Usage:  python scripts/_mutant_runner.py <mutant.py> <test_file> <-k selector>
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print("usage: _mutant_runner.py <mutant.py> <test_file> [-k selector]")
        return 2
    mutant_path, test_file = argv[0], argv[1]
    selector = None
    if "-k" in argv:
        selector = argv[argv.index("-k") + 1]
    # The module the mutant REPLACES. The default is the M1 verifier
    # contract; V6's contract passes its own name.
    module_name = "src.m1.verifier_contract"
    if "--module" in argv:
        module_name = argv[argv.index("--module") + 1]

    spec = importlib.util.spec_from_file_location(module_name, mutant_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)

    import pytest
    args = [test_file, "-p", "no:cacheprovider", "-x", "-q"]
    if selector:
        args += ["-k", selector]
    return int(pytest.main(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
