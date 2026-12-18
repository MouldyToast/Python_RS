import logging

from api.config import refs
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id, on_if_buttonx_id, on_if_drag_id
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

CS2_INTERFACE_INV_INIT = refs.client_scripts.interface_inv_init

_SIDE_INV_ROWS, _SIDE_INV_COLS = 4, 7
_SIDE_INV_DRAG_SWAP = 1        # dragType 1 -> dragcomplete_swap_big
_SIDE_INV_NO_DRAG_COMPONENT = -1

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
    def startup(self, bus, server):
        from api.inv_plugin.held_op_script import move_inventory_item
        from api.inv_plugin.combat_equipment_ops import (
            handle_equip_side_click, handle_worn_click)

        combat_system = getattr(server, "combat_system", None)

        mainmodal = components.toplevel_osrs_stretch_mainmodal
        sidemodal = components.toplevel_osrs_stretch_sidemodal

        def open_equipment_stats(session, op, sub=-1, **_):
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
            inv_send(session, _get_inv(session), force_full=True)
            _update_bonuses(session, combat_system)
            logger.info(f"[{session.username}] equipment stats opened")

        def open_price_checker(session, op, sub=-1, **_):
            if_open_main_side_pair(session, IFACE_PRICECHECKER,
                                   IFACE_PRICECHECKER_SIDE)
            logger.info(f"[{session.username}] price checker opened")

        def open_deathkeep(session, op, sub=-1, **_):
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

        equip_ctx = getattr(combat_system, "equip_ctx", None)
        slot_comps = getattr(combat_system, "equipment_slot_comps", None)
        if equip_ctx is None:
            logger.warning("equipment stats: no combat system — worn "
                           "slot and side-inventory ops disabled")
            return

        for wearpos, comp in (slot_comps or {}).items():
            def on_worn(session, op, sub=-1, obj=-1, slot=wearpos):
                if sub != -1 or IFACE_EQUIPMENT not in getattr(session, "open_modal_ifaces", ()):
                    return True
                before = session.worn[slot]
                handle_worn_click(equip_ctx, session, slot, op, obj=obj)
                if op == 1 and session.worn[slot] != before:
                    _update_bonuses(session, combat_system)
                return True

            on_if_button_id(bus, *comp, on_worn)
            on_if_buttonx_id(bus, *comp, on_worn)

        def on_side_inv(session, op, sub=-1, **_):
            if handle_equip_side_click(equip_ctx, session, sub, op):
                _update_bonuses(session, combat_system)

        on_if_button_id(bus, *components.equipment_side_items,
                        on_side_inv)

        side = _packed(components.equipment_side_items)
        on_if_drag_id(bus, side, side, move_inventory_item)

        logger.info(f"equipment tab: {len(slot_comps or {})} stats-screen "
                    f"worn slots + equipment_side:items ops and drag "
                    f"registered")
