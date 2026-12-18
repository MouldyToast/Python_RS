__all__ = ["FletchingPlugin"]

import logging

from api.player_output.dialogs import skill_menu
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held_u
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_FLETCHING
from content.skills.fletching.fletching_defs import (
    KNIFE, CHISEL, BOW_STRING, HAMMER,
    ANIM_FLETCH, MODE_MAKE, MODE_STRING, MODE_CUT,
    LOG_BY_ID,
    BOW_STRINGING,
    XBOW_ASSEMBLY,
    ALL_AMMO, AMMO_BY_PAIR, BROAD_AMMO_IDS, AmmoType,
    BOLT_TIP_CUTTING,
    CELASTRUS_BARK, BATTLESTAFF, CELASTRUS_LEVEL, CELASTRUS_XP,
    ACHEY_LOGS, WOLF_BONES, OGRE_SHAFT, WOLFBONE_TIPS,
    UNSTRUNG_COMP, COMP_OGRE_BOW,
    COMP_OGRE_LEVEL, COMP_OGRE_XP, COMP_OGRE_STRING_ANIM,
    OGRE_SHAFT_LEVEL, OGRE_SHAFT_XP, WOLFBONE_LEVEL, WOLFBONE_XP,
    RANDOM_YIELD_PRODUCTS,
    VARBIT_BROADER_FLETCHING,
)
from api.inv_plugin.inventory_api import inv_exchange
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_has

logger = logging.getLogger("rsprox.skills")


