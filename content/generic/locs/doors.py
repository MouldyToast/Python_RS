"""Register the door operation and route hooks."""

from api.locs.door_catalog import DoorCatalog
from api.locs.door_state import handle_door_operation
from api.locs.loc_pairs import get_pairs
from api.parsers.sym_resolve import load_sym_names
from api.player_output.output import _observers_of
from api.script.script_dsl import on_op_loc_generic
from engine.plugin.scripts.plugin_script import PluginScript

from .door_data import DOOR_DATA, DOOR_NAMES
from .door_mechanics import DoorMechanics


class DoorPairScript(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        def play_area_sound(loc, sound, radius):
            viewers = _observers_of(loc.x, loc.z, loc.level)
            server.loc_world.play_loc_sound(loc.x, loc.z, loc.level, sound, viewers, radius)

        world = server.loc_world
        symbols = load_sym_names(server.entity_defs.path, "loc.sym")
        catalog = DoorCatalog(world.loc_types, symbols, DOOR_DATA, DOOR_NAMES)
        doors = DoorMechanics(world, server.entity_defs.locs, catalog,
                              get_pairs(server).door_pairs, bus, play_area_sound=play_area_sound)
        server.interactions.door_mechanics = doors
        bus.subscribe_unbound("loc_route", doors.route)
        for op in range(1, 6):
            for option in ("open", "close", "release"):
                on_op_loc_generic(bus, op, option, self._handler(option))

    @staticmethod
    def _handler(option):
        def operate(session, dispatcher, info, **_):
            handle_door_operation(session, dispatcher, info, option)
        return operate
