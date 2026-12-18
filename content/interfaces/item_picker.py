import logging
import math

from api.config import refs
from api.inv_plugin.item_catalogue import ItemCatalogue
from api.player_output.ui_api import if_set_hide, interface_inv_init, mes, shop_main_init
from engine.events.event_bus import PluginScript
from engine.game.inv import Inv, inv_send

logger = logging.getLogger("rsprox.content.itempicker")

CANVAS = refs.components.shopmain_items
PICKER_INV = 620
COLS = 8
MAX_RESULTS = 500
OP_LABELS = ("Spawn", "Spawn-5", "Spawn-10", "Spawn-X", "Spawn-100")
PICKER = ItemCatalogue(component=CANVAS, quantities={1: 1, 2: 5, 3: 10, 5: 100})


def _search(server, query):
    """Objs whose name contains `query`: exact, then prefix, then
    substring, with id breaking ties.  Placeholders and unnamed entries
    are left out so every slot is something spawnable."""
    q = query.lower().strip()
    hits = []
    defs = server.entity_defs.objs
    obj_types = getattr(server, "obj_types", {})
    for obj_id in defs.keys() | obj_types.keys():
        defn = defs.get(obj_id)
        raw = defn.raw if defn is not None else {}
        obj_type = obj_types.get(obj_id)
        if ((defn and (defn.sym_name or "").strip("[]").startswith("placeholder_"))
                or (obj_type and obj_type.placeholdertemplate >= 0)):
            continue

        name = raw.get("name")
        if not name:
            # Cache-backed notes inherit their display name from the base item.
            if obj_type and obj_type.certlink >= 0:
                base_type = obj_types.get(obj_type.certlink)
                if base_type:
                    name = base_type.name
            if not name and raw.get("certlink"):
                base = server.entity_defs.objs_by_sym.get(raw["certlink"])
                if base:
                    name = base.raw.get("name")
            if not name and obj_type:
                name = obj_type.name
        if not name or name.lower() == "null":
            continue
        low = name.lower()
        if q in low:
            rank = 0 if low == q else (1 if low.startswith(q) else 2)
            hits.append((rank, obj_id, name))
    hits.sort()
    return hits[:MAX_RESULTS], len(hits)


def open_picker(session, server, query):
    hits, total = _search(server, query)
    if not hits:
        mes(session, f"No items match '{query}'.")
        return

    PICKER.open(session, (item_id for _, item_id, _ in hits), configure=_configure)
    shown = len(hits)
    mes(session, f"'{query}': {shown} result{'s' if shown != 1 else ''}"
                 + (f" (of {total}, showing first {MAX_RESULTS})"
                    if total > shown else "") + ".")


def _configure(session, items):
    display = Inv(PICKER_INV, MAX_RESULTS, stack="always", scope="temp")
    for slot, item_id in enumerate(items):
        display[slot] = (item_id, 1)
    inv_send(session, display, force_full=True)
    rows = max(2, math.ceil(len(items) / COLS))
    shop_main_init(session, PICKER_INV, "Item Spawner", enable_buy_50=False)
    interface_inv_init(session, CANVAS, PICKER_INV, columns=COLS, rows=rows, options=OP_LABELS)
    for component in (refs.components.shopmain_quantityx, refs.components.shopmain_note_button):
        if_set_hide(session, component, True)


class ItemPickerScript(PluginScript):
    def startup(self, bus, server):
        PICKER.register(bus, server)


try:
    from api.cheat.commands import CommandError, command

    @command("item", usage="<name>",
             aliases=("give", "spawn", "itemui", "pick"),
             help="Open a searchable item spawner")
    def cmd_item(session, server, args):
        if not args:
            raise CommandError("Usage: ::item <name>")
        open_picker(session, server, " ".join(args))
except ImportError:      # pragma: no cover
    logger.warning("item picker: command registry unavailable")
