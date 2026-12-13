"""
content/skills/fletching/fletching.py — Fletching skill plugin.

Auto-discovered by load_plugins("content", ...) like every other skill.
Two files: this + fletching_defs.py.

Dispatch: on_op_held_u (item-on-item) from script_dsl.py. Same pattern
as cooking_combo.py / essence_pouch.py — the dispatcher tries both
orientations, one registration per unordered pair.

Make-X menu: interface 270 (skillmulti), same wire constants as
cooking.py / cooking_combo.py / smithing.py. This plugin is the FOURTH
lazy claimant on the 270 pausebutton chain (after Smithing at startup,
CookingPlugin, CookingComboPlugin). The lazy-claim-and-chain protocol
with reentrancy guard is cooking.py's verbatim.

Reference: OpenRune-Server content/skills/fletching/ + _shared/ —
ported to this codebase's patterns. Every obj/seq id verified against
rev-239 osrs-dumps.

Subsystems:
  1. Log cutting        — knife + log → skillmulti → timed loop
  2. Bow / xbow string  — string + unstrung → quantity menu → timed
  3. Crossbow assembly   — stock + limbs → quantity menu → timed
  4. Ammunition          — various pairs → instant or timed batch
  5. Bolt tip cutting    — chisel + gem → timed loop
  6. Celastrus bark      — knife + bark → timed loop
"""

