import logging
import random
from dataclasses import dataclass

from api.combat.combat_commons import ANIM_PRIO_ATTACK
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
from engine.game.inv import _get_inv, inv_remove, inv_send
from engine.game.player_queue import is_delayed

logger = logging.getLogger("rsprox.content.prayer.bones")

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


@dataclass
class OfferingTask:
    obj_id: int
    loc_id: int
    anchor: tuple
    xp_mult: float
    chaos: bool
    t: int = 0


class BoneBuryScript(PluginScript):
    def startup(self, bus, server):
        production_task.register("offering_task")
        self.tick = 0
        bus.subscribe_unbound("start_cycle", self._start_cycle)
        for obj_id in ALL_BONE_DEFS:
            on_op_held(bus, 1, obj_id, self._bury_or_scatter)
        for altar_id in ALTAR_LOCS:
            on_op_loc_u(bus, altar_id, self._on_altar_use)
        bus.subscribe_unbound("player_tick", self._offering_tick)

    def _start_cycle(self, tick):
        self.tick = tick

    def _bury_or_scatter(self, session, slot, obj_id, **_):
        if not self._can_act(session) or is_delayed(session):
            return
        if getattr(session, "bury_delay_until", 0) > self.tick:
            return

        bone = ALL_BONE_DEFS[obj_id]
        inv = _get_inv(session)
        if not inv_remove(inv, obj_id, slot=slot):
            return
        inv_send(session, inv)

        if bone.is_ash:
            verb, sequence, sound = "scatter", SEQ_SCATTER, SYNTH_SCATTER
        else:
            verb, sequence, sound = "bury", SEQ_BURY, SYNTH_BURY
        _play_player_anim(session, session.combat, sequence, ANIM_PRIO_ATTACK)
        _synth_sound(session, sound)
        mes(session, f"You {verb} the {bone.name}.")
        stat_advance(session, STAT_PRAYER, bone.xp)
        session.bury_delay_until = self.tick + BURY_DELAY_TICKS

    def _on_altar_use(self, session=None, info=None, **_):
        obj_id = info["obj"]
        bdef = ALL_BONE_DEFS.get(obj_id)
        if bdef is None:
            mes(session, "You can only offer bones to the gods.")
            return

        if not self._can_act(session):
            return

        inv = _get_inv(session)
        if not any(e is not None and e[0] == obj_id for e in inv):
            return

        loc_id = info["id"]
        is_chaos = (loc_id == 411
                    and (session.cur_x, session.cur_z,
                         getattr(session, "cur_level", 0))
                    == CHAOS_ALTAR_TILE)

        session.offering_task = OfferingTask(
            obj_id=obj_id,
            loc_id=loc_id,
            anchor=(session.cur_x, session.cur_z),
            xp_mult=ALTAR_XP_MULT,
            chaos=is_chaos,
            t=0,
        )
        self._do_offering(session)

    def _offering_tick(self, session=None, tick=None, **_):
        task = getattr(session, "offering_task", None)
        if task is None:
            return

        if (session.cur_x, session.cur_z) != task.anchor:
            session.offering_task = None
            return

        task.t += 1
        if task.t >= OFFERING_CYCLE:
            task.t = 0
            self._do_offering(session)

    def _do_offering(self, session):
        task = session.offering_task
        if task is None:
            return

        inv = _get_inv(session)
        slot = None
        for i, e in enumerate(inv):
            if e is not None and e[0] == task.obj_id:
                slot = i
                break
        if slot is None:
            session.offering_task = None
            return

        bdef = ALL_BONE_DEFS.get(task.obj_id)
        if bdef is None:
            session.offering_task = None
            return

        st = getattr(session, "combat", None)
        if st is not None:
            _play_player_anim(session, st, SEQ_BONE_SACRIFICE,
                              ANIM_PRIO_ATTACK)

        _send_player_spotanim(session, SPOTANIM_SACRIFICE)

        saved = task.chaos and random.randint(0, 1) == 0

        if saved:
            mes(session, "The Dark Lord spares your sacrifice but "
                         "still rewards you for your efforts.")
        else:
            _, count = inv[slot]
            inv[slot] = ((task.obj_id, count - 1)
                         if count > 1 else None)
            inv_send(session, inv)
            mes(session, f"The gods are very pleased with your "
                         f"offering.")

        stat_advance(session, STAT_PRAYER,
                     bdef.xp * task.xp_mult)
        logger.debug(
            f"[{session.username}] offered {bdef.name} at "
            f"{'chaos' if task.chaos else 'regular'} altar "
            f"(+{bdef.xp * task.xp_mult} prayer xp"
            f"{', saved' if saved else ''})")

    @staticmethod
    def _can_act(session):
        combat = getattr(session, "combat", None)
        return (combat is not None and getattr(combat, "dying_ticks", -1) < 0
                and getattr(session, "hp", 0) > 0)
