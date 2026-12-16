"""
content/skills/prayer/prayer.py — bone burying, ash scattering,
and altar bone offering.

Ported from OpenRune:
  content/skills/prayer/actions/Bones.java       bury/scatter
  _shared/plugins/items/BonesItem.java            iop1 registration
  _shared/plugins/objects/AltarOPlugin.java       bone-on-altar
  _shared/plugins/objects/ChaosAltar.java         chaos altar 50% save

Every obj id, anim, synth, and loc verified against rev-239 osrs-dumps:
  obj.sym     bone/ash item ids + iop1 labels (Bury / Scatter)
  loc.sym     altar 409, guthix_altar 410, chaosaltar 411, etc.
  seq.sym     827 human_pickupfloor, 2295 farming_ingredient_sprinkle,
              3705 human_bone_sacrifice
  spotanim    624 poh_bone_sacrifice
  synth.sym   2738 (bury), 2444 (scatter)

Dispatch:
  Bury/Scatter — on_op_held(bus, 1, obj_id) via held_op1 from
      combat_equipment_ops.py.  Same pattern as consumables.py.
  Altar offering — on_op_loc_u(bus, loc_id) via loc_u from
      interaction_dispatcher.py OPLOCT.  Same pattern as
      runecrafting.py (plugin owns the loc, checks the item).

Repeating action uses the smithing/cooking player_tick production
loop pattern: session.offering_task stores the current state,
player_tick drives each cycle (4-tick cadence from OpenRune
OfferingAction.processWithDelay returning 3).
"""

import logging
import random

from dataclasses import dataclass

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_op_held, on_op_loc_u
from api.player_output.output import (
    _play_player_anim, _synth_sound, _send_player_spotanim,
)
from api.player_output.ui_api import mes
from api.stats.stats import STAT_PRAYER
from api.skills.skill_xp import stat_advance
from engine.game.inv import _get_inv, inv_send

from content.skills.prayer.prayer_defs import (
    ALL_BONE_DEFS,
    ALTAR_XP_MULT,
    SEQ_BONE_SACRIFICE, SEQ_BURY, SEQ_SCATTER,
    SPOTANIM_SACRIFICE,
    SYNTH_BURY, SYNTH_SCATTER,
)

logger = logging.getLogger("rsprox.content.prayer.bones")

BURY_DELAY_TICKS = 1

# ── altar configuration ───────────────────────────────────────────
# All altars with category_897 (prayer) in the cache, plus the
# trapped chaos altar variant (412).  Verified against dump.loc.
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

# Chaos altar tile (OpenRune ChaosAltar.java): loc 411 at this
# position gets the 50% bone-save mechanic.
CHAOS_ALTAR_TILE = (2947, 3820, 0)

# Offering cycle: OpenRune processWithDelay returns 3 → action fires
# every 4 ticks (tick 0 = initiate, tick 4 = next bone).
OFFERING_CYCLE = 4


@dataclass
class OfferingTask:
    """Per-session state for the repeating altar offering loop."""
    obj_id: int         # bone obj id being offered
    loc_id: int         # altar loc id
    anchor: tuple       # (x, z) — cancel if player moves
    xp_mult: float      # XP multiplier (3.5 for home/chaos)
    chaos: bool         # True → 50% chance to keep the bone
    t: int = 0          # tick counter within cycle


