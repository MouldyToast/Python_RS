import random

from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.output import _play_player_anim, _send_player_spotanim, _synth_sound
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_loc_u
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_PRAYER
from content.skills.prayer.prayer_defs import (
    ALL_BONE_DEFS, ALTAR_XP_MULT, SEQ_BONE_SACRIFICE, SEQ_BURY, SEQ_SCATTER,
    SPOTANIM_SACRIFICE, SYNTH_BURY, SYNTH_SCATTER,
)
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_has, inv_send

BURY_DELAY_TICKS = 1

# fmt: off
ALTAR_LOCS = frozenset({
    409,    # altar (home altar — gets gilded 3.5× treatment)
    410,    # guthix_altar
    411,    # chaosaltar
    412,    # trappedchaosaltar
    7812,   # clanwars_tournament_altar (multiloc)
    14860,  # fai_varrock_church_altar
    19145,  # altar (Kourend)
    20377,  # altar (Elidinis statuette)
    27501,  # altar
    28566,  # altar
    29941,  # altar
    32630,  # altar of zamorak
    41650,  # altar
    44034,  # altar
})
# fmt: on

CHAOS_ALTAR_TILE = (2947, 3820, 0)
OFFERING_CYCLE = 4


class BoneBuryScript(PluginScript):
    def startup(self, bus, server):
        self.server = server
        for obj_id in ALL_BONE_DEFS:
            on_op_held(bus, 1, obj_id, self._bury_or_scatter)
        for altar_id in ALTAR_LOCS:
            on_op_loc_u(bus, altar_id, self._on_altar_use)
        production_task.bind(bus, "offering_task")

    def _bury_or_scatter(self, session, slot, obj_id, **_):
        tick = self.server.tick
        if getattr(session, "bury_delay_until", 0) > tick:
            return

        bone = ALL_BONE_DEFS[obj_id]
        if not inv_exchange(session, self.server, [(obj_id, 1)], (), slot=slot, refresh=False):
            return
        # A failed inventory write must not allow another payment this tick.
        session.bury_delay_until = tick + BURY_DELAY_TICKS
        inv_send(session, _get_inv(session))

        if bone.is_ash:
            verb, sequence, sound = "scatter", SEQ_SCATTER, SYNTH_SCATTER
        else:
            verb, sequence, sound = "bury", SEQ_BURY, SYNTH_BURY
        _play_player_anim(session, session.combat, sequence, ANIM_PRIO_ATTACK)
        _synth_sound(session, sound)
        mes(session, f"You {verb} the {bone.name}.")
        stat_advance(session, STAT_PRAYER, bone.xp)

    def _on_altar_use(self, session=None, info=None, **_):
        bone = ALL_BONE_DEFS.get(info["obj"])
        if bone is None or bone.is_ash:
            mes(session, "You can only offer bones to the gods.")
            return

        if not self._can_act(session) or not inv_has(_get_inv(session), bone.obj_id):
            return
        chaos = (info["id"] == 411 and
                 (session.cur_x, session.cur_z, session.cur_level) == CHAOS_ALTAR_TILE)
        production_task.start(session, "offering_task",
            immediate=True, cycle=OFFERING_CYCLE, guard=self._can_act,
            step=lambda player: self._offer(player, bone, chaos))

    def _offer(self, session, bone, chaos):
        inv = _get_inv(session)
        if chaos and not inv_has(inv, bone.obj_id):
            return False
        spared = chaos and random.randint(0, 1) == 0
        if not spared and not inv_exchange(session, self.server, [(bone.obj_id, 1)], ()):
            return False

        _play_player_anim(session, session.combat, SEQ_BONE_SACRIFICE, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, SPOTANIM_SACRIFICE)
        if spared:
            mes(session, "The Dark Lord spares your sacrifice but still rewards you for your efforts.")
        else:
            mes(session, "The gods are very pleased with your offering.")
        stat_advance(session, STAT_PRAYER, bone.xp * ALTAR_XP_MULT)
        return inv_has(inv, bone.obj_id)

    @staticmethod
    def _can_act(session):
        combat = getattr(session, "combat", None)
        return (combat is not None and getattr(combat, "dying_ticks", -1) < 0
                and getattr(session, "hp", 0) > 0)
