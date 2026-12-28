__all__ = ["SailingWorkbenchPlugin"]

import logging

from api.sailing.workbench_definitions import has_build_tools
from api.player_output.ui_api import mes
from api.player_output.dialogs import choice_dialog, mesbox, SkillOption, skill_menu
from api.script.script_dsl import on_op_loc
from api.skills.skilling_products import award_skilling_product
from api.skills import production_task
from api.skills.recipe_definitions import units_available
from api.stats.stats import STAT_CONSTRUCTION
from engine.events.event_bus import PluginScript
from engine.game.inv import ExchangeResult, _get_inv, inv_plan_exchange

logger = logging.getLogger("rsprox.sailing.workbench")


# Rev243 CS2 2046 and enums 1809/1810/5178: individual crafts vs sets.
MENU_MODES = {"hull": 36, "kits": 2}
TASK_ATTR = "workbench_task"


def _craft_refusal(session, plugin, recipe):
    if not has_build_tools(session, plugin.server.sailing_content.workbench):
        return "tools"
    if session.stats[STAT_CONSTRUCTION][0] < recipe.level:
        return "level"
    return None


def _prepare_craft(session, plugin, recipe):
    """Check one set fits after payment. Never carry a plan across ticks."""
    reason = _craft_refusal(session, plugin, recipe)
    if reason:
        return reason, 0
    inv = _get_inv(session)
    plan = inv_plan_exchange(inv, plugin.server, recipe.materials, [(recipe.product, recipe.amount)])
    if plan.result is ExchangeResult.MISSING_INPUT:
        return "materials", 0
    if plan.result is ExchangeResult.NO_SPACE:
        return "room", 0
    return None, units_available(inv, recipe.materials)


def _refusal_message(plugin, recipe, reason):
    if reason == "tools":
        return "You need a hammer and a saw to use this workbench."
    if reason == "level":
        return f"You need a Construction level of {recipe.level} to craft {recipe.name.lower()}."
    if reason == "room":
        return "You don't have enough inventory space for the result."
    materials = ", ".join(f"{amount} × {plugin.server.obj_types[item].name.lower()}"
                          for item, amount in recipe.materials)
    return f"You need {materials} to craft {recipe.name.lower()}."


def _craft(session, plugin, recipe):
    if _craft_refusal(session, plugin, recipe):
        return False
    if not award_skilling_product(session, plugin.server, STAT_CONSTRUCTION, recipe.xp,
                                  recipe.materials, [(recipe.product, recipe.amount)],
                                  xp_before_refresh=True):
        return False
    mes(session, f"You craft some {recipe.name.lower()}.")
    return True


def _open_skillmulti(plugin, session, category):
    recipes = plugin.server.sailing_content.workbench.recipes(category)
    inv = _get_inv(session)
    skill_menu(
        session,
        title="What would you like to craft?",
        mode=MENU_MODES[category],
        options=[
            SkillOption(item_id=recipe.product, label=recipe.name, recipe=recipe,
                        max_quantity=units_available(inv, recipe.materials))
            for recipe in recipes
        ],
        on_select=lambda player, recipe, quantity: _select_recipe(player, plugin, category, recipe, quantity),
    )


def _select_recipe(session, plugin, category, recipe, qty):
    reason, available = _prepare_craft(session, plugin, recipe)
    if reason:
        text = _refusal_message(plugin, recipe, reason)
        if reason == "room":
            mes(session, text)
        else:
            callback = None if reason == "tools" else lambda: _open_skillmulti(plugin, session, category)
            mesbox(session, text, callback)
        return

    if not qty:
        _open_skillmulti(plugin, session, category)
        return
    workbench = plugin.server.sailing_content.workbench
    production_task.start(session, TASK_ATTR,
        count=qty, available=available, cycle=recipe.ticks, anim=workbench.animation, sound=workbench.sound,
        guard=lambda player: _prepare_craft(player, plugin, recipe)[0] is None,
        step=lambda player: _craft(player, plugin, recipe))


def _ready(plugin, session):
    # Reopening or changing workbench categories stops the previous craft.
    production_task.cancel(session, TASK_ATTR)
    if has_build_tools(session, plugin.server.sailing_content.workbench):
        return True
    mesbox(session, "You need a hammer and a saw to use this workbench.", None)
    return False


def _open_chatmenu(plugin, session):
    if not _ready(plugin, session):
        return

    def _on_pick(pick):
        if pick == 1:
            _open_skillmulti(plugin, session, "hull")
        elif pick == 2:
            _open_skillmulti(plugin, session, "kits")

    choice_dialog(session, "What would you like to craft?",
                  ["Hull parts.", "Repair kits."], _on_pick)


def _open_category(plugin, session, category):
    if _ready(plugin, session):
        _open_skillmulti(plugin, session, category)


# ═══════════════════════════════════════════════════════════════════
# PLUGIN
# ═══════════════════════════════════════════════════════════════════

class SailingWorkbenchPlugin(PluginScript):
    """Shipwrights' Workbench — hull parts + repair kit crafting."""

    def __init__(self):
        self.server = None

    def startup(self, bus, server):
        self.server = server
        definitions = server.sailing_content.workbench

        # Register OpLoc 2/3/4 on both workbench variants
        for loc_id in definitions.workbenches:
            # Op2 "Craft" → chatmenu → category → skillmulti
            on_op_loc(bus, 2, loc_id,
                lambda session, dispatcher=None, info=None,
                       _p=self, **kw:
                    _open_chatmenu(_p, session))

            # Op3 "Craft-hull-parts" → direct to hull parts skillmulti
            on_op_loc(bus, 3, loc_id,
                lambda session, dispatcher=None, info=None,
                       _p=self, **kw:
                    _open_category(_p, session, "hull"))

            # Op4 "Craft-repair-kits" → direct to repair kits skillmulti
            on_op_loc(bus, 4, loc_id,
                lambda session, dispatcher=None, info=None,
                       _p=self, **kw:
                    _open_category(_p, session, "kits"))

        production_task.bind(bus, TASK_ATTR)

        logger.info(
            f"SailingWorkbenchPlugin: {len(definitions.hull)} hull recipes, "
            f"{len(definitions.kits)} repair kit recipes; locs {definitions.workbenches}")
