__all__ = ["HerblorePlugin"]

import logging
import random

from api.player_output.dialogs import SkillOption, skill_menu
from api.combat.combat_weapon.combat_equipment import WEARPOS_FRONT
from api.player.worn.equipment_checks import MAX_CAPE, MAX_CAPE_WORN
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u
from api.skills.skilling_products import award_skilling_product
from api.skills.skill_xp import stat_advance
from api.skills import production_task
from api.stats.stats import STAT_HERBLORE
from api.inv_plugin.inventory_api import inv_exchange
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_has, inv_send
from content.skills.herblore.herblore_defs import (
    ANIM_MIX, ANIM_GRIND, ANIM_CUT, SOUND_CUT,
    CYCLE_CLEAN, CYCLE_GRIND, CYCLE_MIX,
    PESTLE_ID, KNIFE_ID, VIAL_WATER_ID,
    CLEANING_HERBS, CLEAN_BY_GRIMY,
    GRINDING_RECIPES, GRIND_BY_ITEM,
    UNF_POTIONS, UNF_BY_HERB, HERB_IDS, SPECIAL_BASE_IDS,
    FINISHED_POTIONS, FINISHED_BY_ITEM, FINISHED_EXCLUDE,
    COMPLEX_POTIONS,
    HERB_TARS, SWAMP_TAR_ID, TAR_QTY,
    BARBARIAN_MIXES, BarbarianMix,
    MODE_MAKE,
)

logger = logging.getLogger("rsprox.skills")


