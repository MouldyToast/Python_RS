"""
engine/interact/loc_route_goals.py — custom loc approach goals.

Zenyte RouteEvent / getRouteEvent equivalent, in the shape of the
DISTANCED_NPCS precedent: content registers, the engine consults.

Some locs cannot be approached by the standard ReachStrategy at all —
stepping stones sit in water, so no adjacent tile is walkable and the
pathfinder either detours around the river or fails with "I can't
reach that!".  Content that owns such a loc registers a goal function;
the interaction dispatcher then routes the player to the returned tile
instead of walking to the loc, and op-range becomes exact-tile
equality (interaction_processor._in_op_range).

fn signature: fn(session, loc_x, loc_z, loc_id) -> (x, z) or None.
Returning None falls back to the standard reach approach for that
click (used e.g. while a deny rule applies).
"""

from dataclasses import dataclass


@dataclass
class LocRoute:
    shape: int
    angle: int
    block_access_flags: int
    destination: tuple[int, int] | None


LOC_ROUTE_GOALS = {}


def register_loc_route_goal(loc_id, fn):
    if loc_id in LOC_ROUTE_GOALS:
        raise ValueError(f"loc route goal already registered: {loc_id}")
    LOC_ROUTE_GOALS[loc_id] = fn


def route_goal_for(session, loc_id, loc_x, loc_z):
    fn = LOC_ROUTE_GOALS.get(loc_id)
    if fn is None:
        return None
    return fn(session, loc_x, loc_z, loc_id)
