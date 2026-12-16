"""
content/skills/prayer/ectofuntus.py — Ectofuntus bone grinding & worship.

Ported from OpenRune:
  ectofuntus/BoneGrinding.java         3-phase grind loop
  ectofuntus/EctofuntusAltar.java      worship (4× XP)
  ectofuntus/SlimeCollecting.java      slime pool
  ectofuntus/BucketOnSlimePool.java    item-on-loc trigger
  ectofuntus/BonesOnEctofuntusLoader.java  item-on-loc trigger
  ectofuntus/EctofuntusBin.java        bin Empty op
  ectofuntus/EctofuntusBoneGrinder.java  handle Wind/Status ops
  ectofuntus/EctofuntusTrapdoor.java   trapdoor open/close/climb
  ectofuntus/EctofuntusStaircase.java  stairs climb up/down
  ectofuntus/GhostDisciple.java        ecto-token claim NPC
  ectofuntus/BonemealItem.java         bonemeal pot "Empty" iop

Every loc, obj, seq, and npc ID verified against rev-239 osrs-dumps.

State is three session attributes:
  ecto_bone_status  0 = empty, 1 = bones loaded (unground)
  ecto_bone_id      bone obj_id being processed (0 = empty)
  ecto_tokens       accumulated tokens (claimed via Ghost Disciple)
"""

import logging

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import (
    on_op_loc, on_op_loc_u, on_op_held,
)
from api.player_output.output import _play_player_anim, _synth_sound
from api.player_output.ui_api import mes
from api.stats.stats import STAT_PRAYER
from api.skills.skill_xp import stat_advance
from engine.game.inv import _get_inv, inv_send, inv_has, inv_count

from content.skills.prayer.prayer_defs import ALL_BONE_DEFS

from content.skills.prayer.ectofuntus_defs import (
    BONEMEAL_BY_BONE, BONEMEAL_POTS, ECTO_XP_MULT,
    LOC_BIN, LOC_ECTOFUNTUS, LOC_GRINDER_HANDLE, LOC_GRINDER_LOADER,
    LOC_TRAPDOOR_CLOSED, LOC_TRAPDOOR_OPEN,
    NPC_GHOST_DISCIPLE,
    OBJ_BUCKET_EMPTY, OBJ_BUCKET_SLIME, OBJ_ECTOTOKEN, OBJ_POT_EMPTY,
    POOL_LOCS,
    SEQ_BONE_DUMP, SEQ_BONE_GRIND, SEQ_BONEMEAL_COLLECT,
    SEQ_ECTO_PRAY, SEQ_SLIME_FILL,
)

logger = logging.getLogger("rsprox.content.prayer.ectofuntus")

# Slime collection cadence: OpenRune processWithDelay returns 2 →
# action fires every 3 ticks.
SLIME_CYCLE = 3


