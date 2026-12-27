"""King Black Dragon visits on the original lair map."""

from api.account.character.persistence_registry import PersistenceSegment
from api.combat.npc_targeting import disengage_on_logout
from api.config.refs import varbits
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from api.mechanics.service_payment import COINS
from api.player.actions import stop_action
from api.player_output.output import _send_player_spotanim, _synth_sound
from engine.game.inv import _get_inv, inv_add_all, inv_refresh
from engine.game.loc_world import locs_for
from engine.game.movement import action_position, run_movement
from engine.game.player_queue import is_delayed
from engine.game.teleport import TELE_DELAY, TELE_GFX, TELE_GFX_HEIGHT, TELE_START_ANIM, can_teleport


LOC_KBD_ENTER = 1816
ENTRANCE = (3067, 10253, 0)
OUTSIDE = (3067, 10254, 0)
LAIR = (2271, 4680, 0)
SPAWN = (2271, 4694)
KING = 239
FEE = 50_000


def inside_lair(x, z, level):
    return level == 0 and 2240 <= x <= 2303 and 4672 <= z <= 4735


register_settings(InstanceSettings(
    key="kbd",
    region_ids=[],
    boundary=inside_lair,
    enter_coord=LAIR[:2],
    exit_coord=OUTSIDE,
    fee=FEE,
    max_players=5,
    destroy_when_empty=True,
    leave_on_teleport=True,
    boss_npcs=[KING],
    respawn_npcs=True,
    boss_name="King Black Dragon",
    recommended_combat=(80, 90),
    description="King of the dragons.",
    npc_spawns=[(KING, *SPAWN)],
    enter_objects=(LOC_KBD_ENTER,),
    exit_objects=(1817,),
))


class KbdFee(PersistenceSegment):
    """Recover outstanding pre-correction debits. New pulls pay only on arrival."""
    key = "kbd_fee_owed"

    def __init__(self, server):
        self.server = server

    def save(self, session):
        return getattr(session, self.key, None)

    def load(self, session, data):
        if type(data) is int and data > 0:
            session.kbd_fee_owed = data

    def after_varps(self, session, data):
        owed = self.save(session)
        if owed:
            inv = _get_inv(session)
            if inv_add_all(inv, self.server, [(COINS, owed)]):
                session.kbd_fee_owed = None
                inv_refresh(session, inv)


class KbdInstanceScript(InstanceScript):
    key = "kbd"

    def configure(self, bus, server):
        server.persistence_registry.register(KbdFee(server))
        bus.subscribe_if_absent("loc_op2", LOC_KBD_ENTER, self._peek)
        bus.subscribe_if_absent("loc_op5", LOC_KBD_ENTER, self.default_instance_entry)
        bus.subscribe_unbound("player_death_finish", self._player_death)

    def _peek(self, session, info, **_):
        self.peek_public_room(session)

    def _player_death(self, session, **_):
        area = session.private_area
        if area is not None and area.key == self.key:
            self.manager.leave(session, area, self._tick())

    def on_enter_object(self, player):
        self.enter_transition(player, lambda: self.manager._telejump(player, *LAIR))

    def enter_transition(self, player, done):
        if self.manager.session_for_player(player) is None:
            self._pull(player, ENTRANCE, LOC_KBD_ENTER, done)

    def on_exit_object(self, player):
        if player.private_area is None:
            self._pull(player, LAIR, 1817, lambda: self.manager._telejump(player, *OUTSIDE))
        elif player.private_area.key == self.key:
            self._pull(player, LAIR, 1817, lambda: self.default_leave_flow(player))

    def _pull(self, player, tile, loc_id, done):
        world = locs_for(player, self.server.loc_world)
        lever = world.capture_loc(*tile, loc_id)
        if (not lever or is_delayed(player) or player.varps.get_varbit(varbits.busy)
                or not can_teleport(player)):
            return

        def steps(p):
            yield 1
            stop_action(p, self.server.bus)
            p.follow_target = None
            p.player_info_state.set_sequence(2140)
            yield 1
            if lever.active:
                world.swap_if_live(*tile, loc_id, 88, duration=4)
            _synth_sound(p, 2400)
            yield 1
            p.player_info_state.set_sequence(TELE_START_ANIM)
            _send_player_spotanim(p, TELE_GFX, height=TELE_GFX_HEIGHT)
            _synth_sound(p, 200)
            yield TELE_DELAY

        def finish(p, arrived):
            if arrived:
                origin = action_position(p)
                done()
                if action_position(p) != origin:
                    # An attack from the previous scene must not start a new route.
                    p.combat.player_retaliate_queue.clear()
                    disengage_on_logout(self.server.npc_world, p)

        def position(p):
            return action_position(p), p.private_area, p.hp > 0

        run_movement(player, 3 + TELE_DELAY, steps, finish, position_of=position, release_animation=True)
