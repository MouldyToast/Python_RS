"""Shipyard workbench: resolved recipes, skillmulti selection and production.

Recipe data is bound from the configured revision-243 cache at startup.
Use the existing shared production loop and inventory operations; preserve
the modal routing used by the rest of the server.
"""

__all__ = ["SailingWorkbenchPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.sailing.workbench_definitions import WorkbenchRecipe
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (
    _close_sub, _open_sub, SUB_MODAL,
    if_set_events, mes, run_client_script,
)
from api.player_output.dialogs import (
    choice_dialog, mesbox,
    CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND, CS2_CHAT_ONSETUPCHANGE,
    EV_PAUSEBUTTON, VARBIT_CHATMODAL_UNCLAMP,
)
from api.script.script_dsl import on_op_loc
from api.skills.skill_xp import stat_advance
from api.skills.production_task import (
    register as _reg_task, cancel_others, tick as _prod_tick,
)
from api.stats.stats import STAT_CONSTRUCTION
from engine.events.event_bus import PluginScript
from engine.game.inv import (
    INV_WORN, Inv, _get_inv, get_inv, inv_add, inv_count, inv_remove, inv_send,
)

logger = logging.getLogger("rsprox.sailing.workbench")


SKILLMULTI_IFACE = refs.interfaces.skillmulti
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MENU_CAP = len(refs.SKILLMULTI_ITEMS)
# Rev243 CS2 2046 and enums 1809/1810/5178: individual crafts vs sets.
MENU_MODES = {"hull": 36, "kits": 2}
MAX_QUANTITY = 28
TASK_ATTR = "workbench_task"


def _has_tools(session, definitions):
    inv = _get_inv(session)
    worn = get_inv(session, INV_WORN)
    held = {item[0] for item in inv if item is not None}
    held.update(worn[slot][0] for slot in (3, 5) if worn[slot] is not None)
    return bool(held & definitions.hammers) and bool(held & definitions.saws)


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
    if not _has_tools(session, plugin.server.sailing_content.workbench):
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
    """Open the 270 skillmulti menu for a list of recipes."""
    recipes = plugin.server.sailing_content.workbench.recipes(category)
    plugin._claim_pausebutton()

    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)

    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
              CHAT_MODAL[1], SUB_MODAL, "workbenchmenu")
    run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

    # Build title string: "What would you like to craft?|Name1|Name2|..."
    title = "What would you like to craft?"
    names = "|".join([title] + [r.name for r in recipes])

    # Build obj array: product IDs padded to MENU_CAP with -1
    objs = [r.product for r in recipes]
    objs += [-1] * (MENU_CAP - len(objs))

    # Dynamic max_qty: highest craftable count across all recipes,
    # clamped to at least 1 (capture: 5 with materials, 1 without)
    inv = _get_inv(session)
    max_qty = min(MAX_QUANTITY, max(1, max((_makeable(inv, r) for r in recipes), default=1)))
    run_client_script(session, CS2_SKILLMULTI_SETUP,
                      MENU_MODES[category], names, max_qty, *objs, max_qty)

    # Enable PAUSEBUTTON events on each item slot
    for i in range(len(recipes)):
        if_set_events(session,
                      refs.SKILLMULTI_ITEMS[i],
                      start=0, end=max_qty, mask=EV_PAUSEBUTTON)

    # Stash pending state on the session (plugin ref needed for server)
    session._pending_workbench = (category, recipes, plugin, max_qty)


def _on_skillmulti_select(session, child, sub):
    """Handle a PAUSEBUTTON on one of the skillmulti item slots."""
    pending = getattr(session, "_pending_workbench", None)
    if pending is None:
        return False   # not ours — let the chain continue

    category, recipes, plugin, max_qty = pending
    session._pending_workbench = None

    idx = refs.SKILLMULTI_ITEM_INDEX.get(child, -1)
    if idx < 0 or idx >= len(recipes):
        logger.warning(f"[{session.username}] workbench select out of "
                       f"range: child={child}, idx={idx}")
        return True

    recipe = recipes[idx]

    reason, _ = _prepare_craft(session, plugin, recipe)
    if reason:
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "workbenchmenu")
        text = _refusal_message(plugin, recipe, reason)
        if reason == "room":
            mes(session, text)
        else:
            callback = None if reason == "tools" else lambda: _open_skillmulti(plugin, session, category)
            mesbox(session, text, callback)
        return True

    _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "workbenchmenu")
    _start_crafting(plugin, session, recipe, min(max(1, sub), max_qty))
    return True


# ═══════════════════════════════════════════════════════════════════
# CHATMENU — "What would you like to craft?" → Hull parts / Repair kits
# ═══════════════════════════════════════════════════════════════════

def _ready(plugin, session):
    # Reopening or changing workbench categories stops the previous craft.
    setattr(session, TASK_ATTR, None)
    if _has_tools(session, plugin.server.sailing_content.workbench):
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
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

    def startup(self, bus, server):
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

    # ── interface 270 chaining (verbatim from fletching.py) ─────

    def _claim_pausebutton(self):
        """Lazy-claim the 270 slot — cooking.py protocol verbatim."""
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        """PAUSEBUTTON_HANDLERS entry for iface 270 while chained:
        ours when a workbench menu is pending, otherwise forwarded."""
        if self._forwarding:
            return
        if getattr(session, "_pending_workbench", None) is not None:
            _on_skillmulti_select(session, child, sub)
            return
        # Not ours — forward to displaced handler
        prior = self._prior_270
        if prior is not None:
            self._forwarding = True
            try:
                prior(session, child, sub)
            finally:
                self._forwarding = False