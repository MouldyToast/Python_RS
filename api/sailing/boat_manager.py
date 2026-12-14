"""Live boat and deck registry, following TSPS BoatManager.ts (02c180b)."""

import logging

from api.instances.instance_region import in_instance_area
from engine.routefinder.collision_flags import BLOCK_WALK, LOC

logger = logging.getLogger("rsprox.sailing.boat_manager")


class BoatRecord:
    """Live hull, deck scene and occupants for one world-entity allocation.

    Rider actions queue zone packets in events_pending. The movement tick
    promotes them to events_ready before observers encode their updates.
    New observers receive the current deck snapshot instead of those events.
    """
    __slots__ = ("we_index", "state", "rider_session", "region",
                 "type_id", "size_x", "size_z", "sail_op_flags",
                 "rebuild_payload", "npc_payload", "_encode_deck_locs",
                 "events_pending", "events_ready", "allocation", "visibility_owner", "guests")

    def __init__(self, we_index, state, rider_session, region,
                 type_id, size_x, size_z,
                 rebuild_payload, npc_payload, encode_deck_locs, *, visibility_owner=None):
        self.allocation = object()
        self.we_index = we_index
        self.state = state                # content BoatState (live pose)
        self.rider_session = rider_session
        self.visibility_owner = visibility_owner
        self.region = region              # InstanceRegion (contains())
        self.type_id = type_id
        self.size_x = size_x              # zones
        self.size_z = size_z
        self.sail_op_flags = None         # Use the deck loc default until the first change.
        self.rebuild_payload = rebuild_payload    # static per region
        self.npc_payload = npc_payload            # boat HP NPC add
        self._encode_deck_locs = encode_deck_locs  # callable(sail_op_flags)
        self.events_pending = []
        self.events_ready = []
        self.guests = set()

    def deck_snapshot(self):
        return self._encode_deck_locs(self.sail_op_flags)


_live_boats = {}


def live_boats():
    return _live_boats.values()


def register_live_boat(record):
    """Register a sailing boat or fixed ship."""
    _live_boats[record.we_index] = record
    logger.info(f"WorldEntity: live boat registered index="
                f"{record.we_index} type={record.type_id} rider="
                f"{getattr(record.rider_session, 'username', '?')}")


def unregister_live_boat(we_index):
    """Remove a disposed boat and clear its deck ground items."""
    record = _live_boats.pop(we_index, None)
    if record is not None:
        from engine.game.ground_obj import get_ground_objs
        ground_objs = get_ground_objs()
        region = getattr(record, "region", None)
        if ground_objs is not None and region is not None:
            ground_objs.clear_area(region.base_x, region.base_z, region.base_x + region.width_tiles - 1,
                                   region.base_z + region.length_tiles - 1)
        logger.info(f"WorldEntity: live boat unregistered "
                    f"index={we_index}")


def get_live_boat(we_index):
    """BoatRecord for a live boat index, or None."""
    return _live_boats.get(we_index)


def can_see_boat(session, record):
    owner = getattr(record, "visibility_owner", None)
    return owner is None or owner is session


def boat_at(x, z):
    """Find the live deck containing an instance tile."""
    if not in_instance_area(x):
        return None
    for rec in _live_boats.values():
        if rec.region is not None and rec.region.contains(x, z):
            return rec
    return None


def is_sailable(map_loader, x, z, level):
    """A hull needs ground-plane water free of solid locs and blocked tiles."""
    return (level == 0 and map_loader.is_water(x, z, level)
            and not map_loader.collision.get(x, z, level) & (LOC | BLOCK_WALK))
