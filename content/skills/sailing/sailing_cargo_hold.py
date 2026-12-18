import logging
from functools import partial

from api.config import refs
from api.script.script_dsl import on_if_button_id, on_inventory_button, on_modal_button
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.output import _flush_varps, _synth_sound
from api.player_output.ui_api import (
    if_open_main_side_pair, if_set_events, if_set_text,
    mes, run_client_script, count_dialog,
)
from api.sailing.cargo import (
    COURIER_CARGO_CATEGORY, SALVAGE_CATEGORY, active_cargo_capacity, cargo_inventory_id, fitted_cargo_hold,
)
from api.sailing.charting_tables import ChartToolSlot
from engine.game.inv import (
    get_inv, _get_inv, inv_add,
    inv_send,
)
from engine.game.item import item_meta, item_stack

logger = logging.getLogger("rsprox.sailing.cargo_hold")


IF_CARGOHOLD      = refs.interfaces.sailing_boat_cargohold
IF_CARGOHOLD_SIDE = refs.interfaces.sailing_boat_cargohold_side

COMP_ITEMS          = refs.components.sailing_boat_cargohold_items
COMP_TOOLS          = refs.components.sailing_boat_cargohold_tools
COMP_CAPACITY       = refs.components.sailing_boat_cargohold_capacity
COMP_TOGGLE_STACKS  = refs.components.sailing_boat_cargohold_toggle_stacks
COMP_FRAME          = refs.components.sailing_boat_cargohold_frame

COMP_SIDE_DISMISS   = refs.components.sailing_boat_cargohold_side_dismiss

COMP_DEPOSITALL_CARGO     = refs.components.sailing_boat_cargohold_depositall_cargo
COMP_DEPOSITALL_SALVAGE   = refs.components.sailing_boat_cargohold_depositall_salvage
COMP_DEPOSITALL_INVENTORY = refs.components.sailing_boat_cargohold_depositall_inventory

_DEPOSIT_ALL_BUTTONS = {
    COMP_DEPOSITALL_INVENTORY[1]: None,
    COMP_DEPOSITALL_SALVAGE[1]: SALVAGE_CATEGORY,
    COMP_DEPOSITALL_CARGO[1]: COURIER_CARGO_CATEGORY,
}
_NOTHING_TO_DEPOSIT = {
    None: "You have nothing suitable to deposit.",
    SALVAGE_CATEGORY: "You have no salvage to deposit.",
    COURIER_CARGO_CATEGORY: "You have no cargo to deposit.",
}


QUANTITY_BUTTONS = {
    20: 0,
    21: 1,
    22: 4,
    23: 3,
    24: 2,
}

COMP_SIDE_ITEMS = refs.components.sailing_boat_cargohold_side_items

VARBIT_DEPOSITBOX_MODE    = refs.varbits.depositbox_mode
VARBIT_DRAW_STACKED       = refs.varbits.cargo_hold_draw_stacked
VARBIT_AMMO_UPDATE        = refs.varbits.sailing_sidepanel_ammo_needs_update
VARBIT_WARNING_DISMISSED  = refs.varbits.sailing_boat_cargohold_warning_dismissed

VARP_CARGOHOLD_INV = refs.varps.sailing_boat_cargohold_inv

VARP_SIDE_WHITELIST = refs.varps.sailing_boat_cargohold_side_whitelist

SYNTH_OPEN         = 10907
SYNTH_DEPOSIT_ALL  = 10905
SYNTH_DEPOSIT_FAIL = 2277
SYNTH_TOOL_COLLECT = 2582

CS2_MAINMODAL_BG = refs.client_scripts.toplevel_mainmodal_background
CS2_STEELBORDER  = refs.client_scripts.steelborder

_MODE_COUNTS = {0: 1, 1: 5, 4: 10}
MODE_X   = 3
MODE_ALL = 2

_TOOL_TEXT = {
    ChartToolSlot.LOG: "your captain's log",
    ChartToolSlot.SPYGLASS: "a spyglass",
    ChartToolSlot.DIVING_GEAR: "some diving gear",
}


