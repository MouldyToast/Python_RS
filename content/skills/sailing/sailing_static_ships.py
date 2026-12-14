"""Fixed world-entity decks and their return trips, following TSPS StaticShips.Sailing."""

from dataclasses import dataclass, field
from types import SimpleNamespace

from api.instances.instance_region import get_region_manager
from api.sailing.boat_manager import (
    BoatRecord, can_see_boat, get_live_boat, register_live_boat, unregister_live_boat,
)
from api.sailing.boat_scene import alloc_boat_instance, make_zone_lookup, next_we_index
from engine.game.movement import telejump
from net.rebuild import world_entity_payload
from net.worldentity_info import adopt_tracked_boat


@dataclass(frozen=True)
class StaticShipSpec:
    config_id: int
    template_zone: tuple[int, int]
    subscene_size: tuple[int, int]
    boarding_tile: tuple[int, int, int]
    boardable: bool = True


@dataclass
class StaticShip:
    spec: StaticShipSpec
    boat: BoatRecord
    passengers: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ReturnTrip:
    location: tuple[int, int, int]
    boat: BoatRecord | None
    steering: object
    exit_cleanup: object


_ships = {}

# TSPS static-ships.json. Quest hooks can supply placement and visibility.
ZENITH = StaticShipSpec(9, (485, 796), (2, 4), (7, 14, 1))


def spawn(spec, fine_x, fine_z, level=0, angle=0, *, owner=None):
    region = alloc_boat_instance(spec)
    if region is None:
        return None
    index = next_we_index()
    while get_live_boat(index) is not None:
        index = next_we_index()
    size_x, size_z = spec.subscene_size
    rebuild = world_entity_payload(region.base_x, region.base_z, size_x, size_z,
                                   make_zone_lookup(spec, region))
    state = SimpleNamespace(fine_x=fine_x, fine_z=fine_z, level=level, angle=angle)
    record = BoatRecord(index, state, None, region, spec.config_id, size_x, size_z,
                        rebuild, None, lambda _: (), visibility_owner=owner)
    ship = StaticShip(spec, record)
    _ships[index] = ship
    register_live_boat(record)
    return ship


def get(index):
    ship = _ships.get(index)
    if ship is not None and get_live_boat(index) is ship.boat:
        return ship


def is_aboard(session, ship):
    return getattr(session, "sailing_static_ship", None) is ship


def root_location(session):
    ride = getattr(session, "worldentity_ride", None)
    return ride[1:] if ride else (session.cur_x, session.cur_z, session.cur_level)


def in_range(session, boat, distance):
    x, z, level = root_location(session)
    state = boat.state
    return (level == state.level and abs(x - (state.fine_x >> 7)) <= distance
            and abs(z - (state.fine_z >> 7)) <= distance)


def _ride(boat):
    state = boat.state
    return boat.we_index, state.fine_x >> 7, state.fine_z >> 7, state.level


def board(session, ship):
    if get(ship.boat.we_index) is not ship or not can_see_boat(session, ship.boat):
        return "That ship is no longer there."
    if getattr(session, "sailing_static_ship", None) is not None:
        return "You're already on a ship."
    steering = getattr(session, "sailing_boat", None)
    ride = getattr(session, "worldentity_ride", None)
    previous_boat = get_live_boat(ride[0]) if ride else None
    if steering is not None and steering.at_helm:
        from content.skills.sailing.sailing_helm import _stop_navigating
        _stop_navigating(session, {}, transferring=True)
    ship.passengers[session.player_index] = (session, ReturnTrip(
        (session.cur_x, session.cur_z, session.cur_level), previous_boat, steering,
        getattr(session, "we_exit_cleanup", None)))
    if previous_boat is not None:
        tracker = getattr(session, "we_tracker", None)
        if tracker is not None and tracker.own_index == previous_boat.we_index:
            tracker.allocations[previous_boat.we_index] = previous_boat.allocation
            tracker.own_index = None
    session.sailing_boat = session.sailing_region = None
    session.sailing_static_ship = ship
    session.worldentity_ride = _ride(ship.boat)
    session.we_exit_cleanup = None
    dx, dz, level = ship.spec.boarding_tile
    region = ship.boat.region
    telejump(session, region.base_x + dx, region.base_z + dz, level)
    session.we_exit_cleanup = _exit_on_teleport
    return None


def _restore(session, previous):
    boat = previous.boat
    if boat is None:
        return previous.location
    if get_live_boat(boat.we_index) is not boat:
        return getattr(session, "sailing_return_coords", None) or (3050, 3193, 0)
    session.worldentity_ride = _ride(boat)
    session.sailing_boat = previous.steering
    session.sailing_region = boat.region
    adopt_tracked_boat(session, boat.we_index)
    return previous.location


def leave(session, *, saving=False):
    ship = getattr(session, "sailing_static_ship", None)
    if ship is None:
        return False
    _, previous = ship.passengers.pop(session.player_index)
    session.sailing_static_ship = session.worldentity_ride = session.we_exit_cleanup = None
    destination = _restore(session, previous)
    if saving:
        session.cur_x, session.cur_z, session.cur_level = destination
    else:
        telejump(session, *destination)
    if session.worldentity_ride:
        session.we_exit_cleanup = previous.exit_cleanup
    return True


def _exit_on_teleport(session, x, z):
    ship = session.sailing_static_ship
    if ship.boat.region.contains(x, z):
        return
    # Release the static deck. A debug teleport keeps its own destination.
    _, previous = ship.passengers.pop(session.player_index)
    session.sailing_static_ship = session.worldentity_ride = session.we_exit_cleanup = None
    if previous.boat and previous.steering and get_live_boat(previous.boat.we_index) is previous.boat:
        _restore(session, previous)
        session.we_exit_cleanup = previous.exit_cleanup
        if previous.exit_cleanup is not None:
            previous.exit_cleanup(session, x, z)


def dispose(ship):
    if get(ship.boat.we_index) is not ship:
        return
    for session, _ in list(ship.passengers.values()):
        leave(session)
    del _ships[ship.boat.we_index]
    unregister_live_boat(ship.boat.we_index)
    get_region_manager().free(ship.boat.region)


def forget(session):
    leave(session, saving=True)
    for ship in list(_ships.values()):
        if ship.boat.visibility_owner is session:
            dispose(ship)
