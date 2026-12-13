"""
content/skills/crafting/crafting.py — Crafting, standalone plugin.

Auto-discovered by load_plugins("content", ...) like Cooking and
Smithing. Two files (this + crafting_defs.py), no api/skills
additions.

SITTING 1 (S1): Item-on-item crafts — gem cutting, amulet stringing,
battlestaff attaching, limestone brick. All pure held_u triggers with
no loc interaction.

SITTING 2–5 (future): leather, glassblowing, pottery, spinning,
weaving, molten glass, jewellery (gold/silver interfaces), tanning,
crafting guild door.

INTERFACE-270 SHARING: gem cutting (amethyst) and battlestaff
attaching use the chatbox skillmulti menu. Same lazy-claim + chain
pattern as cooking.py (see that module's docstring for the full
contract). This is the FOURTH 270 claimant (after Smithing,
Cooking, CookingCombo); the forwarding reentrancy guard handles the
chain depth.

Reference: OpenRune content/skills/crafting/CraftingDefinitions.java
and content/skills/crafting/actions/ for all mechanics; rev-239
osrs-dumps for every id.
"""

__all__ = ["CraftingPlugin"]

import logging
import random
from dataclasses import dataclass
from typing import Optional

from api.config import refs
from api.player_output.output import (_flush_varps, _play_player_anim,
                                      _send_player_spotanim)
from api.player_output.ui_api import (count_dialog, if_set_events,
                                      mes, run_client_script)
from api.skills.skill_xp import stat_advance
from api.script.script_dsl import on_op_held_u
from api.stats.stats import STAT_CRAFTING
from engine.events.event_bus import EventBus, PluginScript
from api.skills.production_task import register as _reg_task, cancel_others
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

from content.skills.crafting.crafting_defs import (

    GEMS, GemDef, CRUSH_XP, CHISEL_ID, CRUSHED_GEM_ID,
    AMULET_STRINGS, AmuletStringDef, AMULET_STRING_XP,
    BALL_OF_WOOL_ID, MAGIC_STRING_ID,
    BATTLESTAVES, BattlestaffDef, BATTLESTAFF_ANIM, BATTLESTAFF_ID,
    LIMESTONE_LEVEL, LIMESTONE_MAX_SUCCESS_LEVEL,
    LIMESTONE_BASE_SUCCESS, LIMESTONE_MAX_SUCCESS,
    LIMESTONE_SUCCESS_XP, LIMESTONE_FAIL_XP,
    LIMESTONE_ANIM, LIMESTONE_ID, LIMESTONE_BRICK_ID, ROCK_ID,

    LEATHER_ITEMS, LEATHER_CATEGORIES, LEATHER_ANIM,
    LEATHER_SHIELDS, LeatherShieldDef,
    GLASS_ITEMS, GlassDef, GLASSBLOWING_ANIM,
    NEEDLE_ID, THREAD_ID, GLASSBLOWING_PIPE_ID, MOLTEN_GLASS_ID,
    STUDS_ID, IMCANDO_HAMMER_ID, HAMMER_ID,

    POTTERY_SHAPES, POTTERY_WHEEL_ANIM, SOFT_CLAY_ID, POTTERS_WHEELS,
    POTTERY_FIRES, POTTERY_OVEN_ANIM, POTTERY_OVENS,
    SPIN_ITEMS, SPINNING_PLAYER_ANIM, SPINNING_WHEEL_OBJ_ANIM,
    SPINNING_WHEELS,
    WEAVE_ITEMS, WEAVING_ANIM, LOOMS,
    MOLTEN_GLASS_XP, SODA_ASH_ID, BUCKET_OF_SAND_ID, FURNACES,
    SEAWEED_ID,
  
    GOLD_JEWELLERY, SILVER_JEWELLERY, JewelleryDef,
    JEWELLERY_ANIM, JEWELLERY_VARP,
    GOLD_IFACE, SILVER_IFACE,
    CS2_CRAFTING_INIT, CS2_SILVER_CRAFTING_INIT, CS2_CRAFTING_CLOSE,
    GOLD_BTN_MAKE1, GOLD_BTN_MAKE5, GOLD_BTN_MAKE10,
    GOLD_BTN_MAKEX, GOLD_BTN_MAKEALL,
    SILVER_BTN_MAKE1, SILVER_BTN_MAKE5, SILVER_BTN_MAKE10,
    SILVER_BTN_MAKEX, SILVER_BTN_MAKEALL,
    GOLD_BAR_ID, SILVER_BAR_ID,

    TAN_LEATHERS, TanLeatherDef, TANNING_IFACE,
    TANNER_NPCS, COINS_ID,
    CRAFTING_GUILD_DOOR_ID, CRAFTING_GUILD_LEVEL, BROWN_APRON_ID,

    SNELM_RECIPES, SNELM_XP, SNELM_LEVEL,
    BROODOO_RECIPES, BROODOO_XP, BROODOO_LEVEL,
    SNAKESKIN_ID, NAIL_IDS,
)

logger = logging.getLogger("rsprox.skills")

# ════════════════════════════════════════════════════════════════
# Chatbox skill-multi menu — interface 270 wire constants.
# Same wire as cooking.py / smithing.py; verified against rev-239
# osrs-dumps (symbols/component.sym 270:15..32 = skillmulti:a..r,
# cs2 2046). enum_1809 modes used by crafting:
#   22 = "Make" (general, default)
#   12 = "Cut"  (gem cutting, if multi-product)
# ════════════════════════════════════════════════════════════════
SKILLMULTI_IFACE   = refs.interfaces.skillmulti
_ITEM_CHILD_BASE   = refs.components.skillmulti_a.child       # 270:15 skillmulti:a … 270:32 :r
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_MAKE = 22                # enum_1809 "Make"
MODE_CUT  = 12                # enum_1809 "Cut"
MENU_CAP  = 18                # item slots a..r


# ════════════════════════════════════════════════════════════════
# Resolved runtime data
# ════════════════════════════════════════════════════════════════
@dataclass
class _Gem:
    """Resolved gem-cutting entry."""
    gem: GemDef
    uncut_id: int
    product_ids: tuple          # tuple of (obj_id, count)
    product_names: tuple        # display names, parallel to product_ids


@dataclass
class _AmuletStr:
    """Resolved amulet-stringing entry."""
    data: AmuletStringDef
    unstrung_id: int
    product_id: int


@dataclass
class _Bstaff:
    """Resolved battlestaff-attaching entry."""
    data: BattlestaffDef
    orb_id: int
    product_id: int
    name: str                   # display name of the product


@dataclass
class _Task:
    """A running production loop (battlestaff / future crafts)."""
    count: int                  # total items to make
    step: object                # callable(session) -> bool
    anim: int                   # player animation per cycle
    gfx: Optional[int] = None  # spotanim per cycle (battlestaff)
    cycle: int = 3              # ticks between products
    done: int = 0
    t: int = 0
    anchor: tuple = (0, 0)
    guard: object = None         # callable(session)->bool; checked before anim


