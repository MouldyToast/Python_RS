__all__ = ["FletchingPlugin"]

import logging
from functools import partial

from api.player_output.dialogs import SkillOption, skill_menu
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held_u
from api.skills import production_task
from api.skills.recipe_definitions import item_name
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_FLETCHING
from content.skills.fletching.fletching_defs import (
    BOW_STRING, FEATHER, MODE_MAKE, MODE_STRING, MODE_CUT,
    LOG_CUTTING, BOW_STRINGING, XBOW_ASSEMBLY, ALL_AMMO, BOLT_TIP_CUTTING,
    CELASTRUS, OGRE_SHAFTS, WOLFBONE_CUTTING, COMP_ASSEMBLY, COMP_STRINGING,
    BROAD_AMMO_IDS, AmmoType, VARBIT_BROADER_FLETCHING, pairs_for,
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
        # Resolve every table before publishing the first handler.
        bindings = []

        def bind(rows, handler, *, alternatives=False, reverse=False):
            for pair, choices in pairs_for(server, rows):
                if not alternatives and len(choices) != 1:
                    raise ValueError(f"Multiple Fletching recipes for {pair}")
                argument = choices if alternatives else choices[0]
                bindings.append((pair[::-1] if reverse else pair, partial(handler, argument)))

        bind(LOG_CUTTING, self._on_knife_log, alternatives=True)
        bind(BOW_STRINGING, self._on_string_bow, reverse=True)  # String first.
        bind(XBOW_ASSEMBLY, self._on_xbow_assembly)
        bind(ALL_AMMO, self._on_ammo, alternatives=True)
        bind(BOLT_TIP_CUTTING, self._on_bolt_tip)
        bind((CELASTRUS,), self._on_celastrus)
        bind((OGRE_SHAFTS,), self._on_ogre_shafts)
        bind((WOLFBONE_CUTTING,), self._on_wolfbone_tips)
        bind((COMP_ASSEMBLY,), self._on_comp_ogre_create)
        bind((COMP_STRINGING,), self._on_comp_ogre_string)

        for pair, handler in bindings:
            on_op_held_u(bus, *pair, handler)
        production_task.bind(bus, "fletching_task")
        logger.info("FletchingPlugin: %d item pairs", len(bindings))

    def _option(self, recipe):
        return SkillOption(item_id=recipe.product, label=item_name(self.server, recipe.product), recipe=recipe)

    def _make(self, session, recipe, quantity=None):
        output = recipe.product_qty if quantity is None else quantity
        if not inv_exchange(session, self.server, recipe.materials, [(recipe.product, output)]):
            mes(session, self.NO_SPACE_MSG)
            return False
        stat_advance(session, self.STAT, recipe.xp)
        return True

    def _on_knife_log(self, products, session, **_):
        log_id, _ = products[0].materials[0]
        inv = _get_inv(session)
        if not inv_has(inv, log_id):
            return
        if not inv_has(inv, products[0].tool):
            return

        title = "How many would you like to make?" if len(products) == 1 else "What would you like to make?"
        skill_menu(
            session,
            title=title,
            mode=MODE_MAKE,
            options=[self._option(recipe) for recipe in products],
            on_select=partial(self._start_recipe, step=self._log_cut_step, cycle=3),
        )

    def _log_cut_step(self, session, recipe):
        inv = _get_inv(session)
        if not recipe.has_materials(inv) or not inv_has(inv, recipe.tool):
            return False
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, self.LEVEL_MSG.format(level=recipe.level))
            return False
        if not self._make(session, recipe):
            return False
        product_name = item_name(self.server, recipe.product).lower()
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

    def _on_string_bow(self, bow, session, **_):
        if session.stats[self.STAT][0] < bow.level:
            kind = "bow" if bow.materials[1][0] == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bow.level} to string that {kind}.")
            return
        inv = _get_inv(session)
        if not bow.has_materials(inv):
            return
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_STRING,
            options=[self._option(bow)],
            on_select=partial(self._start_recipe, step=self._string_step, cycle=2),
        )

    def _string_step(self, session, bow):
        inv = _get_inv(session)
        if not bow.has_materials(inv):
            return False
        if session.stats[self.STAT][0] < bow.level:
            kind = "bow" if bow.materials[1][0] == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bow.level} to string that {kind}.")
            return False
        if not self._make(session, bow):
            return False
        kind = "bow" if bow.materials[1][0] == BOW_STRING else "crossbow"
        mes(session, f"You add a string to the {kind}.")
        return True

    # ════════════════════════════════════════════════════════════
    # CROSSBOW ASSEMBLY — stock + limbs → unstrung xbow
    # ════════════════════════════════════════════════════════════

    def _on_xbow_assembly(self, crossbow, session, **_):
        if session.stats[self.STAT][0] < crossbow.level:
            mes(session, self.LEVEL_MSG.format(level=crossbow.level))
            return
        inv = _get_inv(session)
        if not crossbow.has_materials(inv):
            mes(session, self.NO_ITEMS_MSG)
            return
        if crossbow.tool is not None and not inv_has(inv, crossbow.tool):
            mes(session, self.HAMMER_MSG)
            return
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[self._option(crossbow)],
            on_select=partial(self._start_recipe, step=self._xbow_asm_step, cycle=2),
        )

    def _xbow_asm_step(self, session, crossbow):
        inv = _get_inv(session)
        if not crossbow.has_materials(inv):
            return False
        if crossbow.tool is not None and not inv_has(inv, crossbow.tool):
            mes(session, self.HAMMER_MSG)
            return False
        if session.stats[self.STAT][0] < crossbow.level:
            mes(session, self.LEVEL_MSG.format(level=crossbow.level))
            return False
        if not self._make(session, crossbow):
            return False
        mes(session, "You attach the stock to the limbs and create "
                     "an unstrung crossbow.")
        return True

    # ════════════════════════════════════════════════════════════
    # AMMUNITION
    # ════════════════════════════════════════════════════════════

    @staticmethod
    def _ammo_units(session, ammo):
        inv = _get_inv(session)
        return min(inv_count(inv, item) // cost for item, cost in ammo.materials)

    @staticmethod
    def _ammo_sets(ammo, units):
        size = ammo.ammo_type.set_size
        return (units + size - 1) // size

    def _on_ammo(self, recipes, session, **_):
        level = session.stats[self.STAT][0]
        ammo = next((recipe for recipe in recipes if level >= recipe.level), recipes[0])
        if level < ammo.level:
            mes(session, self.LEVEL_MSG.format(level=ammo.level))
            return

        # Broad ammo requires the "Broader fletching" slayer reward
        # (varbit 3208 = slayer_ammo_unlocked, bit 7 of varp 1076).
        if ammo.product in BROAD_AMMO_IDS:
            if session.varps.get_varbit(VARBIT_BROADER_FLETCHING) == 0:
                mes(session, "You have not unlocked the ability to "
                             "make broad ammunition.")
                return

        available = self._ammo_units(session, ammo)
        if available <= 0:
            mes(session, self.NO_ITEMS_MSG)
        elif ammo.ammo_type.instant or available <= ammo.ammo_type.set_size:
            self._make_ammo(session, ammo, available)
        else:
            skill_menu(
                session,
                title=f"How many sets of {ammo.ammo_type.set_size}?",
                mode=MODE_MAKE,
                options=[self._option(ammo)],
                max_quantity=self._ammo_sets(ammo, available),
                on_select=self._start_ammo,
            )

    def _ammo_timed_step(self, session, ammo):
        available = self._ammo_units(session, ammo)
        batch = min(available, ammo.ammo_type.set_size)
        if not batch or not self._make_ammo(session, ammo, batch):
            return False
        # A stack can shrink after selection. Stop on the last paid tick.
        return available > batch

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
        if ammo.ammo_type is AmmoType.JAVELIN:
            attachment, target = "javelin head", 1
        elif ammo.ammo_type is AmmoType.TIPPED_BOLT:
            attachment, target = "bolt tip", 1
        elif ammo.ammo_type is AmmoType.ARROW and ammo.materials[1][0] != FEATHER:
            attachment, target = "arrow head", 1
        else:
            attachment, target = "feather", 0

        material = item_name(self.server, ammo.materials[target][0]).lower()
        if count == 1:
            article = "an" if attachment.startswith("a") else "a"
            prefix = "an" if material and material[0] in "aeiou" else "a"
            mes(session, f"You attach {article} {attachment} to {prefix} {material}.")
        else:
            if not material.endswith(("s", ")")):
                material += "s"
            mes(session, f"You attach {attachment}s to {count} {material}.")

    # ════════════════════════════════════════════════════════════
    # BOLT TIP CUTTING — chisel + gem
    # ════════════════════════════════════════════════════════════

    def _on_bolt_tip(self, bolt_tip, session, **_):
        if session.stats[self.STAT][0] < bolt_tip.level:
            mes(session, self.LEVEL_MSG.format(level=bolt_tip.level))
            return
        inv = _get_inv(session)
        if not bolt_tip.has_materials(inv):
            return
        if not inv_has(inv, bolt_tip.tool):
            return
        skill_menu(
            session,
            title=f"How many sets of {bolt_tip.product_qty} will you make?",
            mode=MODE_CUT,
            options=[self._option(bolt_tip)],
            on_select=partial(self._start_recipe, step=self._bolt_tip_step, cycle=4),
        )

    def _bolt_tip_step(self, session, bolt_tip):
        inv = _get_inv(session)
        if not bolt_tip.has_materials(inv) or not inv_has(inv, bolt_tip.tool):
            return False
        if session.stats[self.STAT][0] < bolt_tip.level:
            mes(session, self.LEVEL_MSG.format(level=bolt_tip.level))
            return False
        if not self._make(session, bolt_tip):
            return False
        mes(session, "You use your chisel to fletch small bolt tips.")
        return True

    # ════════════════════════════════════════════════════════════
    # CELASTRUS BARK
    # ════════════════════════════════════════════════════════════

    def _on_celastrus(self, recipe, session, **_):
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, f"You need a Fletching level of at least "
                         f"{recipe.level} to do that.")
            return
        inv = _get_inv(session)
        if not recipe.has_materials(inv):
            return
        if not inv_has(inv, recipe.tool):
            mes(session, "You need a knife to fletch this.")
            return
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[self._option(recipe)],
            on_select=partial(self._start_recipe, step=self._celastrus_step, cycle=4),
        )

    def _celastrus_step(self, session, recipe):
        inv = _get_inv(session)
        if not recipe.has_materials(inv):
            return False
        if not inv_has(inv, recipe.tool):
            mes(session, "You need a knife to fletch this.")
            return False
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, f"You need a Fletching level of at least "
                         f"{recipe.level} to do that.")
            return False
        return self._make(session, recipe)

    # ════════════════════════════════════════════════════════════
    # OGRE CONTENT
    # ════════════════════════════════════════════════════════════

    def _on_ogre_shafts(self, recipe, session, **_):
        """Knife + achey logs → ogre arrow shafts (random 2–6)."""
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, self.LEVEL_MSG.format(level=recipe.level))
            return
        inv = _get_inv(session)
        if not recipe.has_materials(inv) or not inv_has(inv, recipe.tool):
            return
        skill_menu(
            session,
            title="How many logs do you wish to fletch?",
            mode=MODE_MAKE,
            options=[self._option(recipe)],
            on_select=partial(self._start_recipe, step=self._ogre_shaft_step, cycle=3),
        )

    def _ogre_shaft_step(self, session, recipe):
        import random
        inv = _get_inv(session)
        if not recipe.has_materials(inv) or not inv_has(inv, recipe.tool):
            return False
        quantity = random.randint(2, 6)
        if not self._make(session, recipe, quantity):
            return False
        mes(session, "You fletch the logs into ogre arrow shafts.")
        return True

    def _on_wolfbone_tips(self, recipe, session, **_):
        """Chisel + wolf bones → wolfbone arrowheads (random 2–6)."""
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, self.LEVEL_MSG.format(level=recipe.level))
            return
        inv = _get_inv(session)
        if not recipe.has_materials(inv) or not inv_has(inv, recipe.tool):
            return
        skill_menu(
            session,
            title="How many bones do you wish to fletch?",
            mode=MODE_CUT,
            options=[self._option(recipe)],
            on_select=partial(self._start_recipe, step=self._wolfbone_step, cycle=3),
        )

    def _wolfbone_step(self, session, recipe):
        import random
        inv = _get_inv(session)
        if not recipe.has_materials(inv) or not inv_has(inv, recipe.tool):
            return False
        quantity = random.randint(2, 6)
        if not self._make(session, recipe, quantity):
            return False
        mes(session, "You fletch the wolf bone into wolfbone tips.")
        return True

    def _on_comp_ogre_create(self, recipe, session, **_):
        """Achey logs + wolf bones → unstrung comp bow."""
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, self.LEVEL_MSG.format(level=recipe.level))
            return
        inv = _get_inv(session)
        if not recipe.has_materials(inv):
            mes(session, self.NO_ITEMS_MSG)
            return
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[self._option(recipe)],
            on_select=partial(self._start_recipe, step=self._comp_create_step, cycle=3),
        )

    def _comp_create_step(self, session, recipe):
        inv = _get_inv(session)
        if not recipe.has_materials(inv):
            return False
        if not self._make(session, recipe):
            return False
        mes(session, "You carefully cut the wood into an unstrung "
                     "composite bow.")
        return True

    def _on_comp_ogre_string(self, recipe, session, **_):
        """Unstrung comp bow + bow string → comp ogre bow."""
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, self.LEVEL_MSG.format(level=recipe.level))
            return
        inv = _get_inv(session)
        if not recipe.has_materials(inv):
            mes(session, self.NO_ITEMS_MSG)
            return
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_STRING,
            options=[self._option(recipe)],
            on_select=partial(self._start_recipe, step=self._comp_string_step, cycle=2),
        )

    def _comp_string_step(self, session, recipe):
        inv = _get_inv(session)
        if not recipe.has_materials(inv):
            return False
        if not self._make(session, recipe):
            return False
        mes(session, "You carefully cut the wood into a composite "
                     "ogre bow.")
        return True

    def _start_recipe(self, session, recipe, quantity, *, step, cycle):
        production_task.start(session, "fletching_task", count=quantity,
            step=lambda player: step(player, recipe),
            anim=recipe.anim, cycle=cycle,
            guard=lambda player: recipe.has_materials(_get_inv(player)))

    def _start_ammo(self, session, ammo, quantity):
        sets = min(quantity, self._ammo_sets(ammo, self._ammo_units(session, ammo)))
        if sets:
            # Both timed families pay on each player tick. The step rechecks
            # the live stacks, including a partial final set, before exchange.
            production_task.start(session, "fletching_task", count=sets, cycle=1,
                step=lambda player: self._ammo_timed_step(player, ammo))
