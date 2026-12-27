"""Teleport levers. The object owns its timed change even if the player leaves."""

from api.combat.npc_targeting import disengage_on_logout
from api.config.refs import varbits
from api.player.actions import stop_action
from api.player_output.output import _send_player_spotanim, _synth_sound
from api.player_output.ui_api import spam
from content.skills.agility import obstacle_runner
from engine.game.loc_world import locs_for
from engine.game.movement import action_position, telejump
from engine.game.player_queue import is_delayed
from engine.game.teleport import TELE_DELAY, TELE_GFX, TELE_GFX_HEIGHT, TELE_START_ANIM, can_teleport


def can_pull(player, lever):
    return (lever.active and not is_delayed(player) and not player.combat.teleporting
            and not player.varps.get_varbit(varbits.busy) and can_teleport(player))


def pull(server, player, lever, tile, destination, *, down=88, message=None, landed=None,
         on_arrival=None, on_cancel=None, logout_tile=None):
    """Run a confirmed pull. A paid destination commits its area and jump together."""
    origin = action_position(player)
    area = player.private_area
    world = locs_for(player, server.loc_world)

    def steps(p):
        yield 1
        stop_action(p, server.bus)
        p.follow_target = None
        disengage_on_logout(server.npc_world, p)
        combat = p.combat
        combat.teleporting = True
        combat.incoming_hits.clear()
        combat.player_retaliate_queue.clear()
        p.player_info_state.set_sequence(2140)
        if message:
            spam(p, message)
        p.varps.set_varbit(varbits.busy, 1)
        yield 1
        if lever.active:
            world.swap_if_live(*tile, lever.id, down, duration=4)
        _synth_sound(p, 2400)
        yield 1
        p.player_info_state.set_sequence(TELE_START_ANIM)
        _send_player_spotanim(p, TELE_GFX, height=TELE_GFX_HEIGHT)
        _synth_sound(p, 200)
        yield TELE_DELAY

    def finish(p, completed):
        here = action_position(p) == origin and p.private_area is area
        arrived = completed and here and p.logged_in and p.hp > 0 and p.combat.dying_ticks < 0
        try:
            if arrived and destination is not None:
                telejump(p, *destination)
                if landed:
                    spam(p, landed)
        finally:
            if p.combat.teleporting:
                p.combat.teleporting = False
                p.varps.set_varbit(varbits.busy, 0)
        if arrived:
            if on_arrival:
                on_arrival(p)
        else:
            if not p.logged_in and here:
                p.cur_x, p.cur_z, p.cur_level = logout_tile or destination
            if on_cancel:
                on_cancel(p)

    def position(p):
        return action_position(p), p.private_area, p.hp > 0

    task = obstacle_runner.run(player, 3 + TELE_DELAY, steps, finish, position_of=position)
    return task is not None and player._movement_script is task
