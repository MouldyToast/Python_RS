"""Shipyard workbench: resolved recipes, skillmulti selection and production.

Recipe data is bound from the configured revision-243 cache at startup.
Use the existing shared production loop and inventory operations; preserve
the modal routing used by the rest of the server.
"""

__all__ = ["SailingWorkbenchPlugin"]

import logging
from dataclasses import dataclass

from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from content.skills.skilling_menu import SkillMultiConfig, SkillMultiEntry, open_skill_multi
from api.sailing.workbench_definitions import WorkbenchRecipe, has_build_tools
from api.player_output.ui_api import mes
from api.player_output.dialogs import choice_dialog, mesbox
from api.script.script_dsl import on_op_loc
from api.skills.skill_xp import stat_advance
from api.skills.production_task import (
    register as _reg_task, cancel_others, tick as _prod_tick,
)
from api.stats.stats import STAT_CONSTRUCTION
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (
    Inv, _get_inv, inv_add, inv_count, inv_remove, inv_send,
)

logger = logging.getLogger("rsprox.sailing.workbench")


# Rev243 CS2 2046 and enums 1809/1810/5178: individual crafts vs sets.
MENU_MODES = {"hull": 36, "kits": 2}
MAX_QUANTITY = 28
TASK_ATTR = "workbench_task"


def _makeable(inv, recipe):
    """Number of complete recipe sets, limited by the scarcest ingredient."""
    return min(inv_count(inv, item) // amount for item, amount in recipe.materials)


def _plan_craft(inv, server, recipe):
    """Stage one whole craft using the normal inventory operations.

    Materials can free slots for output; reject an incomplete exchange
    without modifying the live inventory or awarding XP.
    """
    work = Inv(inv.inv_id, inv.size, stack=inv.stack, scope="temp")
    work[:] = inv[:]
    for item, amount in recipe.materials:
        if inv_remove(work, item, amount) != amount:
            return None
    if inv_add(work, server, recipe.product, recipe.amount) != recipe.amount:
        return None
    return work


def _prepare_craft(session, plugin, recipe):
    """Return a refusal or a complete staged inventory exchange."""
    if not has_build_tools(session, plugin.server.sailing_content.workbench):
        return "tools", None
    if session.stats[STAT_CONSTRUCTION][0] < recipe.level:
        return "level", None
    inv = _get_inv(session)
    if _makeable(inv, recipe) < 1:
        return "materials", None
    work = _plan_craft(inv, plugin.server, recipe)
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


@dataclass
class _Task:
    """A workbench recipe using the standard interruptible production tick."""

    recipe: WorkbenchRecipe
    plugin: object
    count: int
    anchor: tuple
    done: int = 0
    t: int = 0

    @property
    def cycle(self):
        return self.recipe.ticks

    @property
    def anim(self):
        return self.plugin.server.sailing_content.workbench.animation

    @property
    def sound(self):
        return self.plugin.server.sailing_content.workbench.sound

    def guard(self, session):
        return _prepare_craft(session, self.plugin, self.recipe)[0] is None

    def step(self, session):
        # Revalidate on the result tick as well as before the animation.
        reason, work = _prepare_craft(session, self.plugin, self.recipe)
        if reason:
            return False
        inv = _get_inv(session)
        for slot, item in enumerate(work):
            inv[slot] = item
        stat_advance(session, STAT_CONSTRUCTION, self.recipe.xp)
        inv_send(session, inv)
        mes(session, f"You craft some {self.recipe.name.lower()}.")
        return True


def _start_crafting(plugin, session, recipe, count):
    """Start the shared loop only after verifying the complete recipe."""
    reason, _ = _prepare_craft(session, plugin, recipe)
    if reason:
        mes(session, _refusal_message(plugin, recipe, reason))
        return
    count = min(max(1, count), MAX_QUANTITY, _makeable(_get_inv(session), recipe))
    cancel_others(session, keep=TASK_ATTR)
    setattr(session, TASK_ATTR, _Task(
        recipe, plugin, count, (session.cur_x, session.cur_z),
    ))


# ═══════════════════════════════════════════════════════════════════
# SKILLMULTI — open + select
# ═══════════════════════════════════════════════════════════════════

def _open_skillmulti(plugin, session, category):
    recipes = plugin.server.sailing_content.workbench.recipes(category)
    inv = _get_inv(session)
    title = "What would you like to craft?"
    options = tuple(SkillMultiEntry(r.product, r.name, r, min(MAX_QUANTITY, _makeable(inv, r)))
                    for r in recipes)
    config = SkillMultiConfig(MENU_MODES[category], title, options,
                              show_unavailable=True, events_end_at_max_count=True, events_after_setup=True)
    open_skill_multi(plugin.protected_access, session, config,
                     lambda choice: _on_skillmulti_select(plugin, session, category, choice.entry.value, choice.amount))


def _on_skillmulti_select(plugin, session, category, recipe, qty):
    reason, _ = _prepare_craft(session, plugin, recipe)
    if reason:
        text = _refusal_message(plugin, recipe, reason)
        if reason == "room":
            mes(session, text)
        else:
            callback = None if reason == "tools" else lambda: _open_skillmulti(plugin, session, category)
            mesbox(session, text, callback)
        return True

    _start_crafting(plugin, session, recipe, qty)
    return True


# ═══════════════════════════════════════════════════════════════════
# CHATMENU — "What would you like to craft?" → Hull parts / Repair kits
# ═══════════════════════════════════════════════════════════════════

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

    def __init__(self, protected_access: ProtectedAccessLauncher):
        self.protected_access = protected_access
        self.server = None

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        definitions = server.sailing_content.workbench
        _reg_task(TASK_ATTR)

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

        # Production tick
        bus.subscribe_unbound("player_tick", self._production_tick)

        logger.info(
            f"SailingWorkbenchPlugin: {len(definitions.hull)} hull recipes, "
            f"{len(definitions.kits)} repair kit recipes; locs {definitions.workbenches}")

    # ── production tick ─────────────────────────────────────────

    def _production_tick(self, session=None, **_):
        _prod_tick(session, TASK_ATTR)
