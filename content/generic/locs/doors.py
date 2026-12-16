from functools import partial

from api.locs.door_catalog import DoorCatalog
from api.parsers.sym_resolve import load_sym_names
from api.player_output.output import _observers_of
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_loc, on_op_loc_generic
from engine.events.event_bus import PluginScript

from .door_data import DOOR_DATA, DOOR_NAMES
from .door_mechanics import DoorMechanics


def on_door_op1(bus, loc_id, handler):
    def click(session, info, **_):
        option = info["defn"].ops[1].lower()
        operate = partial(bus.publish, "loc_op1_text", hash(option), session=session, info=info)
        handler(session, info, operate)

    on_op_loc(bus, 1, loc_id, click)


class DoorPairScript(PluginScript):
    def startup(self, bus, server):
        world = server.loc_world
        definitions = server.entity_defs
        players = server._players

        def play_area_sound(loc, sound, radius):
            viewers = _observers_of(loc.x, loc.z, loc.level, sessions=players)
            world.play_loc_sound(loc.x, loc.z, loc.level, sound, viewers, radius)

        symbols = load_sym_names(definitions.path, "loc.sym")
        catalog = DoorCatalog(world.loc_types, symbols, DOOR_DATA, DOOR_NAMES)
        doors = DoorMechanics(world, definitions.locs, catalog, definitions.loc_pairs.door_pairs,
                              bus, play_area_sound=play_area_sound)

        def operate(option, session, info, **_):
            if not doors.operate(session, info, option):
                mes(session, "The door doesn't budge.")

        bus.subscribe_unbound("loc_route", doors.route)
        for option in ("open", "close", "release"):
            handler = partial(operate, option)
            for op in range(1, 6):
                on_op_loc_generic(bus, op, option, handler)
