"""V5.1 — the planner, with the dependency order corrected for DISCOVERY.

The frozen ``src/m1/planner.py`` is NOT modified: ``V51Planner`` is a
subclass, so the v3 and v4 frozen manifests keep their pins intact.

WHY THIS EXISTS
---------------
The frozen planner's goal order is:

    if "key" not in inventory and not door_open:  return GOAL_KEY
    if not door_open:                             return GOAL_DOOR
    if "resource" not in inventory and resource_pos is not None:
                                                  return GOAL_RESOURCE
    return GOAL_DELIVER

That is correct when the resource's position is ALWAYS known.  In V5.1 the
agent must DISCOVER the resource (its location is withheld from every
channel), so there is a window in which the door is open, the resource is not
held, and its position is not yet known.  The frozen rule answers
GOAL_DELIVER in that window -- the agent walks to the delivery cell and tries
to deliver an item it does not have.  That is the V5 CIRCULARITY: the agent
cannot go to the resource because it does not know where the resource is, and
it cannot learn where the resource is because it never goes there.

The corrected order keeps the same dependency chain (key -> door -> resource
-> deliver) and removes only the resource_pos condition: you cannot deliver
what you do not hold, whether or not you know where it is.  When the position
is unknown the coordinator EXPLORES (see ``V51Coordinator._next_action``);
when it is known the planner paths there exactly as before.

This changes no scientific design: the same seven arms, the same seeds, the
same endpoints, the same statistics and the same decision rules.
"""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

from .planner import (  # noqa: F401  (re-exported for the callers)
    GOAL_DELIVER,
    GOAL_DOOR,
    GOAL_KEY,
    GOAL_RESOURCE,
    Planner,
)

Cell = Tuple[int, int]


class V51Planner(Planner):
    """The frozen planner with the DISCOVERY-corrected goal order."""

    def current_goal(
        self,
        position: Cell,
        inventory: Sequence[str],
        door_open: bool,
        resource_pos: Optional[Cell],
        goal_pos: Cell,
    ) -> str:
        """Which dependency is next?

        Identical to the frozen order except that the resource is a
        dependency whenever it is not held -- known position or not.
        """
        if "key" not in inventory and not door_open:
            return GOAL_KEY
        if not door_open:
            return GOAL_DOOR
        if "resource" not in inventory:
            return GOAL_RESOURCE
        return GOAL_DELIVER
