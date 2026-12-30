"""Live boat and deck registry, following TSPS BoatManager.ts (affd3aa)."""

from engine.world import current_world
from dataclasses import dataclass
from functools import partial
import logging

from api.config import refs
from api.instances.instance_region import get_region_manager, in_instance_area
from api.instances.world_entity_scene import WorldEntityScene
from api.player_output.output import _flush_varps
from api.sailing.boat_movement import tick_boat
from api.sailing.sailing_state import BoatLocation, get_sailing_state
from engine.routefinder.collision_flags import BLOCK_WALK, LOC

logger = logging.getLogger("rsprox.sailing.boat_manager")

POSE_MIRROR_PERIOD = 5
REBUILD_ZONE_DELTA = 4


class BoatRecord:
    """Live hull, deck scene and occupants for one world-entity allocation.

    Rider actions queue zone packets in events_pending. The movement tick
    promotes them to events_ready before observers encode their updates.
    New observers receive the current deck snapshot instead of those events.
    """
    __slots__ = ("we_index", "state", "rider_session", "region",
                 "scene", "sail_op_flags",
                 "rebuild_payload", "npc_payload", "_encode_deck_locs",
                 "events_pending", "events_ready", "allocation", "visibility_owner", "guests")

    def __init__(self, we_index, state, rider_session, region,
                 type_id, size_x, size_z,
                 rebuild_payload, npc_payload, encode_deck_locs, *, visibility_owner=None, scene=None):
        self.allocation = object()
        self.we_index = we_index
        self.state = state
        self.rider_session = rider_session
        self.visibility_owner = visibility_owner
        self.region = region              # InstanceRegion (contains())
        self.scene = scene if scene is not None else WorldEntityScene(type_id, size_x, size_z)
        self.scene.require_layout(type_id, (size_x, size_z))
        self.sail_op_flags = None         # Use the deck loc default until the first change.
        self.rebuild_payload = rebuild_payload    # static per region
        self.npc_payload = npc_payload            # boat HP NPC add
        self._encode_deck_locs = encode_deck_locs  # callable(sail_op_flags)
        self.events_pending = []
        self.events_ready = []
        self.guests = set()

    @property
    def type_id(self):
        return self.scene.type_id

    @property
    def size_x(self):
        return self.scene.size_x

    @property
    def size_z(self):
        return self.scene.size_z

    def deck_snapshot(self):
        return self._encode_deck_locs(self.sail_op_flags)


def live_boats():
    return current_world().live_boats.values()


def register_live_boat(record):
    """Register a sailing boat or fixed ship."""
    current_world().live_boats[record.we_index] = record
    logger.info(f"WorldEntity: live boat registered index="
                f"{record.we_index} type={record.type_id} rider="
                f"{getattr(record.rider_session, 'username', '?')}")


def unregister_live_boat(we_index):
    """Stop tracking a boat. Its region owns deck cleanup."""
    if current_world().live_boats.pop(we_index, None) is not None:
        logger.info(f"WorldEntity: live boat unregistered "
                    f"index={we_index}")


def dispose_boat(record):
    """Free the deck belonging to this allocation, even if its index can be reused."""
    if get_live_boat(record.we_index) is not record:
        return
    unregister_live_boat(record.we_index)
    manager = get_region_manager()
    if manager is not None and record.region is not None:
        manager.free(record.region)


def get_live_boat(we_index):
    """BoatRecord for a live boat index, or None."""
    return current_world().live_boats.get(we_index)


@dataclass(frozen=True)
class RideContext:
    """The live allocation and deck level captured by a delayed rider action."""

    index: int
    allocation: object
    level: int

    @classmethod
    def capture(cls, session):
        ride = getattr(session, "worldentity_ride", None)
        if ride is None:
            return None
        record = get_live_boat(ride[0])
        if record is None:
            return None
        return cls(ride[0], record.allocation, ride[3])

    def matches(self, session):
        ride = getattr(session, "worldentity_ride", None)
        if ride is None or ride[0] != self.index or ride[3] != self.level:
            return False
        record = get_live_boat(self.index)
        return record is not None and record.allocation is self.allocation


def can_see_boat(session, record):
    owner = getattr(record, "visibility_owner", None)
    return owner is None or owner is session


def boat_at(x, z):
    """Find the live deck containing an instance tile."""
    if not in_instance_area(x):
        return None
    for rec in current_world().live_boats.values():
        if rec.region is not None and rec.region.contains(x, z):
            return rec
    return None


def is_sailable(map_loader, x, z, level):
    """A hull needs ground-plane water free of solid locs and blocked tiles."""
    return (level == 0 and map_loader.is_water(x, z, level)
            and not map_loader.collision.get(x, z, level) & (LOC | BLOCK_WALK))


def _update_rider_root(session, boat):
    ride = getattr(session, "worldentity_ride", None)
    if ride is None:
        return
    x, z = boat.fine_x >> 7, boat.fine_z >> 7
    session.worldentity_ride = (ride[0], x, z, ride[3])
    if (abs((x >> 3) - (session.build_center_x >> 3)) >= REBUILD_ZONE_DELTA
            or abs((z >> 3) - (session.build_center_z >> 3)) >= REBUILD_ZONE_DELTA):
        session.build_center_x = x
        session.build_center_z = z
        session.pending_root_rebuild = (x, z)


def _advance_mooring(session, record, tile_check):
    """A docked owner can be ashore or visiting another deck."""
    if record.rider_session is not None or get_live_boat(record.we_index) is not record:
        return
    if record.events_pending or record.events_ready:
        record.events_ready, record.events_pending = record.events_pending, []
    boat = record.state
    if not boat.speed:
        return

    previous = boat.fine_x, boat.fine_z, boat.angle
    tick_boat(boat, tile_check)
    # Persist each step, including a partial last step against a jetty.
    # The active slot may already have changed while the hull is slowing.
    state = get_sailing_state(session)
    saved = state.boats.get(session.sailing_moored_slot)
    if saved and saved.location.kind == "docked" and saved.location.pose == previous:
        pose = boat.fine_x, boat.fine_z, boat.angle
        state.record(saved.slot, saved.type, BoatLocation("docked", saved.location.dock, pose), activate=False)


def integrate_boats(active, tick, *, map_loader=None, after_move=None):
    """Advance live boats after player main and before observer encoding."""
    tile_check = partial(is_sailable, map_loader) if map_loader is not None else None
    for session in active:
        try:
            moored = getattr(session, "sailing_moored_boat", None)
            if moored is not None:
                _advance_mooring(session, moored, tile_check)
            boat = getattr(session, "sailing_boat", None)
            if boat is None:
                continue
            # Publish player-main events now. Events queued by after_move
            # stay pending until the next tick.
            record = get_live_boat(boat.we_index)
            if record is not None:
                record.events_ready = record.events_pending
                record.events_pending = []

            tick_boat(boat, tile_check)
            _update_rider_root(session, boat)
            if record is not None:
                for guest in record.guests:
                    _update_rider_root(guest, boat)

            # Mirror the post-movement pose every fifth tick (r243).
            if tick % POSE_MIRROR_PERIOD == 0:
                varps = session.varps
                varps.set_varbit(refs.varbits.sailing_boat_spawned_angle, boat.angle)
                varps.set_varbit(refs.varbits.sailing_boat_spawned_finex, boat.fine_x & 127)
                varps.set_varbit(refs.varbits.sailing_boat_spawned_finez, boat.fine_z & 127)
                _flush_varps(session)

            if after_move is not None:
                after_move(session, boat)
        except Exception:
            logger.exception("[%s] boat integrate error", session.username)
