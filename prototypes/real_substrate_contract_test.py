"""
Real-substrate contract test harness (reviewer priorities 1 and 2).

    Priority 1: Real ALS contract test - establish that ALS satisfies the
                 adapter protocol.
    Priority 2: Real Icarus contract test - establish that Icarus
                 satisfies the adapter protocol.

WHAT THIS IS
------------
A HARNESS. It takes the import path (or a factory) of a real substrate,
wraps it in the adapter's runtime validators, and reports PASS/FAIL
against every clause of the Protocol. When the real repositories are
available, running this against them IS priorities 1 and 2.

WHY IT IS NOT RUN AGAINST THE REAL REPOSITORIES YET
----------------------------------------------------
The project constraint is explicit: all work is confined to
`C:\\Users\\user\\SIR program\\`, and neither the Artificial Learning System
nor Project Icarus may be read or modified outside it. Those repositories
live elsewhere on this machine, so they are not in scope.

That constraint is honoured here by CONSTRUCTION, not by omission: this
harness NEVER imports anything outside the project directory. It takes a
MODULE PATH as an argument and imports it at runtime, so the harness
itself is in scope and the imported module is the caller's choice.

WHAT IT CHECKS (per substrate)
------------------------------
  interface   : does it satisfy the Protocol structurally?
  dt          : is the native step positive and finite?
  neurons     : does the Icarus side agree about its own neuron count?
  probe       : does a minimal call return a frame of the right rank and
                a non-None state?
  no-mutation : does validating it leave it byte-identical?
  protocol    : can the adapter be constructed around it?

Usage
-----
  # validate the reference substrates (always available):
  python prototypes/real_substrate_contract_test.py

  # validate a real ALS / Icarus once it is in scope:
  python prototypes/real_substrate_contract_test.py \
      --als-module my_als_pkg.model:ALSModel \
      --icarus-module my_icarus_pkg.model:IcarusModel

  # from Python:
  from real_substrate_contract_test import check_substrate
  report = check_substrate(factory, role='icarus')
"""

import os
import sys
import json
import copy
import importlib
import argparse

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
RESULTS_DIR = os.path.join(HERE, 'results')

torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))
torch.set_num_interop_threads(1)

from src.core import GraphData                                    # noqa: E402
from src.integration import (                                     # noqa: E402
    AdapterConfig, ALSICarusAdapter, ALSFrame, ContractViolation,
    IcarusFrame, ToyALS, ToyIcarus, validate_als_substrate,
    validate_icarus_substrate,
)


def _state_signature(substrate):
    """A comparable snapshot of a substrate's parameters and buffers.

    Used to prove that VALIDATING a substrate does not perturb it.
    """
    sig = []
    for name, param in substrate.named_parameters():
        sig.append(('param', name, param.detach().clone()))
    for name, buf in substrate.named_buffers():
        sig.append(('buffer', name, buf.detach().clone()))
    return sig


def _signature_equal(a, b):
    if len(a) != len(b):
        return False
    for (ka, na, va), (kb, nb, vb) in zip(a, b):
        if ka != kb or na != nb:
            return False
        if not torch.equal(va, vb):
            return False
    return True


def check_substrate(factory, role, num_nodes=6, num_neurons=6):
    """Run every contract clause against one substrate.

    `factory` must return a fresh substrate instance.
    Returns a report dict; `report['passed']` is the overall verdict.
    """
    checks = []

    def record(name, ok, detail=''):
        checks.append({'check': name, 'passed': bool(ok), 'detail': detail})

    # 1. it can be constructed at all
    try:
        substrate = factory()
        record('constructs', True)
    except Exception as exc:                                  # noqa: BLE001
        record('constructs', False, str(exc))
        return {'role': role, 'checks': checks, 'passed': False}

    # 2. structural protocol conformance
    if role == 'als':
        from src.integration.protocols import ALSSubstrate
        record('satisfies ALSSubstrate protocol',
               isinstance(substrate, ALSSubstrate))
    else:
        from src.integration.protocols import IcarusSubstrate
        record('satisfies IcarusSubstrate protocol',
               isinstance(substrate, IcarusSubstrate))

    # 3. dt is positive and finite
    dt = float(getattr(substrate, 'dt', 0.0) or 0.0)
    record('dt is positive and finite',
           dt > 0 and dt == dt and dt != float('inf'), f'dt={dt}')

    # 4. the role-specific attributes
    if role == 'icarus':
        n = int(getattr(substrate, 'num_neurons', 0) or 0)
        record('num_neurons is positive', n > 0, f'num_neurons={n}')
    else:
        record('has als_step', hasattr(substrate, 'als_step'))
    if role == 'als':
        record('has als_step', hasattr(substrate, 'als_step'))
    else:
        record('has icarus_step', hasattr(substrate, 'icarus_step'))

    # 5. runtime semantic validation
    before = _state_signature(substrate)
    try:
        if role == 'als':
            info = validate_als_substrate(substrate, num_nodes=num_nodes)
        else:
            info = validate_icarus_substrate(substrate)
        record('passes runtime semantic validation', True, json.dumps(info))
    except ContractViolation as exc:
        record('passes runtime semantic validation', False, str(exc))
    except Exception as exc:                                  # noqa: BLE001
        record('passes runtime semantic validation', False,
               f'unexpected: {exc}')

    # 6. validation must NOT perturb the substrate
    after = _state_signature(substrate)
    record('validation does not perturb the substrate',
           _signature_equal(before, after),
           'parameters and buffers changed during validation'
           if not _signature_equal(before, after) else '')

    # 7. the adapter can be constructed around it
    try:
        als = factory() if role == 'als' else ToyALS(
            node_feat_dim=4, hidden_dim=8, out_dim=8, activity_dim=4)
        icarus = factory() if role == 'icarus' else ToyIcarus(
            num_neurons=num_neurons)
        cfg = AdapterConfig(als_feature_dim=4, icarus_feature_dim=4,
                            num_nodes=num_nodes)
        adapter = ALSICarusAdapter(als, icarus, cfg, num_nodes=num_nodes)
        record('adapter can be constructed around it', True,
               json.dumps(adapter.describe()['timing']))
    except Exception as exc:                                  # noqa: BLE001
        record('adapter can be constructed around it', False, str(exc))

    passed = all(c['passed'] for c in checks)
    return {'role': role, 'checks': checks, 'passed': passed}


