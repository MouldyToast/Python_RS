__all__ = ["FletchingPlugin"]

import logging

from api.player_output.dialogs import SkillOption, skill_menu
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
        for bow in BOW_STRINGING:
            on_op_held_u(bus, bow.string, bow.unstrung,
                         self._make_string_handler(bow))

        # Crossbow assembly (stock + limbs)
        for crossbow in XBOW_ASSEMBLY:
            on_op_held_u(bus, crossbow.stock, crossbow.limbs,
                         self._make_xbow_handler(crossbow))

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
        for bolt_tip in BOLT_TIP_CUTTING:
            on_op_held_u(bus, CHISEL, bolt_tip.gem,
                         self._make_bolt_tip_handler(bolt_tip))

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

    def _make_string_handler(self, bow):
        def handler(session=None, **kw):
            self._on_string_bow(session, bow)
        return handler

    def _make_xbow_handler(self, crossbow):
        def handler(session=None, **kw):
            self._on_xbow_assembly(session, crossbow)
        return handler

    def _make_ammo_handler(self, pair):
        def handler(session=None, first_obj=None, second_obj=None, **kw):
            self._on_ammo(session, pair, first_obj, second_obj)
        return handler

    def _make_bolt_tip_handler(self, bolt_tip):
        def handler(session=None, **kw):
            self._on_bolt_tip(session, bolt_tip)
        return handler

    def _on_knife_log(self, session, log_id):
        _, products = LOG_BY_ID[log_id]
        inv = _get_inv(session)
        if not inv_has(inv, log_id):
            return
        if not inv_has(inv, KNIFE):
            return

        title = "How many would you like to make?" if len(products) == 1 else "What would you like to make?"
        skill_menu(
            session,
            title=title,
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=recipe.product, label=self._obj_name(recipe.product), recipe=recipe)
                for recipe in products
            ],
            on_select=self._start_log_cut,
        )

    def _log_cut_step(self, session, recipe):
        inv = _get_inv(session)
        if not inv_has(inv, recipe.material, recipe.material_qty) or not inv_has(inv, KNIFE):
            return False
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, self.LEVEL_MSG.format(level=recipe.level))
            return False
        costs = [(recipe.material, recipe.material_qty)]
        if not inv_exchange(session, self.server, costs, [(recipe.product, recipe.product_qty)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, recipe.xp)
        product_name = self._obj_name(recipe.product).lower()
        vowel = product_name[0] in "aeiou" if product_name else False
        if recipe.product_qty > 1:
            msg = (f"You carefully cut the wood into "
                   f"{recipe.product_qty} {product_name}s.")
        else:
            article = "an" if vowel else "a"
            msg = f"You carefully cut the wood into {article} {product_name}."
        mes(session, msg)
        return True

    # ════════════════════════════════════════════════════════════
    # BOW / CROSSBOW STRINGING
    # ════════════════════════════════════════════════════════════

    def _on_string_bow(self, session, bow):
        if session.stats[self.STAT][0] < bow.level:
            kind = "bow" if bow.string == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bow.level} to string that {kind}.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, bow.unstrung) or not inv_has(inv, bow.string):
            return
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_STRING,
            options=[SkillOption(item_id=bow.product, label=self._obj_name(bow.product), recipe=bow)],
            on_select=self._start_bow_string,
        )

    def _string_step(self, session, bow):
        inv = _get_inv(session)
        if not inv_has(inv, bow.unstrung) or not inv_has(inv, bow.string):
            return False
        if session.stats[self.STAT][0] < bow.level:
            kind = "bow" if bow.string == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bow.level} to string that {kind}.")
            return False
        costs = [(bow.unstrung, 1), (bow.string, 1)]
        if not inv_exchange(session, self.server, costs, [(bow.product, 1)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, bow.xp)
        kind = "bow" if bow.string == BOW_STRING else "crossbow"
        mes(session, f"You add a string to the {kind}.")
        return True

    # ════════════════════════════════════════════════════════════
    # CROSSBOW ASSEMBLY — stock + limbs → unstrung xbow
    # ════════════════════════════════════════════════════════════

    def _on_xbow_assembly(self, session, crossbow):
        if session.stats[self.STAT][0] < crossbow.level:
            mes(session, self.LEVEL_MSG.format(level=crossbow.level))
            return
        inv = _get_inv(session)
        if not inv_has(inv, crossbow.stock) or not inv_has(inv, crossbow.limbs):
            mes(session, self.NO_ITEMS_MSG)
            return
        if crossbow.needs_hammer and not inv_has(inv, HAMMER):
            mes(session, self.HAMMER_MSG)
            return
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=crossbow.product, label=self._obj_name(crossbow.product), recipe=crossbow)],
            on_select=self._start_crossbow_assembly,
        )

    def _xbow_asm_step(self, session, crossbow):
        inv = _get_inv(session)
        if not inv_has(inv, crossbow.stock) or not inv_has(inv, crossbow.limbs):
            return False
        if crossbow.needs_hammer and not inv_has(inv, HAMMER):
            mes(session, self.HAMMER_MSG)
            return False
        if session.stats[self.STAT][0] < crossbow.level:
            mes(session, self.LEVEL_MSG.format(level=crossbow.level))
            return False
        costs = [(crossbow.stock, 1), (crossbow.limbs, 1)]
        if not inv_exchange(session, self.server, costs, [(crossbow.product, 1)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, crossbow.xp)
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
            skill_menu(
                session,
                title=f"How many sets of {ammo.type.sets}?",
                mode=MODE_MAKE,
                options=[SkillOption(item_id=ammo.product, label=self._obj_name(ammo.product), recipe=ammo)],
                on_select=self._start_ammo,
            )

    def _ammo_timed_step(self, session, ammo):
        inv = _get_inv(session)
        available = min(inv_count(inv, item) // quantity for item, quantity in ammo.materials)
        return available > 0 and self._make_ammo(session, ammo, min(available, ammo.type.sets))

    def _make_ammo(self, session, ammo, batch):
        costs = [(item, batch * quantity) for item, quantity in ammo.materials]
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

    def _on_bolt_tip(self, session, bolt_tip):
        if session.stats[self.STAT][0] < bolt_tip.level:
            mes(session, self.LEVEL_MSG.format(level=bolt_tip.level))
            return
        inv = _get_inv(session)
        if not inv_has(inv, bolt_tip.gem):
            return
        if not inv_has(inv, CHISEL):
            return
        skill_menu(
            session,
            title=f"How many sets of {bolt_tip.product_qty} will you make?",
            mode=MODE_CUT,
            options=[SkillOption(item_id=bolt_tip.product, label=self._obj_name(bolt_tip.product), recipe=bolt_tip)],
            on_select=self._start_bolt_tip,
        )

    def _bolt_tip_step(self, session, bolt_tip):
        inv = _get_inv(session)
        if not inv_has(inv, bolt_tip.gem) or not inv_has(inv, CHISEL):
            return False
        if session.stats[self.STAT][0] < bolt_tip.level:
            mes(session, self.LEVEL_MSG.format(level=bolt_tip.level))
            return False
        costs = [(bolt_tip.gem, 1)]
        if not inv_exchange(session, self.server, costs, [(bolt_tip.product, bolt_tip.product_qty)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, bolt_tip.xp)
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
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=BATTLESTAFF, label=self._obj_name(BATTLESTAFF))],
            on_select=self._start_celastrus,
        )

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
        skill_menu(
            session,
            title="How many logs do you wish to fletch?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=OGRE_SHAFT, label=self._obj_name(OGRE_SHAFT))],
            on_select=self._start_ogre_shaft,
        )

    def _ogre_shaft_step(self, session):
        import random
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS) or not inv_has(inv, KNIFE):
            return False
        quantity = random.randint(2, 6)
        costs = [(ACHEY_LOGS, 1)]
        if not inv_exchange(session, self.server, costs, [(OGRE_SHAFT, quantity)]):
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
        skill_menu(
            session,
            title="How many bones do you wish to fletch?",
            mode=MODE_CUT,
            options=[SkillOption(item_id=WOLFBONE_TIPS, label=self._obj_name(WOLFBONE_TIPS))],
            on_select=self._start_wolfbone,
        )

    def _wolfbone_step(self, session):
        import random
        inv = _get_inv(session)
        if not inv_has(inv, WOLF_BONES) or not inv_has(inv, CHISEL):
            return False
        quantity = random.randint(2, 6)
        costs = [(WOLF_BONES, 1)]
        if not inv_exchange(session, self.server, costs, [(WOLFBONE_TIPS, quantity)]):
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
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=UNSTRUNG_COMP, label=self._obj_name(UNSTRUNG_COMP))],
            on_select=self._start_comp_create,
        )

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
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_STRING,
            options=[SkillOption(item_id=COMP_OGRE_BOW, label=self._obj_name(COMP_OGRE_BOW))],
            on_select=self._start_comp_string,
        )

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

    def _start_log_cut(self, session, recipe, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=lambda player: self._log_cut_step(player, recipe),
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda player: inv_has(
                _get_inv(player), recipe.material, recipe.material_qty))

    def _start_bow_string(self, session, bow, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=lambda player: self._string_step(player, bow),
            anim=bow.anim, cycle=2,
            guard=lambda player: (
                inv_has(_get_inv(player), bow.unstrung)
                and inv_has(_get_inv(player), bow.string)))

    def _start_crossbow_assembly(self, session, crossbow, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=lambda player: self._xbow_asm_step(player, crossbow),
            cycle=2,
            guard=lambda player: (
                inv_has(_get_inv(player), crossbow.stock)
                and inv_has(_get_inv(player), crossbow.limbs)))

    def _start_bolt_tip(self, session, bolt_tip, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=lambda player: self._bolt_tip_step(player, bolt_tip),
            anim=bolt_tip.anim, cycle=4,
            guard=lambda player: inv_has(
                _get_inv(player), bolt_tip.gem))

    def _start_ammo(self, session, ammo, quantity):
        arrow = ammo.type == AmmoType.ARROW
        production_task.start(session, "fletching_task", count=quantity,
            step=lambda player: self._ammo_timed_step(player, ammo),
            anim=None if arrow else ANIM_FLETCH, cycle=1 if arrow else 2,
            guard=lambda player: all(inv_has(_get_inv(player), obj, amount)
                                     for obj, amount in ammo.materials))

    def _start_celastrus(self, session, _, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=self._celastrus_step,
            anim=ANIM_FLETCH, cycle=4,
            guard=lambda player: inv_has(_get_inv(player), CELASTRUS_BARK))

    def _start_ogre_shaft(self, session, _, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=self._ogre_shaft_step,
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda player: inv_has(_get_inv(player), ACHEY_LOGS))

    def _start_wolfbone(self, session, _, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=self._wolfbone_step,
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda player: inv_has(_get_inv(player), WOLF_BONES))

    def _start_comp_create(self, session, _, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=self._comp_create_step,
            anim=ANIM_FLETCH, cycle=3,
            guard=lambda player: (inv_has(_get_inv(player), ACHEY_LOGS)
                             and inv_has(_get_inv(player), WOLF_BONES)))

    def _start_comp_string(self, session, _, quantity):
        production_task.start(session, "fletching_task", count=quantity,
            step=self._comp_string_step,
            anim=COMP_OGRE_STRING_ANIM, cycle=2,
            guard=lambda player: (inv_has(_get_inv(player), UNSTRUNG_COMP)
                             and inv_has(_get_inv(player), BOW_STRING)))

    def _obj_name(self, obj_id):
        defn = self.server.entity_defs.objs.get(obj_id)
        if defn and defn.name:
            return defn.name
        return f"item {obj_id}"
