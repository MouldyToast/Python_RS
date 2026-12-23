__all__ = ["HerblorePlugin"]

import logging
import random
from functools import partial

from api.player_output.dialogs import SkillOption, skill_menu
from api.combat.combat_weapon.combat_equipment import WEARPOS_FRONT
from api.player.worn.equipment_checks import MAX_CAPE, MAX_CAPE_WORN
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u
from api.skills.recipe_definitions import units_available
from api.skills.skilling_products import award_skilling_product
from api.skills.skill_xp import stat_advance
from api.skills import production_task
from api.stats.stats import STAT_HERBLORE
from api.inv_plugin.combat_equipment_ops import _update_appearance
from api.inv_plugin.inventory_api import inv_exchange
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_has, inv_send
from content.skills.herblore.herblore_defs import (
    ANIM_MIX, ANIM_GRIND, ANIM_CUT, SOUND_CUT,
    CYCLE_CLEAN, CYCLE_GRIND, CYCLE_MIX,
    PESTLE_ID, KNIFE_ID, VIAL_WATER_ID,
    CLEANING_HERBS, CLEAN_BY_GRIMY,
    GRINDING_RECIPES, GRIND_BY_ITEM,
    UnfPotion, UNF_POTIONS, UNF_BY_HERB,
    FINISHED_POTIONS,
    COMPLEX_POTIONS,
    HerbTar, HERB_TARS, SWAMP_TAR_ID, TAR_QTY,
    BARBARIAN_MIXES, BarbarianMix,
    MODE_MAKE,
)

logger = logging.getLogger("rsprox.skills")


