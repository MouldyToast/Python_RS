__all__ = ["CraftingPlugin"]

from net import interface_output
import logging
import random
from dataclasses import dataclass

from api.player_output.dialogs import SkillOption, skill_menu
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import count_dialog, mes, run_client_script
from api.skills.skill_xp import stat_advance
from api.script.script_dsl import on_op_held_u
from api.stats.stats import STAT_CRAFTING
from api.skills import production_task
from engine.events.event_bus import PluginScript
from content.generic.locs.doors import on_door_op1
from api.inv_plugin.inventory_api import inv_exchange
from engine.game.inv import INV_WORN, _get_inv, get_inv, inv_count, inv_has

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

MODE_MAKE = 22                # enum_1809 "Make"
MODE_CUT  = 12                # enum_1809 "Cut"
MODE_SPIN = 16
MODE_WEAVE = 35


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

    # ── startup ─────────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server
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
        for battlestaff in BATTLESTAVES:
            orb_id = self._resolve(server, battlestaff.orb, "obj")
            prod_id = self._resolve(server, battlestaff.product, "obj")
            self._battlestaves[orb_id] = _Bstaff(
                data=battlestaff, orb_id=orb_id, product_id=prod_id,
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
        battlestaff = BATTLESTAFF_ID
        for orb_id in self._battlestaves:
            on_op_held_u(bus, orb_id, battlestaff, self._on_battlestaff)

        # Limestone brick: chisel + limestone
        on_op_held_u(bus, chisel, LIMESTONE_ID, self._on_limestone)

        # Snelm crafting: chisel + snail shell
        for shell_id, _ in SNELM_RECIPES:
            on_op_held_u(bus, chisel, shell_id, self._on_snelm)

        # Broodoo shield: hammer + tribal mask
        for mask_id, _ in BROODOO_RECIPES:
            on_op_held_u(bus, HAMMER_ID, mask_id, self._on_broodoo)

        production_task.bind(bus, "crafting_task")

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
        for firing_recipe in POTTERY_FIRES:
            self._pottery_fire_by_mat[firing_recipe.material] = firing_recipe
        # Spinning: index by each material id
        for spinning_recipe in SPIN_ITEMS:
            for mat in spinning_recipe.materials:
                self._spin_by_mat[mat] = spinning_recipe
        # Weaving: index by material id
        for weaving_recipe in WEAVE_ITEMS:
            self._weave_by_mat[weaving_recipe.material] = weaving_recipe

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

        on_door_op1(bus, CRAFTING_GUILD_DOOR_ID, self._on_guild_door)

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
        single = len(gem.product_ids) == 1
        title = "How many would you like to cut?" if single else "What would you like to make?"
        options = [SkillOption(item_id=item_id, label=gem.product_names[slot], recipe=slot)
                   for slot, (item_id, _) in enumerate(gem.product_ids)]
        skill_menu(
            session,
            title=title,
            mode=MODE_CUT if single else MODE_MAKE,
            options=options,
            on_select=lambda player, slot, quantity: self._cut_gem(player, gem, slot, quantity),
        )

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

        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._gem_step(player, gem, slot),
            anim=gem.gem.anim,
            cycle=2,
            guard=lambda player: inv_has(_get_inv(player), gem.uncut_id))

    def _gem_step(self, session, gem, slot):
        """One gem cut. Return False to end the run."""
        inv = _get_inv(session)
        if not inv_has(inv, gem.uncut_id):
            return False

        req = gem.gem.level + (2 * slot) if len(gem.product_ids) > 1 \
            else gem.gem.level
        if session.stats[STAT_CRAFTING][0] < req:
            return False

        crushed = gem.gem.crushable and not self._gem_success(session, gem.gem.level)
        output = (CRUSHED_GEM_ID, 1) if crushed else gem.product_ids[slot]
        if not inv_exchange(session, self.server, [(gem.uncut_id, 1)], [output]):
            mes(session, "You need some more free inventory space to do this.")
            return False
        name = gem.product_names[slot].lower()
        if crushed:
            mes(session, f"You mis-hit the chisel and smash the {name} to pieces!")
            stat_advance(session, STAT_CRAFTING, CRUSH_XP)
        else:
            if len(gem.product_ids) > 1:
                name = "amethyst"
            mes(session, f"You cut the {name}.")
            stat_advance(session, STAT_CRAFTING, gem.gem.xp)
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

        if not inv_exchange(session, self.server, [(string_id, 1), (unstrung_id, 1)], [(entry.product_id, 1)]):
            return
        stat_advance(session, STAT_CRAFTING, AMULET_STRING_XP)
        mes(session, "You string the amulet.")

    # ════════════════════════════════════════════════════════════
    # BATTLESTAFF ATTACHING
    # ════════════════════════════════════════════════════════════

    def _on_battlestaff(self, session=None, first_obj=None,
                        second_obj=None, **_):
        """held_u: orb + battlestaff. Opens skillmulti menu."""
        orb_id = first_obj if first_obj != BATTLESTAFF_ID else second_obj
        battlestaff = self._battlestaves.get(orb_id)
        if battlestaff is None:
            return

        # Level check
        level = session.stats[STAT_CRAFTING][0]
        if level < battlestaff.data.level:
            name = battlestaff.name.lower()
            vowel = name[0] in "aeiou"
            mes(session,
                f"You need a Crafting level of {battlestaff.data.level} to "
                f"make {'an' if vowel else 'a'} {name}.")
            return

        inv = _get_inv(session)
        if not inv_has(inv, orb_id) or not inv_has(inv, BATTLESTAFF_ID):
            return

        # Single orb + staff → instant make; more → menu
        if inv_count(inv, orb_id) == 1:
            self._make_battlestaff(session, battlestaff, 1)
            return

        self._open_battlestaff_menu(session, battlestaff)

    def _open_battlestaff_menu(self, session, battlestaff):
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=battlestaff.product_id, label=battlestaff.name, recipe=battlestaff)],
            on_select=self._make_battlestaff,
        )

    def _make_battlestaff(self, session, battlestaff, count):
        """Start the battlestaff production loop."""

        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._battlestaff_step(player, battlestaff),
            anim=BATTLESTAFF_ANIM,
            gfx=battlestaff.data.gfx,
            cycle=3,
            guard=lambda player: (inv_has(_get_inv(player), battlestaff.orb_id)
                                       and inv_has(_get_inv(player),
                                                   BATTLESTAFF_ID)))

    def _battlestaff_step(self, session, battlestaff):
        level = session.stats[STAT_CRAFTING][0]
        if level < battlestaff.data.level:
            return False

        costs = [(battlestaff.orb_id, 1), (BATTLESTAFF_ID, 1)]
        if not inv_exchange(session, self.server, costs, [(battlestaff.product_id, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, battlestaff.data.xp)
        orb_name = self._obj_name(battlestaff.orb_id).lower()
        mes(session, f"You attach the battlestaff to the {orb_name}.")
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
        spread = LIMESTONE_MAX_SUCCESS - LIMESTONE_BASE_SUCCESS
        per_level = spread / LIMESTONE_MAX_SUCCESS_LEVEL
        prob = LIMESTONE_BASE_SUCCESS + (level * per_level)
        success = self.rng.random() <= prob
        product = self._limestone_brick_id if success else self._rock_id
        if not inv_exchange(session, self.server, [(LIMESTONE_ID, 1)], [(product, 1)]):
            return
        if success:
            stat_advance(session, STAT_CRAFTING, LIMESTONE_SUCCESS_XP)
            mes(session,
                "You use the chisel on the limestone and carve it "
                "into a building block.")
        else:
            stat_advance(session, STAT_CRAFTING, LIMESTONE_FAIL_XP)
            mes(session,
                "You use the chisel on the limestone but fail to "
                "carve it into a building block.")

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

        if not inv_exchange(session, self.server, [(shell_id, 1)], [(recipe[1], 1)]):
            return
        stat_advance(session, STAT_CRAFTING, SNELM_XP)
        mes(session, "You craft the shell into a snelm.")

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

        costs = [(mask_id, 1), (SNAKESKIN_ID, 2)]
        remaining = 8
        for nail_id in NAIL_IDS:
            take = min(inv_count(inv, nail_id), remaining)
            if take:
                costs.append((nail_id, take))
                remaining -= take
            if not remaining:
                break
        if remaining:
            mes(session, "You need eight nails to make a broodoo shield.")
            return
        if not inv_exchange(session, self.server, costs, [(recipe[1], 1)]):
            return
        stat_advance(session, STAT_CRAFTING, BROODOO_XP)
        mes(session, "You craft the mask into a broodoo shield.")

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
        title = "How many would you like to make?" if len(items) == 1 else "What would you like to make?"
        skill_menu(
            session,
            title=title,
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=item.product, label=self._obj_name(item.product), recipe=item)
                for item in items
            ],
            on_select=lambda player, item, quantity: self._start_leather(player, item, cat_entry, quantity),
        )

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

        # Determine animation: cat 10 (kebbit) has no craft anim
        anim = LEATHER_ANIM if cat_meta.tool != "chisel" else 0

        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._leather_step(player, item, cat_meta),
            anim=anim,
            cycle=4,
            guard=lambda player: inv_has(
                _get_inv(player), item.material, item.mat_count))

    def _leather_step(self, session, item, cat_meta):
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

        if cat_meta.tool in ("chisel", "imcando") and not inv_has(inv, cat_meta.trigger_id):
            return False
        costs = [(item.material, item.mat_count)]
        if cat_meta.uses_thread and self.rng.randint(0, 5) == 0:
            costs.append((THREAD_ID, 1))
        if cat_meta.tool == "studs":
            costs.append((STUDS_ID, 1))
        if not inv_exchange(session, self.server, costs, [(item.product, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, item.xp)
        name = self._obj_name(item.product).lower()
        mes(session, f"You make a {name}.")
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
        self._open_leather_shield_menu(session, shield)

    def _open_leather_shield_menu(self, session, shield):
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=shield.product, label=self._obj_name(shield.product), recipe=shield)],
            on_select=self._start_leather_shield,
        )

    def _start_leather_shield(self, session, shield, count):
        """Start the leather shield production loop."""

        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._leather_shield_step(player, shield),
            anim=shield.anim,
            cycle=4,
            guard=lambda player: inv_has(
                _get_inv(player), shield.leather, 2))

    def _leather_shield_step(self, session, shield):
        if session.stats[STAT_CRAFTING][0] < shield.level or not inv_has(_get_inv(session), HAMMER_ID):
            return False
        costs = [(shield.frame, 1), (shield.leather, 2), (shield.nails, 15)]
        if not inv_exchange(session, self.server, costs, [(shield.product, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, shield.xp)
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
        skill_menu(
            session,
            title="What would you like to make?",
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=item.product, label=self._obj_name(item.product), recipe=item)
                for item in self._glass_items
            ],
            on_select=self._start_glass,
        )

    def _start_glass(self, session, glass, count):
        level = session.stats[STAT_CRAFTING][0]
        if level < glass.level:
            name = self._obj_name(glass.product).lower()
            mes(session,
                f"You need a Crafting level of {glass.level} to make "
                f"a {name}.")
            return

        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._glass_step(player, glass),
            anim=GLASSBLOWING_ANIM,
            cycle=3,
            guard=lambda player: inv_has(_get_inv(player), MOLTEN_GLASS_ID))

    def _glass_step(self, session, glass):
        if not inv_has(_get_inv(session), GLASSBLOWING_PIPE_ID):
            return False
        level = session.stats[STAT_CRAFTING][0]
        if level < glass.level:
            return False

        if not inv_exchange(session, self.server, [(MOLTEN_GLASS_ID, 1)], [(glass.product, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, glass.xp)
        name = self._obj_name(glass.product).lower()
        vowel = name[0] in "aeiou"
        mes(session,
            f"You make {'an' if vowel else 'a'} {name}.")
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
        skill_menu(
            session,
            title="What would you like to make?",
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=item.product, label=self._obj_name(item.product), recipe=item)
                for item in POTTERY_SHAPES
            ],
            on_select=self._start_pottery_shape,
        )

    # ════════════════════════════════════════════════════════════
    # POTTERY FIRING
    # ════════════════════════════════════════════════════════════

    def _on_pottery_fire_item(self, session=None, info=None, **_):
        """loc_u: unfired item on a pottery oven."""
        obj_id = info.get("obj") if info else None
        firing_recipe = self._pottery_fire_by_mat.get(obj_id)
        if firing_recipe is None:
            return
        # Check that the loc is actually a pottery oven
        loc_id = info.get("id") if info else None
        if loc_id not in POTTERY_OVENS:
            return
        self._open_pottery_fire_menu(session, [firing_recipe])

    def _on_pottery_oven_op(self, session=None, info=None, **_):
        """loc op1 'Fire' on a pottery oven — check for unfired items."""
        inv = _get_inv(session)
        available = []
        for firing_recipe in POTTERY_FIRES:
            if inv_has(inv, firing_recipe.material):
                available.append(firing_recipe)
        if not available:
            mes(session, "You have nothing to fire in the oven.")
            return
        self._open_pottery_fire_menu(session, available)

    def _open_pottery_fire_menu(self, session, recipes):
        title = "How many would you like to fire?" if len(recipes) == 1 else "What would you like to fire?"
        skill_menu(
            session,
            title=title,
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=item.product, label=self._obj_name(item.product), recipe=item)
                for item in recipes
            ],
            on_select=self._start_pottery_fire,
        )

    def _start_pottery_shape(self, session, shape, count):
        level = session.stats[STAT_CRAFTING][0]
        if level < shape.level:
            mes(session, f"You need a Crafting level of {shape.level} "
                f"to make that.")
            return
        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._pottery_shape_step(player, shape),
            anim=POTTERY_WHEEL_ANIM, cycle=5,
            guard=lambda player: inv_has(_get_inv(player), SOFT_CLAY_ID))

    def _pottery_shape_step(self, session, shape):
        if session.stats[STAT_CRAFTING][0] < shape.level:
            return False
        if not inv_exchange(session, self.server, [(SOFT_CLAY_ID, 1)], [(shape.product, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, shape.xp)
        name = self._obj_name(shape.product).replace("Unfired ", "").lower()
        mes(session, f"You make the clay into a {name}.")
        return True

    def _start_pottery_fire(self, session, firing_recipe, count):
        level = session.stats[STAT_CRAFTING][0]
        if level < firing_recipe.level:
            mes(session, f"You need a Crafting level of at least "
                f"{firing_recipe.level} to fire that.")
            return
        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._pottery_fire_step(player, firing_recipe),
            anim=POTTERY_OVEN_ANIM, cycle=6,
            guard=lambda player: inv_has(
                _get_inv(player), firing_recipe.material))

    def _pottery_fire_step(self, session, firing_recipe):
        if session.stats[STAT_CRAFTING][0] < firing_recipe.level:
            return False
        if not inv_exchange(session, self.server, [(firing_recipe.material, 1)], [(firing_recipe.product, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, firing_recipe.xp)
        name = self._obj_name(firing_recipe.material).replace("Unfired ", "").lower()
        mes(session, f"You remove the {name} from the oven.")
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
        skill_menu(
            session,
            title="What would you like to spin?",
            mode=MODE_SPIN,
            options=[
                SkillOption(item_id=item.product, label=self._obj_name(item.product), recipe=item)
                for item in SPIN_ITEMS
            ],
            on_select=self._start_spin,
        )

    def _start_spin(self, session, spinning_recipe, count):
        level = session.stats[STAT_CRAFTING][0]
        if level < spinning_recipe.level:
            mes(session, f"You need a Crafting level of at least "
                f"{spinning_recipe.level} to spin that.")
            return
        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._spin_step(player, spinning_recipe),
            anim=SPINNING_PLAYER_ANIM, cycle=5,
            guard=lambda player: any(
                inv_has(_get_inv(player), material) for material in spinning_recipe.materials))

    def _spin_step(self, session, spinning_recipe):
        inv = _get_inv(session)
        # Find which material the player has (crossbow string has
        # multiple alternative materials)
        mat_id = None
        for material in spinning_recipe.materials:
            if inv_has(inv, material):
                mat_id = material
                break
        if mat_id is None:
            return False
        if session.stats[STAT_CRAFTING][0] < spinning_recipe.level:
            return False
        if not inv_exchange(session, self.server, [(mat_id, 1)], [(spinning_recipe.product, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, spinning_recipe.xp)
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
        skill_menu(
            session,
            title="What would you like to weave?",
            mode=MODE_WEAVE,
            options=[
                SkillOption(item_id=item.product, label=self._obj_name(item.product), recipe=item)
                for item in WEAVE_ITEMS
            ],
            on_select=self._start_weave,
        )

    def _start_weave(self, session, weaving_recipe, count):
        level = session.stats[STAT_CRAFTING][0]
        if level < weaving_recipe.level:
            mes(session, f"You need a Crafting level of {weaving_recipe.level} "
                f"to weave that.")
            return
        production_task.start(session, "crafting_task",
            count=count,
            step=lambda player: self._weave_step(player, weaving_recipe),
            anim=WEAVING_ANIM, cycle=3,
            guard=lambda player: inv_has(
                _get_inv(player), weaving_recipe.material, weaving_recipe.mat_count))

    def _weave_step(self, session, weaving_recipe):
        if session.stats[STAT_CRAFTING][0] < weaving_recipe.level:
            return False
        materials = [(weaving_recipe.material, weaving_recipe.mat_count)]
        if not inv_exchange(session, self.server, materials, [(weaving_recipe.product, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, weaving_recipe.xp)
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
        self._open_molten_glass_menu(session)

    def _open_molten_glass_menu(self, session):
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=MOLTEN_GLASS_ID, label=self._obj_name(MOLTEN_GLASS_ID))],
            on_select=lambda player, _, quantity: self._start_molten_glass(player, quantity),
        )

    def _start_molten_glass(self, session, count):
        production_task.start(session, "crafting_task",
            count=count,
            step=self._molten_glass_step,
            anim=POTTERY_OVEN_ANIM,
            cycle=2,
            guard=lambda player: (inv_has(_get_inv(player), SODA_ASH_ID)
                             and inv_has(_get_inv(player),
                                         BUCKET_OF_SAND_ID)))

    def _molten_glass_step(self, session):
        costs = [(SODA_ASH_ID, 1), (BUCKET_OF_SAND_ID, 1)]
        if not inv_exchange(session, self.server, costs, [(MOLTEN_GLASS_ID, 1)]):
            return False
        stat_advance(session, STAT_CRAFTING, MOLTEN_GLASS_XP)
        mes(session, "You heat the sand and soda ash in the furnace "
            "to make glass.")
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
        skill_menu(
            session,
            title="How many would you like to make?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=SODA_ASH_ID, label=self._obj_name(SODA_ASH_ID))],
            on_select=lambda player, _, quantity: self._start_soda(player, quantity),
        )

    def _start_soda(self, session, count):
        anim = getattr(session, "_soda_anim", 897)
        production_task.start(session, "crafting_task",
            count=count,
            step=self._soda_step,
            anim=anim,
            cycle=2,
            guard=lambda player: inv_has(_get_inv(player), SEAWEED_ID))

    def _soda_step(self, session):
        if not inv_exchange(session, self.server, [(SEAWEED_ID, 1)], [(SODA_ASH_ID, 1)]):
            return False
        mes(session, "You heat the seaweed and create soda ash.")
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

        production_task.start(session, "crafting_task",
            count=count,
            step=lambda s, d=jd: self._jewellery_step(s, d),
            anim=JEWELLERY_ANIM,
            cycle=3,
            guard=lambda s, d=jd: all(
                inv_has(_get_inv(s), m, q)
                for m, q in d.materials))

    def _jewellery_step(self, session, jd):
        """One jewellery craft. Return False to end the run."""
        inv = _get_inv(session)
        if not inv_has(inv, jd.mould_id):
            return False
        if session.stats[STAT_CRAFTING][0] < jd.level:
            return False
        if not inv_exchange(session, self.server, jd.materials, [(jd.product, jd.product_qty)]):
            return False
        stat_advance(session, STAT_CRAFTING, jd.xp)
        return True

    # ════════════════════════════════════════════════════════════
    # TANNING
    # ════════════════════════════════════════════════════════════

    def _on_tanner_npc(self, session=None, info=None, **_):
        """NPC op on a tanner — open the tanning interface."""
        from api.player_output.ui_api import if_open_main
        from api.player_output.output import _send

        if_open_main(session, TANNING_IFACE)

        # Populate the interface: set item, name, and cost for each
        # leather type. Components: 100+i = item, 108+i = name,
        # 116+i = cost text.
        for i, tl in enumerate(TAN_LEATHERS):
            hide_name = self._obj_name(tl.product)
            # IF_SETOBJECT (component 324:100+i, item=tl.hide, zoom=250)
            _send(session, *interface_output.set_object(TANNING_IFACE, 100 + i,
                                      tl.hide, 250),
                  f"tan_item_{i}")
            # IF_SETTEXT for name and cost
            _send(session, *interface_output.set_text(TANNING_IFACE, 108 + i,
                                    hide_name),
                  f"tan_name_{i}")
            _send(session, *interface_output.set_text(TANNING_IFACE, 116 + i,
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

        costs = [(tl.hide, actual)]
        if tl.cost:
            costs.append((COINS_ID, actual * tl.cost))
        inv_exchange(session, self.server, costs, [(tl.product, actual)])

    @staticmethod
    def _on_guild_door(session, _info, operate):
        if session.stats[STAT_CRAFTING][0] < CRAFTING_GUILD_LEVEL:
            mes(session, f"You need a Crafting level of {CRAFTING_GUILD_LEVEL} "
                         "to enter the Crafting Guild.")
            return
        if not inv_has(get_inv(session, INV_WORN), BROWN_APRON_ID):
            mes(session, "You need to be wearing a brown apron to enter the Crafting Guild.")
            return
        operate()
