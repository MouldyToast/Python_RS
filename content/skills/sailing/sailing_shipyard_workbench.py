"""
content/skills/sailing/sailing_shipyard_workbench.py — Shipwrights' Workbench crafting.

OpLoc2 "Craft"             → chatmenu (hull parts / repair kits) → skillmulti → loop
OpLoc3 "Craft-hull-parts"  → straight to hull-parts skillmulti → loop
OpLoc4 "Craft-repair-kits" → straight to repair-kits skillmulti → loop

Both the full-size workbench (59723) and small workbench (59724)
share the same ops; both are registered here.

Production uses the standard `production_task.tick` loop:
  4-tick cycle, anim human_poh_build (3676) + synth 938 on tick 1,
  result on tick 4 (message, inv swap, construction XP).

Every item ID verified against rev-239 osrs-dumps (MouldyToast/osrs-dumps).
XP values from OSRS Wiki (sailing workbench tables).

Capture source: craft_hull_parts.txt (rev-239, Port Sarim shipyard)

Install: content/skills/sailing/sailing_shipyard_workbench.py
"""

__all__ = ["SailingWorkbenchPlugin"]

import logging
from dataclasses import dataclass
from typing import Optional

from api.config import refs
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
    _get_inv, inv_add, inv_count, inv_has, inv_remove, inv_send,
)

logger = logging.getLogger("rsprox.sailing.workbench")


# ═══════════════════════════════════════════════════════════════════
# CONSTANTS — verified against rev-239 osrs-dumps
# ═══════════════════════════════════════════════════════════════════

# -- Workbench locs (both have identical ops: op2=Craft, op3=Craft-hull-parts, op4=Craft-repair-kits) --
LOC_WORKBENCH       = 59723  # shipwright_workbench (width=2)
LOC_WORKBENCH_SMALL = 59724  # shipwright_workbench_small (width=2)

# -- Skillmulti interface wire --
SKILLMULTI_IFACE     = refs.interfaces.skillmulti
_ITEM_CHILD_BASE     = refs.components.skillmulti_a.child    # 270:15 skillmulti:a … 270:32 :r
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MENU_CAP             = 18    # max item slots a..r
MODE_CRAFT           = 36    # skillmulti mode for workbench crafting
                             # falls to enum_1809 default="Make",
                             # enum_5178 default=true (qty buttons visible),
                             # enum_1810 default=true (slider enabled)

# -- Production loop --
ANIM_BUILD = 3676    # human_poh_build
SYNTH_BUILD = 938    # hammering sound
CYCLE_TICKS = 4      # 4-tick production cycle (anim tick 1, result tick 4)
PLANKS_PER = 5       # materials consumed per craft


# ═══════════════════════════════════════════════════════════════════
# RECIPE DEFINITIONS
#
# All obj IDs from rev-239 symbols/obj.sym.
# Level reqs from dump.obj param=param_436.
# XP from OSRS Wiki workbench tables.
# ═══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class HullPartDef:
    """One hull-part crafting recipe."""
    name: str           # display name for skillmulti + game message
    product: int        # output obj id
    material: int       # plank obj id (consumed × PLANKS_PER)
    level: int          # construction level required
    xp: float           # construction XP per craft
    material_name: str = ""  # plural material name for "You need five ..."


# -- Regular hull parts (5 planks → 1 hull part) --
HULL_PARTS = (
    HullPartDef("Wooden hull parts",   32041,   960, 1,   72.5,  "planks"),
    HullPartDef("Oak hull parts",      32044,  8778, 8,  150.0,  "oak planks"),
    HullPartDef("Teak hull parts",     32047,  8780, 23, 225.0,  "teak planks"),
    HullPartDef("Mahogany hull parts", 32050,  8782, 41, 350.0,  "mahogany planks"),
    HullPartDef("Camphor hull parts",  32053, 31432, 53, 400.0,  "camphor planks"),
    HullPartDef("Ironwood hull parts", 32056, 31435, 77, 437.5,  "ironwood planks"),
    HullPartDef("Rosewood hull parts", 32059, 31438, 84, 475.0,  "rosewood planks"),
)

# -- Large hull parts (5 hull parts → 1 large hull part) --
# XP is minimal — the real XP came from crafting the regular hull
# parts. Oak confirmed at 3 XP (capture large_hull_parts.txt tick 443).
# Others estimated at same flat 3 — adjust when captured.
LARGE_HULL_PARTS = (
    HullPartDef("Large wooden hull parts",   32062, 32041, 1,  3.0, "wooden hull parts"),
    HullPartDef("Large oak hull parts",      32065, 32044, 8,  3.0, "oak hull parts"),
    HullPartDef("Large teak hull parts",     32068, 32047, 23, 3.0, "teak hull parts"),
    HullPartDef("Large mahogany hull parts", 32071, 32050, 41, 3.0, "mahogany hull parts"),
    HullPartDef("Large camphor hull parts",  32074, 32053, 53, 3.0, "camphor hull parts"),
    HullPartDef("Large ironwood hull parts", 32077, 32056, 77, 3.0, "ironwood hull parts"),
    HullPartDef("Large rosewood hull parts", 32080, 32059, 84, 3.0, "rosewood hull parts"),
)