__all__ = ["FletchingPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import (_close_sub, _open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_held_u
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_FLETCHING
from content.skills.fletching.fletching_defs import (
    KNIFE, CHISEL, BOW_STRING, HAMMER,
    ANIM_FLETCH, MODE_MAKE, MODE_STRING, MODE_CUT,
    LOG_BY_ID,
    BOW_STRINGING,
    XBOW_ASSEMBLY,
    ALL_AMMO, AMMO_BY_PAIR, BROAD_AMMO_IDS, AmmoType,
    BOLT_TIP_CUTTING,
    CELASTRUS_BARK, BATTLESTAFF, CELASTRUS_LEVEL, CELASTRUS_XP,
    ACHEY_LOGS, WOLF_BONES, OGRE_SHAFT, WOLFBONE_TIPS,
    UNSTRUNG_COMP, COMP_OGRE_BOW,
    COMP_OGRE_LEVEL, COMP_OGRE_XP, COMP_OGRE_STRING_ANIM,
    OGRE_SHAFT_LEVEL, OGRE_SHAFT_XP, WOLFBONE_LEVEL, WOLFBONE_XP,
    RANDOM_YIELD_PRODUCTS,
    VARBIT_BROADER_FLETCHING,
)
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

logger = logging.getLogger("rsprox.skills")

# ════════════════════════════════════════════════════════════════
# Chatbox make menu — interface 270 `skillmulti` wire constants.
# cooking.py's block verbatim (rev-239 symbols/component.sym).
# ════════════════════════════════════════════════════════════════
SKILLMULTI_IFACE = refs.interfaces.skillmulti
_ITEM_CHILD_BASE = refs.components.skillmulti_a.child           # 270:15 skillmulti:a … 270:32 :r
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MENU_CAP = 18


@dataclass
class _Task:
    """One queued production run. step(session) -> bool does ONE make.
    The loop owns anim/cadence only (cooking.py shape)."""
    count: int
    step: object                 # callable(session) -> bool
    anim: int = ANIM_FLETCH
    anchor: tuple = None         # (x, z) at start — movement cancels
    cycle: int = 3               # ticks between products
    t: int = 0
    done: int = 0
    guard: object = None         # callable(session)->bool; checked before anim


class FletchingPlugin(PluginScript):
    STAT = STAT_FLETCHING

    LEVEL_MSG = "You need a Fletching level of {level} to do that."
    NO_ITEMS_MSG = "You don't have the necessary items to do this."
    NO_SPACE_MSG = "You need some more free inventory space to do this."
    HAMMER_MSG = "You need a hammer to do this."

    # ── registration ────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

        from api.skills.production_task import register
        register("fletching_task")

        # Knife + log
        for log_id in LOG_BY_ID:
            on_op_held_u(bus, KNIFE, log_id,
                         self._make_log_handler(log_id))

        # Bow / crossbow stringing
        for bs in BOW_STRINGING:
            on_op_held_u(bus, bs.string, bs.unstrung,
                         self._make_string_handler(bs))

        # Crossbow assembly (stock + limbs)
        for xa in XBOW_ASSEMBLY:
            on_op_held_u(bus, xa.stock, xa.limbs,
                         self._make_xbow_handler(xa))

        # Ammunition — register every unique material pair.
        #    Multiple recipes can share a pair (tipped bolts: opal
        #    tips go on both bronze bolts and dragon bolts, but those
        #    are different frozenset keys).  Each pair fires _on_ammo.
        _ammo_pairs = set()
        for ammo in ALL_AMMO:
            pair = frozenset(m[0] for m in ammo.materials)
            if pair in _ammo_pairs:
                continue
            _ammo_pairs.add(pair)
            ids = list(pair)
            a = ids[0]
            b = ids[1] if len(ids) > 1 else ids[0]
            on_op_held_u(bus, a, b,
                         self._make_ammo_handler(pair))

        # 5. Bolt tip cutting — chisel + gem
        for btc in BOLT_TIP_CUTTING:
            on_op_held_u(bus, CHISEL, btc.gem,
                         self._make_bolt_tip_handler(btc))

        # Celastrus bark — knife + bark
        on_op_held_u(bus, KNIFE, CELASTRUS_BARK,
                     self._on_celastrus)

        # Ogre shafts — knife + achey logs (random 2–6 yield)
        on_op_held_u(bus, KNIFE, ACHEY_LOGS,
                     self._on_ogre_shafts)

        # Wolfbone tips — chisel + wolf bones (random 2–6 yield)
        on_op_held_u(bus, CHISEL, WOLF_BONES,
                     self._on_wolfbone_tips)

        # Composite ogre bow — achey logs + wolf bones → unstrung
        #    This overlaps with ogre shafts (knife + achey) but uses
        #    a DIFFERENT pair (achey + wolf_bones, no knife).
        on_op_held_u(bus, ACHEY_LOGS, WOLF_BONES,
                     self._on_comp_ogre_create)

        # 1Comp ogre bow stringing — unstrung + bow string
        on_op_held_u(bus, UNSTRUNG_COMP, BOW_STRING,
                     self._on_comp_ogre_string)

        # Production tick
        bus.subscribe_unbound("player_tick", self._production_tick)

        logger.info(f"FletchingPlugin: {len(LOG_BY_ID)} log tiers, "
                    f"{len(BOW_STRINGING)} bow strings, "
                    f"{len(XBOW_ASSEMBLY)} xbow assemblies, "
                    f"{len(ALL_AMMO)} ammo recipes, "
                    f"{len(BOLT_TIP_CUTTING)} bolt tip cuts, "
                    f"celastrus bark")

    # ── handler factories ───────────────────────────────────────
    # Each returns a closure capturing the data, matching the
    # on_op_held_u signature: (session, first_obj, first_slot,
    # second_obj, second_slot, **kw).

    def _make_log_handler(self, log_id):
        def handler(session=None, **kw):
            self._on_knife_log(session, log_id)
        return handler

    def _make_string_handler(self, bs):
        def handler(session=None, **kw):
            self._on_string_bow(session, bs)
        return handler

    def _make_xbow_handler(self, xa):
        def handler(session=None, **kw):
            self._on_xbow_assembly(session, xa)
        return handler

    def _make_ammo_handler(self, pair):
        def handler(session=None, first_obj=None, second_obj=None, **kw):
            self._on_ammo(session, pair, first_obj, second_obj)
        return handler

    def _make_bolt_tip_handler(self, btc):
        def handler(session=None, **kw):
            self._on_bolt_tip(session, btc)
        return handler

    # ════════════════════════════════════════════════════════════
    # LOG CUTTING — knife + log → skillmulti menu
    # ════════════════════════════════════════════════════════════

    def _on_knife_log(self, session, log_id):
        name, products = LOG_BY_ID[log_id]
        inv = _get_inv(session)
        if not inv_has(inv, log_id):
            return
        if not inv_has(inv, KNIFE):
            return

        # Single product (teak/mahogany) → quantity menu, not
        # multi-product. Multi → skillmulti.
        if len(products) == 1:
            self._open_single_menu(session, products[0].product,
                                   MODE_MAKE, "log_cut", products)
        else:
            self._open_multi_menu(session, products, MODE_MAKE,
                                  "log_cut")

    def _log_cut_step(self, session, lp):
        """One log cut: level gate, consume log(s), add product, xp,
        message. Return False to end the run."""
        inv = _get_inv(session)
        if not inv_has(inv, lp.material, lp.material_qty):
            return False
        if session.stats[self.STAT][0] < lp.level:
            mes(session, self.LEVEL_MSG.format(level=lp.level))
            return False
        inv_remove(inv, lp.material, lp.material_qty)
        inv_add(inv, self.server, lp.product, lp.product_qty)
        stat_advance(session, self.STAT, lp.xp)
        pname = self._obj_name(lp.product).lower()
        vowel = pname[0] in "aeiou" if pname else False
        if lp.product_qty > 1:
            msg = (f"You carefully cut the wood into "
                   f"{lp.product_qty} {pname}s.")
        else:
            article = "an" if vowel else "a"
            msg = f"You carefully cut the wood into {article} {pname}."
        mes(session, msg)
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # BOW / CROSSBOW STRINGING
    # ════════════════════════════════════════════════════════════

    def _on_string_bow(self, session, bs):
        if session.stats[self.STAT][0] < bs.level:
            kind = "bow" if bs.string == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bs.level} to string that {kind}.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, bs.unstrung) or not inv_has(inv, bs.string):
            return
        self._open_single_menu(session, bs.product, MODE_STRING,
                               "bow_string", (bs,))

    def _string_step(self, session, bs):
        inv = _get_inv(session)
        if not inv_has(inv, bs.unstrung) or not inv_has(inv, bs.string):
            return False
        if session.stats[self.STAT][0] < bs.level:
            kind = "bow" if bs.string == BOW_STRING else "crossbow"
            mes(session, f"You need a Fletching level of "
                         f"{bs.level} to string that {kind}.")
            return False
        inv_remove(inv, bs.unstrung, 1)
        inv_remove(inv, bs.string, 1)
        inv_add(inv, self.server, bs.product, 1)
        stat_advance(session, self.STAT, bs.xp)
        kind = "bow" if bs.string == BOW_STRING else "crossbow"
        mes(session, f"You add a string to the {kind}.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # CROSSBOW ASSEMBLY — stock + limbs → unstrung xbow
    # ════════════════════════════════════════════════════════════

    def _on_xbow_assembly(self, session, xa):
        if session.stats[self.STAT][0] < xa.level:
            mes(session, self.LEVEL_MSG.format(level=xa.level))
            return
        inv = _get_inv(session)
        if not inv_has(inv, xa.stock) or not inv_has(inv, xa.limbs):
            mes(session, self.NO_ITEMS_MSG)
            return
        if xa.needs_hammer and not inv_has(inv, HAMMER):
            mes(session, self.HAMMER_MSG)
            return
        self._open_single_menu(session, xa.product, MODE_MAKE,
                               "xbow_asm", (xa,))

    def _xbow_asm_step(self, session, xa):
        inv = _get_inv(session)
        if not inv_has(inv, xa.stock) or not inv_has(inv, xa.limbs):
            return False
        if xa.needs_hammer and not inv_has(inv, HAMMER):
            mes(session, self.HAMMER_MSG)
            return False
        if session.stats[self.STAT][0] < xa.level:
            mes(session, self.LEVEL_MSG.format(level=xa.level))
            return False
        inv_remove(inv, xa.stock, 1)
        inv_remove(inv, xa.limbs, 1)
        inv_add(inv, self.server, xa.product, 1)
        stat_advance(session, self.STAT, xa.xp)
        mes(session, "You attach the stock to the limbs and create "
                     "an unstrung crossbow.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # AMMUNITION
    # ════════════════════════════════════════════════════════════
    #
    # OpenRune flow (AmmunitionFletchingItemAction.java):
    #
    #   Instant types (bolts, darts, tipped bolts):
    #       ALWAYS skip dialogue. amount = min(stack_a, stack_b).
    #       Process in sets of type.sets, all at once, until
    #       materials are exhausted.
    #
    #   Non-instant types (arrows, javelins):
    #       If EITHER stack ≤ type.sets → skip dialogue, process
    #       min(stacks) items at once (same path as instant).
    #       Otherwise → open "How many sets of N?" menu, then
    #       process one set per tick cycle for the chosen count.
    #
    #   Arrows: 1-tick cadence, no animation.
    #   Javelins: 2-tick cadence, with ANIM_FLETCH on tick 1.

    def _on_ammo(self, session, pair, first_obj, second_obj):
        """Resolve which ammo recipe(s) match the used pair, then
        either instant-make or open a quantity menu."""
        recipes = AMMO_BY_PAIR.get(pair)
        if not recipes:
            return

        # All 58 pairs map to exactly one recipe (verified), but
        # the defensive loop handles hypothetical future additions.
        ammo = None
        for r in recipes:
            if session.stats[self.STAT][0] >= r.level:
                ammo = r
                break
        if ammo is None:
            ammo = recipes[0]

        if session.stats[self.STAT][0] < ammo.level:
            mes(session, self.LEVEL_MSG.format(level=ammo.level))
            return

        # Broad ammo requires the "Broader fletching" slayer reward
        # (varbit 3208 = slayer_ammo_unlocked, bit 7 of varp 1076).
        if ammo.product in BROAD_AMMO_IDS:
            if session.varps.get_varbit(VARBIT_BROADER_FLETCHING) == 0:
                mes(session, "You have not unlocked the ability to "
                             "make broad ammunition.")
                return

        inv = _get_inv(session)
        for mat_id, mat_qty in ammo.materials:
            if not inv_has(inv, mat_id):
                mes(session, self.NO_ITEMS_MSG)
                return

        # Available material count (minimum across all inputs).
        available = min(inv_count(inv, m[0]) // m[1]
                        for m in ammo.materials)

        sets = ammo.type.sets

        if ammo.type.instant or available <= sets:
            # Instant types always skip dialogue.
            # Non-instant with small stacks also skip.
            self._ammo_direct(session, ammo, available)
        else:
            # Non-instant with large stacks: "How many sets of N?"
            self._open_single_menu(session, ammo.product, MODE_MAKE,
                                   "ammo", (ammo,),
                                   title=f"How many sets of "
                                         f"{ammo.type.sets}?")

    def _ammo_direct(self, session, ammo, available):
        """Process ammunition without dialogue. Used by instant types
        (all of it at once) and non-instant with small stacks (one
        batch, capped at type.sets)."""
        if available <= 0:
            mes(session, self.NO_ITEMS_MSG)
            return

        sets = ammo.type.sets

        if ammo.type.instant:
            # Instant: process ALL available, in full sets of
            # type.sets, looping until exhausted.
            total = available  # make every available item
        else:
            # Non-instant small stack: one batch, up to type.sets.
            total = min(available, sets)

        inv = _get_inv(session)
        for mat_id, mat_qty in ammo.materials:
            inv_remove(inv, mat_id, total * mat_qty)
        produced = total * ammo.product_qty
        inv_add(inv, self.server, ammo.product, produced)
        stat_advance(session, self.STAT, ammo.xp * produced)
        self._ammo_message(session, ammo, total)
        inv_send(session, inv)

    def _ammo_timed_step(self, session, ammo):
        """One batch (type.sets items) of a timed ammo type.
        Called once per tick cycle by the production loop."""
        inv = _get_inv(session)
        sets = ammo.type.sets
        available = min(inv_count(inv, m[0]) // m[1]
                        for m in ammo.materials)
        batch = min(available, sets)
        if batch <= 0:
            return False
        for mat_id, mat_qty in ammo.materials:
            inv_remove(inv, mat_id, batch * mat_qty)
        produced = batch * ammo.product_qty
        inv_add(inv, self.server, ammo.product, produced)
        stat_advance(session, self.STAT, ammo.xp * produced)
        self._ammo_message(session, ammo, batch)
        inv_send(session, inv)
        return True

    def _ammo_message(self, session, ammo, count):
        """Chat message for ammunition making.
        OpenRune: FletchingDefinitions.getProcessMessage — per-type
        format using the material name. Names already ending in 's'
        or '(unf)' are not re-pluralised."""
        at = ammo.type

        def _plural(name, n):
            """Append 's' only when needed."""
            if n <= 1:
                return name
            if name.endswith("s") or name.endswith(")"):
                return name
            return name + "s"

        def _an(name):
            """'a'/'an' by first letter."""
            return "an" if name and name[0] in "aeiou" else "a"

        if at == AmmoType.DART:
            mat = self._obj_name(ammo.materials[0][0]).lower()
            if count == 1:
                mes(session, f"You attach a feather to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach feathers to {count} "
                             f"{_plural(mat, count)}.")
        elif at == AmmoType.JAVELIN:
            mat = self._obj_name(ammo.materials[1][0]).lower()
            if count == 1:
                mes(session, f"You attach a javelin head to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach javelin heads to {count} "
                             f"{_plural(mat, count)}.")
        elif at == AmmoType.TIPPED_BOLT:
            mat = self._obj_name(ammo.materials[1][0]).lower()
            if count == 1:
                mes(session, f"You attach a bolt tip to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach bolt tips to {count} "
                             f"{_plural(mat, count)}.")
        else:
            # ARROW, BOLT: "feather → material[0]"
            mat = self._obj_name(ammo.materials[0][0]).lower()
            if count == 1:
                mes(session, f"You attach a feather to "
                             f"{_an(mat)} {mat}.")
            else:
                mes(session, f"You attach feathers to {count} "
                             f"{_plural(mat, count)}.")

    # ════════════════════════════════════════════════════════════
    # BOLT TIP CUTTING — chisel + gem
    # ════════════════════════════════════════════════════════════

    def _on_bolt_tip(self, session, btc):
        if session.stats[self.STAT][0] < btc.level:
            mes(session, self.LEVEL_MSG.format(level=btc.level))
            return
        inv = _get_inv(session)
        if not inv_has(inv, btc.gem):
            return
        if not inv_has(inv, CHISEL):
            return
        self._open_single_menu(session, btc.product, MODE_CUT,
                               "bolt_tip", (btc,),
                               title=f"How many sets of "
                                     f"{btc.product_qty} will you "
                                     f"make?")

    def _bolt_tip_step(self, session, btc):
        inv = _get_inv(session)
        if not inv_has(inv, btc.gem):
            return False
        if session.stats[self.STAT][0] < btc.level:
            mes(session, self.LEVEL_MSG.format(level=btc.level))
            return False
        inv_remove(inv, btc.gem, 1)
        inv_add(inv, self.server, btc.product, btc.product_qty)
        stat_advance(session, self.STAT, btc.xp)
        mes(session, "You use your chisel to fletch small bolt tips.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # CELASTRUS BARK
    # ════════════════════════════════════════════════════════════

    def _on_celastrus(self, session=None, **kw):
        if session.stats[self.STAT][0] < CELASTRUS_LEVEL:
            mes(session, f"You need a Fletching level of at least "
                         f"{CELASTRUS_LEVEL} to do that.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, CELASTRUS_BARK):
            return
        if not inv_has(inv, KNIFE):
            mes(session, "You need a knife to fletch this.")
            return
        self._open_single_menu(session, BATTLESTAFF, MODE_MAKE,
                               "celastrus", None)

    def _celastrus_step(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, CELASTRUS_BARK):
            return False
        if not inv_has(inv, KNIFE):
            mes(session, "You need a knife to fletch this.")
            return False
        if session.stats[self.STAT][0] < CELASTRUS_LEVEL:
            mes(session, f"You need a Fletching level of at least "
                         f"{CELASTRUS_LEVEL} to do that.")
            return False
        inv_remove(inv, CELASTRUS_BARK, 1)
        inv_add(inv, self.server, BATTLESTAFF, 1)
        stat_advance(session, self.STAT, CELASTRUS_XP)
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # OGRE CONTENT
    # ════════════════════════════════════════════════════════════

    def _on_ogre_shafts(self, session=None, **kw):
        """Knife + achey logs → ogre arrow shafts (random 2–6)."""
        if session.stats[self.STAT][0] < OGRE_SHAFT_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=OGRE_SHAFT_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS) or not inv_has(inv, KNIFE):
            return
        self._open_single_menu(session, OGRE_SHAFT, MODE_MAKE,
                               "ogre_shaft", None,
                               title="How many logs do you wish to "
                                     "fletch?")

    def _ogre_shaft_step(self, session):
        import random
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS):
            return False
        inv_remove(inv, ACHEY_LOGS, 1)
        qty = random.randint(2, 6)
        inv_add(inv, self.server, OGRE_SHAFT, qty)
        stat_advance(session, self.STAT, OGRE_SHAFT_XP)
        mes(session, "You fletch the logs into ogre arrow shafts.")
        inv_send(session, inv)
        return True

    def _on_wolfbone_tips(self, session=None, **kw):
        """Chisel + wolf bones → wolfbone arrowheads (random 2–6)."""
        if session.stats[self.STAT][0] < WOLFBONE_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=WOLFBONE_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, WOLF_BONES) or not inv_has(inv, CHISEL):
            return
        self._open_single_menu(session, WOLFBONE_TIPS, MODE_CUT,
                               "wolfbone", None,
                               title="How many bones do you wish to "
                                     "fletch?")

    def _wolfbone_step(self, session):
        import random
        inv = _get_inv(session)
        if not inv_has(inv, WOLF_BONES):
            return False
        inv_remove(inv, WOLF_BONES, 1)
        qty = random.randint(2, 6)
        inv_add(inv, self.server, WOLFBONE_TIPS, qty)
        stat_advance(session, self.STAT, WOLFBONE_XP)
        mes(session, "You fletch the wolf bone into wolfbone tips.")
        inv_send(session, inv)
        return True

    def _on_comp_ogre_create(self, session=None, **kw):
        """Achey logs + wolf bones → unstrung comp bow."""
        if session.stats[self.STAT][0] < COMP_OGRE_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=COMP_OGRE_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS) or not inv_has(inv, WOLF_BONES):
            mes(session, self.NO_ITEMS_MSG)
            return
        self._open_single_menu(session, UNSTRUNG_COMP, MODE_MAKE,
                               "comp_create", None)

    def _comp_create_step(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, ACHEY_LOGS) or not inv_has(inv, WOLF_BONES):
            return False
        inv_remove(inv, ACHEY_LOGS, 1)
        inv_remove(inv, WOLF_BONES, 1)
        inv_add(inv, self.server, UNSTRUNG_COMP, 1)
        stat_advance(session, self.STAT, COMP_OGRE_XP)
        mes(session, "You carefully cut the wood into an unstrung "
                     "composite bow.")
        inv_send(session, inv)
        return True

    def _on_comp_ogre_string(self, session=None, **kw):
        """Unstrung comp bow + bow string → comp ogre bow."""
        if session.stats[self.STAT][0] < COMP_OGRE_LEVEL:
            mes(session, self.LEVEL_MSG.format(level=COMP_OGRE_LEVEL))
            return
        inv = _get_inv(session)
        if not inv_has(inv, UNSTRUNG_COMP) or not inv_has(inv, BOW_STRING):
            mes(session, self.NO_ITEMS_MSG)
            return
        self._open_single_menu(session, COMP_OGRE_BOW, MODE_STRING,
                               "comp_string", None)

    def _comp_string_step(self, session):
        inv = _get_inv(session)
        if not inv_has(inv, UNSTRUNG_COMP) or not inv_has(inv, BOW_STRING):
            return False
        inv_remove(inv, UNSTRUNG_COMP, 1)
        inv_remove(inv, BOW_STRING, 1)
        inv_add(inv, self.server, COMP_OGRE_BOW, 1)
        stat_advance(session, self.STAT, COMP_OGRE_XP)
        mes(session, "You carefully cut the wood into a composite "
                     "ogre bow.")
        inv_send(session, inv)
        return True

    # ════════════════════════════════════════════════════════════
    # Interface 270 — skillmulti menu (shared wire)
    # ════════════════════════════════════════════════════════════

    def _open_multi_menu(self, session, products, mode, tag):
        """Open the multi-product skillmulti menu (log cutting with
        2+ products). `products` is a tuple of LogProduct."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "fletchmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = "What would you like to make?"
        names = "|".join([title] +
                         [self._obj_name(p.product) for p in products])
        objs = [p.product for p in products]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          mode, names, 28, *objs, 28)

        for i in range(len(products)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_fletch_menu = (tag, list(products))

    def _open_single_menu(self, session, product_id, mode, tag, data,
                          title=None):
        """Open a single-product quantity menu."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "fletchmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        pname = self._obj_name(product_id)
        if title is None:
            title = "How many would you like to make?"
        names = "|".join([title, pname])
        objs = [product_id] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          mode, names, 28, *objs, 28)

        if_set_events(session,
                      (SKILLMULTI_IFACE, _ITEM_CHILD_BASE),
                      start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_fletch_menu = (tag, list(data) if data else [])

    # ── 270 chaining ────────────────────────────────────────────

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
        ours when a fletch menu is pending, otherwise forwarded to
        the displaced handler."""
        if getattr(session, "pending_fletch_menu", None) is not None:
            self._menu_resume(session, child, sub)
            return
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    def _menu_resume(self, session, child, sub):
        """child = 15+slot (which product), sub = quantity chosen."""
        from api.player_output.dialogs import CHAT_MODAL

        pending = getattr(session, "pending_fletch_menu", None)
        session.pending_fletch_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1],
                   "fletchmenu")
        if pending is None:
            return

        tag, data = pending
        slot = child - _ITEM_CHILD_BASE
        qty = sub if 1 <= sub <= 28 else 1

        if tag == "log_cut":
            if 0 <= slot < len(data):
                lp = data[slot]
                self._begin_timed(
                    session, qty,
                    lambda s, _lp=lp: self._log_cut_step(s, _lp),
                    ANIM_FLETCH, cycle=3,
                    guard=lambda s, _lp=lp: inv_has(
                        _get_inv(s), _lp.material, _lp.material_qty))

        elif tag == "bow_string":
            if data:
                bs = data[0]
                self._begin_timed(
                    session, qty,
                    lambda s, _bs=bs: self._string_step(s, _bs),
                    bs.anim, cycle=2,
                    guard=lambda s, _bs=bs: (
                        inv_has(_get_inv(s), _bs.unstrung)
                        and inv_has(_get_inv(s), _bs.string)))

        elif tag == "xbow_asm":
            if data:
                xa = data[0]
                self._begin_timed(
                    session, qty,
                    lambda s, _xa=xa: self._xbow_asm_step(s, _xa),
                    -1, cycle=2,
                    guard=lambda s, _xa=xa: (
                        inv_has(_get_inv(s), _xa.stock)
                        and inv_has(_get_inv(s), _xa.limbs)))

        elif tag == "bolt_tip":
            if data:
                btc = data[0]
                self._begin_timed(
                    session, qty,
                    lambda s, _btc=btc: self._bolt_tip_step(s, _btc),
                    btc.anim, cycle=4,
                    guard=lambda s, _btc=btc: inv_has(
                        _get_inv(s), _btc.gem))

        elif tag == "ammo":
            if data:
                ammo = data[0]
                # Arrows: 1-tick cadence, no animation.
                # Javelins: 2-tick cadence, with fletching animation.
                if ammo.type == AmmoType.ARROW:
                    self._begin_timed(
                        session, qty,
                        lambda s, _a=ammo: self._ammo_timed_step(s, _a),
                        -1, cycle=1,
                        guard=lambda s, _a=ammo: all(
                            inv_has(_get_inv(s), m[0], m[1])
                            for m in _a.materials))
                else:
                    self._begin_timed(
                        session, qty,
                        lambda s, _a=ammo: self._ammo_timed_step(s, _a),
                        ANIM_FLETCH, cycle=2,
                        guard=lambda s, _a=ammo: all(
                            inv_has(_get_inv(s), m[0], m[1])
                            for m in _a.materials))

        elif tag == "celastrus":
            self._begin_timed(
                session, qty,
                lambda s: self._celastrus_step(s),
                ANIM_FLETCH, cycle=4,
                guard=lambda s: inv_has(_get_inv(s), CELASTRUS_BARK))

        elif tag == "ogre_shaft":
            self._begin_timed(
                session, qty,
                lambda s: self._ogre_shaft_step(s),
                ANIM_FLETCH, cycle=3,
                guard=lambda s: inv_has(_get_inv(s), ACHEY_LOGS))

        elif tag == "wolfbone":
            self._begin_timed(
                session, qty,
                lambda s: self._wolfbone_step(s),
                ANIM_FLETCH, cycle=3,
                guard=lambda s: inv_has(_get_inv(s), WOLF_BONES))

        elif tag == "comp_create":
            self._begin_timed(
                session, qty,
                lambda s: self._comp_create_step(s),
                ANIM_FLETCH, cycle=3,
                guard=lambda s: (inv_has(_get_inv(s), ACHEY_LOGS)
                                 and inv_has(_get_inv(s), WOLF_BONES)))

        elif tag == "comp_string":
            self._begin_timed(
                session, qty,
                lambda s: self._comp_string_step(s),
                COMP_OGRE_STRING_ANIM, cycle=2,
                guard=lambda s: (inv_has(_get_inv(s), UNSTRUNG_COMP)
                                 and inv_has(_get_inv(s), BOW_STRING)))

    # ════════════════════════════════════════════════════════════
    # Production loop
    # ════════════════════════════════════════════════════════════

    def _cancel_others(self, session):
        """Clear every other skill's production task via the central
        registry (api/skills/production_task.py)."""
        from api.skills.production_task import cancel_others
        cancel_others(session, keep="fletching_task")

    def _begin_timed(self, session, count, step_fn, anim, cycle=3,
                     guard=None):
        """Begin a timed production run."""
        self._cancel_others(session)
        task = _Task(count=count, step=step_fn, anim=anim, cycle=cycle,
                     guard=guard)
        task.anchor = (session.cur_x, session.cur_z)
        session.fletching_task = task

    def _production_tick(self, session=None, **_):
        from api.skills.production_task import tick
        tick(session, "fletching_task")

    # ── helpers ─────────────────────────────────────────────────

    def _obj_name(self, obj_id):
        defn = self.server.entity_defs.objs.get(obj_id)
        if defn and defn.name:
            return defn.name
        return f"item {obj_id}"
