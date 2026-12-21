from functools import partial

from api.player_output.output import _synth_sound
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_loc, on_op_loc_u_obj
from api.stats.stats import add_run_energy
from content.bosses.toa import crondis_container as container
from content.bosses.toa.toa_scaling import EncounterStage
from engine.game.player_queue import delay


SOURCE = 45398
EMPTY = 45399
TILES = ((3926, 5250), (3940, 5250), (3926, 5306), (3940, 5306))
FILL_SOUND = 6522
EMPTY_SOUND = 6524


def register(bus, server, instance_for):
    fill = partial(_fill, server, instance_for)
    on_op_loc(bus, 1, SOURCE, fill)
    on_op_loc_u_obj(bus, container.CONTAINER, fill)


def restore(world, instance):
    for tile in TILES:
        x, z = instance.region.to_instance(*tile)
        shape, angle = world.live_loc_is(x, z, 0, EMPTY)
        if shape is not None:
            world.swap_loc(x, z, 0, EMPTY, shape, angle, SOURCE)


def _fill(server, instance_for, session, info, **_):
    if info.get("op") == "t" and info["component"] != 149 << 16:
        return
    if info["id"] not in (SOURCE, EMPTY):
        mes(session, "Nothing interesting happens.")
        return
    instance = instance_for(session)
    if instance is None or instance.toa_raid.current_room != "crondis":
        return
    world = server.loc_world
    x, z = info["x"], info["z"]
    if session.cur_level != 0 or instance.region.to_source(x, z) not in TILES:
        return
    room = instance.toa_raid.room_states["crondis"]
    if room.stage == EncounterStage.COMPLETED:
        mes(session, "You don't need to do that right now.")
        return
    if info["id"] == EMPTY:
        if world.live_loc_is(x, z, 0, EMPTY)[0] is not None:
            mes(session, "It's empty.")
            _synth_sound(session, EMPTY_SOUND)
        return
    slot = container.held_slot(session)
    if slot is None:
        mes(session, "You don't have anything to fill.")
        return
    if container.water(session, slot) >= container.CAPACITY:
        mes(session, "Your container is full.")
        return
    extra_players = max(0, room.team_size - 1)
    ticks = max(1, 128 - 18 * extra_players)
    if not world.swap_temporarily(x, z, 0, SOURCE, EMPTY, ticks):
        return
    container.set_water(session, slot, container.CAPACITY)
    session.player_info_state.set_sequence(container.PICKUP)
    _synth_sound(session, FILL_SOUND)
    mes(session, "You fill your container.")
    if session.run_energy < 50:
        add_run_energy(session, 20)
        mes(session, "While you're there, you take a drink of refreshing water!")
    delay(session, 1)