def _ops(*nums):
    mask = 0
    for n in nums:
        mask |= getattr(IfEvent, f"Op{n}")
    return mask


HOLD_MODAL = (IF_CARGOHOLD, IF_CARGOHOLD_SIDE)
HOLD_EVENTS = _ops(1, 2, 3, 4, 5, 6, 10)
SIDE_EVENTS = HOLD_EVENTS | IfEvent.Depth1 | IfEvent.DragTarget


def _resolve_count(session, op, available):
    mode = (session.varps.get_varbit(VARBIT_DEPOSITBOX_MODE) if op == 1 else
            {2: 0, 3: 1, 4: 4, 5: MODE_X, 6: MODE_ALL}.get(op))
    if mode is None:
        return 0, False
    if mode == MODE_ALL:
        return available, False
    if mode == MODE_X:
        return 0, True
    return min(_MODE_COUNTS.get(mode, 1), available), False


def _refresh_side_whitelist(session, server, backpack):
    mask = server.sailing_content.cargo_whitelist.side_mask(backpack, server.obj_types)
    session.varps.set_varp(VARP_SIDE_WHITELIST, mask)
    _flush_varps(session)


def open_cargo_hold(session, server):
    cargo = get_inv(session, cargo_inventory_id(session))
    backpack = _get_inv(session)

    session.varps.set_varp(VARP_CARGOHOLD_INV, cargo.inv_id)
    _refresh_side_whitelist(session, server, backpack)

    inv_send(session, cargo, force_full=True, other=True)

    _synth_sound(session, SYNTH_OPEN)

    if_open_main_side_pair(session, IF_CARGOHOLD, IF_CARGOHOLD_SIDE)

    if_set_events(session, COMP_ITEMS, 0, cargo.size - 1, HOLD_EVENTS)
    if_set_events(session, COMP_SIDE_ITEMS, 0, backpack.size - 1, SIDE_EVENTS)
    if_set_events(session, COMP_TOOLS, 0, 4, _ops(1))

    if_set_events(session, COMP_SIDE_DISMISS, 0, 0, _ops(1))

    cap = active_cargo_capacity(session, server)
    if_set_text(session, COMP_CAPACITY, str(cap))

    boat_name = getattr(session, "sailing_boat_name", "Cargo Hold")
    title = f"Cargo Hold: {boat_name}"
    run_client_script(session, CS2_STEELBORDER,
                      pack_combined(*COMP_FRAME), title)

    logger.info(f"[{session.username}] cargo hold opened "
                f"({cargo.occupied_space()}/{cap})")


def _on_deposit_all_inventory(session, server, *, category=None):
    backpack = _get_inv(session)
    cargo = get_inv(session, cargo_inventory_id(session))
    cap = active_cargo_capacity(session, server)

    eligible = {}
    for slot, entry in enumerate(backpack):
        if entry is not None and entry[1] > 0:
            if server.sailing_content.cargo_whitelist.allows(entry[0], server.obj_types, category=category):
                eligible.setdefault(entry[0], []).append(slot)

    if not eligible:
        mes(session, _NOTHING_TO_DEPOSIT[category])
        _synth_sound(session, SYNTH_DEPOSIT_FAIL)
        _ping_ammo_update(session)
        return

    deposited = 0
    for obj_id, slots in eligible.items():
        stored = wanted = 0
        for slot in slots:
            entry = backpack[slot]
            count, meta = entry[1], item_meta(entry)
            wanted += count
            added = inv_add(cargo, server, obj_id, count, meta=meta, slot_limit=cap)
            if added > 0:
                backpack[slot] = item_stack(obj_id, count - added, meta) if added < count else None
                stored += added
        deposited += stored
        if stored < wanted:
            mes(session, "Your cargo hold is full.")
        if stored == 0:
            break

    _synth_sound(session, SYNTH_DEPOSIT_ALL)
    inv_send(session, backpack)
    inv_send(session, cargo, other=True)
    _refresh_side_whitelist(session, server, backpack)
    _ping_ammo_update(session)

    logger.debug(f"[{session.username}] deposit-all inventory: "
                 f"{deposited} items")


