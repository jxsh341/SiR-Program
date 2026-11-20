"""The M1 scenario rules — the deterministic protocol both the in-process and
the cross-process runners must apply.

Keeping these here (rather than inside the experiment script) is what makes
the cross-process resume test meaningful: a resumed process applies exactly
the same scenario as the process it replaces, so any divergence is a real
contract failure rather than a difference between two copies of the protocol.
"""

from __future__ import annotations

from typing import Optional, Tuple

from .coordinator import Coordinator
from .planner import route_obstacle_cell


def maybe_inject_obstacle(coord: Coordinator) -> Optional[Tuple[int, int]]:
    """The controlled obstacle: injected once, on the agent's real route, in a
    cell it can route around. Deterministic given the seed and the state."""
    if coord.env.door_open and not coord.env.obstacle_cells:
        route = coord.planner.path(
            coord.env.known_grid(), coord.env.agent, coord.env.resource_pos, True, ()
        )
        if route:
            cell = route_obstacle_cell(route)
            if cell is not None and coord.env.inject_obstacle(cell):
                coord.journal.append("environment", "obstacle_injected", at=list(cell),
                                     route=[list(c) for c in route])   # v3/C2: injection-time route recorded
                return cell
    return None