class BoneBuryScript(PluginScript):

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        bones = 0
        ashes = 0
        for bdef in ALL_BONE_DEFS.values():
            if bdef.is_ash:
                on_op_held(bus, 1, bdef.obj_id, self._scatter)
                ashes += 1
            else:
                on_op_held(bus, 1, bdef.obj_id, self._bury)
                bones += 1
        # Register altar locs for item-on-loc (loc-keyed: prayer
        # owns the altars, handler checks the item is a bone).
        for altar_id in ALTAR_LOCS:
            on_op_loc_u(bus, altar_id, self._on_altar_use)

        bus.subscribe_unbound("player_tick", self._offering_tick)
        logger.info(f"BoneBuryScript: {bones} bones, {ashes} ashes, "
                    f"{len(ALTAR_LOCS)} altars")

    # ── bury ───────────────────────────────────────────────────────

    def _bury(self, session, slot=-1, obj_id=-1, **_):
        bdef = ALL_BONE_DEFS.get(obj_id)
        if bdef is None:
            return
        if not self._can_act(session):
            return
        inv = self._valid_slot(session, slot, obj_id)
        if inv is None:
            return
        tick = self.server.tick
        if getattr(session, "bury_delay_until", 0) > tick:
            return

        _, count = inv[slot]
        inv[slot] = (obj_id, count - 1) if count > 1 else None
        inv_send(session, inv)

        st = getattr(session, "combat", None)
        if st is not None:
            from api.combat.combat_commons import ANIM_PRIO_ATTACK
            _play_player_anim(session, st, SEQ_BURY, ANIM_PRIO_ATTACK)
        _synth_sound(session, SYNTH_BURY)
        mes(session, f"You bury the {bdef.name}.")

        stat_advance(session, STAT_PRAYER, bdef.xp)
        session.bury_delay_until = tick + BURY_DELAY_TICKS
        logger.debug(f"[{session.username}] buried {bdef.name} "
                     f"(+{bdef.xp} prayer xp)")

    # ── scatter ────────────────────────────────────────────────────

    def _scatter(self, session, slot=-1, obj_id=-1, **_):
        bdef = ALL_BONE_DEFS.get(obj_id)
        if bdef is None:
            return
        if not self._can_act(session):
            return
        inv = self._valid_slot(session, slot, obj_id)
        if inv is None:
            return
        tick = self.server.tick
        if getattr(session, "bury_delay_until", 0) > tick:
            return

        _, count = inv[slot]
        inv[slot] = (obj_id, count - 1) if count > 1 else None
        inv_send(session, inv)

        st = getattr(session, "combat", None)
        if st is not None:
            from api.combat.combat_commons import ANIM_PRIO_ATTACK
            _play_player_anim(session, st, SEQ_SCATTER,
                              ANIM_PRIO_ATTACK)
        _synth_sound(session, SYNTH_SCATTER)
        mes(session, f"You scatter the {bdef.name}.")

        stat_advance(session, STAT_PRAYER, bdef.xp)
        session.bury_delay_until = tick + BURY_DELAY_TICKS
        logger.debug(f"[{session.username}] scattered {bdef.name} "
                     f"(+{bdef.xp} prayer xp)")

    # ── altar bone offering (AltarOPlugin.handleItemOnObject) ──────

    def _on_altar_use(self, session=None, info=None, **_):
        """Item-on-loc handler (loc_u keyed by altar loc id).
        Validates the item is a bone and starts the repeating
        offering loop."""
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

        # Determine altar type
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
        # First bone offered immediately (OpenRune start() +
        # processWithDelay fires on tick 0 of the action)
        self._do_offering(session)

    # ── offering production tick ───────────────────────────────────

    def _offering_tick(self, session=None, tick=None, **_):
        task = getattr(session, "offering_task", None)
        if task is None:
            return

        # Cancel if player moved (same guard as smithing)
        if (session.cur_x, session.cur_z) != task.anchor:
            session.offering_task = None
            return

        task.t += 1
        if task.t >= OFFERING_CYCLE:
            task.t = 0
            self._do_offering(session)

    def _do_offering(self, session):
        """Consume one bone, play anim/gfx, award XP.  Mirrors
        OpenRune OfferingAction.processWithDelay."""
        task = session.offering_task
        if task is None:
            return

        inv = _get_inv(session)
        # Find the bone in inventory (any slot)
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

        # Animation (player)
        st = getattr(session, "combat", None)
        if st is not None:
            from api.combat.combat_commons import ANIM_PRIO_ATTACK
            _play_player_anim(session, st, SEQ_BONE_SACRIFICE,
                              ANIM_PRIO_ATTACK)

        # Spotanim on the player (ideally on the altar tile, but
        # coord-targeted spotanim packet is not yet wired; player
        # spotanim is the fallback — visually close since the player
        # is adjacent to the altar).
        _send_player_spotanim(session, SPOTANIM_SACRIFICE)

        # Chaos altar: 50% chance to save the bone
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

    # ── helpers ────────────────────────────────────────────────────

    @staticmethod
    def _valid_slot(session, slot, obj_id):
        """Verify the item is still in the clicked slot."""
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)):
            return None
        entry = inv[slot]
        if entry is None or entry[0] != obj_id:
            return None
        return inv

    @staticmethod
    def _can_act(session):
        """Reject if dead or dying — same guard as consumables."""
        st = getattr(session, "combat", None)
        if st is None or getattr(st, "dying_ticks", -1) >= 0:
            return False
        return getattr(session, "hp", 0) > 0