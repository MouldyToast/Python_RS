__all__ = ["SmithingPlugin"]

import logging
from dataclasses import dataclass
from functools import partial

from api.parsers.sym_resolve import resolve_sym
from api.player_output.dialogs import SkillOption, bind_make_quantity, init_make_quantity, make_quantity, skill_menu
from api.player_output.ui_api import close_modals, if_open_main_modal, mes
from api.skills.skill_plugin import SkillPlugin
from api.skills import production_task
from api.skills.recipe_definitions import item_name, positive_quantity
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_SMITHING
from api.inv_plugin.inventory_api import inv_exchange
from engine.game.inv import _get_inv, inv_count, inv_has
from content.skills.smithing.smithing_defs import (
    ANVILS, BAR_ORDER, ENUM_BARS, ENUM_LEVEL, ENUM_QTY, FURNACES,
    GOLD_XP_WITH_GAUNTLETS, GOLDSMITH_GAUNTLETS, GRID, HAMMERS,
    RING_OF_FORGING, SEQ_PICKUP, SEQ_SMELT, SEQ_SMITH,
    SMELTABLE, SMITH_XP, SMITHING_IFACE, SYNTH_SMELT, SYNTH_SMITH,
    VARBIT_SMITHING_BAR_TYPE, CANNONBALL_DOUBLE_QTY, CANNONBALL_QTY,
    CANNONBALL_CYCLE, CANNONBALL_LEVEL, CANNONBALL_XP, CANNONBALL,
    AMMO_MOULD, DOUBLE_AMMO_MOULD)

logger = logging.getLogger("rsprox.skills")

MODE_SMELT = 13                 # enum_1809 op text "Smelt"; quantity
                                # row on (enum_5178 default true),
                                # free X on (enum_1810 default true)

