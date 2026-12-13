"""
content/skills/smithing/smithing.py — Smithing, fully standalone.

Auto-discovered by load_plugins("content", ...) like Mining and
Woodcutting. Two files (this + smithing_defs.py), no api/skills
additions — the chatbox smelt-menu wire and the timed production loop
live HERE. If a second skill (Cooking, Crafting, Fletching) wants
either piece later, lift the two clearly-marked sections into
api/skills/ then; nothing outside this file knows they exist.

  ANVIL  (op1 "Smith", 12 locs)
      hammer + best-bar gate → varbit 3216 (smithing_bar_type) →
      flush → open interface 312. The client renders the whole grid
      itself from that varbit + stat + inv transmits (cs2 415/430).
      Product clicks come back as IF_BUTTON on 312:9..38; quantity is
      varp 2224 (makexcrafting), mirrored server-side from the
      quantity-button IF_BUTTONs.

  FURNACE (op2 "Smelt", 19 locs)
      opens the chatbox skillmulti menu (interface 270, cs2 2046,
      mode 13 = "Smelt"). Quantity is fully CLIENT-side there and
      arrives as the RESUME_PAUSEBUTTON sub — the item-button draw
      proc creates 29 hidden cc children (subs 0..28) precisely so
      the click can resume with the chosen count. Routed through the
      existing dialogs.PAUSEBUTTON_HANDLERS seam.

Product level / bars-required / quantity-made are read from cache
enums 846/845/844 at startup (the exact enums the client renders
from), so the data cannot disagree with what the interface shows.

VARP FLUSH ORDER (matters): dispatch runs inside process_interaction,
which is AFTER this tick's player_tick varp flush — a varbit set here
would not reach the client until next tick, while IF_OPENSUB goes out
now, and the interface would render from the stale bar type. So
_open_anvil flushes manually before opening, exactly like
choice_dialog does.

THE PRODUCTION LOOP drives off the "player_tick" unbound bus event
(the alchemy/prayer/bot pattern) because script_dsl's player-queue
events are explicitly NOT WIRED, and the interaction keep_alive loop
doesn't apply — the loc interaction already completed when the menu
opened. 5-tick cycle = the live anvil/furnace cadence (wiki's "3
seconds per bar"). Movement cancels: a walk click, a fresh loc
interaction, a teleport and death's respawn move all break the anchor
tile. A new click simply replaces the running task.

Reference: OpenRune content/skills/smithing/ (AnvilSmithingScript,
SmeltingScript) for flow and messages; rev-239 osrs-dumps for every
id (see smithing_defs). rsmod has no smithing.
"""

__all__ = ["SmithingPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.player_output.output import (_flush_varps, _play_player_anim,
                                      _synth_sound)
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      close_modals, count_dialog,
                                      if_open_main_modal,
                                      if_set_events, mes,
                                      run_client_script)
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_SMITHING
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)
from content.skills.smithing.smithing_defs import (
    ANVILS, BAR_ORDER, ENUM_BARS, ENUM_LEVEL, ENUM_QTY, FURNACES,
    GOLD_XP_WITH_GAUNTLETS, GOLDSMITH_GAUNTLETS, GRID, HAMMERS,
    QUANTITY_VARP, RING_OF_FORGING, SEQ_PICKUP, SEQ_SMELT, SEQ_SMITH,
    SMELTABLE, SMITH_XP, SMITHING_IFACE, SYNTH_SMELT, SYNTH_SMITH,
    VARBIT_SMITHING_BAR_TYPE, CANNONBALL_DOUBLE_QTY, CANNONBALL_QTY,
    CANNONBALL_CYCLE, CANNONBALL_LEVEL, CANNONBALL_XP, CANNONBALL,
    AMMO_MOULD, DOUBLE_AMMO_MOULD)

logger = logging.getLogger("rsprox.skills")