class HerblorePlugin(PluginScript):
    STAT = STAT_HERBLORE

    # ── amulet of chemistry ────────────────────────────────────
    _AMULET_ID = 21163          # amulet_of_chemistry
    _CHEM_CHANCE = 20           # 1-in-20 = 5%
    _CHEM_MAX_CHARGES = 5
    _CHEM_VARBIT = 16173        # charges_alchemists_amulet_quantity

    _CAPE_IDS = frozenset((9774, 9775, MAX_CAPE, MAX_CAPE_WORN))

    def __init__(self):
        self.server = None
        self.rng = random.Random()

    # ── registration ────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server

        # ── Phase 1A: Herb cleaning ────────────────────────────
        # on_op_held(bus, 1, grimy_id, handler) — click grimy herb
        for herb in CLEANING_HERBS:
            on_op_held(bus, 1, herb.grimy,
                       lambda session=None, obj_id=None, slot=None,
                              _h=herb, **kw:
                       self._start_clean(session, _h))

        # ── Phase 1B: Pestle grinding ──────────────────────────
        # on_op_held_u(bus, item_id, pestle_id, handler)
        for recipe in GRINDING_RECIPES:
            on_op_held_u(bus, recipe.item, PESTLE_ID,
                         lambda session=None, _r=recipe, **kw:
                         self._start_grind(session, _r, use_knife=False))
            # Chocolate bar alternative: knife
            if recipe.knife_alt:
                on_op_held_u(bus, recipe.item, KNIFE_ID,
                             lambda session=None, _r=recipe, **kw:
                             self._start_grind(session, _r, use_knife=True))

        unfinished_pairs = set()
        for potion in UNF_POTIONS:
            pair = (potion.herb, potion.base)
            if pair not in unfinished_pairs:
                unfinished_pairs.add(pair)
                on_op_held_u(bus, potion.herb, potion.base,
                             lambda session, base_id=potion.base, **_:
                             self._choose_unfinished_potion(session, base_id))

        for herb in CLEANING_HERBS:
            if herb.clean in UNF_BY_HERB:
                on_op_held_u(bus, herb.grimy, VIAL_WATER_ID,
                             lambda session, herb=herb, **_:
                             self._cape_unfinished_potion(session, herb.grimy, herb.clean))

        registered_pairs = set()
        for potion in FINISHED_POTIONS:
            pair = frozenset((potion.unf, potion.secondary))
            if pair not in registered_pairs:
                registered_pairs.add(pair)
                on_op_held_u(bus, potion.unf, potion.secondary, self._choose_finished_potion)

        for potion in COMPLEX_POTIONS:
            for first, second in potion.trigger_pairs:
                pair = frozenset((first, second))
                if pair not in registered_pairs:
                    registered_pairs.add(pair)
                    on_op_held_u(bus, first, second,
                                 lambda session, potion=potion, **_: self._offer_mix(session, potion, self._complex_step))

        for tar in HERB_TARS:
            on_op_held_u(bus, tar.herb, SWAMP_TAR_ID,
                         lambda session=None, _t=tar, **kw:
                         self._offer_mix(session, _t, self._tar_step))

        # ── Phase 6B: Barbarian mixes ─────────────────────────
        _barb_pairs = set()
        for bm in BARBARIAN_MIXES:
            pair = frozenset((bm.potion, bm.ingredient))
            if pair not in _barb_pairs:
                _barb_pairs.add(pair)
                on_op_held_u(bus, bm.potion, bm.ingredient,
                             lambda session=None, _bm=bm, **kw:
                             self._start_barb_mix(session, _bm))

        production_task.bind(bus, "herblore_task")

        logger.info(f"HerblorePlugin: {len(CLEANING_HERBS)} herbs, "
                    f"{len(GRINDING_RECIPES)} grind recipes, "
                    f"{len(UNF_POTIONS)} unfinished potions, "
                    f"{len(FINISHED_POTIONS)} finished potions, "
                    f"{len(COMPLEX_POTIONS)} complex, "
                    f"{len(HERB_TARS)} tars, "
                    f"{len(BARBARIAN_MIXES)} barb mixes")

    # ── herb cleaning ───────────────────────────────────────────

    def _start_clean(self, session, herb):
        """Click on a grimy herb. Level gate, then immediate clean.
        Sets up a repeating task for remaining herbs."""
        if session.stats[self.STAT][0] < herb.level:
            mes(session,
                f"You need a Herblore level of {herb.level} "
                f"to clean this herb.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, herb.grimy):
            return
        production_task.start(session, "herblore_task",
            immediate=True,
            step=lambda player: self._clean_step(player, herb),
            cycle=CYCLE_CLEAN,
            guard=lambda player: inv_has(_get_inv(player), herb.grimy),
        )

    def _clean_step(self, session, herb):
        """One herb: remove grimy, add clean, award xp.
        Return False to stop the run."""
        inv = _get_inv(session)
        if not inv_has(inv, herb.grimy):
            return False
        if session.stats[self.STAT][0] < herb.level:
            mes(session,
                f"You need a Herblore level of {herb.level} "
                f"to clean this herb.")
            return False
        if not award_skilling_product(session, self.server, self.STAT, herb.xp,
                                      [(herb.grimy, 1)], [(herb.clean, 1)]):
            return False
        return True

    # ── pestle grinding ─────────────────────────────────────────

    def _start_grind(self, session, recipe, use_knife):
        """Use item on pestle (or knife). Level gate, then start
        the grinding task."""
        if recipe.level > 0 and session.stats[self.STAT][0] < recipe.level:
            mes(session,
                f"You need a Herblore level of {recipe.level} "
                f"to do that.")
            return
        inv = _get_inv(session)
        tool = KNIFE_ID if use_knife else PESTLE_ID
        if not inv_has(inv, recipe.item) or not inv_has(inv, tool):
            mes(session, "Nothing interesting happens.")
            return
        anim = ANIM_CUT if use_knife else ANIM_GRIND
        sound = SOUND_CUT if use_knife else None
        production_task.start(session, "herblore_task",
            immediate=True,
            step=lambda player: self._grind_step(player, recipe, use_knife),
            anim=anim,
            sound=sound,
            cycle=CYCLE_GRIND,
            guard=lambda player: inv_has(
                _get_inv(player), recipe.item),
        )

    def _grind_step(self, session, recipe, use_knife):
        """One grind: remove input, add product, award xp, message.
        Return False to stop."""
        inv = _get_inv(session)
        tool = KNIFE_ID if use_knife else PESTLE_ID
        if not inv_has(inv, recipe.item) or not inv_has(inv, tool):
            return False
        if recipe.level > 0 and session.stats[self.STAT][0] < recipe.level:
            return False
        # Determine output quantity
        qty = recipe.qty
        if recipe.qty_max > 0:
            qty = self.rng.randint(recipe.qty, recipe.qty_max)
        costs = [(recipe.item, 1)]
        if not award_skilling_product(session, self.server, self.STAT, recipe.xp,
                                      costs, [(recipe.product, qty)]):
            mes(session, "You need some more free inventory space to do this.")
            return False
        # Message
        if use_knife:
            mes(session, "You cut the chocolate bar into tiny pieces.")
        else:
            name = self._item_name(recipe.item)
            mes(session, f"You crush the {name}.")
        return True

    def _choose_unfinished_potion(self, session, base_id):
        recipes = (potion for potion in UNF_POTIONS if potion.base == base_id)
        self._choose_potions(session, recipes, self._unfinished_potion_step)

    def _choose_finished_potion(self, session, **_):
        self._choose_potions(session, FINISHED_POTIONS, self._finished_step)

    def _choose_potions(self, session, recipes, step):
        inv = _get_inv(session)
        held = [(potion, count) for potion in recipes
                if (count := units_available(inv, potion.inputs))]
        choices = [(potion, count) for potion, count in held
                   if session.stats[self.STAT][0] >= potion.level]
        if choices:
            self._offer_choices(session, choices, partial(self._begin_mix, step=step))
        elif held:
            required = min(potion.level for potion, _ in held)
            mes(session, f"You need a Herblore level of {required} to make this potion.")

    def _offer_choices(self, session, choices, select):
        if len(choices) == 1 and choices[0][1] == 1:
            select(session, choices[0][0], 1)
            return
        options = []
        for recipe, count in choices:
            product = recipe.unf if isinstance(recipe, UnfPotion) else recipe.product
            options.append(SkillOption(item_id=product, label=self._item_name(product).title(),
                                       recipe=recipe, max_quantity=count))
        title = "How many would you like to make?" if len(options) == 1 else "What would you like to make?"
        skill_menu(session, title=title, mode=MODE_MAKE, options=options, on_select=select)

    @staticmethod
    def _mix_supply(inv, recipe):
        if isinstance(recipe, HerbTar) and not inv_has(inv, PESTLE_ID):
            return 0
        return units_available(inv, recipe.inputs)

    def _mix_count(self, session, recipe):
        target = "this" if isinstance(recipe, HerbTar) else "this potion"
        if session.stats[self.STAT][0] < recipe.level:
            mes(session, f"You need a Herblore level of {recipe.level} to make {target}.")
            return 0
        count = self._mix_supply(_get_inv(session), recipe)
        if not count:
            mes(session, f"You don't have all the ingredients needed to make {target}.")
            return 0
        return count

    def _offer_mix(self, session, recipe, step):
        count = self._mix_count(session, recipe)
        if count:
            self._offer_choices(session, [(recipe, count)], partial(self._begin_mix, step=step))

    def _begin_mix(self, session, recipe, count, *, step):
        count = min(count, self._mix_count(session, recipe))
        if not count:
            return

        production_task.start(
            session, "herblore_task", immediate=True, count=count,
            step=lambda player: step(player, recipe),
            guard=lambda player: self._mix_supply(_get_inv(player), recipe) > 0,
            anim=ANIM_MIX, cycle=CYCLE_MIX,
        )

    def _unfinished_potion_step(self, session, potion):
        if session.stats[self.STAT][0] < potion.level:
            return False
        if not award_skilling_product(session, self.server, self.STAT, potion.xp,
                                      potion.inputs, [(potion.unf, 1)]):
            return False
        herb_name = self._item_name(potion.herb)
        base_name = self._item_name(potion.base)
        mes(session, f"You put the {herb_name} into the {base_name}.")
        return True

    def _finished_step(self, session, potion):
        if session.stats[self.STAT][0] < potion.level:
            return False
        amulet = session.worn[WEARPOS_FRONT]
        extra_dose = (potion.four_dose > 0 and amulet is not None
                      and amulet[0] == self._AMULET_ID
                      and self.rng.randint(1, self._CHEM_CHANCE) == 1)
        product = potion.four_dose if extra_dose else potion.product
        if not award_skilling_product(session, self.server, self.STAT, potion.xp,
                                      potion.inputs, [(product, 1)]):
            return False

        bonus_message = self._spend_chemistry_charge(session) if extra_dose else None
        mes(session, f"You mix the {self._item_name(potion.secondary)} into your potion.")
        if bonus_message:
            mes(session, bonus_message)
        return True

    def _spend_chemistry_charge(self, session):
        # Zero starts a full allowance on the first amulet and after a crumble.
        charges = session.varps.get_varbit(self._CHEM_VARBIT) or self._CHEM_MAX_CHARGES
        remaining = min(charges, self._CHEM_MAX_CHARGES) - 1
        session.varps.set_varbit(self._CHEM_VARBIT, remaining)
        _flush_varps(session)
        if remaining:
            return "Your amulet of chemistry helps you create a 4-dose potion."

        session.worn[WEARPOS_FRONT] = None
        inv_send(session, session.worn)
        _update_appearance(self.server.combat_system.equip_ctx, session)
        return "Your amulet of chemistry crumbles away."

    # ── complex potions (multi-input) ───────────────────────────

    def _complex_step(self, session, potion):
        if session.stats[self.STAT][0] < potion.level:
            return False
        if not award_skilling_product(session, self.server, self.STAT, potion.xp,
                                      potion.inputs, [(potion.product, 1)]):
            return False
        first_name = self._item_name(potion.inputs[0][0])
        mes(session, f"You mix the {first_name} into your potion.")
        return True

    # ── herb tar ────────────────────────────────────────────────

    def _tar_step(self, session, tar):
        """One tar make: remove 1 herb + 15 swamp tar, add 15 tar
        product, xp, message. Pestle required but not consumed."""
        inv = _get_inv(session)
        if not inv_has(inv, PESTLE_ID):
            return False
        if session.stats[self.STAT][0] < tar.level:
            return False
        if not award_skilling_product(session, self.server, self.STAT, tar.xp,
                                      tar.inputs, [(tar.product, TAR_QTY)]):
            mes(session, "You need some more free inventory space to do this.")
            return False
        name = self._item_name(tar.product)
        mes(session, f"You mix the {name}.")
        return True

    # ── barbarian mixes ─────────────────────────────────────────

    def _start_barb_mix(self, session, bm):
        if session.stats[self.STAT][0] < bm.level:
            mes(session, f"You need a Herblore level of at least "
                f"{bm.level} to combine the potion with the fish eggs.")
            return
        if not award_skilling_product(session, self.server, self.STAT, bm.xp,
                                      [(bm.potion, 1), (bm.ingredient, 1)], [(bm.product, 1)]):
            return
        _play_player_anim(session, session.combat, ANIM_MIX, prio=0)
        mes(session, "You combine your potion with the fish eggs.")

    # ── herblore cape perk ──────────────────────────────────────

    def _cape_unfinished_potion(self, session, grimy_id, clean_id):
        """Grimy herb on vial of water while wearing herblore cape.
        Auto-clean then make unfinished potion in one step."""
        worn = getattr(session, "worn", None) or []
        has_cape = any(w is not None and w[0] in self._CAPE_IDS
                       for w in worn)
        if not has_cape:
            mes(session, "You need to clean this herb first.")
            return
        herb_info = CLEAN_BY_GRIMY.get(grimy_id)
        if herb_info is None:
            return
        if session.stats[self.STAT][0] < herb_info.level:
            mes(session, f"You need a Herblore level of "
                f"{herb_info.level} to clean this herb.")
            return
        unf_list = UNF_BY_HERB.get(clean_id)
        if not unf_list:
            return
        # Filter to vial-of-water recipes only (cape perk is
        # standard herbs, not coconut milk or blood vial)
        vial_recipes = [u for u in unf_list
                        if u.base == VIAL_WATER_ID]
        if not vial_recipes:
            return
        potion = vial_recipes[0]
        inputs = ((grimy_id, 1), (VIAL_WATER_ID, 1))
        available = units_available(_get_inv(session), inputs)
        if not available:
            return

        def begin(player, recipe, quantity):
            count = min(quantity, units_available(_get_inv(player), inputs))
            if count:
                production_task.start(
                    player, "herblore_task", immediate=True, count=count,
                    step=lambda current: self._cape_unfinished_potion_step(current, herb_info, recipe),
                    guard=lambda current: units_available(_get_inv(current), inputs) > 0,
                    anim=ANIM_MIX, cycle=CYCLE_MIX,
                )

        self._offer_choices(session, [(potion, available)], begin)

    def _cape_unfinished_potion_step(self, session, herb_info, potion):
        """One cape-perk step: clean grimy, add to vial, award
        cleaning xp + unfinished potion xp (if any)."""
        inv = _get_inv(session)
        if (not inv_has(inv, herb_info.grimy)
                or not inv_has(inv, VIAL_WATER_ID)):
            return False
        if session.stats[self.STAT][0] < herb_info.level:
            return False
        # Verify cape is still worn
        worn = getattr(session, "worn", None) or []
        if not any(w is not None and w[0] in self._CAPE_IDS
                   for w in worn):
            mes(session, "You need to clean this herb first.")
            return False
        if not inv_exchange(session, self.server, [(herb_info.grimy, 1), (VIAL_WATER_ID, 1)], [(potion.unf, 1)]):
            return False
        stat_advance(session, self.STAT, herb_info.xp)
        if potion.xp > 0:
            stat_advance(session, self.STAT, potion.xp)
        herb_name = self._item_name(herb_info.clean)
        mes(session, f"You put the {herb_name} into the vial of water.")
        return True

    def _item_name(self, obj_id):
        """Get the obj name from entity_defs, lowercased for messages."""
        defn = self.server.entity_defs.objs.get(obj_id)
        if defn and defn.name:
            return defn.name.lower()
        return "item"