class EctofuntusScript(PluginScript):

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server

        # ── bone-on-loader (loc-keyed: ectofuntus owns the loc) ─────
        on_op_loc_u(bus, LOC_GRINDER_LOADER, self._on_loader_use)

        # ── grinder handle: Wind (op1), Status (op2) ──────────────
        on_op_loc(bus, 1, LOC_GRINDER_HANDLE, self._grinder_wind)
        on_op_loc(bus, 2, LOC_GRINDER_HANDLE, self._grinder_status)

        # ── bin: Empty (op1) ──────────────────────────────────────
        on_op_loc(bus, 1, LOC_BIN, self._bin_empty)

        # ── bucket-on-pool (loc-keyed: ectofuntus owns the pool) ──
        for pool_id in POOL_LOCS:
            on_op_loc_u(bus, pool_id, self._on_pool_use)

        # ── ectofuntus altar: Worship (op1) ───────────────────────
        on_op_loc(bus, 1, LOC_ECTOFUNTUS, self._worship)

        # ── trapdoor open (loc 16113 has op1=Open, not a climb) ─────
        # Climb-down on 16114 and stairs 16108/16109 are handled by
        # the generic ladders system via loc_transitions.json.
        # Only the Open action (swapping closed→open model) and
        # Close (open→closed) need custom handlers here.
        on_op_loc(bus, 1, LOC_TRAPDOOR_CLOSED, self._trapdoor_open)
        bus.subscribe_if_absent(
            "loc_op2", LOC_TRAPDOOR_OPEN, self._trapdoor_close)

        # ── bonemeal pot "Empty" (iop1 on bonemeal pots) ──────────
        for bm_id in BONEMEAL_POTS:
            on_op_held(bus, 1, bm_id, self._empty_bonemeal)

        # ── slime collection tick ─────────────────────────────────
        bus.subscribe_unbound("player_tick", self._slime_tick)

        # ── ghost disciple NPC ────────────────────────────────────
        from api.script.script_dsl import on_op_npc
        on_op_npc(bus, 1, NPC_GHOST_DISCIPLE, self._ghost_disciple)

        logger.info("EctofuntusScript: registered "
                    f"{len(BONEMEAL_BY_BONE)} bone types")

    # ── bone loading (item-on-loader) ──────────────────────────────

    def _on_loader_use(self, session=None, info=None, **_):
        bone_id = info["obj"]
        if bone_id not in BONEMEAL_BY_BONE:
            mes(session, "Nothing interesting happens.")
            return

        status = getattr(session, "ecto_bone_status", 0)
        stored = getattr(session, "ecto_bone_id", 0)

        if status == 1:
            mes(session, "You need to grind the bones already "
                         "inside the grinder first.")
            return
        if stored != 0:
            mes(session, "You need to collect the ground bones "
                         "from the bin first.")
            return

        # Superior dragon bones need 70 Prayer
        if bone_id == 22124:
            cur_level = session.stats[STAT_PRAYER][0]
            from api.stats.stats import xp_for_level
            base = 1
            _, centi = session.stats[STAT_PRAYER]
            while base < 99 and centi // 100 >= xp_for_level(base + 1):
                base += 1
            if base < 70:
                mes(session, "You need a Prayer level of at least "
                             "70 to grind superior dragon bones.")
                return

        inv = _get_inv(session)
        slot = None
        for i, e in enumerate(inv):
            if e is not None and e[0] == bone_id:
                slot = i
                break
        if slot is None:
            return

        _, count = inv[slot]
        inv[slot] = (bone_id, count - 1) if count > 1 else None
        inv_send(session, inv)

        self._play_anim(session, SEQ_BONE_DUMP)
        session.ecto_bone_status = 1
        session.ecto_bone_id = bone_id
        bdef = BONEMEAL_BY_BONE[bone_id]
        mes(session, f"You put the {bdef.name} in the loader.")

    # ── grinding ───────────────────────────────────────────────────

    def _grinder_wind(self, session, **_):
        status = getattr(session, "ecto_bone_status", 0)
        stored = getattr(session, "ecto_bone_id", 0)

        if status == 0 and stored != 0:
            mes(session, "You need to collect the ground bones "
                         "from the bin first.")
            return
        if status == 0:
            mes(session, "You have to add some bones in the "
                         "loader first.")
            return

        self._play_anim(session, SEQ_BONE_GRIND)
        session.ecto_bone_status = 0
        mes(session, "You wind the handle and grind the bones.")

    def _grinder_status(self, session, **_):
        status = getattr(session, "ecto_bone_status", 0)
        stored = getattr(session, "ecto_bone_id", 0)

        if status == 1 and stored != 0:
            bdef = BONEMEAL_BY_BONE.get(stored)
            name = bdef.name if bdef else "bones"
            mes(session, f"The bone grinder contains some "
                         f"{name} inside it.")
        elif stored != 0:
            bdef = BONEMEAL_BY_BONE.get(stored)
            name = bdef.name if bdef else "bones"
            mes(session, f"The bone grinder contains some ground "
                         f"{name} inside it.")
        else:
            mes(session, "The bone grinder is currently empty.")

    # ── bin collection ─────────────────────────────────────────────

    def _bin_empty(self, session, **_):
        status = getattr(session, "ecto_bone_status", 0)
        stored = getattr(session, "ecto_bone_id", 0)

        if status == 1:
            mes(session, "You need to grind the bones already "
                         "inside the grinder first.")
            return
        if stored == 0:
            mes(session, "There's no bonemeal in the bin "
                         "right now.")
            return

        inv = _get_inv(session)
        if not inv_has(inv, OBJ_POT_EMPTY):
            mes(session, "You need an empty pot to collect "
                         "the bonemeal.")
            return

        bdef = BONEMEAL_BY_BONE.get(stored)
        if bdef is None:
            session.ecto_bone_id = 0
            return

        # Remove pot, add bonemeal
        for i, e in enumerate(inv):
            if e is not None and e[0] == OBJ_POT_EMPTY:
                _, c = e
                inv[i] = (OBJ_POT_EMPTY, c - 1) if c > 1 else None
                break
        from engine.game.inv import inv_add
        inv_add(inv, self.server, bdef.bonemeal_id, 1)
        inv_send(session, inv)

        self._play_anim(session, SEQ_BONEMEAL_COLLECT)
        session.ecto_bone_id = 0
        mes(session, "You collect the ground bonemeal.")

    # ── slime collection ───────────────────────────────────────────

    def _on_pool_use(self, session=None, info=None, **_):
        if info["obj"] != OBJ_BUCKET_EMPTY:
            mes(session, "Nothing interesting happens.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, OBJ_BUCKET_EMPTY):
            mes(session, "You need an empty bucket to "
                         "collect slime.")
            return
        session.slime_task = {
            "anchor": (session.cur_x, session.cur_z),
            "t": 0,
        }
        # First bucket filled immediately
        self._fill_slime(session)

    def _slime_tick(self, session=None, tick=None, **_):
        task = getattr(session, "slime_task", None)
        if task is None:
            return
        if (session.cur_x, session.cur_z) != task["anchor"]:
            session.slime_task = None
            return
        task["t"] += 1
        if task["t"] >= SLIME_CYCLE:
            task["t"] = 0
            self._fill_slime(session)

    def _fill_slime(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, OBJ_BUCKET_EMPTY):
            session.slime_task = None
            return
        for i, e in enumerate(inv):
            if e is not None and e[0] == OBJ_BUCKET_EMPTY:
                _, c = e
                inv[i] = ((OBJ_BUCKET_EMPTY, c - 1)
                          if c > 1 else None)
                break
        from engine.game.inv import inv_add
        inv_add(inv, self.server, OBJ_BUCKET_SLIME, 1)
        inv_send(session, inv)
        self._play_anim(session, SEQ_SLIME_FILL)

    # ── worship ────────────────────────────────────────────────────

    def _worship(self, session, **_):
        tick = self.server.tick
        if getattr(session, "ecto_worship_tick", 0) == tick:
            return
        session.ecto_worship_tick = tick

        inv = _get_inv(session)
        if not inv_has(inv, OBJ_BUCKET_SLIME):
            mes(session, "You need a bucket of slime and some "
                         "bonemeal to do this.")
            return

        # Find a bonemeal pot in inventory
        bm_slot = None
        bm_def = None
        for i, e in enumerate(inv):
            if e is not None and e[0] in BONEMEAL_POTS:
                bm_slot = i
                bm_def = BONEMEAL_POTS[e[0]]
                break
        if bm_slot is None:
            mes(session, "You need a bucket of slime and some "
                         "bonemeal to do this.")
            return

        # Consume slime bucket
        for i, e in enumerate(inv):
            if e is not None and e[0] == OBJ_BUCKET_SLIME:
                _, c = e
                inv[i] = ((OBJ_BUCKET_SLIME, c - 1)
                          if c > 1 else None)
                break

        # Consume bonemeal pot
        bm_obj_id = inv[bm_slot][0]
        _, bm_count = inv[bm_slot]
        inv[bm_slot] = ((bm_obj_id, bm_count - 1)
                        if bm_count > 1 else None)

        # Return empty pot + empty bucket
        from engine.game.inv import inv_add
        inv_add(inv, self.server, OBJ_POT_EMPTY, 1)
        inv_add(inv, self.server, OBJ_BUCKET_EMPTY, 1)
        inv_send(session, inv)

        self._play_anim(session, SEQ_ECTO_PRAY)

        # Award 4× XP
        bone_def = ALL_BONE_DEFS.get(bm_def.bone_id)
        if bone_def is not None:
            stat_advance(session, STAT_PRAYER,
                         bone_def.xp * ECTO_XP_MULT)

        # Accumulate ecto-tokens
        tokens = getattr(session, "ecto_tokens", 0) + 5
        session.ecto_tokens = tokens

        logger.debug(f"[{session.username}] worshipped ectofuntus "
                     f"with {bm_def.name} "
                     f"(+{bone_def.xp * ECTO_XP_MULT if bone_def else 0} xp, "
                     f"tokens={tokens})")

    # ── bonemeal pot "Empty" iop1 ──────────────────────────────────

    def _empty_bonemeal(self, session, slot=-1, obj_id=-1, **_):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)):
            return
        entry = inv[slot]
        if entry is None or entry[0] != obj_id:
            return
        inv[slot] = (OBJ_POT_EMPTY, 1)
        inv_send(session, inv)
        mes(session, "You empty the pot.")

    # ── trapdoor ───────────────────────────────────────────────────

    def _trapdoor_open(self, session, dispatcher=None, info=None,
                       **_):
        self._swap_loc(dispatcher, info, session,
                       LOC_TRAPDOOR_CLOSED, LOC_TRAPDOOR_OPEN)

    def _trapdoor_close(self, session, dispatcher=None, info=None,
                        **_):
        self._swap_loc(dispatcher, info, session,
                       LOC_TRAPDOOR_OPEN, LOC_TRAPDOOR_CLOSED)

    # ── ghost disciple ─────────────────────────────────────────────

    def _ghost_disciple(self, session, **_):
        tokens = getattr(session, "ecto_tokens", 0)
        if tokens <= 0:
            mes(session, "You haven't got any unclaimed "
                         "ecto-tokens right now.")
            return
        inv = _get_inv(session)
        from engine.game.inv import inv_add
        inv_add(inv, self.server, OBJ_ECTOTOKEN, tokens)
        inv_send(session, inv)
        session.ecto_tokens = 0
        mes(session, f"The ghost disciple hands you "
                     f"{tokens} ecto-token{'s' if tokens != 1 else ''}.")

    # ── helpers ────────────────────────────────────────────────────

    def _play_anim(self, session, seq_id):
        st = getattr(session, "combat", None)
        if st is not None:
            from api.combat.combat_commons import ANIM_PRIO_ATTACK
            _play_player_anim(session, st, seq_id, ANIM_PRIO_ATTACK)

    @staticmethod
    def _swap_loc(dispatcher, info, session, from_id, to_id):
        """In-place loc swap (same tile, same shape/angle)."""
        lw = getattr(dispatcher, "loc_world", None)
        if lw is None:
            return
        from engine.game.loc_world import _lookup_loc
        level = getattr(session, "cur_level", 0)
        shape, angle = _lookup_loc(lw, info["x"], info["z"],
                                   level, from_id)
        if shape is None:
            shape, angle = 10, 0   # default wall-decor
        lw.swap_loc(info["x"], info["z"], level,
                    from_id, shape, angle, to_id)