def _ping_ammo_update(session):
    session.varps.set_varbit(VARBIT_AMMO_UPDATE, 1)
    session.varps.set_varbit(VARBIT_AMMO_UPDATE, 0)


def _on_toggle_stacks(session, **_):
    cur = session.varps.get_varbit(VARBIT_DRAW_STACKED)
    session.varps.set_varbit(VARBIT_DRAW_STACKED, 1 - cur)


def _on_dismiss_warning(session):
    session.varps.set_varbit(VARBIT_WARNING_DISMISSED, 1)
    _flush_varps(session)


def _on_tool_op(session, server, sub=-1, **_):
    text = _TOOL_TEXT.get(sub)
    if text is None:
        return
    tool = server.sailing_content.charting.tools_by_slot[sub]
    backpack = _get_inv(session)

    if backpack.free_space() < len(tool.items):
        mes(session, "You don't have enough inventory space.")
        return

    for obj_id in tool.items:
        inv_add(backpack, server, obj_id, 1)

    mes(session, f"You collect {text} from the tools compartment.")
    inv_send(session, backpack)
    _refresh_side_whitelist(session, server, backpack)
    _synth_sound(session, SYNTH_TOOL_COLLECT)

    logger.debug(f"[{session.username}] tool collected: sub={sub} "
                 f"items={tool.items}")


def _cargo_inventory(session):
    return get_inv(session, cargo_inventory_id(session))


def _cargo_item_op(session, server, op, sub, *, withdraw):
    if not _hold_is_open(session):
        return False
    cargo = _cargo_inventory(session)
    source = cargo if withdraw else _get_inv(session)
    obj, held = source[sub]
    if op == 10:
        item = server.entity_defs.objs.get(obj)
        mes(session, (item.raw.get("desc") if item else None) or "It's an item.")
        return
    if withdraw and obj in server.sailing_content.port_tasks.cargo_item_ids:
        if op != 1:
            return False
        from content.skills.sailing.sailing_tasks import withdraw_cargo_to_worn
        withdraw_cargo_to_worn(session, server, sub, obj)
        return
    if not withdraw and not server.sailing_content.cargo_whitelist.allows(obj, server.obj_types):
        mes(session, "The cargo hold cannot store that item.")
        return False

    transfer = partial(_transfer, session, server, sub, withdraw=withdraw)
    count, needs_prompt = _resolve_count(session, op, held)
    if not needs_prompt:
        if count > 0:
            transfer(count)
        return

    boat = session.sailing_boat

    def submit(amount):
        if (amount > 0 and _hold_is_open(session) and session.sailing_boat is boat
                and _cargo_inventory(session) is cargo):
            transfer(amount)

    action = "withdraw" if withdraw else "deposit"
    count_dialog(session, f"How many would you like to {action}?", submit)


def _transfer(session, server, slot, count, *, withdraw):
    backpack = _get_inv(session)
    cargo = _cargo_inventory(session)
    source, target = (cargo, backpack) if withdraw else (backpack, cargo)
    limit = None if withdraw else active_cargo_capacity(session, server)
    entry = source[slot]
    obj, available = entry
    meta = item_meta(entry)
    moved = inv_add(target, server, obj, min(count, available), meta=meta, slot_limit=limit)
    if not moved:
        mes(session, "You don't have enough inventory space." if withdraw else "Your cargo hold is full.")
        return
    source[slot] = item_stack(obj, available - moved, meta) if moved < available else None
    inv_send(session, source, other=withdraw)
    inv_send(session, target, other=not withdraw)
    _refresh_side_whitelist(session, server, backpack)