class FletchingPlugin(PluginScript):
    STAT = STAT_FLETCHING

    LEVEL_MSG = "You need a Fletching level of {level} to do that."
    NO_ITEMS_MSG = "You don't have the necessary items to do this."
    NO_SPACE_MSG = "You need some more free inventory space to do this."
    HAMMER_MSG = "You need a hammer to do this."

    # ── registration ────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server

        # Knife + log
        for log_id in LOG_BY_ID:
            on_op_held_u(bus, KNIFE, log_id,
                         self._make_log_handler(log_id))

        # Bow / crossbow stringing
        for bs in BOW_STRINGING:
            on_op_held_u(bus, bs.string, bs.unstrung,
                         self._make_string_handler(bs))

        # Crossbow assembly (stock + limbs)
        for xa in XBOW_ASSEMBLY:
            on_op_held_u(bus, xa.stock, xa.limbs,
                         self._make_xbow_handler(xa))

        # Ammunition — register every unique material pair.
        #    Multiple recipes can share a pair (tipped bolts: opal
        #    tips go on both bronze bolts and dragon bolts, but those
        #    are different frozenset keys).  Each pair fires _on_ammo.
        _ammo_pairs = set()
        for ammo in ALL_AMMO:
            pair = frozenset(m[0] for m in ammo.materials)
            if pair in _ammo_pairs:
                continue
            _ammo_pairs.add(pair)
            ids = list(pair)
            a = ids[0]
            b = ids[1] if len(ids) > 1 else ids[0]
            on_op_held_u(bus, a, b,
                         self._make_ammo_handler(pair))

        # 5. Bolt tip cutting — chisel + gem
        for btc in BOLT_TIP_CUTTING:
            on_op_held_u(bus, CHISEL, btc.gem,
                         self._make_bolt_tip_handler(btc))

        # Celastrus bark — knife + bark
        on_op_held_u(bus, KNIFE, CELASTRUS_BARK,
                     self._on_celastrus)

        # Ogre shafts — knife + achey logs (random 2–6 yield)
        on_op_held_u(bus, KNIFE, ACHEY_LOGS,
                     self._on_ogre_shafts)

        # Wolfbone tips — chisel + wolf bones (random 2–6 yield)
        on_op_held_u(bus, CHISEL, WOLF_BONES,
                     self._on_wolfbone_tips)

        # Composite ogre bow — achey logs + wolf bones → unstrung
        #    This overlaps with ogre shafts (knife + achey) but uses
        #    a DIFFERENT pair (achey + wolf_bones, no knife).
        on_op_held_u(bus, ACHEY_LOGS, WOLF_BONES,
                     self._on_comp_ogre_create)

        # 1Comp ogre bow stringing — unstrung + bow string
        on_op_held_u(bus, UNSTRUNG_COMP, BOW_STRING,
                     self._on_comp_ogre_string)

        production_task.bind(bus, "fletching_task")

        logger.info(f"FletchingPlugin: {len(LOG_BY_ID)} log tiers, "
                    f"{len(BOW_STRINGING)} bow strings, "
                    f"{len(XBOW_ASSEMBLY)} xbow assemblies, "
                    f"{len(ALL_AMMO)} ammo recipes, "
                    f"{len(BOLT_TIP_CUTTING)} bolt tip cuts, "
                    f"celastrus bark")

    # ── handler factories ───────────────────────────────────────
    # Each returns a closure capturing the data, matching the
    # on_op_held_u signature: (session, first_obj, first_slot,
    # second_obj, second_slot, **kw).

    def _make_log_handler(self, log_id):
        def handler(session=None, **kw):
            self._on_knife_log(session, log_id)
        return handler

    def _make_string_handler(self, bs):
        def handler(session=None, **kw):
            self._on_string_bow(session, bs)
        return handler

    def _make_xbow_handler(self, xa):
        def handler(session=None, **kw):
            self._on_xbow_assembly(session, xa)
        return handler

    def _make_ammo_handler(self, pair):
        def handler(session=None, first_obj=None, second_obj=None, **kw):
            self._on_ammo(session, pair, first_obj, second_obj)
        return handler

    def _make_bolt_tip_handler(self, btc):
        def handler(session=None, **kw):
            self._on_bolt_tip(session, btc)
        return handler


    def _on_knife_log(self, session, log_id):
        name, products = LOG_BY_ID[log_id]
        inv = _get_inv(session)
        if not inv_has(inv, log_id):
            return
        if not inv_has(inv, KNIFE):
            return

        title = "How many would you like to make?" if len(products) == 1 else "What would you like to make?"
        skill_menu(session, title, MODE_MAKE,
                   [(p.product, self._obj_name(p.product), p) for p in products], self._start_log_cut)

    def _log_cut_step(self, session, lp):
        """One log cut: level gate, consume log(s), add product, xp,
        message. Return False to end the run."""
        inv = _get_inv(session)
        if not inv_has(inv, lp.material, lp.material_qty):
            return False
        if session.stats[self.STAT][0] < lp.level:
            mes(session, self.LEVEL_MSG.format(level=lp.level))
            return False
        costs = [(lp.material, lp.material_qty)]
        if not inv_exchange(session, self.server, costs, [(lp.product, lp.product_qty)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, lp.xp)
        pname = self._obj_name(lp.product).lower()
        vowel = pname[0] in "aeiou" if pname else False
        if lp.product_qty > 1:
            msg = (f"You carefully cut the wood into "
                   f"{lp.product_qty} {pname}s.")
        else:
            article = "an" if vowel else "a"
            msg = f"You carefully cut the wood into {article} {pname}."
        mes(session, msg)
        return True

    # ════════════════════════════════════════════════════════════
    # BOW / CROSSBOW STRINGING
    # ════════════════════════════════════════════════════════════

    def _on_string_bow(self, session, bs):
        if session.stats[self.STAT][0] < bs.level:
            kind = "bow" if bs.string == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bs.level} to string that {kind}.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, bs.unstrung) or not inv_has(inv, bs.string):
            return
        skill_menu(session, "How many would you like to make?", MODE_STRING,
                   [(bs.product, self._obj_name(bs.product), bs)],
                   self._start_bow_string)

    def _string_step(self, session, bs):
        inv = _get_inv(session)
        if not inv_has(inv, bs.unstrung) or not inv_has(inv, bs.string):
            return False
        if session.stats[self.STAT][0] < bs.level:
            kind = "bow" if bs.string == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bs.level} to string that {kind}.")
            return False
        costs = [(bs.unstrung, 1), (bs.string, 1)]
        if not inv_exchange(session, self.server, costs, [(bs.product, 1)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, bs.xp)
        kind = "bow" if bs.string == BOW_STRING else "crossbow"
        mes(session, f"You add a string to the {kind}.")
        return True

    # ════════════════════════════════════════════════════════════
    # CROSSBOW ASSEMBLY — stock + limbs → unstrung xbow
    # ════════════════════════════════════════════════════════════

    def _on_xbow_assembly(self, session, xa):
        if session.stats[self.STAT][0] < xa.level:
            mes(session, self.LEVEL_MSG.format(level=xa.level))
            return
        inv = _get_inv(session)
        if not inv_has(inv, xa.stock) or not inv_has(inv, xa.limbs):
            mes(session, self.NO_ITEMS_MSG)
            return
        if xa.needs_hammer and not inv_has(inv, HAMMER):
            mes(session, self.HAMMER_MSG)
            return
        skill_menu(session, "How many would you like to make?", MODE_MAKE,
                   [(xa.product, self._obj_name(xa.product), xa)],
                   self._start_xbow_asm)

    def _xbow_asm_step(self, session, xa):
        inv = _get_inv(session)
        if not inv_has(inv, xa.stock) or not inv_has(inv, xa.limbs):
            return False
        if xa.needs_hammer and not inv_has(inv, HAMMER):
            mes(session, self.HAMMER_MSG)
            return False
        if session.stats[self.STAT][0] < xa.level:
            mes(session, self.LEVEL_MSG.format(level=xa.level))
            return False
        costs = [(xa.stock, 1), (xa.limbs, 1)]
        if not inv_exchange(session, self.server, costs, [(xa.product, 1)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, xa.xp)
        mes(session, "You attach the stock to the limbs and create "
                     "an unstrung crossbow.")
        return True

    # ════════════════════════════════════════════════════════════
    # AMMUNITION
    # ════════════════════════════════════════════════════════════
    #
    # OpenRune flow (AmmunitionFletchingItemAction.java):
    #
    #   Instant types (bolts, darts, tipped bolts):
    #       ALWAYS skip dialogue. amount = min(stack_a, stack_b).
    #       Process in sets of type.sets, all at once, until
    #       materials are exhausted.
    #
    #   Non-instant types (arrows, javelins):
    #       If EITHER stack ≤ type.sets → skip dialogue, process
    #       min(stacks) items at once (same path as instant).
    #       Otherwise → open "How many sets of N?" menu, then
    #       process one set per tick cycle for the chosen count.
    #
    #   Arrows: 1-tick cadence, no animation.
    #   Javelins: 2-tick cadence, with ANIM_FLETCH on tick 1.

    def _on_ammo(self, session, pair, first_obj, second_obj):
        """Resolve which ammo recipe(s) match the used pair, then
        either instant-make or open a quantity menu."""
        recipes = AMMO_BY_PAIR.get(pair)
        if not recipes:
            return

        # All 58 pairs map to exactly one recipe (verified), but
        # the defensive loop handles hypothetical future additions.
        ammo = None
        for r in recipes:
            if session.stats[self.STAT][0] >= r.level:
                ammo = r
                break
        if ammo is None:
            ammo = recipes[0]

        if session.stats[self.STAT][0] < ammo.level:
            mes(session, self.LEVEL_MSG.format(level=ammo.level))
            return

        # Broad ammo requires the "Broader fletching" slayer reward
        # (varbit 3208 = slayer_ammo_unlocked, bit 7 of varp 1076).
        if ammo.product in BROAD_AMMO_IDS:
            if session.varps.get_varbit(VARBIT_BROADER_FLETCHING) == 0:
                mes(session, "You have not unlocked the ability to "
                             "make broad ammunition.")
                return

        inv = _get_inv(session)
        for mat_id, mat_qty in ammo.materials:
            if not inv_has(inv, mat_id):
                mes(session, self.NO_ITEMS_MSG)
                return

        # Available material count (minimum across all inputs).
        available = min(inv_count(inv, m[0]) // m[1]
                        for m in ammo.materials)

        if available <= 0:
            mes(session, self.NO_ITEMS_MSG)
        elif ammo.type.instant or available <= ammo.type.sets:
            self._make_ammo(session, ammo, available)
        else:
            skill_menu(session, f'How many sets of {ammo.type.sets}?', MODE_MAKE,
                       [(ammo.product, self._obj_name(ammo.product), ammo)],
                       self._start_ammo)

    def _ammo_timed_step(self, session, ammo):
        inv = _get_inv(session)
        available = min(inv_count(inv, item) // qty for item, qty in ammo.materials)
        return available > 0 and self._make_ammo(session, ammo, min(available, ammo.type.sets))

    def _make_ammo(self, session, ammo, batch):
        costs = [(item, batch * qty) for item, qty in ammo.materials]
        produced = batch * ammo.product_qty
        if not inv_exchange(session, self.server, costs, [(ammo.product, produced)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, ammo.xp * produced)
        self._ammo_message(session, ammo, batch)
        return True

    def _ammo_message(self, session, ammo, count):
        """Chat message for ammunition making.
        OpenRune: FletchingDefinitions.getProcessMessage — per-type
        format using the material name. Names already ending in 's'
        or '(unf)' are not re-pluralised."""
        at = ammo.type

        def _plural(name, n):
            """Append 's' only when needed."""
            if n <= 1:
                return name
            if name.endswith("s") or name.endswith(")"):
                return name
            return name + "s"

        def _an(name):
            """'a'/'an' by first letter."""
            return "an" if name and name[0] in "aeiou" else "a"

        if at == AmmoType.DART:
            mat = self._obj_name(ammo.materials[0][0]).lower()
            if count == 1:
                mes(session, f"You attach a feather to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach feathers to {count} "
                             f"{_plural(mat, count)}.")
        elif at == AmmoType.JAVELIN:
            mat = self._obj_name(ammo.materials[1][0]).lower()
            if count == 1:
                mes(session, f"You attach a javelin head to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach javelin heads to {count} "
                             f"{_plural(mat, count)}.")
        elif at == AmmoType.TIPPED_BOLT:
            mat = self._obj_name(ammo.materials[1][0]).lower()
            if count == 1:
                mes(session, f"You attach a bolt tip to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach bolt tips to {count} "
                             f"{_plural(mat, count)}.")
        else:
            # ARROW, BOLT: "feather → material[0]"
            mat = self._obj_name(ammo.materials[0][0]).lower()
            if count == 1:
                mes(session, f"You attach a feather to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach feathers to {count} "
                             f"{_plural(mat, count)}.")

    # ════════════════════════════════════════════════════════════
    # BOLT TIP CUTTING — chisel + gem
    # ════════════════════════════════════════════════════════════

    def _on_bolt_tip(self, session, btc):
        if session.stats[self.STAT][0] < btc.level:
            mes(session, self.LEVEL_MSG.format(level=btc.level))
            return
        inv = _get_inv(session)
        if not inv_has(inv, btc.gem):
            return
        if not inv_has(inv, CHISEL):
            return
        skill_menu(session, f'How many sets of {btc.product_qty} will you make?', MODE_CUT,
                   [(btc.product, self._obj_name(btc.product), btc)],
                   self._start_bolt_tip)

    def _bolt_tip_step(self, session, btc):
        inv = _get_inv(session)
        if not inv_has(inv, btc.gem):
            return False
        if session.stats[self.STAT][0] < btc.level:
            mes(session, self.LEVEL_MSG.format(level=btc.level))
            return False
        costs = [(btc.gem, 1)]
        if not inv_exchange(session, self.server, costs, [(btc.product, btc.product_qty)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, btc.xp)
        mes(session, "You use your chisel to fletch small bolt tips.")
        return True

    # ════════════════════════════════════════════════════════════
    # CELASTRUS BARK
    # ════════════════════════════════════════════════════════════

    def _on_celastrus(self, session=None, **kw):
        if session.stats[self.STAT][0] < CELASTRUS_LEVEL:
            mes(session, f"You need a Fletching level of at least "
                         f"{CELASTRUS_LEVEL} to do that.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, CELASTRUS_BARK):
            return
        if not inv_has(inv, KNIFE):
            mes(session, "You need a knife to fletch this.")
            return
        skill_menu(session, "How many would you like to make?", MODE_MAKE,
                   [(BATTLESTAFF, self._obj_name(BATTLESTAFF), None)],
                   self._start_celastrus)

    def _celastrus_step(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, CELASTRUS_BARK):
            return False
        if not inv_has(inv, KNIFE):
            mes(session, "You need a knife to fletch this.")
            return False
        if session.stats[self.STAT][0] < CELASTRUS_LEVEL:
            mes(session, f"You need a Fletching level of at least "
                         f"{CELASTRUS_LEVEL} to do that.")
            return False
        costs = [(CELASTRUS_BARK, 1)]
        if not inv_exchange(session, self.server, costs, [(BATTLESTAFF, 1)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, CELASTRUS_XP)
        return True

    # ════════════════════════════════════════════════════════════
    # OGRE CONTENT
    # ════════════════════════════════════════════════════════════

    def _on_ogre_shafts(self, session=None, **kw):
        """Knife + achey logs → ogre arrow shafts (random 2–6)."""
        if session.stats[self.STAT][0] < OGRE_SHAFT_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=OGRE_SHAFT_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS) or not inv_has(inv, KNIFE):
            return
        skill_menu(session, 'How many logs do you wish to fletch?', MODE_MAKE,
                   [(OGRE_SHAFT, self._obj_name(OGRE_SHAFT), None)],
                   self._start_ogre_shaft)

    def _ogre_shaft_step(self, session):
        import random
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS):
            return False
        qty = random.randint(2, 6)
        costs = [(ACHEY_LOGS, 1)]
        if not inv_exchange(session, self.server, costs, [(OGRE_SHAFT, qty)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, OGRE_SHAFT_XP)
        mes(session, "You fletch the logs into ogre arrow shafts.")
        return True

    def _on_wolfbone_tips(self, session=None, **kw):
        """Chisel + wolf bones → wolfbone arrowheads (random 2–6)."""
        if session.stats[self.STAT][0] < WOLFBONE_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=WOLFBONE_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, WOLF_BONES) or not inv_has(inv, CHISEL):
            return
        skill_menu(session, 'How many bones do you wish to fletch?', MODE_CUT,
                   [(WOLFBONE_TIPS, self._obj_name(WOLFBONE_TIPS), None)],
                   self._start_wolfbone)

    def _wolfbone_step(self, session):
        import random
        inv = _get_inv(session)
        if not inv_has(inv, WOLF_BONES):
            return False
        qty = random.randint(2, 6)
        costs = [(WOLF_BONES, 1)]
        if not inv_exchange(session, self.server, costs, [(WOLFBONE_TIPS, qty)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, WOLFBONE_XP)
        mes(session, "You fletch the wolf bone into wolfbone tips.")
        return True

    def _on_comp_ogre_create(self, session=None, **kw):
        """Achey logs + wolf bones → unstrung comp bow."""
        if session.stats[self.STAT][0] < COMP_OGRE_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=COMP_OGRE_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS) or not inv_has(inv, WOLF_BONES):
            mes(session, self.NO_ITEMS_MSG)
            return
        skill_menu(session, "How many would you like to make?", MODE_MAKE,
                   [(UNSTRUNG_COMP, self._obj_name(UNSTRUNG_COMP), None)],
                   self._start_comp_create)

    def _comp_create_step(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS) or not inv_has(inv, WOLF_BONES):
            return False
        costs = [(ACHEY_LOGS, 1), (WOLF_BONES, 1)]
        if not inv_exchange(session, self.server, costs, [(UNSTRUNG_COMP, 1)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, COMP_OGRE_XP)
        mes(session, "You carefully cut the wood into an unstrung "
                     "composite bow.")
        return True

    def _on_comp_ogre_string(self, session=None, **kw):
        """Unstrung comp bow + bow string → comp ogre bow."""
        if session.stats[self.STAT][0] < COMP_OGRE_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=COMP_OGRE_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, UNSTRUNG_COMP) or not inv_has(inv, BOW_STRING):
            mes(session, self.NO_ITEMS_MSG)
            return
        skill_menu(session, "How many would you like to make?", MODE_STRING,
                   [(COMP_OGRE_BOW, self._obj_name(COMP_OGRE_BOW), None)],
                   self._start_comp_string)

    def _comp_string_step(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, UNSTRUNG_COMP) or not inv_has(inv, BOW_STRING):
            return False
        costs = [(UNSTRUNG_COMP, 1), (BOW_STRING, 1)]
        if not inv_exchange(session, self.server, costs, [(COMP_OGRE_BOW, 1)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, COMP_OGRE_XP)
        mes(session, "You carefully cut the wood into a composite "
                     "ogre bow.")
        return True

    def _start_log_cut(self, session, lp, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=lambda s: self._log_cut_step(s, lp),
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda s: inv_has(
                _get_inv(s), lp.material, lp.material_qty))

    def _start_bow_string(self, session, bs, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=lambda s: self._string_step(s, bs),
            anim=bs.anim, cycle=2,
            guard=lambda s: (
                inv_has(_get_inv(s), bs.unstrung)
                and inv_has(_get_inv(s), bs.string)))

    def _start_xbow_asm(self, session, xa, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=lambda s: self._xbow_asm_step(s, xa),
            cycle=2,
            guard=lambda s: (
                inv_has(_get_inv(s), xa.stock)
                and inv_has(_get_inv(s), xa.limbs)))

    def _start_bolt_tip(self, session, btc, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=lambda s: self._bolt_tip_step(s, btc),
            anim=btc.anim, cycle=4,
            guard=lambda s: inv_has(
                _get_inv(s), btc.gem))

    def _start_ammo(self, session, ammo, qty):
        arrow = ammo.type == AmmoType.ARROW
        production_task.start(session, "fletching_task", count=qty,
            step=lambda player: self._ammo_timed_step(player, ammo),
            anim=None if arrow else ANIM_FLETCH, cycle=1 if arrow else 2,
            guard=lambda player: all(inv_has(_get_inv(player), obj, amount)
                                     for obj, amount in ammo.materials))

    def _start_celastrus(self, session, _, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=self._celastrus_step,
            anim=ANIM_FLETCH, cycle=4,
            guard=lambda s: inv_has(_get_inv(s), CELASTRUS_BARK))

    def _start_ogre_shaft(self, session, _, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=self._ogre_shaft_step,
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda s: inv_has(_get_inv(s), ACHEY_LOGS))

    def _start_wolfbone(self, session, _, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=self._wolfbone_step,
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda s: inv_has(_get_inv(s), WOLF_BONES))

    def _start_comp_create(self, session, _, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=self._comp_create_step,
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda s: (inv_has(_get_inv(s), ACHEY_LOGS)
                             and inv_has(_get_inv(s), WOLF_BONES)))

    def _start_comp_string(self, session, _, qty):
        production_task.start(session, "fletching_task", count=qty,
            step=self._comp_string_step,
            anim=COMP_OGRE_STRING_ANIM, cycle=2,
            guard=lambda s: (inv_has(_get_inv(s), UNSTRUNG_COMP)
                             and inv_has(_get_inv(s), BOW_STRING)))

    def _obj_name(self, obj_id):
        defn = self.server.entity_defs.objs.get(obj_id)
        if defn and defn.name:
            return defn.name
        return f"item {obj_id}"
