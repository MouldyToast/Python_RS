"""
content/interfaces/equipment_tab.py — equipment stats, price checker,
items-kept-on-death, call-follower.

Phase 4 of the event-bus migration. Ported verbatim from
tab_content._install_equipment(), with one deliberate change:
live bonuses now come from server.combat_system (captured at plugin
startup) instead of the combat.SYSTEM module global — this was
SYSTEM's last consumer, so the global is retired in the same patch.

OpenRune equivalent: content/interfaces/equipment/
(EquipmentTabScript, stats/EquipmentStats, death/ItemsKeptOnDeath,
prices/GuidePrice).

CS2 917  = toplevel_mainmodal_background(colour, transparency)
CS2 2524 = toplevel_mainmodal_open(colour, transparency)
Equipment stats: main 84 → mainmodal (161:16), side 85 → sidemodal
(161:74), both Modal subs — OpenRune ifOpenMainSidePair. Bonus texts
are server-set (rsmod updateBonuses) — the .if3 defaults are
placeholders.
"""

import logging

from api.config import refs
from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_if_button_id, on_if_drag_id
from api.player_output.ui_api import _set_text
from api.config.refs import components
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import (
    if_open_main_modal, if_open_main_side_pair, if_set_events, mes,
    run_client_script,
)
from engine.game.inv import (
    INV_CAPACITY, INV_INVENTORY, _get_inv, inv_send,
)

logger = logging.getLogger("rsprox.tabs")

IFACE_EQUIPMENT, IFACE_EQUIPMENT_SIDE = 84, 85
IFACE_PRICECHECKER, IFACE_PRICECHECKER_SIDE = 464, 233
IFACE_DEATHKEEP = refs.interfaces.deathkeep

# CS2 149 interface_inv_init(component, inv, rows, cols, dragType,
# dragComponent, op1..op5) — builds the cc children for an inventory
# grid on an arbitrary component AND installs the if_setoninvtransmit
# hook that keeps it redrawn on every UPDATE_INV_FULL. Without it
# equipment_side:items stays the empty layer it is in the .if3.
# rsmod: ClientScripts.interfaceInvInit.
CS2_INTERFACE_INV_INIT = refs.client_scripts.interface_inv_init

# rsmod EquipmentStats.openStats passes objRowCount=4, objColCount=7.
# In the cache proc (153 interface_inv_update_big) the first is the
# items-per-row divisor and the second the row count — 4x7 = 28 slots.
_SIDE_INV_ROWS, _SIDE_INV_COLS = 4, 7
_SIDE_INV_DRAG_SWAP = 1        # dragType 1 -> dragcomplete_swap_big
_SIDE_INV_NO_DRAG_COMPONENT = -1

# ifSetEvents(equipment_side:items, inv.indices, Op1, Op10, Depth1,
# DragTarget) — verbatim from EquipmentStats.openStats. op1 is the
# "Equip" label passed to CS2 149; op10 is the hardcoded Examine.
_SIDE_INV_EVENTS = (IfEvent.Op1 | IfEvent.Op10 | IfEvent.Depth1
                    | IfEvent.DragTarget)


def _packed(comp):
    """(interface << 16) | child — the CS2 component argument form."""
    return (comp[0] << 16) | comp[1]

# (component, fallback text). Keyed by Comp so it joins directly against
# combat_equipment_ops.equipment_bonus_texts() with no name string.
_EQUIP_BONUS_TEXTS = [
    (components.equipment_stabatt, "Stab: +0"),
    (components.equipment_slashatt, "Slash: +0"),
    (components.equipment_crushatt, "Crush: +0"),
    (components.equipment_magicatt, "Magic: +0"),
    (components.equipment_rangeatt, "Range: +0"),
    (components.equipment_attackspeedbase, "Base: 2.4s"),
    (components.equipment_attackspeedactual, "Actual: 2.4s"),
    (components.equipment_stabdef, "Stab: +0"),
    (components.equipment_slashdef, "Slash: +0"),
    (components.equipment_crushdef, "Crush: +0"),
    (components.equipment_magicdef, "Range: +0"),   # rsmod maps def_range → magicdef
    (components.equipment_rangedef, "Magic: +0"),   # and def_magic → rangedef
    (components.equipment_meleestrength, "Melee STR: +0"),
    (components.equipment_rangestrength, "Ranged STR: +0"),
    (components.equipment_magicdamage, "Magic DMG: +0.0%"),
    (components.equipment_prayer, "Prayer: +0"),
    (components.equipment_typemultiplier, "Undead: +0%"),
    (components.equipment_slayermultiplier, "Slayer: +0%"),
]


def _update_bonuses(session, combat_system):
    """rsmod EquipmentStats.updateBonuses — rerun after every equip or
    unequip made from this screen, not just on open. Live values come
    from the combat system; the static placeholders remain the
    fallback when combat isn't installed."""
    live = {}
    try:
        if (combat_system is not None
                and getattr(session, "worn", None) is not None):
            live = combat_system.equipment_bonus_texts(session)
    except Exception as exc:
        logger.warning(f"equipment stats: live bonuses failed: {exc}")
    for comp, fallback in _EQUIP_BONUS_TEXTS:
        _set_text(session, comp, live.get(comp, fallback))


class EquipmentTabPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        from api.inv_plugin.combat_equipment_ops import handle_equip_side_click

        combat_system = getattr(server, "combat_system", None)

        mainmodal = components.toplevel_osrs_stretch_mainmodal
        sidemodal = components.toplevel_osrs_stretch_sidemodal

        def open_equipment_stats(session, op, sub=-1, **_):
            # rsmod EquipmentStats.openStats, in order:
            #   ifOpenMainSidePair -> interfaceInvInit -> ifSetEvents
            #   -> updateBonuses.
            # invTransmit is folded in AFTER the init rather than
            # before: our UPDATE_INV_FULL goes out immediately (not
            # queued to end-of-cycle like rsmod's), so sending it last
            # is what fires the freshly-installed if_setoninvtransmit
            # hook on equipment_side:items.
            if_open_main_side_pair(session, IFACE_EQUIPMENT,
                                   IFACE_EQUIPMENT_SIDE)
            run_client_script(session, CS2_INTERFACE_INV_INIT,
                              _packed(components.equipment_side_items),
                              INV_INVENTORY,
                              _SIDE_INV_ROWS, _SIDE_INV_COLS,
                              _SIDE_INV_DRAG_SWAP,
                              _SIDE_INV_NO_DRAG_COMPONENT,
                              "Equip", "", "", "", "")
            if_set_events(session, components.equipment_side_items,
                          0, INV_CAPACITY - 1, _SIDE_INV_EVENTS)
            # FULL transmit of inv 93, forced: CS2 149 has just
            # installed an if_setoninvtransmit hook on
            # equipment_side:items, and firing it is what keeps the
            # grid in sync from here on. Nothing is modified at open
            # time, so without force_full this takes inv_send's
            # "resync path" branch — same packet, but it logs a DEBUG
            # line meant for bank resends rather than this.
            inv_send(session, _get_inv(session), force_full=True)
            _update_bonuses(session, combat_system)
            logger.info(f"[{session.username}] equipment stats opened")

        def open_price_checker(session, op, sub=-1, **_):
            if_open_main_side_pair(session, IFACE_PRICECHECKER,
                                   IFACE_PRICECHECKER_SIDE)
            logger.info(f"[{session.username}] price checker opened")

        def open_deathkeep(session, op, sub=-1, **_):
            # rsmod ifOpenMainModal(deathkeep 4) = CS2 2524 + modal
            # open. Full official flow also runs a deathkeep-init CS2
            # with the risk values — skipped here, the page opens
            # with defaults.
            if_open_main_modal(session, IFACE_DEATHKEEP)
            logger.info(f"[{session.username}] items kept on death opened")

        def call_follower(session, op, sub=-1, **_):
            mes(session, "You do not have a follower.")

        if mainmodal and sidemodal:
            for comp, fn in ((components.wornitems_equipment, open_equipment_stats),
                             (components.wornitems_pricechecker, open_price_checker),
                             (components.wornitems_deathkeep, open_deathkeep),
                             (components.wornitems_call_follower, call_follower)):
                on_if_button_id(bus, *comp, fn)

        # ── equipment (84) worn slots + equipment_side (85:0) inv ────
        # rsmod EquipmentStats.startup:
        #   for ((slot, component) in enum equipment_stats_to_slots_map)
        #       onIfModalButton(component) { opWornMain(slot, it.op) }
        #   onIfModalButton(equipment_stats_side_inv)
        #       { opHeldSide(it.comsub, it.op) }
        # These are DISTINCT from the wornitems (387) registrations in
        # api/inv_plugin/worn_op_script.py — different components, same ops.
        equip_ctx = getattr(combat_system, "equip_ctx", None)
        slot_comps = getattr(combat_system, "equipment_slot_comps", None)
        if equip_ctx is None:
            logger.warning("equipment stats: no combat system — worn "
                           "slot and side-inventory ops disabled")
            return

        def _make_worn_handler(wearpos):
            def on_worn(session, op, sub=-1, _wp=wearpos, **_):
                before = (session.worn[_wp]
                          if _wp < len(session.worn) else None)
                if op == 10:
                    server.worn_interactions.examine(session, session.worn, _wp)
                else:
                    server.worn_interactions.interact(session, session.worn, _wp, op)
                # rsmod: cheap "was it unequipped" check on op1 only.
                after = (session.worn[_wp]
                         if _wp < len(session.worn) else None)
                if op == 1 and after != before:
                    _update_bonuses(session, combat_system)
            return on_worn

        for wearpos, comp in (slot_comps or {}).items():
            on_if_button_id(bus, comp[0], comp[1],
                            _make_worn_handler(wearpos))

        def on_side_inv(session, op, sub=-1, **_):
            if handle_equip_side_click(equip_ctx, session, sub, op):
                _update_bonuses(session, combat_system)

        on_if_button_id(bus, *components.equipment_side_items,
                        on_side_inv)

        # rsmod EquipmentStats.startup:
        #   onIfModalDrag(equipment_stats_side_inv) { dragHeldButton(it) }
        #   -> invMoveToSlot(inv, inv, fromSlot, intoSlot)
        # Swap, not insert: CS2 149 was given dragType 1, which binds
        # interface_inv_dragcomplete_swap_big (dragType 2 would be
        # shuffle). Same semantics as the inventory:items fallback in
        # PlayerInputProcess._handle_if_buttond — inv 93 has no insert
        # mode. Worn set is untouched, so no updateBonuses.
        def on_side_drag(session, sel_sub=-1, tgt_sub=-1, **_):
            inv = _get_inv(session)
            if not (0 <= sel_sub < len(inv)
                    and 0 <= tgt_sub < len(inv)) or sel_sub == tgt_sub:
                return
            inv[sel_sub], inv[tgt_sub] = inv[tgt_sub], inv[sel_sub]
            inv_send(session, inv)
            logger.debug(f"[{session.username}] equipment_side drag: "
                         f"slot {sel_sub} <-> {tgt_sub}")

        _side_packed = _packed(components.equipment_side_items)
        on_if_drag_id(bus, _side_packed, _side_packed, on_side_drag)

        logger.info(f"equipment tab: {len(slot_comps or {})} stats-screen "
                    f"worn slots + equipment_side:items ops and drag "
                    f"registered")