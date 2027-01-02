import logging
from functools import partial

from api.cache.enum_type import load_enum
from api.config import refs
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.inv_plugin.item_catalogue import ItemCatalogue, examine_item
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_set_events, if_set_text, mes, run_client_script
from api.script.script_dsl import on_configured_button
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_WORN, _get_inv, get_inv, inv_send
from content.interfaces.tournament_supplies.tournament_loadout_defs import (
    CS2_LOADOUT_CATALOGUE, INV_PREVIEW, INV_SIZE, LOADOUTS, WORN_SIZE,
)

logger = logging.getLogger("rsprox.content.supplies")

ENUM_ITEMS = 1124
ENUM_BETA_EXTRA = 1906
INCLUDE_BETA_EXTRA = False
LIST_COMP = refs.components.tournament_supplies_list
PREVIEW_ITEMS = refs.components.tournament_supplies_inv
COMP_CATALOGUE_LIST = refs.components.tournament_supplies_catalogue_list
COMP_LOADOUT_APPLY = refs.components.tournament_supplies_loadout_apply
SUPPLIES = ItemCatalogue(component=LIST_COMP, quantities={1: 1, 2: 5, 3: 10},
                         allow_bulk_stacks=False, warn_on_partial=True)
WORN_SLOT_COMPS = {
    0: refs.components.tournament_supplies_slot0,
    1: refs.components.tournament_supplies_slot1,
    2: refs.components.tournament_supplies_slot2,
    3: refs.components.tournament_supplies_slot3,
    4: refs.components.tournament_supplies_slot4,
    5: refs.components.tournament_supplies_slot5,
    7: refs.components.tournament_supplies_slot7,
    9: refs.components.tournament_supplies_slot9,
    10: refs.components.tournament_supplies_slot10,
    12: refs.components.tournament_supplies_slot12,
    13: refs.components.tournament_supplies_slot13,
}


def _walk(server, enum_id, out):
    """Append the same contiguous entries the client creates."""
    loader = getattr(server, "dumps_loader", None)
    if loader is None:
        entries = load_enum(server.cache, enum_id)
    else:
        definition = loader.enums.definitions.get(enum_id)
        if definition is None:
            return
        entries = dict(definition.entries)
    key = 0
    while (obj_id := entries.get(key, -1)) >= 0:
        out.append(obj_id)
        key += 1


def _table(server):
    table = getattr(server, "_tournament_supplies_items", None)
    if table is None:
        table = []
        _walk(server, ENUM_ITEMS, table)
        if INCLUDE_BETA_EXTRA:
            _walk(server, ENUM_BETA_EXTRA, table)
        server._tournament_supplies_items = table
        logger.info("tournament supplies: %s entries from cache", len(table))
    return table


def open_supplies(session, server):
    SUPPLIES.open(session, _table(server), configure=_configure)


def _configure(session, _items):
    preview = get_inv(session, INV_PREVIEW)
    preview.clear()
    inv_send(session, preview, force_full=True)
    if_set_events(session, PREVIEW_ITEMS, 0, INV_SIZE - 1, IfEvent.Op10)
    if LOADOUTS:
        names = "|".join(loadout["name"] for loadout in LOADOUTS)
        run_client_script(session, CS2_LOADOUT_CATALOGUE, names)
        if_set_events(session, COMP_CATALOGUE_LIST, 0, len(LOADOUTS) - 1, IfEvent.Op1)


def _preview_loadout(session, view, op, sub, obj):
    if op != 1 or obj != -1 or not 0 <= sub < len(LOADOUTS):
        return False
    view.selected = sub
    loadout = LOADOUTS[sub]
    preview = get_inv(session, INV_PREVIEW)
    preview[:] = loadout["worn"] + loadout["inv"]
    inv_send(session, preview, force_full=True)
    if_set_text(session, refs.components.tournament_supplies_loadout_name, loadout["name"])
    return True


def _apply_loadout(session, view, op, sub, obj, *, server):
    if op != 1 or sub != -1 or obj not in (-1, None):
        return False
    if view.selected is None:
        mes(session, "Select a load-out first.")
        return False
    loadout = LOADOUTS[view.selected]
    worn = get_inv(session, INV_WORN)
    backpack = _get_inv(session)
    worn[:] = loadout["worn"]
    backpack[:] = loadout["inv"]
    equip_ctx = getattr(server.combat_system, "equip_ctx", None)
    if equip_ctx is not None:
        after_equipment_change(equip_ctx, session)
    else:
        inv_send(session, worn, force_full=True)
        inv_send(session, backpack, force_full=True)
    mes(session, f"Applied load-out: {loadout['name']}.")
    return True


def _examine_preview(session, view, op, sub, obj, *, server, worn_slot=None):
    if view.selected is None or op != 10:
        return False
    if worn_slot is None:
        if not 0 <= sub < INV_SIZE:
            return False
        slot = WORN_SIZE + sub
    else:
        if sub != -1 or obj != -1:
            return False
        slot = worn_slot
    entry = get_inv(session, INV_PREVIEW)[slot]
    if entry is None or (worn_slot is None and obj != entry[0]):
        return False
    examine_item(session, server, entry[0])
    return True


class TournamentSuppliesScript(PluginScript):
    def startup(self, bus, server):
        SUPPLIES.register(bus, server)
        on_configured_button(bus, COMP_CATALOGUE_LIST, _preview_loadout, dynamic=True)
        on_configured_button(bus, COMP_LOADOUT_APPLY, partial(_apply_loadout, server=server))
        on_configured_button(bus, PREVIEW_ITEMS, partial(_examine_preview, server=server), dynamic=True)
        for slot, component in WORN_SLOT_COMPS.items():
            on_configured_button(bus, component, partial(_examine_preview, worn_slot=slot, server=server))


try:
    from api.cheat.commands import command, _msg

    @command("supplies", aliases=("tournament",),
             help="Open the Tournament Supplies catalogue")
    def cmd_supplies(session, server, args):
        open_supplies(session, server)
        _msg(session, "Opened Tournament Supplies.")
except ImportError:      # pragma: no cover
    logger.warning("tournament supplies: command registry unavailable")