def load_factory(spec):
    """Turn 'module.path:Attribute' into a zero-argument factory."""
    if ':' in spec:
        mod_name, attr = spec.split(':', 1)
    else:
        mod_name, attr = spec, None
    module = importlib.import_module(mod_name)
    if attr is None:
        # a module may expose FACTORY
        if hasattr(module, 'FACTORY'):
            return module.FACTORY
        raise ValueError(
            f"'{spec}' must name a class, or the module must expose "
            f"FACTORY")
    obj = getattr(module, attr)
    if callable(obj):
        return obj
    raise ValueError(f"'{attr}' in '{mod_name}' is not callable")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--als-module', default=None,
                    help="e.g. 'my_pkg.model:ALSModel'")
    ap.add_argument('--icarus-module', default=None,
                    help="e.g. 'my_pkg.model:IcarusModel'")
    ap.add_argument('--num-nodes', type=int, default=6)
    ap.add_argument('--num-neurons', type=int, default=6)
    ap.add_argument('--out', default='real_substrate_contract.json')
    args = ap.parse_args()

    print("=" * 78)
    print("REAL-SUBSTRATE CONTRACT TEST")
    print("=" * 78)

    reports = {}

    if args.als_module:
        print(f"\nALS substrate: {args.als_module}")
        reports['als'] = check_substrate(load_factory(args.als_module),
                                         'als', num_nodes=args.num_nodes)
    else:
        print("\nALS substrate: reference ToyALS "
              "(no real ALS supplied -- the real repository is outside "
              "the project directory and is not in scope)")
        reports['als'] = check_substrate(
            lambda: ToyALS(node_feat_dim=4, hidden_dim=8, out_dim=8,
                            activity_dim=4), 'als', num_nodes=args.num_nodes)

    if args.icarus_module:
        print(f"\nIcarus substrate: {args.icarus_module}")
        reports['icarus'] = check_substrate(
            load_factory(args.icarus_module), 'icarus',
            num_neurons=args.num_neurons)
    else:
        print("\nIcarus substrate: reference ToyIcarus "
              "(no real Icarus supplied -- the real repository is outside "
              "the project directory and is not in scope)")
        reports['icarus'] = check_substrate(
            lambda: ToyIcarus(num_neurons=args.num_neurons), 'icarus',
            num_neurons=args.num_neurons)

    all_passed = True
    for role, report in reports.items():
        print(f"\n--- {role.upper()} ---")
        for c in report['checks']:
            status = 'PASS' if c['passed'] else 'FAIL'
            detail = f"  ({c['detail']})" if c['detail'] else ''
            print(f"  {status}  {c['check']}{detail}")
        all_passed = all_passed and report['passed']

    os.makedirs(RESULTS_DIR, exist_ok=True)
    out_path = os.path.join(RESULTS_DIR, args.out)
    with open(out_path, 'w') as f:
        json.dump({'reports': reports,
                   'real_als_supplied': bool(args.als_module),
                   'real_icarus_supplied': bool(args.icarus_module),
                   'all_passed': all_passed}, f, indent=2)

    print("\n" + "=" * 78)
    print(f"  all checks passed: {all_passed}")
    print(f"  Saved: {out_path}")
    print("=" * 78)
    return 0 if all_passed else 1


if __name__ == '__main__':
    sys.exit(main())