# ════════════════════════════════════════════════════════════════
# Plugin
# ════════════════════════════════════════════════════════════════
class CraftingPlugin(PluginScript):

    def __init__(self):
        self.server = None
        self.rng = random.Random()
        # S1 resolved tables
        self._gems = {}          # {uncut_id: _Gem}
        self._amulets = {}       # {unstrung_id: [_AmuletStr, ...]}
        self._battlestaves = {}  # {orb_id: _Bstaff}
        self._limestone_brick_id = None
        self._rock_id = None
        # S2 resolved tables
        self._leather_cats = {}  # {trigger_material_id: (cat_index, cat_meta, items)}
        self._leather_shields = {}  # {frozenset(frame,leather): LeatherShieldDef}
        self._glass_items = []   # [_Glass, ...]
        # S3 tables (raw ids, no sym resolution needed)
        self._pottery_fire_by_mat = {}  # {unfired_id: PotteryFireDef}
        self._spin_by_mat = {}   # {material_id: SpinDef}
        self._weave_by_mat = {}  # {material_id: WeaveDef}
        # S4 tables
        self._gold_by_comp = {}  # {component_id: JewelleryDef}
        self._silver_by_comp = {}  # {component_id: JewelleryDef}
        # Interface-270 chain state
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

    # ── startup ─────────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server
        _reg_task("crafting_task")
        self._resolve_s1(server)
        self._resolve_s2(server)
        self._resolve_s3()
        self._resolve_s4()
        self._register_s1(bus)
        self._register_s2(bus)
        self._register_s3(bus)
        self._register_s4(bus)
        self._register_s5(bus)
        logger.info(
            f"CraftingPlugin S1: {len(self._gems)} gems, "
            f"{sum(len(v) for v in self._amulets.values())} amulet "
            f"strings, {len(self._battlestaves)} battlestaves, "
            f"limestone brick")
        logger.info(
            f"CraftingPlugin S2: {len(self._leather_cats)} leather "
            f"categories, {len(self._leather_shields)} shields, "
            f"{len(self._glass_items)} glass products")
        logger.info(
            f"CraftingPlugin S3: {len(POTTERY_SHAPES)} pottery shapes, "
            f"{len(POTTERY_FIRES)} pottery fires, "
            f"{len(SPIN_ITEMS)} spin, {len(WEAVE_ITEMS)} weave, "
            f"molten glass, soda ash")
        logger.info(
            f"CraftingPlugin S4: {len(self._gold_by_comp)} gold, "
            f"{len(self._silver_by_comp)} silver jewellery")
        logger.info(
            f"CraftingPlugin S5: {len(TAN_LEATHERS)} tan entries, "
            f"{len(TANNER_NPCS)} tanners, crafting guild door")

    def _resolve(self, server, sym, kind):
        """sym name (or raw int id) -> numeric id.  KeyError on unknown
        sym = loud startup failure, never a silent wrong product."""
        if isinstance(sym, int):
            return sym
        from api.script.script_dsl import resolve_sym
        return resolve_sym(kind, sym)

    def _obj_name(self, obj_id):
        defn = self.server.entity_defs.objs.get(obj_id)
        if defn and defn.name:
            return defn.name
        return f"item-{obj_id}"

    # ── S1 resolve ──────────────────────────────────────────────

    def _resolve_s1(self, server):
        # Gems
        for gem in GEMS:
            uncut_id = self._resolve(server, gem.uncut, "obj")
            prods = []
            names = []
            for sym, count in gem.products:
                pid = self._resolve(server, sym, "obj")
                prods.append((pid, count))
                names.append(self._obj_name(pid))
            self._gems[uncut_id] = _Gem(
                gem=gem, uncut_id=uncut_id,
                product_ids=tuple(prods), product_names=tuple(names))

        # Amulet stringing
        for astr in AMULET_STRINGS:
            uid = self._resolve(server, astr.unstrung, "obj")
            pid = self._resolve(server, astr.product, "obj")
            entry = _AmuletStr(data=astr, unstrung_id=uid, product_id=pid)
            self._amulets.setdefault(uid, []).append(entry)

        # Battlestaves
        for bs in BATTLESTAVES:
            orb_id = self._resolve(server, bs.orb, "obj")
            prod_id = self._resolve(server, bs.product, "obj")
            self._battlestaves[orb_id] = _Bstaff(
                data=bs, orb_id=orb_id, product_id=prod_id,
                name=self._obj_name(prod_id))

        # Limestone
        self._limestone_brick_id = self._resolve(
            server, LIMESTONE_BRICK_ID, "obj")
        self._rock_id = self._resolve(server, ROCK_ID, "obj")

    # ── S1 register ─────────────────────────────────────────────

    def _register_s1(self, bus):
        chisel = CHISEL_ID

        # Gem cutting: chisel + each uncut gem
        for uncut_id, gem in self._gems.items():
            on_op_held_u(bus, chisel, uncut_id, self._on_gem)

        # Amulet stringing: string + unstrung amulet
        for uid, entries in self._amulets.items():
            for entry in entries:
                on_op_held_u(bus, entry.data.string_id, uid,
                             self._on_amulet_string)

        # Battlestaff attaching: orb + battlestaff
        bstaff = BATTLESTAFF_ID
        for orb_id in self._battlestaves:
            on_op_held_u(bus, orb_id, bstaff, self._on_battlestaff)

        # Limestone brick: chisel + limestone
        on_op_held_u(bus, chisel, LIMESTONE_ID, self._on_limestone)

        # Snelm crafting: chisel + snail shell
        for shell_id, _ in SNELM_RECIPES:
            on_op_held_u(bus, chisel, shell_id, self._on_snelm)

        # Broodoo shield: hammer + tribal mask
        for mask_id, _ in BROODOO_RECIPES:
            on_op_held_u(bus, HAMMER_ID, mask_id, self._on_broodoo)

        # Production tick for battlestaves (and future crafts)
        bus.subscribe_unbound("player_tick", self._production_tick)

    # ── S2 resolve ──────────────────────────────────────────────

    def _resolve_s2(self, server):
        # Leather categories
        for cat_idx, (items, cat_meta) in enumerate(
                zip(LEATHER_ITEMS, LEATHER_CATEGORIES)):
            self._leather_cats[cat_meta.trigger_id] = (
                cat_idx, cat_meta, items)

        # Leather shields — keyed by frozenset(frame, leather) for
        # the held_u trigger pair
        for shield in LEATHER_SHIELDS:
            key = frozenset((shield.frame, shield.leather))
            self._leather_shields[key] = shield

        # Glassblowing products
        for glass in GLASS_ITEMS:
            self._glass_items.append(glass)

    # ── S2 register ─────────────────────────────────────────────

    def _register_s2(self, bus):
        needle = NEEDLE_ID

        # Leather crafting: needle + each leather material
        # (cats 0,1,4-9,11 — all the "needle" categories)
        for trigger_id, (_, cat_meta, _) in self._leather_cats.items():
            if cat_meta.tool == "needle":
                on_op_held_u(bus, needle, trigger_id, self._on_leather)

        # Studded (cat 2): studs + leather body/chaps
        for item in LEATHER_ITEMS[2]:
            on_op_held_u(bus, STUDS_ID, item.material,
                         self._on_leather_studs)

        # Spiked vambraces (cat 3): imcando hammer + vambraces
        for item in LEATHER_ITEMS[3]:
            on_op_held_u(bus, IMCANDO_HAMMER_ID, item.material,
                         self._on_leather_spiked)

        # Kebbit (cat 10): chisel + kebbit parts
        # NOTE: chisel+uncut gem is already registered. The held_u
        # dispatcher tries both orientations, so the kebbit claws/teeth
        # IDs (7538, 7536) won't collide with gem IDs. If somehow the
        # chisel+kebbit pair IS a gem pair, the gem handler will fire
        # first (registered in S1). This is fine because held_u stops
        # at the first matching handler.
        for item in LEATHER_ITEMS[10]:
            on_op_held_u(bus, CHISEL_ID, item.material,
                         self._on_leather_kebbit)

        # Leather shields: frame + leather (each shield has unique pair)
        for shield in LEATHER_SHIELDS:
            on_op_held_u(bus, shield.frame, shield.leather,
                         self._on_leather_shield)

        # Glassblowing: pipe + molten glass
        on_op_held_u(bus, GLASSBLOWING_PIPE_ID, MOLTEN_GLASS_ID,
                     self._on_glassblowing)

        # Thread + needle hint (from OpenRune ThreadOnNeedleItemAction)
        on_op_held_u(bus, THREAD_ID, needle, self._on_thread_needle)

    # ── S3 resolve ──────────────────────────────────────────────

    def _resolve_s3(self):
        # Pottery firing: index by unfired material id
        for pf in POTTERY_FIRES:
            self._pottery_fire_by_mat[pf.material] = pf
        # Spinning: index by each material id
        for sp in SPIN_ITEMS:
            for mat in sp.materials:
                self._spin_by_mat[mat] = sp
        # Weaving: index by material id
        for wv in WEAVE_ITEMS:
            self._weave_by_mat[wv.material] = wv

    # ── S3 register ─────────────────────────────────────────────

    def _register_s3(self, bus):

        # Pottery shaping: op1 "Use" on potter's wheel locs
        for loc_id in POTTERS_WHEELS:
            bus.subscribe("loc_op1", loc_id, self._on_potters_wheel)

        # Pottery firing: loc_u unfired item on pottery oven
        for mat_id in self._pottery_fire_by_mat:
            bus.subscribe("loc_u_obj", mat_id, self._on_pottery_fire_item)
        # Also register op1 "Fire" on ovens for when player clicks
        # the oven without an item (shows the menu if they have materials)
        for loc_id in POTTERY_OVENS:
            bus.subscribe("loc_op1", loc_id, self._on_pottery_oven_op)

        # Spinning: loc_u each material on any spinning wheel
        for mat_id in self._spin_by_mat:
            bus.subscribe("loc_u_obj", mat_id, self._on_spin_item)
        # Also register op2 "Spin" on spinning wheel locs
        for loc_id in SPINNING_WHEELS:
            bus.subscribe("loc_op2", loc_id, self._on_spin_wheel_op)

        # Weaving: loc_u each material on any loom
        for mat_id in self._weave_by_mat:
            bus.subscribe("loc_u_obj", mat_id, self._on_weave_item)
        # Also register op2 "Weave" on loom locs
        for loc_id in LOOMS:
            bus.subscribe("loc_op2", loc_id, self._on_loom_op)

        # Molten glass: loc_u soda ash or bucket of sand on furnace
        bus.subscribe("loc_u_obj", SODA_ASH_ID, self._on_furnace_item)
        bus.subscribe("loc_u_obj", BUCKET_OF_SAND_ID,
                      self._on_furnace_item)

        # Soda ash: loc_u seaweed on range/fire
        bus.subscribe("loc_u_obj", SEAWEED_ID, self._on_soda_ash_item)

    # ── S4 resolve ──────────────────────────────────────────────

    def _resolve_s4(self):
        for jd in GOLD_JEWELLERY:
            self._gold_by_comp[jd.component_id] = jd
        for jd in SILVER_JEWELLERY:
            self._silver_by_comp[jd.component_id] = jd

    # ── S4 register ─────────────────────────────────────────────

    def _register_s4(self, bus):
        # Gold bar on furnace → open gold jewellery interface
        bus.subscribe("loc_u_obj", GOLD_BAR_ID, self._on_gold_bar)
        # Silver bar on furnace → open silver jewellery interface
        bus.subscribe("loc_u_obj", SILVER_BAR_ID, self._on_silver_bar)

        # IF_BUTTON handlers for gold interface (446)
        for comp_id, jd in self._gold_by_comp.items():
            packed = (GOLD_IFACE << 16) | comp_id
            bus.subscribe("if_button", packed,
                          self._make_jewellery_click_handler(jd))
        # Gold quantity buttons
        qty_map = {GOLD_BTN_MAKE1: 1, GOLD_BTN_MAKE5: 5,
                   GOLD_BTN_MAKE10: 10, GOLD_BTN_MAKEALL: 28}
        for comp_id, qty_val in qty_map.items():
            packed = (GOLD_IFACE << 16) | comp_id
            bus.subscribe("if_button", packed,
                          self._make_jewellery_qty_handler(
                              qty_val, GOLD_IFACE))
        # Gold make-X — opens count dialog
        packed = (GOLD_IFACE << 16) | GOLD_BTN_MAKEX
        bus.subscribe("if_button", packed,
                      self._make_jewellery_makex_handler())

        # IF_BUTTON handlers for silver interface (6)
        for comp_id, jd in self._silver_by_comp.items():
            packed = (SILVER_IFACE << 16) | comp_id
            bus.subscribe("if_button", packed,
                          self._make_jewellery_click_handler(jd))
        # Silver quantity buttons
        qty_map = {SILVER_BTN_MAKE1: 1, SILVER_BTN_MAKE5: 5,
                   SILVER_BTN_MAKE10: 10, SILVER_BTN_MAKEALL: 28}
        for comp_id, qty_val in qty_map.items():
            packed = (SILVER_IFACE << 16) | comp_id
            bus.subscribe("if_button", packed,
                          self._make_jewellery_qty_handler(
                              qty_val, SILVER_IFACE))
        # Silver make-X — opens count dialog
        packed = (SILVER_IFACE << 16) | SILVER_BTN_MAKEX
        bus.subscribe("if_button", packed,
                      self._make_jewellery_makex_handler())

    # ── S5 register ─────────────────────────────────────────────

    def _register_s5(self, bus):
        from api.script.script_dsl import on_op_npc

        # Tanner NPCs: op1 "Trade" / op3 "Trade" (varies by NPC)
        for npc_id in TANNER_NPCS:
            on_op_npc(bus, 1, npc_id, self._on_tanner_npc)
            on_op_npc(bus, 3, npc_id, self._on_tanner_npc)

        # Tanning interface button clicks (324)
        for ordinal in range(len(TAN_LEATHERS)):
            for offset, qty in ((0, 28), (8, -1), (16, 5), (24, 1)):
                comp = 124 + offset + ordinal
                packed = (TANNING_IFACE << 16) | comp
                bus.subscribe(
                    "if_button", packed,
                    self._make_tan_handler(ordinal, qty))

        # Crafting guild door
        bus.subscribe("loc_op1", CRAFTING_GUILD_DOOR_ID,
                      self._on_guild_door)

    # ════════════════════════════════════════════════════════════
    # GEM CUTTING
    # ════════════════════════════════════════════════════════════

    def _on_gem(self, session=None, first_obj=None, second_obj=None,
                **_):
        """held_u: chisel + uncut gem (either orientation)."""
        uncut = first_obj if first_obj != CHISEL_ID else second_obj
        gem = self._gems.get(uncut)
        if gem is None:
            return

        # Level check
        level = session.stats[STAT_CRAFTING][0]
        base_level = gem.gem.level
        if level < base_level:
            self._gem_level_msg(session, gem)
            return

        # Single-product gem with only 1 in inventory: skip menu
        if len(gem.product_ids) == 1:
            inv = _get_inv(session)
            count = inv_count(inv, uncut)
            if count == 1:
                self._cut_gem(session, gem, 0, 1)
                return
            # Otherwise open the "how many" menu
            self._open_gem_menu(session, gem)
            return

        # Multi-product (amethyst): always open selection menu
        self._open_gem_menu(session, gem)

    def _gem_level_msg(self, session, gem):
        name = self._obj_name(gem.uncut_id).lower()
        # Pluralise like OpenRune's hasRequirements
        if name.endswith("y"):
            plural = name[:-1] + "ies"
        elif name.endswith("s") or name.endswith("x") or name.endswith("z"):
            plural = name + "'"
        else:
            plural = name + "s"
        mes(session,
            f"You need a Crafting level of {gem.gem.level} to cut "
            f"{plural}.")

    def _open_gem_menu(self, session, gem):
        """Open interface 270 for gem cutting.  Single-product shows
        just the uncut gem (qty chooser); multi-product (amethyst)
        shows all products."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftgem")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        if len(gem.product_ids) == 1:
            title = "How many would you like to cut?"
            names = "|".join([title, gem.product_names[0]])
            objs = [gem.product_ids[0][0]]
            mode = MODE_CUT
        else:
            title = "What would you like to make?"
            names = "|".join([title] + list(gem.product_names))
            objs = [pid for pid, _ in gem.product_ids]
            mode = MODE_MAKE

        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          mode, names, 28, *objs, 28)

        n_items = len(gem.product_ids) if len(gem.product_ids) > 1 else 1
        for i in range(n_items):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_craft_gem = gem

    def _gem_resume(self, session, child, sub):
        """Resume from the gem-cutting skillmulti menu."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        gem = getattr(session, "pending_craft_gem", None)
        session.pending_craft_gem = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftgem")
        if gem is None:
            return

        slot = child - _ITEM_CHILD_BASE
        n_products = len(gem.product_ids)
        if n_products == 1:
            slot = 0  # single-product: any click is slot 0
        if not (0 <= slot < n_products):
            return

        qty = sub if 1 <= sub <= 28 else 1
        self._cut_gem(session, gem, slot, qty)

    def _cut_gem(self, session, gem, slot, count):
        """Start the gem-cutting production loop."""
        # Check amethyst staggered level
        level = session.stats[STAT_CRAFTING][0]
        req = gem.gem.level + (2 * slot) if len(gem.product_ids) > 1 \
            else gem.gem.level
        if level < req:
            mes(session,
                f"You need a Crafting level of at least {req} to "
                f"craft that.")
            return

        inv = _get_inv(session)
        if not inv_has(inv, gem.uncut_id):
            return

        cancel_others(session, keep="crafting_task")
        task = _Task(
            count=count,
            step=lambda s, g=gem, sl=slot: self._gem_step(s, g, sl),
            anim=gem.gem.anim,
            cycle=2,  # 2-tick cadence (OpenRune processWithDelay=1)
            guard=lambda s, g=gem: inv_has(_get_inv(s), g.uncut_id))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _gem_step(self, session, gem, slot):
        """One gem cut. Return False to end the run."""
        inv = _get_inv(session)
        if not inv_has(inv, gem.uncut_id):
            return False

        req = gem.gem.level + (2 * slot) if len(gem.product_ids) > 1 \
            else gem.gem.level
        if session.stats[STAT_CRAFTING][0] < req:
            return False

        inv_remove(inv, gem.uncut_id, 1)

        # Semi-precious crush check
        if gem.gem.crushable and not self._gem_success(
                session, gem.gem.level):
            mes(session,
                f"You mis-hit the chisel and smash the "
                f"{gem.product_names[slot].lower()} to pieces!")
            stat_advance(session, STAT_CRAFTING, CRUSH_XP)
            inv_add(inv, self.server, CRUSHED_GEM_ID, 1)
        else:
            pid, pcount = gem.product_ids[slot]
            name = gem.product_names[slot].lower()
            if len(gem.product_ids) > 1:
                name = "amethyst"  # OpenRune special-cases this
            mes(session, f"You cut the {name}.")
            stat_advance(session, STAT_CRAFTING, gem.gem.xp)
            inv_add(inv, self.server, pid, pcount)

        inv_send(session, inv)
        return True

    def _gem_success(self, session, requirement):
        """Semi-precious gem success check (opal/jade/red topaz).
        From OpenRune GemCuttingCrafting.successful():
            base = (5/833) × level
            req  = 0.5 - (requirement × 0.0093)
            success if random() < base + req
        """
        level = session.stats[STAT_CRAFTING][0]
        base = (5.0 / 833.0) * level
        req = 0.5 - (requirement * 0.0093)
        return self.rng.random() < base + req

    # ════════════════════════════════════════════════════════════
    # AMULET STRINGING
    # ════════════════════════════════════════════════════════════

    def _on_amulet_string(self, session=None, first_obj=None,
                          second_obj=None, **_):
        """held_u: string + unstrung amulet. Instant, 4 xp."""
        # Determine which is the string and which is the unstrung
        string_id = None
        unstrung_id = None
        for obj in (first_obj, second_obj):
            if obj in (BALL_OF_WOOL_ID, MAGIC_STRING_ID):
                string_id = obj
            else:
                unstrung_id = obj
        if string_id is None or unstrung_id is None:
            return

        entries = self._amulets.get(unstrung_id)
        if not entries:
            return

        # Resolve emerald ambiguity: magic_string -> pre-nature
        entry = entries[0]
        if len(entries) > 1:
            for e in entries:
                if e.data.string_id == string_id:
                    entry = e
                    break

        inv = _get_inv(session)
        if not inv_has(inv, string_id) or not inv_has(inv, unstrung_id):
            return

        inv_remove(inv, string_id, 1)
        inv_remove(inv, unstrung_id, 1)
        inv_add(inv, self.server, entry.product_id, 1)
        stat_advance(session, STAT_CRAFTING, AMULET_STRING_XP)
        mes(session, "You string the amulet.")
        inv_send(session, inv)

    # ════════════════════════════════════════════════════════════
    # BATTLESTAFF ATTACHING
    # ════════════════════════════════════════════════════════════

    def _on_battlestaff(self, session=None, first_obj=None,
                        second_obj=None, **_):
        """held_u: orb + battlestaff. Opens skillmulti menu."""
        orb_id = first_obj if first_obj != BATTLESTAFF_ID else second_obj
        bstaff = self._battlestaves.get(orb_id)
        if bstaff is None:
            return

        # Level check
        level = session.stats[STAT_CRAFTING][0]
        if level < bstaff.data.level:
            name = bstaff.name.lower()
            vowel = name[0] in "aeiou"
            mes(session,
                f"You need a Crafting level of {bstaff.data.level} to "
                f"make {'an' if vowel else 'a'} {name}.")
            return

        inv = _get_inv(session)
        if not inv_has(inv, orb_id) or not inv_has(inv, BATTLESTAFF_ID):
            return

        # Single orb + staff → instant make; more → menu
        if inv_count(inv, orb_id) == 1:
            self._make_battlestaff(session, bstaff, 1)
            return

        self._open_bstaff_menu(session, bstaff)

    def _open_bstaff_menu(self, session, bstaff):
        """Open interface 270 for battlestaff attaching."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftbstaff")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "How many would you like to make?"
        names = "|".join([title, bstaff.name])
        objs = [bstaff.product_id] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)
        if_set_events(session,
                      (SKILLMULTI_IFACE, _ITEM_CHILD_BASE),
                      start=0, end=28,
                      mask=EV_PAUSEBUTTON)

        session.pending_craft_bstaff = bstaff

    def _bstaff_resume(self, session, child, sub):
        """Resume from battlestaff skillmulti menu."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        bstaff = getattr(session, "pending_craft_bstaff", None)
        session.pending_craft_bstaff = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftbstaff")
        if bstaff is None:
            return

        qty = sub if 1 <= sub <= 28 else 1
        self._make_battlestaff(session, bstaff, qty)

    def _make_battlestaff(self, session, bstaff, count):
        """Start the battlestaff production loop."""
        # Cancel any running crafting task
        cancel_others(session, keep="crafting_task")

        task = _Task(
            count=count,
            step=lambda s, b=bstaff: self._bstaff_step(s, b),
            anim=BATTLESTAFF_ANIM,
            gfx=bstaff.data.gfx,
            cycle=3,
            guard=lambda s, b=bstaff: (inv_has(_get_inv(s), b.orb_id)
                                       and inv_has(_get_inv(s),
                                                   BATTLESTAFF_ID)))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _bstaff_step(self, session, bstaff):
        """One battlestaff craft. Return False to end the run."""
        inv = _get_inv(session)
        if not inv_has(inv, bstaff.orb_id) \
                or not inv_has(inv, BATTLESTAFF_ID):
            return False

        level = session.stats[STAT_CRAFTING][0]
        if level < bstaff.data.level:
            return False

        inv_remove(inv, bstaff.orb_id, 1)
        inv_remove(inv, BATTLESTAFF_ID, 1)
        inv_add(inv, self.server, bstaff.product_id, 1)
        stat_advance(session, STAT_CRAFTING, bstaff.data.xp)
        orb_name = self._obj_name(bstaff.orb_id).lower()
        mes(session, f"You attach the battlestaff to the {orb_name}.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # LIMESTONE BRICK
    # ════════════════════════════════════════════════════════════

    def _on_limestone(self, session=None, first_obj=None,
                      second_obj=None, **_):
        """held_u: chisel + limestone. Instant, success roll."""
        inv = _get_inv(session)
        if not inv_has(inv, LIMESTONE_ID):
            mes(session, "You have run out of limestone.")
            return

        level = session.stats[STAT_CRAFTING][0]
        if level < LIMESTONE_LEVEL:
            mes(session,
                f"You need a Crafting level of at least "
                f"{LIMESTONE_LEVEL} to turn the limestone into a "
                f"brick.")
            return

        _play_player_anim(session, session.combat, LIMESTONE_ANIM,
                          prio=0)
        inv_remove(inv, LIMESTONE_ID, 1)

        spread = LIMESTONE_MAX_SUCCESS - LIMESTONE_BASE_SUCCESS
        per_level = spread / LIMESTONE_MAX_SUCCESS_LEVEL
        prob = LIMESTONE_BASE_SUCCESS + (level * per_level)
        if self.rng.random() <= prob:
            stat_advance(session, STAT_CRAFTING, LIMESTONE_SUCCESS_XP)
            inv_add(inv, self.server, self._limestone_brick_id, 1)
            mes(session,
                "You use the chisel on the limestone and carve it "
                "into a building block.")
        else:
            stat_advance(session, STAT_CRAFTING, LIMESTONE_FAIL_XP)
            inv_add(inv, self.server, self._rock_id, 1)
            mes(session,
                "You use the chisel on the limestone but fail to "
                "carve it into a building block.")

        inv_send(session, inv)

    # ════════════════════════════════════════════════════════════
    # Interface-270 lazy claim + chain (cooking.py pattern)
    # ════════════════════════════════════════════════════════════

    def _claim_pausebutton(self):
        """Install (or re-install) the chained 270 route."""
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        """PAUSEBUTTON_HANDLERS entry for iface 270: ours when a
        crafting menu is pending, else forwarded to the displaced
        handler (Cooking/Smithing)."""
        if getattr(session, "pending_craft_gem", None) is not None:
            self._gem_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_bstaff", None) is not None:
            self._bstaff_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_leather", None) is not None:
            self._leather_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_lshield", None) is not None:
            self._lshield_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_glass", None) is not None:
            self._glass_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_pottery", None) is not None:
            self._pottery_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_spin", None) is not None:
            self._spin_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_weave", None) is not None:
            self._weave_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_mglass", None) is not None:
            self._mglass_resume(session, child, sub)
            return
        if getattr(session, "pending_craft_soda", None) is not None:
            self._soda_resume(session, child, sub)
            return
        # Future S4–S5 menus will add more pending_craft_* checks.

        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    # ════════════════════════════════════════════════════════════
    # Production tick (battlestaff loop; future crafts plug in here)
    # ════════════════════════════════════════════════════════════

    def _production_tick(self, session=None, **_):
        from api.skills.production_task import tick
        tick(session, "crafting_task")

    # ════════════════════════════════════════════════════════════
    # SNELM CRAFTING
    # ════════════════════════════════════════════════════════════

    def _on_snelm(self, session=None, first_obj=None,
                  second_obj=None, **_):
        """held_u: chisel + snail shell → snelm. Instant."""
        shell_id = first_obj if first_obj != CHISEL_ID else second_obj
        recipe = None
        for s_id, p_id in SNELM_RECIPES:
            if s_id == shell_id:
                recipe = (s_id, p_id)
                break
        if recipe is None:
            return

        level = session.stats[STAT_CRAFTING][0]
        if level < SNELM_LEVEL:
            mes(session,
                f"You need a Crafting level of {SNELM_LEVEL} to "
                f"craft snelms.")
            return

        inv = _get_inv(session)
        if not inv_has(inv, shell_id):
            return

        inv_remove(inv, shell_id, 1)
        inv_add(inv, self.server, recipe[1], 1)
        stat_advance(session, STAT_CRAFTING, SNELM_XP)
        mes(session, "You craft the shell into a snelm.")
        inv_send(session, inv)

    # ════════════════════════════════════════════════════════════
    # BROODOO SHIELD CRAFTING
    # ════════════════════════════════════════════════════════════

    def _on_broodoo(self, session=None, first_obj=None,
                    second_obj=None, **_):
        """held_u: hammer + tribal mask → broodoo shield.
        Also consumes 2 snakeskins + 8 nails (any type). Instant."""
        mask_id = first_obj if first_obj != HAMMER_ID else second_obj
        recipe = None
        for m_id, p_id in BROODOO_RECIPES:
            if m_id == mask_id:
                recipe = (m_id, p_id)
                break
        if recipe is None:
            return

        level = session.stats[STAT_CRAFTING][0]
        if level < BROODOO_LEVEL:
            mes(session,
                f"You need a Crafting level of {BROODOO_LEVEL} to "
                f"make a broodoo shield.")
            return

        inv = _get_inv(session)

        # Check materials: mask, 2 snakeskins, 8 nails (any type)
        if not inv_has(inv, mask_id):
            return
        if not inv_has(inv, SNAKESKIN_ID, 2):
            mes(session, "You need two snakeskins to make a "
                "broodoo shield.")
            return

        # Count nails across all types
        total_nails = sum(inv_count(inv, n) for n in NAIL_IDS)
        if total_nails < 8:
            mes(session, "You need eight nails to make a "
                "broodoo shield.")
            return

        # Consume materials
        inv_remove(inv, mask_id, 1)
        inv_remove(inv, SNAKESKIN_ID, 2)

        # Remove 8 nails, consuming lowest-tier first
        remaining = 8
        for nail_id in NAIL_IDS:
            if remaining <= 0:
                break
            have = inv_count(inv, nail_id)
            take = min(have, remaining)
            if take > 0:
                inv_remove(inv, nail_id, take)
                remaining -= take

        inv_add(inv, self.server, recipe[1], 1)
        stat_advance(session, STAT_CRAFTING, BROODOO_XP)
        mes(session, "You craft the mask into a broodoo shield.")
        inv_send(session, inv)

    # ════════════════════════════════════════════════════════════
    # LEATHER CRAFTING
    # ════════════════════════════════════════════════════════════

    def _on_leather(self, session=None, first_obj=None,
                    second_obj=None, **_):
        """held_u: needle + leather material (cats 0,1,4-9,11)."""
        mat_id = first_obj if first_obj != NEEDLE_ID else second_obj
        entry = self._leather_cats.get(mat_id)
        if entry is None:
            return
        _, cat_meta, items = entry

        inv = _get_inv(session)
        if not inv_has(inv, THREAD_ID):
            mat_name = self._obj_name(mat_id).lower()
            mes(session,
                f"You need some thread to make anything out of "
                f"{mat_name}.")
            return

        self._open_leather_menu(session, items, entry)

    def _on_leather_studs(self, session=None, first_obj=None,
                          second_obj=None, **_):
        """held_u: studs + leather body/chaps (cat 2)."""
        entry = self._leather_cats.get(STUDS_ID)
        if entry is None:
            return
        _, _, items = entry
        self._open_leather_menu(session, items, entry)

    def _on_leather_spiked(self, session=None, first_obj=None,
                           second_obj=None, **_):
        """held_u: imcando hammer + vambraces (cat 3)."""
        entry = self._leather_cats.get(IMCANDO_HAMMER_ID)
        if entry is None:
            return
        _, _, items = entry
        self._open_leather_menu(session, items, entry)

    def _on_leather_kebbit(self, session=None, first_obj=None,
                           second_obj=None, **_):
        """held_u: chisel + kebbit claws/teeth (cat 10)."""
        entry = self._leather_cats.get(CHISEL_ID)
        if entry is None:
            return
        _, _, items = entry
        self._open_leather_menu(session, items, entry)

    def _open_leather_menu(self, session, items, cat_entry):
        """Open interface 270 for leather crafting."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftleather")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        if len(items) == 1:
            title = "How many would you like to make?"
        else:
            title = "What would you like to make?"

        product_names = [self._obj_name(it.product) for it in items]
        names = "|".join([title] + product_names)
        objs = [it.product for it in items]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)

        for i in range(len(items)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_craft_leather = (items, cat_entry)

    def _leather_resume(self, session, child, sub):
        """Resume from leather skillmulti menu."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        pending = getattr(session, "pending_craft_leather", None)
        session.pending_craft_leather = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftleather")
        if pending is None:
            return
        items, cat_entry = pending
        slot = child - _ITEM_CHILD_BASE
        if not (0 <= slot < len(items)):
            return
        qty = sub if 1 <= sub <= 28 else 1
        self._start_leather(session, items[slot], cat_entry, qty)

    def _start_leather(self, session, item, cat_entry, count):
        """Start the leather production loop."""
        cat_idx, cat_meta, _ = cat_entry
        level = session.stats[STAT_CRAFTING][0]
        if level < item.level:
            name = self._obj_name(item.product).lower()
            mes(session, f"You need a Crafting level of {item.level} "
                f"to make a {name}.")
            return

        inv = _get_inv(session)
        if not inv_has(inv, item.material, item.mat_count):
            self._leather_material_msg(session, item)
            return

        if cat_meta.uses_thread and not inv_has(inv, THREAD_ID):
            mes(session, "You've run out of thread.")
            return

        # Cancel existing task
        cancel_others(session, keep="crafting_task")

        # Determine animation: cat 10 (kebbit) has no craft anim
        anim = LEATHER_ANIM if cat_meta.tool != "chisel" else 0

        task = _Task(
            count=count,
            step=lambda s, i=item, c=cat_meta: self._leather_step(s, i, c),
            anim=anim,
            cycle=4,
            guard=lambda s, i=item: inv_has(
                _get_inv(s), i.material, i.mat_count))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _leather_step(self, session, item, cat_meta):
        """One leather craft. Return False to end the run."""
        inv = _get_inv(session)

        if not inv_has(inv, item.material, item.mat_count):
            return False

        if cat_meta.uses_thread:
            if not inv_has(inv, THREAD_ID):
                mes(session, "You've run out of thread.")
                return False
            if not inv_has(inv, NEEDLE_ID):
                mes(session, "You haven't got any more needles.")
                return False

        level = session.stats[STAT_CRAFTING][0]
        if level < item.level:
            return False

        # Consume materials
        inv_remove(inv, item.material, item.mat_count)

        # Thread consumption: 1-in-6 chance (OpenRune: Utils.random(5)==0)
        if cat_meta.uses_thread and self.rng.randint(0, 5) == 0:
            inv_remove(inv, THREAD_ID, 1)

        # Extra tool consumption (studs are consumed; imcando hammer isn't)
        if cat_meta.tool == "studs":
            inv_remove(inv, STUDS_ID, 1)

        inv_add(inv, self.server, item.product, 1)
        stat_advance(session, STAT_CRAFTING, item.xp)
        name = self._obj_name(item.product).lower()
        mes(session, f"You make a {name}.")
        inv_send(session, inv)
        return True

    def _leather_material_msg(self, session, item):
        """Material shortage message for leather crafting."""
        mat_name = self._obj_name(item.material).lower()
        if item.mat_count > 1:
            # Pluralise
            if mat_name.endswith("y"):
                plural = mat_name[:-1] + "ies"
            elif mat_name.endswith("s"):
                plural = mat_name
            else:
                plural = mat_name + "s"
            mes(session, f"You need {item.mat_count} {plural} to "
                f"make a {self._obj_name(item.product).lower()}.")
        else:
            mes(session, f"You need {item.mat_count} {mat_name} to "
                f"make a {self._obj_name(item.product).lower()}.")

    def _on_thread_needle(self, session=None, **_):
        """held_u: thread + needle — hint message."""
        mes(session,
            "Perhaps I should use the needle with a piece of leather "
            "instead.")

    # ════════════════════════════════════════════════════════════
    # LEATHER SHIELDS
    # ════════════════════════════════════════════════════════════

    def _on_leather_shield(self, session=None, first_obj=None,
                           second_obj=None, **_):
        """held_u: shield frame + d'hide/leather."""
        key = frozenset((first_obj, second_obj))
        shield = self._leather_shields.get(key)
        if shield is None:
            return

        level = session.stats[STAT_CRAFTING][0]
        if level < shield.level:
            mes(session,
                f"You need at least level {shield.level} Crafting to "
                f"make that.")
            return

        inv = _get_inv(session)
        if not inv_has(inv, HAMMER_ID):
            mes(session, "You need a hammer to do this.")
            return

        # Check all materials
        missing = []
        for mat_id, mat_qty in ((shield.frame, 1),
                                (shield.leather, 2),
                                (shield.nails, 15)):
            if not inv_has(inv, mat_id, mat_qty):
                name = self._obj_name(mat_id)
                missing.append(f"{mat_qty}x {name}")
        if missing:
            for m in missing:
                mes(session, f"You are missing: {m}")
            return

        # Open "how many" menu
        self._open_lshield_menu(session, shield)

    def _open_lshield_menu(self, session, shield):
        """Open interface 270 for leather shield."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftlshield")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "How many would you like to make?"
        name = self._obj_name(shield.product)
        names = "|".join([title, name])
        objs = [shield.product] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)
        if_set_events(session,
                      (SKILLMULTI_IFACE, _ITEM_CHILD_BASE),
                      start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_craft_lshield = shield

    def _lshield_resume(self, session, child, sub):
        """Resume from leather shield menu."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        shield = getattr(session, "pending_craft_lshield", None)
        session.pending_craft_lshield = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftlshield")
        if shield is None:
            return
        qty = sub if 1 <= sub <= 28 else 1
        self._start_lshield(session, shield, qty)

    def _start_lshield(self, session, shield, count):
        """Start the leather shield production loop."""
        cancel_others(session, keep="crafting_task")

        task = _Task(
            count=count,
            step=lambda s, sh=shield: self._lshield_step(s, sh),
            anim=shield.anim,
            cycle=4,
            guard=lambda s, sh=shield: inv_has(
                _get_inv(s), sh.leather, 2))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _lshield_step(self, session, shield):
        """One leather shield craft."""
        inv = _get_inv(session)
        for mat_id, mat_qty in ((shield.frame, 1),
                                (shield.leather, 2),
                                (shield.nails, 15)):
            if not inv_has(inv, mat_id, mat_qty):
                return False

        inv_remove(inv, shield.frame, 1)
        inv_remove(inv, shield.leather, 2)
        inv_remove(inv, shield.nails, 15)
        inv_add(inv, self.server, shield.product, 1)
        stat_advance(session, STAT_CRAFTING, shield.xp)
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # GLASSBLOWING
    # ════════════════════════════════════════════════════════════

    def _on_glassblowing(self, session=None, **_):
        """held_u: glassblowing pipe + molten glass."""
        inv = _get_inv(session)
        if not inv_has(inv, MOLTEN_GLASS_ID):
            return

        # Single glass with only 1 → skip menu for the first product
        # OpenRune always opens the menu though, so let's match that.
        self._open_glass_menu(session)

    def _open_glass_menu(self, session):
        """Open interface 270 for glassblowing (8 products)."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftglass")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "What would you like to make?"
        names_list = [self._obj_name(g.product) for g in self._glass_items]
        names = "|".join([title] + names_list)
        objs = [g.product for g in self._glass_items]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)

        for i in range(len(self._glass_items)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_craft_glass = True

    def _glass_resume(self, session, child, sub):
        """Resume from glassblowing menu."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        session.pending_craft_glass = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftglass")

        slot = child - _ITEM_CHILD_BASE
        if not (0 <= slot < len(self._glass_items)):
            return
        glass = self._glass_items[slot]

        level = session.stats[STAT_CRAFTING][0]
        if level < glass.level:
            name = self._obj_name(glass.product).lower()
            mes(session,
                f"You need a Crafting level of {glass.level} to make "
                f"a {name}.")
            return

        qty = sub if 1 <= sub <= 28 else 1
        self._start_glass(session, glass, qty)

    def _start_glass(self, session, glass, count):
        """Start the glassblowing production loop."""
        cancel_others(session, keep="crafting_task")

        task = _Task(
            count=count,
            step=lambda s, g=glass: self._glass_step(s, g),
            anim=GLASSBLOWING_ANIM,
            cycle=3,
            guard=lambda s: inv_has(_get_inv(s), MOLTEN_GLASS_ID))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _glass_step(self, session, glass):
        """One glassblowing craft."""
        inv = _get_inv(session)
        if not inv_has(inv, MOLTEN_GLASS_ID):
            return False

        level = session.stats[STAT_CRAFTING][0]
        if level < glass.level:
            return False

        inv_remove(inv, MOLTEN_GLASS_ID, 1)
        inv_add(inv, self.server, glass.product, 1)
        stat_advance(session, STAT_CRAFTING, glass.xp)
        name = self._obj_name(glass.product).lower()
        vowel = name[0] in "aeiou"
        mes(session,
            f"You make {'an' if vowel else 'a'} {name}.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # POTTERY SHAPING
    # ════════════════════════════════════════════════════════════

    def _on_potters_wheel(self, session=None, info=None, **_):
        """loc op1 'Use' on a potter's wheel."""
        inv = _get_inv(session)
        if not inv_has(inv, SOFT_CLAY_ID):
            mes(session, "You need some soft clay to use the "
                "potter's wheel.")
            return
        self._open_pottery_shape_menu(session)

    def _open_pottery_shape_menu(self, session):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftpottery")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "What would you like to make?"
        names = [self._obj_name(p.product) for p in POTTERY_SHAPES]
        name_str = "|".join([title] + names)
        objs = [p.product for p in POTTERY_SHAPES]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, name_str, 28, *objs, 28)
        for i in range(len(POTTERY_SHAPES)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_craft_pottery = ("shape", None)

    # ════════════════════════════════════════════════════════════
    # POTTERY FIRING
    # ════════════════════════════════════════════════════════════

    def _on_pottery_fire_item(self, session=None, info=None, **_):
        """loc_u: unfired item on a pottery oven."""
        obj_id = info.get("obj") if info else None
        pf = self._pottery_fire_by_mat.get(obj_id)
        if pf is None:
            return
        # Check that the loc is actually a pottery oven
        loc_id = info.get("id") if info else None
        if loc_id not in POTTERY_OVENS:
            return
        self._open_pottery_fire_menu(session, pf)

    def _on_pottery_oven_op(self, session=None, info=None, **_):
        """loc op1 'Fire' on a pottery oven — check for unfired items."""
        inv = _get_inv(session)
        available = []
        for pf in POTTERY_FIRES:
            if inv_has(inv, pf.material):
                available.append(pf)
        if not available:
            mes(session, "You have nothing to fire in the oven.")
            return
        if len(available) == 1:
            self._open_pottery_fire_menu(session, available[0])
        else:
            # Multiple unfired items — show all in the menu
            self._open_pottery_fire_menu_multi(session, available)

    def _open_pottery_fire_menu(self, session, pf):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftpottery")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "How many would you like to fire?"
        name = self._obj_name(pf.product)
        objs = [pf.product] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, f"{title}|{name}", 28, *objs, 28)
        if_set_events(session, (SKILLMULTI_IFACE, _ITEM_CHILD_BASE),
                      start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_craft_pottery = ("fire", [pf])

    def _open_pottery_fire_menu_multi(self, session, pfs):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftpottery")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "What would you like to fire?"
        names = [self._obj_name(pf.product) for pf in pfs]
        objs = [pf.product for pf in pfs]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, "|".join([title] + names),
                          28, *objs, 28)
        for i in range(len(pfs)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_craft_pottery = ("fire", list(pfs))

    def _pottery_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        pending = getattr(session, "pending_craft_pottery", None)
        session.pending_craft_pottery = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftpottery")
        if pending is None:
            return
        kind, data = pending
        slot = child - _ITEM_CHILD_BASE
        qty = sub if 1 <= sub <= 28 else 1

        if kind == "shape":
            if not (0 <= slot < len(POTTERY_SHAPES)):
                return
            ps = POTTERY_SHAPES[slot]
            self._start_pottery_shape(session, ps, qty)
        elif kind == "fire":
            if not (0 <= slot < len(data)):
                return
            pf = data[slot]
            self._start_pottery_fire(session, pf, qty)

    def _start_pottery_shape(self, session, ps, count):
        cancel_others(session, keep="crafting_task")
        level = session.stats[STAT_CRAFTING][0]
        if level < ps.level:
            mes(session, f"You need a Crafting level of {ps.level} "
                f"to make that.")
            return
        task = _Task(count=count,
                     step=lambda s, p=ps: self._pottery_shape_step(s, p),
                     anim=POTTERY_WHEEL_ANIM, cycle=5,
                     guard=lambda s: inv_has(_get_inv(s), SOFT_CLAY_ID))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _pottery_shape_step(self, session, ps):
        inv = _get_inv(session)
        if not inv_has(inv, SOFT_CLAY_ID):
            return False
        if session.stats[STAT_CRAFTING][0] < ps.level:
            return False
        inv_remove(inv, SOFT_CLAY_ID, 1)
        inv_add(inv, self.server, ps.product, 1)
        stat_advance(session, STAT_CRAFTING, ps.xp)
        name = self._obj_name(ps.product).replace("Unfired ", "").lower()
        mes(session, f"You make the clay into a {name}.")
        inv_send(session, inv)
        return True

    def _start_pottery_fire(self, session, pf, count):
        cancel_others(session, keep="crafting_task")
        level = session.stats[STAT_CRAFTING][0]
        if level < pf.level:
            mes(session, f"You need a Crafting level of at least "
                f"{pf.level} to fire that.")
            return
        task = _Task(count=count,
                     step=lambda s, p=pf: self._pottery_fire_step(s, p),
                     anim=POTTERY_OVEN_ANIM, cycle=6,
                     guard=lambda s, p=pf: inv_has(
                         _get_inv(s), p.material))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _pottery_fire_step(self, session, pf):
        inv = _get_inv(session)
        if not inv_has(inv, pf.material):
            return False
        if session.stats[STAT_CRAFTING][0] < pf.level:
            return False
        inv_remove(inv, pf.material, 1)
        inv_add(inv, self.server, pf.product, 1)
        stat_advance(session, STAT_CRAFTING, pf.xp)
        name = self._obj_name(pf.material).replace("Unfired ", "").lower()
        mes(session, f"You remove the {name} from the oven.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # SPINNING
    # ════════════════════════════════════════════════════════════

    def _on_spin_item(self, session=None, info=None, **_):
        """loc_u: spinning material on a spinning wheel."""
        obj_id = info.get("obj") if info else None
        if self._spin_by_mat.get(obj_id) is None:
            return
        loc_id = info.get("id") if info else None
        if loc_id not in SPINNING_WHEELS:
            return
        self._open_spin_menu(session)

    def _on_spin_wheel_op(self, session=None, info=None, **_):
        """loc op2 'Spin' on a spinning wheel."""
        self._open_spin_menu(session)

    def _open_spin_menu(self, session):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftspin")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        MODE_SPIN = 16  # enum_1809 "Spin"
        title = "What would you like to spin?"
        names = [self._obj_name(sp.product) for sp in SPIN_ITEMS]
        objs = [sp.product for sp in SPIN_ITEMS]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_SPIN, "|".join([title] + names),
                          28, *objs, 28)
        for i in range(len(SPIN_ITEMS)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_craft_spin = True

    def _spin_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        session.pending_craft_spin = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftspin")
        slot = child - _ITEM_CHILD_BASE
        if not (0 <= slot < len(SPIN_ITEMS)):
            return
        sp = SPIN_ITEMS[slot]
        level = session.stats[STAT_CRAFTING][0]
        if level < sp.level:
            mes(session, f"You need a Crafting level of at least "
                f"{sp.level} to spin that.")
            return
        qty = sub if 1 <= sub <= 28 else 1
        self._start_spin(session, sp, qty)

    def _start_spin(self, session, sp, count):
        cancel_others(session, keep="crafting_task")
        task = _Task(count=count,
                     step=lambda s, d=sp: self._spin_step(s, d),
                     anim=SPINNING_PLAYER_ANIM, cycle=5,
                     guard=lambda s, d=sp: any(
                         inv_has(_get_inv(s), m) for m in d.materials))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _spin_step(self, session, sp):
        inv = _get_inv(session)
        # Find which material the player has (crossbow string has
        # multiple alternative materials)
        mat_id = None
        for m in sp.materials:
            if inv_has(inv, m):
                mat_id = m
                break
        if mat_id is None:
            return False
        if session.stats[STAT_CRAFTING][0] < sp.level:
            return False
        inv_remove(inv, mat_id, 1)
        inv_add(inv, self.server, sp.product, 1)
        stat_advance(session, STAT_CRAFTING, sp.xp)
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # WEAVING
    # ════════════════════════════════════════════════════════════

    def _on_weave_item(self, session=None, info=None, **_):
        """loc_u: weaving material on a loom."""
        obj_id = info.get("obj") if info else None
        if self._weave_by_mat.get(obj_id) is None:
            return
        loc_id = info.get("id") if info else None
        if loc_id not in LOOMS:
            return
        self._open_weave_menu(session)

    def _on_loom_op(self, session=None, info=None, **_):
        """loc op2 'Weave' on a loom."""
        self._open_weave_menu(session)

    def _open_weave_menu(self, session):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftweave")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        MODE_WEAVE = 35  # enum_1809 "Weave"
        title = "What would you like to weave?"
        names = [self._obj_name(wv.product) for wv in WEAVE_ITEMS]
        objs = [wv.product for wv in WEAVE_ITEMS]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_WEAVE, "|".join([title] + names),
                          28, *objs, 28)
        for i in range(len(WEAVE_ITEMS)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_craft_weave = True

    def _weave_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        session.pending_craft_weave = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftweave")
        slot = child - _ITEM_CHILD_BASE
        if not (0 <= slot < len(WEAVE_ITEMS)):
            return
        wv = WEAVE_ITEMS[slot]
        qty = sub if 1 <= sub <= 28 else 1
        self._start_weave(session, wv, qty)

    def _start_weave(self, session, wv, count):
        cancel_others(session, keep="crafting_task")
        level = session.stats[STAT_CRAFTING][0]
        if level < wv.level:
            mes(session, f"You need a Crafting level of {wv.level} "
                f"to weave that.")
            return
        task = _Task(count=count,
                     step=lambda s, d=wv: self._weave_step(s, d),
                     anim=WEAVING_ANIM, cycle=3,
                     guard=lambda s, d=wv: inv_has(
                         _get_inv(s), d.material, d.mat_count))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _weave_step(self, session, wv):
        inv = _get_inv(session)
        if not inv_has(inv, wv.material, wv.mat_count):
            return False
        if session.stats[STAT_CRAFTING][0] < wv.level:
            return False
        inv_remove(inv, wv.material, wv.mat_count)
        inv_add(inv, self.server, wv.product, 1)
        stat_advance(session, STAT_CRAFTING, wv.xp)
        name = self._obj_name(wv.product).lower()
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # MOLTEN GLASS
    # ════════════════════════════════════════════════════════════

    def _on_furnace_item(self, session=None, info=None, **_):
        """loc_u: soda ash or bucket of sand on a furnace."""
        loc_id = info.get("id") if info else None
        if loc_id not in FURNACES:
            return
        inv = _get_inv(session)
        if not (inv_has(inv, SODA_ASH_ID) and
                inv_has(inv, BUCKET_OF_SAND_ID)):
            mes(session, "You need soda ash and a bucket of sand to "
                "make molten glass.")
            return
        self._open_mglass_menu(session)

    def _open_mglass_menu(self, session):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftmglass")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "How many would you like to make?"
        name = self._obj_name(MOLTEN_GLASS_ID)
        objs = [MOLTEN_GLASS_ID] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, f"{title}|{name}", 28, *objs, 28)
        if_set_events(session, (SKILLMULTI_IFACE, _ITEM_CHILD_BASE),
                      start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_craft_mglass = True

    def _mglass_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        session.pending_craft_mglass = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftmglass")
        qty = sub if 1 <= sub <= 28 else 1
        self._start_mglass(session, qty)

    def _start_mglass(self, session, count):
        cancel_others(session, keep="crafting_task")
        task = _Task(count=count,
                     step=self._mglass_step,
                     anim=POTTERY_OVEN_ANIM,  # Animation.SMITH in OpenRune
                     cycle=2,
                     guard=lambda s: (inv_has(_get_inv(s), SODA_ASH_ID)
                                      and inv_has(_get_inv(s),
                                                  BUCKET_OF_SAND_ID)))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _mglass_step(self, session):
        inv = _get_inv(session)
        if not (inv_has(inv, SODA_ASH_ID) and
                inv_has(inv, BUCKET_OF_SAND_ID)):
            return False
        inv_remove(inv, SODA_ASH_ID, 1)
        inv_remove(inv, BUCKET_OF_SAND_ID, 1)
        inv_add(inv, self.server, MOLTEN_GLASS_ID, 1)
        stat_advance(session, STAT_CRAFTING, MOLTEN_GLASS_XP)
        mes(session, "You heat the sand and soda ash in the furnace "
            "to make glass.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # SODA ASH
    # ════════════════════════════════════════════════════════════

    def _on_soda_ash_item(self, session=None, info=None, **_):
        """loc_u: seaweed on a range or fire."""
        inv = _get_inv(session)
        if not inv_has(inv, SEAWEED_ID):
            mes(session, "You need seaweed to make soda ash.")
            return
        # Determine anim from loc name: "Fire" → 897, else → 896
        loc_id = info.get("id") if info else None
        anim = 897  # default fire
        if loc_id is not None:
            loc_def = self.server.entity_defs.locs.get(loc_id)
            if loc_def and loc_def.name and loc_def.name.lower() != "fire":
                anim = 896
        session._soda_anim = anim
        self._open_soda_menu(session)

    def _open_soda_menu(self, session):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)
        from api.player_output.ui_api import _open_sub, SUB_MODAL

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "craftsoda")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "How many would you like to make?"
        name = self._obj_name(SODA_ASH_ID)
        objs = [SODA_ASH_ID] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, f"{title}|{name}", 28, *objs, 28)
        if_set_events(session, (SKILLMULTI_IFACE, _ITEM_CHILD_BASE),
                      start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_craft_soda = True

    def _soda_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        session.pending_craft_soda = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "craftsoda")
        qty = sub if 1 <= sub <= 28 else 1
        self._start_soda(session, qty)

    def _start_soda(self, session, count):
        cancel_others(session, keep="crafting_task")
        anim = getattr(session, "_soda_anim", 897)
        task = _Task(count=count,
                     step=self._soda_step,
                     anim=anim,
                     cycle=2,
                     guard=lambda s: inv_has(_get_inv(s), SEAWEED_ID))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _soda_step(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, SEAWEED_ID):
            return False
        inv_remove(inv, SEAWEED_ID, 1)
        inv_add(inv, self.server, SODA_ASH_ID, 1)
        mes(session, "You heat the seaweed and create soda ash.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # JEWELLERY CRAFTING
    # ════════════════════════════════════════════════════════════

    def _on_gold_bar(self, session=None, info=None, **_):
        """loc_u: gold bar on a furnace."""
        loc_id = info.get("id") if info else None
        if loc_id not in FURNACES:
            return
        self._open_jewellery_iface(session, GOLD_IFACE,
                                   CS2_CRAFTING_INIT)

    def _on_silver_bar(self, session=None, info=None, **_):
        """loc_u: silver bar on a furnace."""
        loc_id = info.get("id") if info else None
        if loc_id not in FURNACES:
            return
        self._open_jewellery_iface(session, SILVER_IFACE,
                                   CS2_SILVER_CRAFTING_INIT)

    def _open_jewellery_iface(self, session, iface_id, cs2_init):
        """Open a jewellery interface (446 gold or 6 silver)."""
        from api.player_output.ui_api import if_open_main

        if_open_main(session, iface_id)
        run_client_script(session, cs2_init)

        # Ensure quantity varp is at least 1
        cur = session.varps.get_varp(JEWELLERY_VARP)
        if cur < 1:
            session.varps.set_varp(JEWELLERY_VARP, 1)
            _flush_varps(session)

        session.pending_craft_jewellery = iface_id

    def _close_jewellery_iface(self, session):
        """Close whichever jewellery interface is open."""
        from api.player_output.ui_api import _close_sub, MAINMODAL
        _close_sub(session, MAINMODAL[0], MAINMODAL[1],
                   "jewellery_close")
        run_client_script(session, CS2_CRAFTING_CLOSE)
        session.pending_craft_jewellery = None

    def _make_jewellery_click_handler(self, jd):
        """Create a closure that captures the JewelleryDef for a
        specific component button. Called once per item at registration
        time."""
        def handler(session=None, op=None, sub=None, **_):
            self._on_jewellery_item(session, jd)
        return handler

    def _on_jewellery_item(self, session, jd):
        """Handle a jewellery item button click."""
        level = session.stats[STAT_CRAFTING][0]
        if level < jd.level:
            self._close_jewellery_iface(session)
            mes(session, f"You need at least level {jd.level} "
                f"Crafting to make that.")
            return

        inv = _get_inv(session)

        # Mould check — moulds are NOT consumed, just required
        if not inv_has(inv, jd.mould_id):
            mould_name = self._obj_name(jd.mould_id).lower()
            mes(session, f"You need a {mould_name} to make that.")
            return

        for mat_id, mat_qty in jd.materials:
            if not inv_has(inv, mat_id, mat_qty):
                mes(session, "You don't have the items needed to "
                    "make this.")
                return

        # Get quantity from varp
        qty = session.varps.get_varp(JEWELLERY_VARP)
        if qty < 1:
            qty = 1
        qty = min(qty, 28)

        self._close_jewellery_iface(session)
        self._start_jewellery(session, jd, qty)

    def _make_jewellery_qty_handler(self, qty_value, iface_id):
        """Create a closure for a quantity button (make 1/5/10/all)."""
        def handler(session=None, **_):
            session.varps.set_varp(JEWELLERY_VARP, qty_value)
            _flush_varps(session)
        return handler

    def _make_jewellery_makex_handler(self):
        """Create a closure for the Make-X button on gold/silver
        jewellery interfaces.  Opens the count dialog; on resume sets
        JEWELLERY_VARP so the next item-click uses the entered qty."""
        def handler(session=None, **_):
            def _resume(count, _s=session):
                _s.varps.set_varp(JEWELLERY_VARP,
                                  max(1, min(28, int(count))))
                _flush_varps(_s)
            count_dialog(session,
                         "How many would you like to make?", _resume)
        return handler

    def _start_jewellery(self, session, jd, count):
        """Start the jewellery crafting loop."""
        cancel_others(session, keep="crafting_task")

        task = _Task(
            count=count,
            step=lambda s, d=jd: self._jewellery_step(s, d),
            anim=JEWELLERY_ANIM,
            cycle=3,
            guard=lambda s, d=jd: all(
                inv_has(_get_inv(s), m, q)
                for m, q in d.materials))
        task.anchor = (session.cur_x, session.cur_z)
        session.crafting_task = task

    def _jewellery_step(self, session, jd):
        """One jewellery craft. Return False to end the run."""
        inv = _get_inv(session)
        if not inv_has(inv, jd.mould_id):
            return False
        for mat_id, mat_qty in jd.materials:
            if not inv_has(inv, mat_id, mat_qty):
                return False
        if session.stats[STAT_CRAFTING][0] < jd.level:
            return False

        for mat_id, mat_qty in jd.materials:
            inv_remove(inv, mat_id, mat_qty)
        inv_add(inv, self.server, jd.product, jd.product_qty)
        stat_advance(session, STAT_CRAFTING, jd.xp)
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # TANNING
    # ════════════════════════════════════════════════════════════

    def _on_tanner_npc(self, session=None, info=None, **_):
        """NPC op on a tanner — open the tanning interface."""
        from api.player_output.ui_api import if_open_main
        from api.player_output.output import _send
        from net.protocol_defs_r243 import ServerProt

        if_open_main(session, TANNING_IFACE)

        # Populate the interface: set item, name, and cost for each
        # leather type. Components: 100+i = item, 108+i = name,
        # 116+i = cost text.
        for i, tl in enumerate(TAN_LEATHERS):
            hide_name = self._obj_name(tl.product)
            # IF_SETOBJECT (component 324:100+i, item=tl.hide, zoom=250)
            from api.player_output.interfaces import build_if_set_object
            _send(session, ServerProt.IF_SETOBJECT,
                  build_if_set_object(TANNING_IFACE, 100 + i,
                                      tl.hide, 250),
                  f"tan_item_{i}")
            # IF_SETTEXT for name and cost
            from api.player_output.interfaces import build_if_set_text
            _send(session, ServerProt.IF_SETTEXT,
                  build_if_set_text(TANNING_IFACE, 108 + i,
                                    hide_name),
                  f"tan_name_{i}")
            _send(session, ServerProt.IF_SETTEXT,
                  build_if_set_text(TANNING_IFACE, 116 + i,
                                    f"{tl.cost} coins"),
                  f"tan_cost_{i}")

    def _make_tan_handler(self, ordinal, qty):
        """Create a closure for a tanning button click.
        qty=-1 means make-X (opens count dialog)."""
        if qty == -1:
            def handler(session=None, **_):
                def _resume(count, _s=session, _o=ordinal):
                    self._tan_leather(_s, _o,
                                      max(1, min(28, int(count))))
                count_dialog(session,
                             "How many would you like to tan?",
                             _resume)
            return handler
        def handler(session=None, **_):
            self._tan_leather(session, ordinal, qty)
        return handler

    def _tan_leather(self, session, ordinal, count):
        """Tan `count` hides of the given type. Instant batch."""
        if ordinal < 0 or ordinal >= len(TAN_LEATHERS):
            return
        tl = TAN_LEATHERS[ordinal]

        inv = _get_inv(session)
        # Close the interface
        from api.player_output.ui_api import _close_sub, MAINMODAL
        _close_sub(session, MAINMODAL[0], MAINMODAL[1], "tan_close")

        hides = inv_count(inv, tl.hide)
        if hides == 0:
            mes(session, "You don't have any hides to tan.")
            return

        coins = inv_count(inv, COINS_ID)
        affordable = coins // tl.cost if tl.cost > 0 else count
        actual = min(count, hides, affordable)
        if actual <= 0:
            mes(session, "You don't have enough coins.")
            return

        total_cost = actual * tl.cost
        inv_remove(inv, tl.hide, actual)
        if total_cost > 0:
            inv_remove(inv, COINS_ID, total_cost)
        inv_add(inv, self.server, tl.product, actual)
        inv_send(session, inv)

    # ════════════════════════════════════════════════════════════
    # CRAFTING GUILD DOOR
    # ════════════════════════════════════════════════════════════

    def _on_guild_door(self, session=None, info=None,
                       dispatcher=None, **_):
        """loc op1 on the Crafting Guild door (14910)."""
        level = session.stats[STAT_CRAFTING][0]
        if level < CRAFTING_GUILD_LEVEL:
            mes(session,
                f"You need a Crafting level of {CRAFTING_GUILD_LEVEL} "
                f"to enter the Crafting Guild.")
            return

        # Check for brown apron — must be equipped
        from engine.game.inv import get_inv, INV_WORN
        worn = get_inv(session, INV_WORN)
        has_apron = inv_has(worn, BROWN_APRON_ID)
        # TODO: Also check for crafting cape (perk) — deferred

        if not has_apron:
            mes(session,
                "You need to be wearing a brown apron to enter "
                "the Crafting Guild.")
            return

        # Passed — open the door normally
        from content.generic.locs.door_mechanics import handle_door_open
        handle_door_open(session, dispatcher, info)
