__all__ = ["SailingWorkbenchPlugin"]

import logging

from api.sailing.workbench_definitions import has_build_tools
from api.player_output.ui_api import mes
from api.player_output.dialogs import choice_dialog, mesbox, SkillOption, skill_menu
from api.script.script_dsl import on_op_loc
from api.skills.skill_xp import stat_advance
from api.skills import production_task
from api.stats.stats import STAT_CONSTRUCTION
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_plan_exchange, inv_send

logger = logging.getLogger("rsprox.sailing.workbench")


# Rev243 CS2 2046 and enums 1809/1810/5178: individual crafts vs sets.
MENU_MODES = {"hull": 36, "kits": 2}
MAX_QUANTITY = 28
TASK_ATTR = "workbench_task"


def _makeable(inv, recipe):
    """Number of complete recipe sets, limited by the scarcest ingredient."""
    return min(inv_count(inv, item) // amount for item, amount in recipe.materials)


def _prepare_craft(session, plugin, recipe):
    """Return a refusal or a complete staged inventory exchange."""
    if not has_build_tools(session, plugin.server.sailing_content.workbench):
        return "tools", None
    if session.stats[STAT_CONSTRUCTION][0] < recipe.level:
        return "level", None
    inv = _get_inv(session)
    if _makeable(inv, recipe) < 1:
        return "materials", None
    work = inv_plan_exchange(inv, plugin.server, recipe.materials, [(recipe.product, recipe.amount)])
    if work is None:
        return "room", None
    return None, work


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
    reason, work = _prepare_craft(session, plugin, recipe)
    if reason:
        return False
    inv = _get_inv(session)
    inv.apply(work)
    stat_advance(session, STAT_CONSTRUCTION, recipe.xp)
    inv_send(session, inv)
    mes(session, f"You craft some {recipe.name.lower()}.")
    return True


def _start_crafting(plugin, session, recipe, count):
    """Start the shared loop only after verifying the complete recipe."""
    reason, _ = _prepare_craft(session, plugin, recipe)
    if reason:
        mes(session, _refusal_message(plugin, recipe, reason))
        return
    count = min(max(1, count), MAX_QUANTITY, _makeable(_get_inv(session), recipe))
    workbench = plugin.server.sailing_content.workbench
    production_task.start(session, TASK_ATTR,
        count=count, cycle=recipe.ticks, anim=workbench.animation, sound=workbench.sound,
        guard=lambda player: _prepare_craft(player, plugin, recipe)[0] is None,
        step=lambda player: _craft(player, plugin, recipe))


def _open_skillmulti(plugin, session, category):
    recipes = plugin.server.sailing_content.workbench.recipes(category)
    inv = _get_inv(session)
    max_quantity = max((_makeable(inv, recipe) for recipe in recipes), default=1)
    skill_menu(
        session,
        title="What would you like to craft?",
        mode=MENU_MODES[category],
        options=[
            SkillOption(item_id=recipe.product, label=recipe.name, recipe=recipe)
            for recipe in recipes
        ],
        on_select=lambda player, recipe, quantity: _select_recipe(player, plugin, category, recipe, quantity),
        max_quantity=max_quantity,
    )


def _select_recipe(session, plugin, category, recipe, qty):
    reason, _ = _prepare_craft(session, plugin, recipe)
    if reason:
        text = _refusal_message(plugin, recipe, reason)
        if reason == "room":
            mes(session, text)
        else:
            callback = None if reason == "tools" else lambda: _open_skillmulti(plugin, session, category)
            mesbox(session, text, callback)
        return

    _start_crafting(plugin, session, recipe, qty)


def _ready(plugin, session):
    # Reopening or changing workbench categories stops the previous craft.
    setattr(session, TASK_ATTR, None)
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