# ════════════════════════════════════════════════════════════════
# Chatbox smelt menu — interface 270 `skillmulti` wire constants.
# Verified against rev-239 osrs-dumps (cs2 2046/2048/2052/2054).
# ════════════════════════════════════════════════════════════════
SKILLMULTI_IFACE = refs.interfaces.skillmulti          # symbols/interface.sym
_ITEM_CHILD_BASE = refs.components.skillmulti_a.child           # 270:15 skillmulti:a … 270:32 :r
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_SMELT = 13                 # enum_1809 op text "Smelt"; quantity
                                # row on (enum_5178 default true),
                                # free X on (enum_1810 default true)

# ════════════════════════════════════════════════════════════════
# Production loop — one timed make-X run per session, 5-tick cycle.
# ════════════════════════════════════════════════════════════════
PRODUCTION_CYCLE = 5            # ticks per item — live anvil/furnace


@dataclass
class _Task:
    """One queued make-X run. step(session) -> bool does ONE item:
    re-check gates, remove materials, add product, award xp, message.
    Return False to stop (the step owns its failure messages). The
    loop owns anim/sound/cadence only.

        t == 1           anim + sound (cycle start)
        t == anim2_tick  anim2 (optional mid-cycle animation)
        t == cycle       step(); re-arm (t = 0) or clear.
    """
    count: int
    step: object                 # callable(session) -> bool
    anim: int
    sound: int
    anchor: tuple = None         # (x, z) at start — movement cancels
    cycle: int = PRODUCTION_CYCLE
    t: int = 0
    done: int = 0
    anim2: int = None            # optional mid-cycle animation
    anim2_tick: int = 0          # tick to play anim2 on
    anim3: int = None            # optional late-cycle animation
    anim3_tick: int = 0          # tick to play anim3 on
    guard: object = None         # callable(session)->bool; checked before anim


@dataclass(frozen=True)
class _Product:
    obj_id: int
    name: str           # obj name from entity_defs, e.g. "Bronze dagger"
    level: int          # enum_846 (0 → 1)
    bars: int           # enum_845
    qty: int            # enum_844


@dataclass(frozen=True)
class _Bar:
    index: int          # varbit 3216 value
    obj_id: int
    metal: str          # "bronze" — obj name minus " bar"
    xp: float           # smith xp per bar consumed
    min_level: int      # lowest product level — the open-interface gate
    products: dict      # {child_id: _Product}


@dataclass(frozen=True)
class _Smelt:
    obj_id: int
    name: str           # "Bronze bar"
    level: int
    xp: float
    materials: tuple    # ((obj_id, count, name), ...)


def _aan(name):
    return ("an " if name[:1].lower() in "aeiou" else "a ") + name


