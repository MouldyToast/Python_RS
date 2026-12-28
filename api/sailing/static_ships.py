"""Fixed world-entity decks and their return trips, following TSPS StaticShips.Sailing (62775a1)."""

from engine.world import current_world
from dataclasses import dataclass, field
from types import SimpleNamespace

from api.sailing.boarding import attach_deck, detach_deck
from api.sailing.boat_manager import (
    BoatRecord, can_see_boat, dispose_boat, get_live_boat, register_live_boat,
)
from api.sailing.boat_scene import DeckSpaceExhausted, make_zone_lookup, next_we_index, pending_deck
from engine.game.movement import telejump
from api.instances.world_entity_scene import WorldEntityScene
from net.worldentity_info import adopt_tracked_boat, release_tracked_boat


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
    guest: bool
    exit_cleanup: object


def spawn(spec, fine_x, fine_z, level=0, angle=0, *, owner=None, world_entity_types=None):
    scene = WorldEntityScene.resolve(spec.config_id, spec.subscene_size, world_entity_types)
    try:
        with pending_deck(spec) as region:
            index = next_we_index()
            rebuild = scene.rebuild(region, make_zone_lookup(spec, region))
            state = SimpleNamespace(fine_x=fine_x, fine_z=fine_z, level=level, angle=angle)
            record = BoatRecord(index, state, None, region, scene.type_id, scene.size_x, scene.size_z,
                                rebuild, None, lambda _: (), visibility_owner=owner, scene=scene)
            ship = StaticShip(spec, record)
            register_live_boat(record)
    except DeckSpaceExhausted:
        return None
    current_world().static_ships[index] = ship
    return ship


def get(index):
    ship = current_world().static_ships.get(index)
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


def board(session, ship, *, release_helm=None):
    if get(ship.boat.we_index) is not ship or not can_see_boat(session, ship.boat):
        return "unavailable"
    if getattr(session, "sailing_static_ship", None) is not None:
        return "already-aboard"

    steering = getattr(session, "sailing_boat", None)
    ride = getattr(session, "worldentity_ride", None)
    previous_boat = get_live_boat(ride[0]) if ride else None
    guest = previous_boat is not None and getattr(session, "sailing_guest_boat", None) is previous_boat
    if steering is not None and steering.at_helm and release_helm is not None:
        release_helm(session)
    ship.passengers[session.player_index] = (session, ReturnTrip(
        (session.cur_x, session.cur_z, session.cur_level), previous_boat, steering, guest,
        getattr(session, "we_exit_cleanup", None)))
    if previous_boat is not None:
        release_tracked_boat(session, previous_boat)

    detach_deck(session)
    attach_deck(session, ship.boat)
    session.sailing_static_ship = ship
    dx, dz, level = ship.spec.boarding_tile
    region = ship.boat.region
    telejump(session, region.base_x + dx, region.base_z + dz, level)
    session.we_exit_cleanup = _exit_on_teleport
    return None


def _restore(session, previous):
    boat = previous.boat
    if boat is None:
        return previous.location
    if get_live_boat(boat.we_index) is not boat or (previous.guest and boat.rider_session is None):
        return getattr(session, "sailing_return_coords", None) or (3050, 3193, 0)
    attach_deck(session, boat, steering=previous.steering, guest=previous.guest)
    if previous.steering is not None:
        adopt_tracked_boat(session, boat.we_index)
    return previous.location


def leave(session, *, saving=False):
    ship = getattr(session, "sailing_static_ship", None)
    if ship is None:
        return False
    _, previous = ship.passengers.pop(session.player_index)
    session.sailing_static_ship = None
    detach_deck(session)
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
    session.sailing_static_ship = None
    detach_deck(session)
    if previous.exit_cleanup is not None:
        _restore(session, previous)
        if session.worldentity_ride is not None:
            session.we_exit_cleanup = previous.exit_cleanup
            previous.exit_cleanup(session, x, z)


def dispose(ship):
    if get(ship.boat.we_index) is not ship:
        return
    for session, _ in list(ship.passengers.values()):
        leave(session)
    del current_world().static_ships[ship.boat.we_index]
    dispose_boat(ship.boat)


def forget(session):
    leave(session, saving=True)
    for ship in list(current_world().static_ships.values()):
        if ship.boat.visibility_owner is session:
            dispose(ship)
