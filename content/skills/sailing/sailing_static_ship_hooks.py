"""TSPS StaticShipHooks.Sailing world-entity interaction consumer."""

from types import SimpleNamespace

from api.player_output.ui_api import mes
from api.script.script_dsl import on_player_logout
from net.protocol import register_world_entity_option_handler
from api.sailing.boat_manager import can_see_boat, get_live_boat
from api.sailing import static_ships


BOARD_RANGE = 8
BOARD_REFUSALS = {
    "unavailable": "That ship is no longer there.",
    "already-aboard": "You're already on a ship.",
}


def _release_helm(session):
    from content.skills.sailing.sailing_helm import _stop_navigating
    _stop_navigating(session, {}, transferring=True)


def interact(session, index, option, bus):
    boat = get_live_boat(index)
    tracker = getattr(session, "we_tracker", None)
    if (boat is None or tracker is None or tracker.allocations.get(index) is not boat.allocation
            or not can_see_boat(session, boat) or not static_ships.in_range(session, boat, 32)):
        return
    ship = static_ships.get(index)
    if option != 1 or ship is None or not ship.spec.boardable:
        return
    if not static_ships.in_range(session, boat, BOARD_RANGE):
        mes(session, "You can't reach that ship.")
        return
    if static_ships.is_aboard(session, ship):
        static_ships.leave(session)
    else:
        boarding = SimpleNamespace(player=session, ship=ship, cancel=False)
        bus.publish_unbound("sailing:static-ship-boarding", event=boarding)
        if boarding.cancel:
            return
        refusal = static_ships.board(session, ship, release_helm=_release_helm)
        if refusal:
            mes(session, BOARD_REFUSALS[refusal])
        else:
            bus.publish_unbound("sailing:static-ship-boarded", player=session, ship=ship)


def register(bus, server):
    register_world_entity_option_handler(server.packet_registry,
                                         lambda session, index, option: interact(session, index, option, bus))
    on_player_logout(bus, lambda session, **_: static_ships.forget(session))