class SmithingPlugin(SkillPlugin):
    STAT = STAT_SMITHING
    TABLE_KIND = "loc"
    # NODES is built in _resolve_nodes from ANVILS/FURNACES — the
    # class attr stays a truthy placeholder for the base-class check.
    NODES = ANVILS + FURNACES

    def __init__(self):
        super().__init__()
        self._bars = {}         # {varbit value: _Bar}
        self._smelt = []        # [_Smelt] in menu order (bars only)
        self._hammer_ids = frozenset()
        self._ring_id = None
        self._gauntlet_ids = frozenset()
        self._product_children = set()
        # Cannonball — separate furnace path, not in _smelt.
        self._cannonball_smelt = None   # _Smelt for cannonball
        self._cannonball_id = None
        self._ammo_mould_id = None
        self._double_mould_id = None
        self._steel_bar_id = None
        self._bar_by_obj = {}   # {bar obj_id: _Bar} — reverse lookup for loc_u
        self._anvil_ids = set() # resolved anvil loc ids for loc_u registration

    # ── registration ────────────────────────────────────────────

    def _resolve_nodes(self, server):
        """Anvil/furnace table plus all the smith/smelt data.

        Everything resolves HERE, once, loudly — a missing sym or a
        product absent from the cache enums is a startup error naming
        the sym, never a silent wrong item at click time (same
        discipline as the gathering drivers)."""
        nodes = {}
        for sym in ANVILS:
            lid = self.resolve(server, sym, "loc")
            nodes[lid] = "anvil"
            self._anvil_ids.add(lid)
        for sym in FURNACES:
            loc_id = self.resolve(server, sym, "loc")
            if loc_id in nodes:
                raise ValueError(f"SmithingPlugin: {sym!r} duplicate")
            nodes[loc_id] = "furnace"

        self._resolve_data(server)
        return nodes

    def _resolve_data(self, server):
        enums = server.dumps_loader.enums
        e_level = enums[ENUM_LEVEL]["str_values"]
        e_bars = enums[ENUM_BARS]["str_values"]
        e_qty = enums[ENUM_QTY]["str_values"]

        def obj_name(obj_id, sym):
            defn = server.entity_defs.objs.get(obj_id)
            if defn is None or not defn.name:
                raise ValueError(f"SmithingPlugin: obj {sym!r} "
                                 f"({obj_id}) has no definition/name")
            return defn.name

        for index, bar_sym in BAR_ORDER.items():
            bar_id = self.resolve(server, bar_sym, "obj")
            bar_name = obj_name(bar_id, bar_sym)
            products = {}
            for child, prod_sym in GRID[bar_sym].items():
                pid = self.resolve(server, prod_sym, "obj")
                try:
                    level = max(1, int(e_level[prod_sym]))
                    bars = int(e_bars[prod_sym])
                except KeyError:
                    raise ValueError(
                        f"SmithingPlugin: {prod_sym!r} missing from "
                        f"cache enum 845/846 — grid out of date")
                products[child] = _Product(
                    obj_id=pid,
                    name=obj_name(pid, prod_sym),
                    level=level,
                    bars=bars,
                    qty=max(1, int(e_qty.get(prod_sym, 1))))
                self._product_children.add(child)
            self._bars[index] = _Bar(
                index=index,
                obj_id=bar_id,
                metal=bar_name.lower().replace(" bar", ""),
                xp=SMITH_XP[bar_sym],
                min_level=min(p.level for p in products.values()),
                products=products)

        for bar_sym, level, xp, mats in SMELTABLE:
            bar_id = self.resolve(server, bar_sym, "obj")
            resolved_mats = []
            for mat_sym, count in mats:
                mid = self.resolve(server, mat_sym, "obj")
                resolved_mats.append((mid, count, obj_name(mid, mat_sym)))
            self._smelt.append(_Smelt(
                obj_id=bar_id,
                name=obj_name(bar_id, bar_sym),
                level=level, xp=xp,
                materials=tuple(resolved_mats)))

        self._hammer_ids = frozenset(
            self.resolve(server, s, "obj") for s in HAMMERS)
        self._ring_id = self.resolve(server, RING_OF_FORGING, "obj")
        self._gauntlet_ids = frozenset(
            (self.resolve(server, GOLDSMITH_GAUNTLETS, "obj"),))

        # Cannonball: resolved here, routed in dispatch, never in _smelt.
        self._cannonball_id = self.resolve(server, CANNONBALL, "obj")
        self._ammo_mould_id = self.resolve(server, AMMO_MOULD, "obj")
        self._double_mould_id = self.resolve(server,
                                             DOUBLE_AMMO_MOULD, "obj")
        self._steel_bar_id = self.resolve(server, "steel_bar", "obj")
        steel_name = obj_name(self._steel_bar_id, "steel_bar")
        self._cannonball_smelt = _Smelt(
            obj_id=self._cannonball_id,
            name=obj_name(self._cannonball_id, CANNONBALL),
            level=CANNONBALL_LEVEL, xp=CANNONBALL_XP,
            materials=((self._steel_bar_id, 1, steel_name),))

        # Reverse lookup: bar obj_id → _Bar, for use-bar-on-anvil.
        self._bar_by_obj = {b.obj_id: b for b in self._bars.values()}

    def _register_hooks(self, bus, server):
        from api.parsers.component_names import COMPONENT_EVENTS
        from api.player_output.dialogs import register_pausebutton_handler
        from api.player_output.interfaces import IfEvent
        from api.script.script_dsl import on_if_button_id

        # Loc routing through the registry — one shared handler per
        # (op, verb), routed by type id, same as Mining/Woodcutting.
        # Furnaces carry Smelt on op2 (verified across all 19
        # registered locs); anvils carry Smith on op1.
        self.registry.bind_verb(bus, "loc", 1, "Smith", self)
        self.registry.bind_verb(bus, "loc", 2, "Smelt", self)

        # Interface 312's ops are set client-side (cs2 430 if_setop),
        # but the CLIENT still consults the server events mask before
        # sending IF_BUTTON — component-level ops authorize on the
        # (-1, -1) sub range (rsmod GameframeScript: ifSetEvents(
        # component, -1..-1, IfEvent.Op1)). Registered at login via
        # COMPONENT_EVENTS so opens cost zero packets.
        for child in range(3, 39):      # quantity row + product grid
            COMPONENT_EVENTS[(SMITHING_IFACE, child)] = \
                (-1, -1, IfEvent.Op1)

        # Quantity buttons: the client updates its own varp copy of
        # 2224 (skillmain_setquantity) for the highlight; the server
        # mirrors it here so the product click reads the right count.
        # The if_button pipeline flushes varps after dispatch, so the
        # echoed value reaches the client too (a visual no-op).
        def qty(value):
            def handler(session=None, **_):
                session.varps.set_varp(QUANTITY_VARP, value)
            return handler
        on_if_button_id(bus, SMITHING_IFACE, 3, qty(1))
        on_if_button_id(bus, SMITHING_IFACE, 4, qty(5))
        on_if_button_id(bus, SMITHING_IFACE, 5, qty(10))
        on_if_button_id(bus, SMITHING_IFACE, 6, self._qty_x)
        on_if_button_id(bus, SMITHING_IFACE, 7, qty(28))

        for child in sorted(self._product_children):
            def handler(session=None, _child=child, **_):
                self._product_click(session, _child)
            on_if_button_id(bus, SMITHING_IFACE, child, handler)

        # The smelt menu's reply path (dialogs' seam for non-chatmenu
        # pausebutton interfaces — ToA partylist uses it the same way).
        register_pausebutton_handler(SKILLMULTI_IFACE,
                                     self._smelt_resume)

        bus.subscribe_unbound("player_tick", self._production_tick)

        from api.skills.production_task import register
        register("smithing_task")

        # Use-item-on-anvil (OPLOCt): if the item is a bar, force that
        # bar type and open the smithing interface — same as OSRS.
        from api.script.script_dsl import on_op_loc_u
        for anvil_id in self._anvil_ids:
            on_op_loc_u(bus, anvil_id, self._handle_bar_on_anvil)

    # ── routing entry points ────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 dispatcher=None, info=None, interaction=None, **_):
        # No keep_alive: the interaction completes when the menu
        # opens; the production loop takes over from the button click.
        if node == "anvil":
            self._open_anvil(session)
        elif self._should_cannonball(session):
            self._open_cannonball(session)
        else:
            self._open_smelt(session)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        # First claimant of "Smith"/"Smelt" owns the fallback for the
        # quest/minigame anvils and furnaces left unregistered. Worklist
        # entry (::skillgaps) + a neutral line, mirroring Mining.
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, "Nothing interesting happens.")

    # ── use-bar-on-anvil (OPLOCt) ──────────────────────────────

    def _handle_bar_on_anvil(self, session=None, info=None, **_):
        """OPLOCt handler: a player used an inventory item on a
        registered anvil.  If the item is a known bar, force-select it
        and open the smithing interface; otherwise fall through with
        the standard message.  The obj id in info is client-supplied,
        but _open_anvil_for_bar re-checks the inventory before opening
        so a spoofed id just gets the "need bars" gate."""
        obj_id = info.get("obj") if info else None
        bar = self._bar_by_obj.get(obj_id)
        if bar is None:
            mes(session, "Nothing interesting happens.")
            return
        self._open_anvil_for_bar(session, bar)

    def _open_anvil_for_bar(self, session, bar):
        """Open the smithing interface with a specific bar pre-selected.
        Same as _open_anvil but skips the best-bar scan — the player
        told us which bar they want."""
        inv = _get_inv(session)
        if not self._has_hammer(session, inv):
            mes(session, "You need a hammer to work the metal with.")
            return
        level = session.stats[self.STAT][0]
        if level < bar.min_level:
            mes(session,
                f"You need a Smithing level of at least "
                f"{bar.min_level} to work {bar.metal} bars.")
            return
        if not inv_has(inv, bar.obj_id):
            mes(session, "You need some metal bars to work with.")
            return

        session.varps.set_varbit(VARBIT_SMITHING_BAR_TYPE, bar.index)
        if session.varps.get_varp(QUANTITY_VARP) < 1:
            session.varps.set_varp(QUANTITY_VARP, 1)
        _flush_varps(session)
        if_open_main_modal(session, SMITHING_IFACE)

    # ── the production loop ─────────────────────────────────────

    def _start_task(self, session, task):
        """Begin (or replace) this session's run. Per-session state
        lives in session.smithing_task — PlayerSession routes unknown
        attrs to the instance __dict__ (ENTITY_ATTRS delegation), the
        same way dialogs' pending_choice_input works."""
        from api.skills.production_task import cancel_others
        cancel_others(session, keep="smithing_task")
        task.anchor = (session.cur_x, session.cur_z)
        session.smithing_task = task

    def _production_tick(self, session=None, **_):
        from api.skills.production_task import tick
        tick(session, "smithing_task")

    # ── anvil: open the smithing interface ──────────────────────

    def _has_hammer(self, session, inv):
        held = {s[0] for s in inv if s is not None}
        for entry in (getattr(session, "worn", None) or []):
            if entry is not None:
                held.add(entry[0])
        return bool(held & self._hammer_ids)

    def _open_anvil(self, session):
        inv = _get_inv(session)
        if not self._has_hammer(session, inv):
            mes(session, "You need a hammer to work the metal with.")
            return
        level = session.stats[self.STAT][0]

        # Prefer the current varbit selection if it is still usable,
        # else the best held bar (OpenRune selectedBar).
        pick = None
        current = session.varps.get_varbit(VARBIT_SMITHING_BAR_TYPE)
        bar = self._bars.get(current)
        if (bar is not None and inv_has(inv, bar.obj_id)
                and level >= bar.min_level):
            pick = bar
        else:
            held_underleveled = None
            for index in sorted(self._bars, reverse=True):
                b = self._bars[index]
                if not inv_has(inv, b.obj_id):
                    continue
                if level >= b.min_level:
                    pick = b
                    break
                held_underleveled = b
            if pick is None:
                if held_underleveled is not None:
                    mes(session,
                        f"You need a Smithing level of at least "
                        f"{held_underleveled.min_level} to work "
                        f"{held_underleveled.metal} bars.")
                else:
                    mes(session, "You need some metal bars to work "
                                 "with.")
                return

        session.varps.set_varbit(VARBIT_SMITHING_BAR_TYPE, pick.index)
        if session.varps.get_varp(QUANTITY_VARP) < 1:
            session.varps.set_varp(QUANTITY_VARP, 1)
        _flush_varps(session)   # BEFORE the open — see module note
        if_open_main_modal(session, SMITHING_IFACE)

    # ── anvil: interface clicks ─────────────────────────────────

    def _qty_x(self, session=None, **_):
        def resume(count, _s=session):
            _s.varps.set_varp(QUANTITY_VARP,
                              max(1, min(28, int(count))))
            # Resume packets don't share the if_button flush — send it.
            _flush_varps(_s)
        count_dialog(session, "How many would you like to make?",
                     resume)

    def _product_click(self, session, child):
        bar = self._bars.get(
            session.varps.get_varbit(VARBIT_SMITHING_BAR_TYPE))
        if bar is None:
            return
        product = bar.products.get(child)
        if product is None:
            return          # slot empty for this metal (client hides it)
        qty = max(1, session.varps.get_varp(QUANTITY_VARP))

        close_modals(session)
        if not self._can_smith(session, bar, product):
            return
        self._start_task(session, _Task(
            count=qty,
            step=lambda s, b=bar, p=product: self._smith_step(s, b, p),
            anim=SEQ_SMITH,
            sound=SYNTH_SMITH,
            guard=lambda s, b=bar, p=product: inv_count(
                _get_inv(s), b.obj_id) >= p.bars))

    def _can_smith(self, session, bar, product):
        inv = _get_inv(session)
        if not self._has_hammer(session, inv):
            mes(session, "You need a hammer to work the metal with.")
            return False
        if session.stats[self.STAT][0] < product.level:
            mes(session,
                f"You need a Smithing level of at least "
                f"{product.level} to make "
                f"{_aan(product.name.lower())}.")
            return False
        if inv_count(inv, bar.obj_id) < product.bars:
            mes(session,
                f"You don't have enough {bar.metal} bars to make "
                f"{_aan(product.name.lower())}.")
            return False
        return True

    def _smith_step(self, session, bar, product):
        """One anvil cycle. Space is guaranteed: removing >= 1
        non-stackable bar frees >= 1 slot, and every multi-output
        product (nails, darts, bolts, ...) is stackable."""
        if not self._can_smith(session, bar, product):
            return False
        inv = _get_inv(session)
        inv_remove(inv, bar.obj_id, product.bars)
        inv_add(inv, self.server, product.obj_id, product.qty)
        stat_advance(session, self.STAT, product.bars * bar.xp)
        mes(session, f"You hammer the {bar.metal} to make "
                     f"{_aan(product.name.lower())}.")
        inv_send(session, inv)
        return True

    # ── furnace: the chatbox smelt menu (skillmulti wire) ───────

    def _open_smelt(self, session):
        """Open interface 270 with the 8 standard bars.

        Wire (verified against rev-239 cs2 2046 + the itembutton
        procs; steps 1/2/4 are choice_dialog's chat-modal dance):
          1. varbit 10670 chatmodal_unclamp = 1, flush
          2. RUNCLIENTSCRIPT 2379 (chatbox reset background)
          3. IF_OPENSUB 270 → chatbox:chatmodal (162:567), Modal
          4. RUNCLIENTSCRIPT 924 (~chat_onsetupchange)
          5. RUNCLIENTSCRIPT 2046:
                 (mode, "Title|name1|…", max_qty,
                  obj0..obj17 (−1 = null terminator), suggested_qty)
             The cs2 splits the string on '|': title first, then one
             name per item; item count derives from the first null.
          6. IF_SETEVENTS 270:15+i, subs 0..28, PauseButton — the
             draw proc creates 29 hidden ccs per item button so the
             click resumes with %skillmulti_quantity as the sub.
        """
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "smeltmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        names = "|".join(["What would you like to smelt?"]
                         + [s.name for s in self._smelt])
        objs = [s.obj_id for s in self._smelt]
        objs += [-1] * (18 - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_SMELT, names, 28, *objs, 28)

        for i in range(len(self._smelt)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_smelt_items = list(self._smelt)

    # ── furnace: cannonball pre-emption ─────────────────────────

    def _should_cannonball(self, session):
        """True when the player holds an ammo mould and a steel bar.
        Mirrors OpenRune FurnaceObject: mould + bar → cannonball path,
        else normal smelting."""
        inv = _get_inv(session)
        return ((inv_has(inv, self._ammo_mould_id)
                 or inv_has(inv, self._double_mould_id))
                and inv_has(inv, self._steel_bar_id))

    def _open_cannonball(self, session):
        """Open interface 270 with just the cannonball product.
        Same skillmulti wire as _open_smelt but single item."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "smeltmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        items = [self._cannonball_smelt]
        names = "|".join(["How many bars would you like to smith?"]
                         + [s.name for s in items])
        objs = [s.obj_id for s in items]
        objs += [-1] * (18 - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_SMELT, names, 28, *objs, 28)

        if_set_events(session,
                      (SKILLMULTI_IFACE, _ITEM_CHILD_BASE),
                      start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_smelt_items = items

    # ── furnace: smelt menu resume (shared by both paths) ──────

    def _smelt_resume(self, session, child, sub):
        """PAUSEBUTTON_HANDLERS entry for iface 270: child = 15+slot
        (which item), sub = quantity chosen client-side (0 arrives in
        no-quantity modes — treated as 1).  Both _open_smelt and
        _open_cannonball stash their item list on the session; the
        slot indexes into that list."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        items = getattr(session, "pending_smelt_items", None)
        session.pending_smelt_items = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "smeltmenu")
        if items is None:
            return
        slot = child - _ITEM_CHILD_BASE
        if not (0 <= slot < len(items)):
            return
        qty = sub if 1 <= sub <= 28 else 1

        smelt = items[slot]
        if not self._can_smelt(session, smelt):
            return
        is_cball = smelt.obj_id == self._cannonball_id
        cycle = CANNONBALL_CYCLE if is_cball else PRODUCTION_CYCLE
        self._start_task(session, _Task(
            count=qty,
            step=lambda s, b=smelt: self._smelt_step(s, b),
            anim=SEQ_SMELT,
            sound=SYNTH_SMELT,
            cycle=cycle,
            anim2=SEQ_PICKUP if is_cball else None,
            anim2_tick=4 if is_cball else 0,
            anim3=SEQ_PICKUP if is_cball else None,
            anim3_tick=CANNONBALL_CYCLE if is_cball else 0,
            guard=lambda s, b=smelt: inv_count(
                _get_inv(s), b.materials[0][0]) >= b.materials[0][1]))

    # ── furnace: the smelt loop ─────────────────────────────────

    def _can_smelt(self, session, smelt):
        if session.stats[self.STAT][0] < smelt.level:
            mes(session,
                f"You need a Smithing level of at least {smelt.level} "
                f"to smelt {smelt.name.lower()}s.")
            return False
        inv = _get_inv(session)
        if smelt.obj_id == self._cannonball_id:
            if not (inv_has(inv, self._ammo_mould_id)
                    or inv_has(inv, self._double_mould_id)):
                mes(session,
                    "You need an ammo mould to make cannonballs.")
                return False
            bars = 2 if inv_has(inv, self._double_mould_id) else 1
            if inv_count(inv, self._steel_bar_id) < bars:
                mes(session,
                    "You don't have enough steel bars.")
                return False
            return True
        for obj_id, count, name in smelt.materials:
            if inv_count(inv, obj_id) < count:
                mes(session,
                    f"You need {count} {name.lower()}"
                    f"{'s' if count > 1 else ''} to smelt "
                    f"{_aan(smelt.name.lower())}.")
                return False
        return True

    def _worn(self, session, ids):
        for entry in (getattr(session, "worn", None) or []):
            if entry is not None and entry[0] in ids:
                return True
        return False

    def _smelt_step(self, session, smelt):
        if not self._can_smelt(session, smelt):
            return False
        inv = _get_inv(session)

        # Cannonball: double mould doubles bars consumed AND output.
        if smelt.obj_id == self._cannonball_id:
            double = inv_has(inv, self._double_mould_id)
            bars = 2 if double else 1
            qty = CANNONBALL_DOUBLE_QTY if double else CANNONBALL_QTY
            inv_remove(inv, self._steel_bar_id, bars)
            inv_add(inv, self.server, smelt.obj_id, qty)
            stat_advance(session, self.STAT, smelt.xp * bars)
            mes(session, "You make some cannonballs.")
            inv_send(session, inv)
            return True

        for obj_id, count, _name in smelt.materials:
            inv_remove(inv, obj_id, count)

        # Iron: 50% bare, guaranteed with a worn ring of forging.
        # Failure still consumes the ore (live behaviour). The 140-use
        # ring breakage is deferred — see smithing_defs.
        success = True
        if smelt.name.lower().startswith("iron"):
            success = (self._worn(session, (self._ring_id,))
                       or self.rng.random() < 0.5)

        if success:
            xp = smelt.xp
            if smelt.name.lower().startswith("gold"):
                from content.items.skillcapes import is_wearing_cape
                if (self._worn(session, self._gauntlet_ids)
                        or is_wearing_cape(session, "smithing")):
                    xp = GOLD_XP_WITH_GAUNTLETS
            inv_add(inv, self.server, smelt.obj_id, 1)
            stat_advance(session, self.STAT, xp)
            first_mat = smelt.materials[0][2].lower()
            mes(session, f"You smelt the {first_mat} in the furnace.")
        else:
            mes(session, "The ore is too impure and you fail to "
                         "refine it.")
        inv_send(session, inv)
        return True