@dataclass(frozen=True)
class RepairKitDef:
    """One repair-kit crafting recipe."""
    name: str
    product: int        # repair kit obj id
    material: int       # plank obj id
    level: int          # construction level required
    xp: float           # construction XP per craft
    material_name: str = ""  # plural material name for "You need five ..."


# -- Repair kits (5 planks → 1 repair kit) --
# Level reqs from dump.obj param=param_436.  XP unconfirmed by capture;
# estimates based on wiki hull-part ratios — adjust when verified.
REPAIR_KITS = (
    RepairKitDef("Repair kit",           31964,   960, 1,   72.5,  "planks"),
    RepairKitDef("Oak repair kit",       31967,  8778, 19, 150.0,  "oak planks"),
    RepairKitDef("Teak repair kit",      31970,  8780, 30, 225.0,  "teak planks"),
    RepairKitDef("Mahogany repair kit",  31973,  8782, 47, 350.0,  "mahogany planks"),
    RepairKitDef("Camphor repair kit",   31976, 31432, 66, 400.0,  "camphor planks"),
    RepairKitDef("Ironwood repair kit",  31979, 31435, 80, 437.5,  "ironwood planks"),
    RepairKitDef("Rosewood repair kit",  31982, 31438, 92, 475.0,  "rosewood planks"),
)


# ═══════════════════════════════════════════════════════════════════
# PRODUCTION TASK
# ═══════════════════════════════════════════════════════════════════

TASK_ATTR = "workbench_task"


@dataclass
class _Task:
    """Running workbench production loop. Duck-types to production_task.tick."""
    recipe: object      # HullPartDef or RepairKitDef
    server: object      # server ref (inv_add needs it for stackability)
    count: int          # total items to make
    cycle: int = CYCLE_TICKS
    done: int = 0
    t: int = 0
    anim: int = ANIM_BUILD
    sound: int = SYNTH_BUILD
    anchor: tuple = (0, 0)
    guard: object = None  # callable(session)->bool

    def step(self, session) -> bool:
        """Execute one craft. Remove materials, add product, award XP."""
        r = self.recipe
        inv = _get_inv(session)

        # Double-check materials (guard should prevent this, but be safe)
        if inv_count(inv, r.material) < PLANKS_PER:
            mes(session, "You don't have enough planks to do that.")
            return False

        inv_remove(inv, r.material, PLANKS_PER)
        inv_add(inv, self.server, r.product, 1)
        stat_advance(session, STAT_CONSTRUCTION, r.xp)
        inv_send(session, inv)
        mes(session, f"You craft some {r.name.lower()}.")
        return True


# ═══════════════════════════════════════════════════════════════════
# MENU HELPERS
# ═══════════════════════════════════════════════════════════════════

def _can_craft(session, recipe):
    """Level + material check for a single recipe."""
    con_level = session.stats[STAT_CONSTRUCTION][0]
    if con_level < recipe.level:
        return False
    inv = _get_inv(session)
    return inv_count(inv, recipe.material) >= PLANKS_PER


def _max_craftable(session, recipe):
    """How many of this recipe the player can make right now."""
    inv = _get_inv(session)
    return inv_count(inv, recipe.material) // PLANKS_PER


def _start_crafting(plugin, session, recipe, count):
    """Begin a production loop for the given recipe and quantity."""
    con_level = session.stats[STAT_CONSTRUCTION][0]
    if con_level < recipe.level:
        mes(session, f"You need a Construction level of {recipe.level} "
                      f"to craft {recipe.name.lower()}.")
        return

    inv = _get_inv(session)
    available = inv_count(inv, recipe.material) // PLANKS_PER
    if available <= 0:
        mes(session, "You don't have enough planks to do that.")
        return

    count = min(count, available)
    cancel_others(session, keep=TASK_ATTR)

    task = _Task(
        recipe=recipe,
        server=plugin.server,
        count=count,
        anchor=(session.cur_x, session.cur_z),
        guard=lambda s, r=recipe: (
            inv_count(_get_inv(s), r.material) >= PLANKS_PER
        ),
    )
    setattr(session, TASK_ATTR, task)


# ═══════════════════════════════════════════════════════════════════
# SKILLMULTI — open + select
# ═══════════════════════════════════════════════════════════════════

