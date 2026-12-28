"""Ectofuntus grinding, slime collection and worship adapted from OpenRune."""

import logging

from api.inv_plugin.inventory_api import inv_exchange, inv_replace_one
from engine.events.event_bus import PluginScript
from api.script.script_dsl import (
    on_op_loc, on_op_loc_u, on_op_held,
)
from api.player_output.output import _play_player_anim
from api.player_output.ui_api import mes
from api.stats.stats import STAT_PRAYER, base_level
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from engine.game.inv import ExchangeResult, _get_inv, inv_has, inv_send

from content.skills.prayer.ectofuntus_defs import (
    BONEMEAL_BY_BONE, WORSHIP_XP,
    LOC_BIN, LOC_ECTOFUNTUS, LOC_GRINDER_HANDLE, LOC_GRINDER_LOADER,
    LOC_TRAPDOOR_CLOSED, LOC_TRAPDOOR_OPEN,
    NPC_GHOST_DISCIPLE,
    OBJ_BUCKET_EMPTY, OBJ_BUCKET_SLIME, OBJ_ECTOTOKEN, OBJ_POT_EMPTY,
    POOL_LOCS,
    SEQ_BONE_DUMP, SEQ_BONE_GRIND, SEQ_BONEMEAL_COLLECT,
    SEQ_ECTO_PRAY, SEQ_SLIME_FILL,
)

logger = logging.getLogger("rsprox.content.prayer.ectofuntus")

SLIME_CYCLE = 3


class EctofuntusScript(PluginScript):

    def startup(self, bus, server):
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

        # Some bonemeal pots have no grinding recipe but still offer Empty.
        for name, obj in server.entity_defs.objs_by_sym.items():
            if name.startswith("pot_bonemeal") or obj.id == OBJ_BUCKET_SLIME:
                for op, label in obj.iops.items():
                    if label == "Empty":
                        on_op_held(bus, op, obj.id, self._empty_container)

        production_task.bind(bus, "slime_task")

        # ── ghost disciple NPC ────────────────────────────────────
        from api.script.script_dsl import on_op_npc
        on_op_npc(bus, 1, NPC_GHOST_DISCIPLE, self._ghost_disciple)

        logger.info("EctofuntusScript: registered "
                    f"{len(BONEMEAL_BY_BONE)} bone types")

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

        if bone_id == 22124 and base_level(session.stats, STAT_PRAYER) < 70:
            mes(session, "You need a Prayer level of at least 70 to grind superior dragon bones.")
            return

        if not inv_exchange(session, self.server, [(bone_id, 1)], (), refresh=False):
            return

        # Record each paid grinder transition before any fallible output.
        session.ecto_bone_status = 1
        session.ecto_bone_id = bone_id
        inv_send(session, _get_inv(session))
        self._play_anim(session, SEQ_BONE_DUMP)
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
        recipe = BONEMEAL_BY_BONE.get(stored)
        if recipe is None:
            session.ecto_bone_id = 0
            mes(session, "There's no bonemeal in the bin right now.")
            return

        result = inv_exchange(session, self.server, [(OBJ_POT_EMPTY, 1)],
                              [(recipe.bonemeal_id, 1)], refresh=False)
        if result is ExchangeResult.MISSING_INPUT:
            mes(session, "You need an empty pot to collect the bonemeal.")
            return
        if result is ExchangeResult.NO_SPACE:
            mes(session, "You don't have enough inventory space.")
            return

        session.ecto_bone_id = 0
        inv_send(session, _get_inv(session))
        self._play_anim(session, SEQ_BONEMEAL_COLLECT)
        mes(session, "You collect the ground bonemeal.")

    # ── slime collection ───────────────────────────────────────────

    def _on_pool_use(self, session, info, **_):
        if info["obj"] != OBJ_BUCKET_EMPTY:
            mes(session, "Nothing interesting happens.")
            return
        if not inv_has(_get_inv(session), OBJ_BUCKET_EMPTY):
            mes(session, "You need an empty bucket to collect slime.")
            return
        production_task.start(session, "slime_task", step=self._fill_slime,
                              cycle=SLIME_CYCLE, immediate=True)

    def _fill_slime(self, session):
        result = inv_exchange(session, self.server, [(OBJ_BUCKET_EMPTY, 1)], [(OBJ_BUCKET_SLIME, 1)])
        if not result:
            if result is ExchangeResult.NO_SPACE:
                mes(session, "You don't have enough inventory space.")
            return False
        self._play_anim(session, SEQ_SLIME_FILL)
        mes(session, "You fill the bucket from the pool of slime.")
        return inv_has(_get_inv(session), OBJ_BUCKET_EMPTY)

    # ── worship ────────────────────────────────────────────────────

    def _worship(self, session, **_):
        tick = self.server.tick
        if getattr(session, "ecto_worship_tick", None) == tick:
            return
        session.ecto_worship_tick = tick

        held = {item[0] for item in _get_inv(session) if item and item[1] > 0}
        meal = next((pot for pot in WORSHIP_XP if pot in held), None)
        if meal is None or OBJ_BUCKET_SLIME not in held:
            mes(session, "You need a bucket of slime and some bonemeal to do this.")
            return

        costs = [(OBJ_BUCKET_SLIME, 1), (meal, 1)]
        outputs = [(OBJ_POT_EMPTY, 1), (OBJ_BUCKET_EMPTY, 1)]
        if not inv_exchange(session, self.server, costs, outputs):
            mes(session, "You don't have enough inventory space.")
            return

        self._play_anim(session, SEQ_ECTO_PRAY)
        xp = stat_advance(session, STAT_PRAYER, WORSHIP_XP[meal])
        session.ecto_tokens = getattr(session, "ecto_tokens", 0) + 5
        logger.debug("[%s] worshipped Ectofuntus with pot %s (+%s xp, tokens=%s)",
                     session.username, meal, xp, session.ecto_tokens)

    def _empty_container(self, session, slot, obj_id, **_):
        inv = _get_inv(session)
        if not inv.matches(slot, obj_id) or inv[slot][1] <= 0:
            return
        bucket = obj_id == OBJ_BUCKET_SLIME
        if not inv_replace_one(session, slot, obj_id, OBJ_BUCKET_EMPTY if bucket else OBJ_POT_EMPTY):
            mes(session, "You don't have enough inventory space.")
            return
        mes(session, "You empty the bucket." if bucket else "You empty the pot.")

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
        if not inv_exchange(session, self.server, (), [(OBJ_ECTOTOKEN, tokens)], refresh=False):
            mes(session, "You need some more free inventory space to do this.")
            return
        # A failed inventory write must not leave paid tokens claimable.
        session.ecto_tokens = 0
        inv_send(session, _get_inv(session))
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
