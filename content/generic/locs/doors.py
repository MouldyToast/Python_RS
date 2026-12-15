"""Register the door operation and route hooks."""

from api.player_output.output import _observers_of
from api.script.script_dsl import on_op_loc_generic
from engine.events.event_bus import PluginScript

from .door_mechanics import DoorMechanics, handle_door_operation
from .loc_pairs import get_pairs


class DoorPairScript(PluginScript):
    def startup(self, bus, server):
        def play_area_sound(loc, sound, radius):
            viewers = _observers_of(loc.x, loc.z, loc.level)
            server.loc_world.play_loc_sound(loc.x, loc.z, loc.level, sound, viewers, radius)

        doors = DoorMechanics(server.loc_world, server.entity_defs.locs,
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