def _on_hold_loc(session, dispatcher, info, server, *, operation, **_):
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or region is None or not region.contains(info["x"], info["z"]):
        return
    if not region.contains(session.cur_x, session.cur_z):
        return
    if dispatcher is not None:
        from api.sailing.boat_scene import hotspot_loc

        boat_type = session.sailing_boat_type
        fitted = fitted_cargo_hold(server.sailing_content.facilities, session.varps, boat_type.key,
                                   session.sailing_data_slot)
        if fitted is None:
            return
        loc = hotspot_loc(region, boat_type, *fitted)
        if ((info["x"], info["z"], session.cur_level) != (loc.x, loc.z, loc.level)
                or info.get("base_id", info["id"]) != loc.loc_id
                or dispatcher._resolve_multiloc(session, loc.loc_id) != info["id"]):
            return

    from content.skills.sailing.sailing_task_defs import VB_CARRYING_CARGO
    carrying = session.varps.get_varbit(VB_CARRYING_CARGO) == 1
    if operation == "Deposit-all":
        _on_deposit_all_inventory(session, server)
    elif operation == "Deposit-held" and carrying:
        from content.skills.sailing.sailing_tasks import deposit_carried_cargo
        deposit_carried_cargo(session, server)
    elif operation == "Open" and not carrying:
        open_cargo_hold(session, server)


def _hold_is_open(session):
    return (getattr(session, "sailing_boat", None) is not None
            and tuple(getattr(session, "open_modal_ifaces", ())) == HOLD_MODAL
            and session.varps.get_varp(VARP_CARGOHOLD_INV) == cargo_inventory_id(session))


def register_cargo_hold(bus, server):
    for loc_id in sorted(server.sailing_content.cargo_hold_loc_ids):
        for op, operation in server.loc_world.loc_types[loc_id]["ops"].items():
            if operation in ("Open", "Deposit-held", "Deposit-all"):
                bus.subscribe(f"loc_op{op}", loc_id,
                              partial(_on_hold_loc, server=server, operation=operation))

    def resync(session, source, op, slot):
        if _hold_is_open(session) and 0 <= slot < source.size:
            inv_send(session, source, other=source is _cargo_inventory(session))

    def quantity(session, op, child):
        if _hold_is_open(session):
            session.varps.set_varbit(VARBIT_DEPOSITBOX_MODE, QUANTITY_BUTTONS[child])
        else:
            return False

    def deposit_all(session, op, category):
        if not _hold_is_open(session):
            return False
        _on_deposit_all_inventory(session, server, category=category)

    def dismiss(session, op, sub):
        if op == 1 and sub == 0 and _hold_is_open(session):
            _on_dismiss_warning(session)

    def tool(session, op, sub):
        if op == 1 and _hold_is_open(session):
            _on_tool_op(session, server, sub)

    for child in QUANTITY_BUTTONS:
        on_modal_button(bus, (IF_CARGOHOLD, child), HOLD_MODAL, partial(quantity, child=child))
    for child, category in _DEPOSIT_ALL_BUTTONS.items():
        on_modal_button(bus, (IF_CARGOHOLD, child), HOLD_MODAL, partial(deposit_all, category=category))

    on_modal_button(bus, COMP_TOGGLE_STACKS, HOLD_MODAL, lambda session, op: _on_toggle_stacks(session))
    on_if_button_id(bus, *COMP_TOOLS, tool)
    on_inventory_button(bus, COMP_SIDE_ITEMS, HOLD_MODAL, _get_inv, SIDE_EVENTS,
                        partial(_cargo_item_op, server=server, withdraw=False), resync=resync)
    on_inventory_button(bus, COMP_ITEMS, HOLD_MODAL, _cargo_inventory, HOLD_EVENTS,
                        partial(_cargo_item_op, server=server, withdraw=True), resync=resync)
    on_if_button_id(bus, *COMP_SIDE_DISMISS, dismiss)

    logger.info(f"Sailing cargo hold: {len(server.sailing_content.cargo_hold_loc_ids)} loc IDs / "
                f"quantity / deposit-all / toggle / tools / deposit / "
                f"withdraw registered")