# ════════════════════════════════════════════════════════════════
# Production loop — one timed make-X run per session, 5-tick cycle.
# ════════════════════════════════════════════════════════════════
PRODUCTION_CYCLE = 5            # ticks per item — live anvil/furnace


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

    # ── registration ────────────────────────────────────────────

    def _resolve_nodes(self, server):
        """Anvil/furnace table plus all the smith/smelt data.

        Everything resolves HERE, once, loudly — a missing sym or a
        product absent from the cache enums is a startup error naming
        the sym, never a silent wrong item at click time (same
        discipline as the gathering drivers)."""
        nodes = {}
        for kind, symbols in (("anvil", ANVILS), ("furnace", FURNACES)):
            for sym in symbols:
                loc_id = resolve_sym("loc", sym)
                if loc_id in nodes:
                    raise ValueError(f"SmithingPlugin: duplicate loc {loc_id} for {sym!r}")
                nodes[loc_id] = kind

        self._resolve_data(server)
        return nodes

    def _resolve_data(self, server):
        enums = server.dumps_loader.enums

        def product_value(enum_id, symbol):
            try:
                value = int(enums[enum_id]["str_values"][symbol])
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"Smithing enum {enum_id}: missing or invalid {symbol}") from error
            if enum_id == ENUM_LEVEL:
                # Bronze dagger and axe are encoded as level zero in cache 2796.
                if value < 0:
                    raise ValueError(f"Smithing enum {enum_id}: negative level for {symbol}")
                return max(1, value)
            return positive_quantity(value, f"Smithing enum {enum_id}: {symbol}")

        for index, bar_sym in BAR_ORDER.items():
            bar_id = resolve_sym("obj", bar_sym)
            bar_name = item_name(server, bar_id)
            products = {}
            for child, prod_sym in GRID[bar_sym].items():
                pid = resolve_sym("obj", prod_sym)
                products[child] = _Product(
                    obj_id=pid,
                    name=item_name(server, pid),
                    level=product_value(ENUM_LEVEL, prod_sym),
                    bars=product_value(ENUM_BARS, prod_sym),
                    qty=product_value(ENUM_QTY, prod_sym))
                self._product_children.add(child)
            self._bars[index] = _Bar(
                index=index,
                obj_id=bar_id,
                metal=bar_name.lower().replace(" bar", ""),
                xp=SMITH_XP[bar_sym],
                min_level=min(p.level for p in products.values()),
                products=products)

        for bar_sym, level, xp, mats in SMELTABLE:
            bar_id = resolve_sym("obj", bar_sym)
            if not mats:
                raise ValueError(f"Smelting {bar_sym} requires materials")
            resolved_mats = []
            for mat_sym, count in mats:
                mid = resolve_sym("obj", mat_sym)
                positive_quantity(count, f"Smelting {bar_sym} cost for {mat_sym}")
                resolved_mats.append((mid, count, item_name(server, mid)))
            self._smelt.append(_Smelt(
                obj_id=bar_id,
                name=item_name(server, bar_id),
                level=level, xp=xp,
                materials=tuple(resolved_mats)))

        self._hammer_ids = frozenset(
            resolve_sym("obj", s) for s in HAMMERS)
        self._ring_id = resolve_sym("obj", RING_OF_FORGING)
        self._gauntlet_ids = frozenset(
            (resolve_sym("obj", GOLDSMITH_GAUNTLETS),))

        # Cannonball: resolved here, routed in dispatch, never in _smelt.
        self._cannonball_id = resolve_sym("obj", CANNONBALL)
        self._ammo_mould_id = resolve_sym("obj", AMMO_MOULD)
        self._double_mould_id = resolve_sym("obj", DOUBLE_AMMO_MOULD)
        self._steel_bar_id = resolve_sym("obj", "steel_bar")
        for tool in (*self._hammer_ids, self._ring_id, *self._gauntlet_ids,
                     self._ammo_mould_id, self._double_mould_id):
            item_name(server, tool)
        positive_quantity(CANNONBALL_QTY, CANNONBALL)
        positive_quantity(CANNONBALL_DOUBLE_QTY, f"{CANNONBALL} double mould")
        steel_name = item_name(server, self._steel_bar_id)
        self._cannonball_smelt = _Smelt(
            obj_id=self._cannonball_id,
            name=item_name(server, self._cannonball_id),
            level=CANNONBALL_LEVEL, xp=CANNONBALL_XP,
            materials=((self._steel_bar_id, 1, steel_name),))

        # Reverse lookup: bar obj_id → _Bar, for use-bar-on-anvil.
        self._bar_by_obj = {b.obj_id: b for b in self._bars.values()}

    def _register_hooks(self, bus, server):
        from api.parsers.component_names import COMPONENT_EVENTS
        from api.player_output.interfaces import IfEvent
        from api.script.script_dsl import on_main_button

        # Loc routing through the registry — one shared handler per
        # (op, verb), routed by type id, same as Mining/Woodcutting.
        # Furnaces carry Smelt on op2 (verified across all 19
        # registered locs); anvils carry Smith on op1.
        self.registry.bind_verb(bus, "loc", 1, "Smith", self)
        self.registry.bind_verb(bus, "loc", 2, "Smelt", self)

        for child in range(3, 39):
            COMPONENT_EVENTS[(SMITHING_IFACE, child)] = (-1, -1, IfEvent.Op1)

        bind_make_quantity(bus, "smithing")
        for child in sorted(self._product_children):
            on_main_button(bus, SMITHING_IFACE, child, partial(self._smith_product, child=child))

        production_task.bind(bus, "smithing_task")

        # Use-item-on-anvil (OPLOCt): if the item is a bar, force that
        # bar type and open the smithing interface — same as OSRS.
        from api.script.script_dsl import on_op_loc_u
        for loc_id, kind in self._nodes.items():
            if kind == "anvil":
                on_op_loc_u(bus, loc_id, self._handle_bar_on_anvil)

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

        self._show_anvil(session, bar)

    def _show_anvil(self, session, bar):
        session.varps.set_varbit(VARBIT_SMITHING_BAR_TYPE, bar.index)
        init_make_quantity(session)
        if_open_main_modal(session, SMITHING_IFACE)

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

        self._show_anvil(session, pick)

    def _smith_product(self, session, child):
        bar = self._bars.get(
            session.varps.get_varbit(VARBIT_SMITHING_BAR_TYPE))
        if bar is None:
            return
        product = bar.products.get(child)
        if product is None:
            return

        close_modals(session)
        if not self._can_smith(session, bar, product):
            return
        production_task.start(
            session, "smithing_task", count=make_quantity(session),
            step=lambda player: self._smith_step(player, bar, product),
            cycle=PRODUCTION_CYCLE, anim=SEQ_SMITH, sound=SYNTH_SMITH,
            guard=lambda player: inv_count(_get_inv(player), bar.obj_id) >= product.bars,
        )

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
        if not self._can_smith(session, bar, product):
            return False
        costs = [(bar.obj_id, product.bars)]
        if not inv_exchange(session, self.server, costs, [(product.obj_id, product.qty)]):
            mes(session, "You need some more free inventory space to do this.")
            return False
        stat_advance(session, self.STAT, product.bars * bar.xp)
        mes(session, f"You hammer the {bar.metal} to make "
                     f"{_aan(product.name.lower())}.")
        return True

    def _open_smelt(self, session):
        skill_menu(
            session,
            title="What would you like to smelt?",
            mode=MODE_SMELT,
            options=[
                SkillOption(item_id=item.obj_id, label=item.name, recipe=item)
                for item in self._smelt
            ],
            on_select=self._start_smelt,
        )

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
        smelt = self._cannonball_smelt
        skill_menu(
            session,
            title="How many bars would you like to smith?",
            mode=MODE_SMELT,
            options=[SkillOption(item_id=smelt.obj_id, label=smelt.name, recipe=smelt)],
            on_select=self._start_smelt,
        )

    def _start_smelt(self, session, smelt, qty):
        if not self._can_smelt(session, smelt):
            return
        is_cball = smelt.obj_id == self._cannonball_id
        cycle = CANNONBALL_CYCLE if is_cball else PRODUCTION_CYCLE
        production_task.start(session, "smithing_task",
            count=qty,
            step=lambda player: self._smelt_step(player, smelt),
            anim=SEQ_SMELT,
            sound=SYNTH_SMELT,
            cycle=cycle,
            animations=((4, SEQ_PICKUP), (CANNONBALL_CYCLE, SEQ_PICKUP)) if is_cball else (),
            guard=lambda player: inv_count(
                _get_inv(player), smelt.materials[0][0]) >= smelt.materials[0][1])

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
            if not inv_exchange(session, self.server, [(self._steel_bar_id, bars)], [(smelt.obj_id, qty)]):
                mes(session, "You need some more free inventory space to do this.")
                return False
            stat_advance(session, self.STAT, smelt.xp * bars)
            mes(session, "You make some cannonballs.")
            return True

        success = (not smelt.name.lower().startswith("iron")
                   or self._worn(session, (self._ring_id,)) or self.rng.random() < 0.5)
        costs = [(obj, count) for obj, count, _ in smelt.materials]
        outputs = [(smelt.obj_id, 1)] if success else []
        if not inv_exchange(session, self.server, costs, outputs):
            return False
        if success:
            xp = smelt.xp
            if smelt.name.lower().startswith("gold"):
                from content.items.skillcapes import is_wearing_cape
                if (self._worn(session, self._gauntlet_ids)
                        or is_wearing_cape(session, "smithing")):
                    xp = GOLD_XP_WITH_GAUNTLETS
            stat_advance(session, self.STAT, xp)
            first_mat = smelt.materials[0][2].lower()
            mes(session, f"You smelt the {first_mat} in the furnace.")
        else:
            mes(session, "The ore is too impure and you fail to "
                         "refine it.")
        return True
