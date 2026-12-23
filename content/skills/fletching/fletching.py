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
    BOW_STRING, FEATHER, HAMMER, MODE_MAKE, MODE_STRING, MODE_CUT,
    LOG_CUTTING, BOW_STRINGING, XBOW_ASSEMBLY, ALL_AMMO, BOLT_TIP_CUTTING,
    CELASTRUS, OGRE_SHAFTS, WOLFBONE_CUTTING, COMP_ASSEMBLY, COMP_STRINGING,
    BROAD_AMMO_IDS, AmmoType, VARBIT_BROADER_FLETCHING, pairs_for,
)
from api.inv_plugin.inventory_api import inv_exchange
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_has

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

        def single(rows, step, cycle, *, mode=MODE_MAKE, title="How many would you like to make?",
                   reverse=False):
            bind(rows, partial(self._open_recipe, step=step, cycle=cycle, mode=mode, title=title),
                 reverse=reverse)

        bind(LOG_CUTTING, self._on_knife_log, alternatives=True)
        bind(ALL_AMMO, self._on_ammo, alternatives=True)
        single(BOW_STRINGING, self._string_step, 2, mode=MODE_STRING, reverse=True)
        single(XBOW_ASSEMBLY, self._xbow_asm_step, 2)
        single(BOLT_TIP_CUTTING, self._bolt_tip_step, 4, mode=MODE_CUT,
               title="How many sets of {quantity} will you make?")
        single((CELASTRUS,), self._make, 4)
        single((OGRE_SHAFTS,), self._ogre_shaft_step, 3, title="How many logs do you wish to fletch?")
        single((WOLFBONE_CUTTING,), self._wolfbone_step, 3, mode=MODE_CUT,
               title="How many bones do you wish to fletch?")
        single((COMP_ASSEMBLY,), self._comp_create_step, 3)
        single((COMP_STRINGING,), self._comp_string_step, 2, mode=MODE_STRING)

        for pair, handler in bindings:
            on_op_held_u(bus, *pair, handler)
        production_task.bind(bus, "fletching_task")
        logger.info("FletchingPlugin: %d item pairs", len(bindings))

    def _option(self, inv, recipe):
        return SkillOption(item_id=recipe.product, label=item_name(self.server, recipe.product),
                           recipe=recipe, max_quantity=recipe.makes_available(inv))

    def _meets_requirements(self, session, recipe):
        if session.stats[self.STAT][0] < recipe.level:
            if recipe in BOW_STRINGING:
                kind = "bow" if recipe.materials[1][0] == BOW_STRING else "crossbow"
                mes(session, f"You need a Fletching level of {recipe.level} to string that {kind}.")
            elif recipe is CELASTRUS:
                mes(session, f"You need a Fletching level of at least {recipe.level} to do that.")
            else:
                mes(session, self.LEVEL_MSG.format(level=recipe.level))
            return False
        if recipe.product in BROAD_AMMO_IDS and not session.varps.get_varbit(VARBIT_BROADER_FLETCHING):
            mes(session, "You have not unlocked the ability to make broad ammunition.")
            return False
        return True

    def _has_supplies(self, session, recipe, *, opening=False):
        inv = _get_inv(session)
        if not recipe.units_available(inv):
            if opening and (recipe in XBOW_ASSEMBLY or recipe in (COMP_ASSEMBLY, COMP_STRINGING)):
                mes(session, self.NO_ITEMS_MSG)
            return False
        if recipe.tool is None or inv_has(inv, recipe.tool):
            return True
        if recipe.tool == HAMMER:
            mes(session, self.HAMMER_MSG)
        elif recipe is CELASTRUS:
            mes(session, "You need a knife to fletch this.")
        return False

    def _open_recipe(self, recipe, session, *, step, cycle, mode, title, **_):
        if not self._meets_requirements(session, recipe):
            return
        if not self._has_supplies(session, recipe, opening=True):
            return
        skill_menu(
            session,
            title=title.format(quantity=recipe.product_qty),
            mode=mode,
            options=[self._option(_get_inv(session), recipe)],
            on_select=partial(self._start_recipe, step=step, cycle=cycle),
        )

    def _start_recipe(self, session, recipe, quantity, *, step, cycle):
        quantity = min(quantity, recipe.makes_available(_get_inv(session)))
        if not quantity:
            return

        def can_fletch(player):
            # During a run, missing supplies take precedence over a lost boost.
            return self._has_supplies(player, recipe) and self._meets_requirements(player, recipe)

        # One-tick ammo sets have no interval between the guard and payment.
        def finish(player):
            if cycle > 1 and not can_fletch(player):
                return False
            return step(player, recipe)

        production_task.start(session, "fletching_task", count=quantity, cycle=cycle,
                              anim=recipe.anim, guard=can_fletch, step=finish)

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
            options=[self._option(inv, recipe) for recipe in products],
            on_select=partial(self._start_recipe, step=self._log_cut_step, cycle=3),
        )

    def _log_cut_step(self, session, recipe):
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

    def _string_step(self, session, bow):
        if not self._make(session, bow):
            return False
        kind = "bow" if bow.materials[1][0] == BOW_STRING else "crossbow"
        mes(session, f"You add a string to the {kind}.")
        return True

    # ════════════════════════════════════════════════════════════
    # CROSSBOW ASSEMBLY — stock + limbs → unstrung xbow
    # ════════════════════════════════════════════════════════════

    def _xbow_asm_step(self, session, crossbow):
        if not self._make(session, crossbow):
            return False
        mes(session, "You attach the stock to the limbs and create "
                     "an unstrung crossbow.")
        return True

    # ════════════════════════════════════════════════════════════
    # AMMUNITION
    # ════════════════════════════════════════════════════════════

    def _on_ammo(self, recipes, session, **_):
        level = session.stats[self.STAT][0]
        ammo = next((recipe for recipe in recipes if level >= recipe.level), recipes[0])
        if not self._meets_requirements(session, ammo):
            return

        inv = _get_inv(session)
        available = ammo.units_available(inv)
        if available <= 0:
            mes(session, self.NO_ITEMS_MSG)
        elif ammo.ammo_type.instant or available <= ammo.ammo_type.set_size:
            self._make_ammo(session, ammo, available)
        else:
            skill_menu(
                session,
                title=f"How many sets of {ammo.ammo_type.set_size}?",
                mode=MODE_MAKE,
                options=[self._option(inv, ammo)],
                on_select=partial(self._start_recipe, step=self._ammo_timed_step, cycle=1),
            )

    def _ammo_timed_step(self, session, ammo):
        available = ammo.units_available(_get_inv(session))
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

    def _bolt_tip_step(self, session, bolt_tip):
        if not self._make(session, bolt_tip):
            return False
        mes(session, "You use your chisel to fletch small bolt tips.")
        return True

    # ════════════════════════════════════════════════════════════
    # OGRE CONTENT
    # ════════════════════════════════════════════════════════════

    def _ogre_shaft_step(self, session, recipe):
        import random
        quantity = random.randint(2, 6)
        if not self._make(session, recipe, quantity):
            return False
        mes(session, "You fletch the logs into ogre arrow shafts.")
        return True

    def _wolfbone_step(self, session, recipe):
        import random
        quantity = random.randint(2, 6)
        if not self._make(session, recipe, quantity):
            return False
        mes(session, "You fletch the wolf bone into wolfbone tips.")
        return True

    def _comp_create_step(self, session, recipe):
        if not self._make(session, recipe):
            return False
        mes(session, "You carefully cut the wood into an unstrung "
                     "composite bow.")
        return True

    def _comp_string_step(self, session, recipe):
        if not self._make(session, recipe):
            return False
        mes(session, "You carefully cut the wood into a composite "
                     "ogre bow.")
        return True