class HerblorePlugin(PluginScript):
    STAT = STAT_HERBLORE

    # ── amulet of chemistry ────────────────────────────────────
    _AMULET_ID = 21163          # amulet_of_chemistry
    _AMULET_IMBUED_ID = 29988   # amulet_of_chemistry_imbued_uncharged
    _AMULET_IDS = frozenset((_AMULET_ID,))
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
                                 lambda session, potion=potion, **_: self._start_complex(session, potion))

        for tar in HERB_TARS:
            on_op_held_u(bus, tar.herb, SWAMP_TAR_ID,
                         lambda session=None, _t=tar, **kw:
                         self._start_tar(session, _t))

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

    def _eligible_potions(self, session, recipes):
        level = session.stats[self.STAT][0]
        eligible = [recipe for recipe in recipes if level >= recipe.level]
        if recipes and not eligible:
            required = min(recipe.level for recipe in recipes)
            mes(session, f"You need a Herblore level of {required} to make this potion.")
        return eligible

    def _choose_unfinished_potion(self, session, base_id):
        inv = _get_inv(session)
        recipes = [
            potion for potion in UNF_POTIONS
            if potion.base == base_id and inv_has(inv, potion.herb) and inv_has(inv, potion.base)
        ]
        candidates = self._eligible_potions(session, recipes)
        if not candidates:
            return
        if (len(candidates) == 1
                and min(inv_count(inv, candidates[0].herb),
                        inv_count(inv, candidates[0].base)) == 1):
            self._begin_unfinished_potion(session, candidates[0], 1)
            return
        self._open_unfinished_menu(session, candidates)

    def _open_unfinished_menu(self, session, candidates):
        title = "How many would you like to make?" if len(candidates) == 1 else "What would you like to make?"
        skill_menu(
            session,
            title=title,
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=item.unf, label=self._item_name(item.unf).title(), recipe=item)
                for item in candidates
            ],
            on_select=self._begin_unfinished_potion,
        )

    def _begin_unfinished_potion(self, session, potion, count):
        if session.stats[self.STAT][0] < potion.level:
            mes(session, f"You need a Herblore level of "
                f"{potion.level} to make this potion.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, potion.herb) or not inv_has(inv, potion.base):
            mes(session, "You don't have all the ingredients "
                "needed to make this potion.")
            return
        production_task.start(session, "herblore_task",
            immediate=True,
            step=lambda player: self._unfinished_potion_step(player, potion),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda player: inv_has(
                _get_inv(player), potion.herb),
        )

    def _unfinished_potion_step(self, session, potion):
        if session.stats[self.STAT][0] < potion.level:
            return False
        if not award_skilling_product(session, self.server, self.STAT, potion.xp,
                                      [(potion.herb, 1), (potion.base, 1)], [(potion.unf, 1)]):
            return False
        herb_name = self._item_name(potion.herb)
        base_name = self._item_name(potion.base)
        mes(session, f"You put the {herb_name} into the {base_name}.")
        return True

    def _choose_finished_potion(self, session, **_):
        inv = _get_inv(session)
        recipes = [
            potion for potion in FINISHED_POTIONS
            if inv_has(inv, potion.unf) and inv_has(inv, potion.secondary)
        ]
        candidates = self._eligible_potions(session, recipes)
        if not candidates:
            return
        if (len(candidates) == 1
                and min(inv_count(inv, candidates[0].unf),
                        inv_count(inv, candidates[0].secondary)) == 1):
            self._begin_finished(session, candidates[0], 1)
            return
        self._open_finished_menu(session, candidates)

    def _open_finished_menu(self, session, candidates):
        title = "How many would you like to make?" if len(candidates) == 1 else "What would you like to make?"
        skill_menu(
            session,
            title=title,
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=item.product, label=self._item_name(item.product).title(), recipe=item)
                for item in candidates
            ],
            on_select=self._begin_finished,
        )

    def _begin_finished(self, session, potion, count):
        if session.stats[self.STAT][0] < potion.level:
            mes(session, f"You need a Herblore level of "
                f"{potion.level} to make this potion.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, potion.unf) or not inv_has(inv, potion.secondary):
            mes(session, "You don't have all the ingredients "
                "needed to make this potion.")
            return
        production_task.start(session, "herblore_task",
            immediate=True,
            step=lambda player: self._finished_step(player, potion),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda player: inv_has(
                _get_inv(player), potion.unf),
        )

    def _finished_step(self, session, potion):
        inv = _get_inv(session)
        if not inv_has(inv, potion.unf) or not inv_has(inv, potion.secondary):
            return False
        if session.stats[self.STAT][0] < potion.level:
            return False
        amulet = session.worn[WEARPOS_FRONT] if potion.four_dose > 0 else None
        charges = 0
        if amulet and amulet[0] in self._AMULET_IDS:
            charges = session.varps.get_varbit(self._CHEM_VARBIT)
        extra_dose = charges > 0 and self.rng.randint(1, self._CHEM_CHANCE) == 1
        product = potion.four_dose if extra_dose else potion.product
        costs = [(potion.unf, 1), (potion.secondary, 1)]
        if not inv_exchange(session, self.server, costs, [(product, 1)]):
            return False
        if extra_dose:
            session.varps.set_varbit(self._CHEM_VARBIT, charges - 1)
            _flush_varps(session)
            if charges == 1:
                session.worn[WEARPOS_FRONT] = None
                inv_send(session, session.worn)
                mes(session, "Your amulet of chemistry crumbles away.")
        if potion.xp > 0:
            stat_advance(session, self.STAT, potion.xp)
        sec_name = self._item_name(potion.secondary)
        mes(session, f"You mix the {sec_name} into your potion.")
        if extra_dose and charges > 1:
            mes(session, "Your amulet of chemistry helps you "
                "create a 4-dose potion.")
        return True

    # ── complex potions (multi-input) ───────────────────────────

    def _start_complex(self, session, potion):
        if session.stats[self.STAT][0] < potion.level:
            mes(session, f"You need a Herblore level of "
                f"{potion.level} to make this potion.")
            return
        inv = _get_inv(session)
        for obj_id, qty in potion.inputs:
            if inv_count(inv, obj_id) < qty:
                mes(session, "You don't have all the ingredients "
                    "needed to make this potion.")
                return
        max_makes = min(inv_count(inv, obj_id) // qty
                        for obj_id, qty in potion.inputs)
        if max_makes <= 0:
            return
        if max_makes == 1:
            self._begin_complex(session, potion, 1)
            return
        self._open_complex_menu(session, potion)

    def _open_complex_menu(self, session, potion):
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=potion.product, label=self._item_name(potion.product).title(), recipe=potion)],
            on_select=self._begin_complex,
        )

    def _begin_complex(self, session, potion, count):
        if session.stats[self.STAT][0] < potion.level:
            mes(session, f"You need a Herblore level of "
                f"{potion.level} to make this potion.")
            return
        inv = _get_inv(session)
        for obj_id, qty in potion.inputs:
            if inv_count(inv, obj_id) < qty:
                mes(session, "You don't have all the ingredients "
                    "needed to make this potion.")
                return
        production_task.start(session, "herblore_task",
            immediate=True,
            step=lambda player: self._complex_step(player, potion),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda player: all(
                inv_count(_get_inv(player), item_id) >= amount
                for item_id, amount in potion.inputs),
        )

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

    def _start_tar(self, session, tar):
        """Herb on swamp tar (with pestle in inventory).
        Produces 15 tar per make, consuming 1 herb + 15 swamp tar."""
        if session.stats[self.STAT][0] < tar.level:
            mes(session, f"You need a Herblore level of "
                f"{tar.level} to make this.")
            return
        inv = _get_inv(session)
        if (not inv_has(inv, tar.herb)
                or inv_count(inv, SWAMP_TAR_ID) < TAR_QTY
                or not inv_has(inv, PESTLE_ID)):
            mes(session, "You don't have all the ingredients "
                "needed to make this.")
            return
        # Max makes
        max_makes = min(
            inv_count(inv, tar.herb),
            inv_count(inv, SWAMP_TAR_ID) // TAR_QTY,
        )
        if max_makes <= 0:
            return
        if max_makes == 1:
            self._begin_tar(session, tar, 1)
            return
        self._open_tar_menu(session, tar)

    def _open_tar_menu(self, session, tar):
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=tar.product, label=self._item_name(tar.product).title(), recipe=tar)],
            on_select=self._begin_tar,
        )

    def _begin_tar(self, session, tar, count):
        if session.stats[self.STAT][0] < tar.level:
            mes(session, f"You need a Herblore level of "
                f"{tar.level} to make this.")
            return
        inv = _get_inv(session)
        if (not inv_has(inv, tar.herb)
                or inv_count(inv, SWAMP_TAR_ID) < TAR_QTY
                or not inv_has(inv, PESTLE_ID)):
            mes(session, "You don't have all the ingredients "
                "needed to make this.")
            return
        production_task.start(session, "herblore_task",
            immediate=True,
            step=lambda player: self._tar_step(player, tar),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda player: inv_has(
                _get_inv(player), tar.herb),
        )

    def _tar_step(self, session, tar):
        """One tar make: remove 1 herb + 15 swamp tar, add 15 tar
        product, xp, message. Pestle required but not consumed."""
        inv = _get_inv(session)
        if (not inv_has(inv, tar.herb)
                or inv_count(inv, SWAMP_TAR_ID) < TAR_QTY
                or not inv_has(inv, PESTLE_ID)):
            return False
        if session.stats[self.STAT][0] < tar.level:
            return False
        costs = [(tar.herb, 1), (SWAMP_TAR_ID, TAR_QTY)]
        if not award_skilling_product(session, self.server, self.STAT, tar.xp,
                                      costs, [(tar.product, TAR_QTY)]):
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
        inv = _get_inv(session)
        if not inv_has(inv, grimy_id) or not inv_has(inv, VIAL_WATER_ID):
            return
        # Single candidate — start make run directly
        max_makes = min(inv_count(inv, grimy_id),
                        inv_count(inv, VIAL_WATER_ID))
        if max_makes <= 1:
            self._begin_cape_unfinished_potion(session, herb_info, potion, 1)
            return
        self._open_cape_unfinished_potion_menu(session, herb_info, potion)

    def _open_cape_unfinished_potion_menu(self, session, herb_info, potion):
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=potion.unf, label=self._item_name(potion.unf).title(), recipe=potion)],
            on_select=lambda player, recipe, quantity: self._begin_cape_unfinished_potion(player, herb_info, recipe, quantity),
        )

    def _begin_cape_unfinished_potion(self, session, herb_info, potion, count):
        """Start a cape-perk auto-clean-and-make run."""
        production_task.start(session, "herblore_task",
            immediate=True,
            step=lambda player: self._cape_unfinished_potion_step(player, herb_info, potion),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda player: inv_has(
                _get_inv(player), herb_info.grimy),
        )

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