def _open_skillmulti(plugin, session, recipes, tag):
    """Open the 270 skillmulti menu for a list of recipes."""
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
    max_qty = max(1, max(
        (inv_count(inv, r.material) // PLANKS_PER for r in recipes),
        default=1))
    run_client_script(session, CS2_SKILLMULTI_SETUP,
                      MODE_CRAFT, names, max_qty, *objs, max_qty)

    # Enable PAUSEBUTTON events on each item slot
    for i in range(len(recipes)):
        if_set_events(session,
                      (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                      start=0, end=max_qty, mask=EV_PAUSEBUTTON)

    # Stash pending state on the session (plugin ref needed for server)
    session._pending_workbench = (tag, list(recipes), plugin)


def _on_skillmulti_select(session, child, sub):
    """Handle a PAUSEBUTTON on one of the skillmulti item slots."""
    pending = getattr(session, "_pending_workbench", None)
    if pending is None:
        return False   # not ours — let the chain continue

    tag, recipes, plugin = pending
    session._pending_workbench = None

    idx = child - _ITEM_CHILD_BASE
    if idx < 0 or idx >= len(recipes):
        logger.warning(f"[{session.username}] workbench select out of "
                       f"range: child={child}, idx={idx}")
        return True

    recipe = recipes[idx]

    # Material check — capture (missing_materials.txt tick 222):
    # mesbox "You need five oak planks to craft some oak hull parts."
    # then re-opens the skillmulti on continue.
    inv = _get_inv(session)
    if inv_count(inv, recipe.material) < PLANKS_PER:
        mat = recipe.material_name or "materials"
        text = (f"You need five {mat} to craft some "
                f"{recipe.name.lower()}.")
        # mesbox callback re-opens the same skillmulti
        mesbox(session, text,
               lambda _p=plugin, _s=session, _r=recipes, _t=tag:
                   _open_skillmulti(_p, _s, _r, _t))
        return True

    # Close the skillmulti interface (capture line 150: if_closesub)
    _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "workbenchmenu")

    count = max(1, sub)
    _start_crafting(plugin, session, recipe, count)
    return True


# ═══════════════════════════════════════════════════════════════════
# CHATMENU — "What would you like to craft?" → Hull parts / Repair kits
# ═══════════════════════════════════════════════════════════════════

def _open_chatmenu(plugin, session):
    """OpLoc2 "Craft" — ask which category then open the right skillmulti."""
    def _on_pick(pick):
        if pick == 1:
            _open_hull_parts_menu(plugin, session)
        elif pick == 2:
            _open_repair_kits_menu(plugin, session)
    choice_dialog(session,
                  "What would you like to craft?",
                  ["Hull parts.", "Repair kits."],
                  _on_pick)


def _open_hull_parts_menu(plugin, session):
    """Open the skillmulti for hull parts.

    Three cases based on inventory (all thresholds ≥ PLANKS_PER):
      1. Has planks only       → all 7 regular hull parts
      2. Has hull parts only   → all 7 large hull parts
      3. Has both              → filtered to only craftable recipes
      4. Has neither           → all 7 regular (fallback; mesbox on select)

    Captures: craft_hull_parts.txt (case 1), missing_materials.txt (4),
    large_hull_parts.txt (2), oak_planks_and_hull_parts.txt (3).
    """
    inv = _get_inv(session)

    has_planks = any(
        inv_count(inv, r.material) >= PLANKS_PER for r in HULL_PARTS)
    has_hull_parts = any(
        inv_count(inv, r.material) >= PLANKS_PER for r in LARGE_HULL_PARTS)

    if has_planks and has_hull_parts:
        # Both — show only the specific recipes the player can craft
        recipes = []
        for r in HULL_PARTS:
            if inv_count(inv, r.material) >= PLANKS_PER:
                recipes.append(r)
        for r in LARGE_HULL_PARTS:
            if inv_count(inv, r.material) >= PLANKS_PER:
                recipes.append(r)
    elif has_hull_parts:
        recipes = list(LARGE_HULL_PARTS)
    else:
        # Has planks only, or neither (fallback)
        recipes = list(HULL_PARTS)

    _open_skillmulti(plugin, session, recipes, "hull")


def _open_repair_kits_menu(plugin, session):
    """Open the skillmulti for repair kits."""
    _open_skillmulti(plugin, session, list(REPAIR_KITS), "repair")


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
        _reg_task(TASK_ATTR)

        # Register OpLoc 2/3/4 on both workbench variants
        for loc_id in (LOC_WORKBENCH, LOC_WORKBENCH_SMALL):
            # Op2 "Craft" → chatmenu → category → skillmulti
            on_op_loc(bus, 2, loc_id,
                lambda session, dispatcher=None, info=None,
                       _p=self, **kw:
                    _open_chatmenu(_p, session))

            # Op3 "Craft-hull-parts" → direct to hull parts skillmulti
            on_op_loc(bus, 3, loc_id,
                lambda session, dispatcher=None, info=None,
                       _p=self, **kw:
                    _open_hull_parts_menu(_p, session))

            # Op4 "Craft-repair-kits" → direct to repair kits skillmulti
            on_op_loc(bus, 4, loc_id,
                lambda session, dispatcher=None, info=None,
                       _p=self, **kw:
                    _open_repair_kits_menu(_p, session))

        # Production tick
        bus.subscribe_unbound("player_tick", self._production_tick)

        logger.info(
            f"SailingWorkbenchPlugin: {len(HULL_PARTS)} hull parts, "
            f"{len(LARGE_HULL_PARTS)} large hull parts, "
            f"{len(REPAIR_KITS)} repair kits — "
            f"locs {LOC_WORKBENCH}, {LOC_WORKBENCH_SMALL}")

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