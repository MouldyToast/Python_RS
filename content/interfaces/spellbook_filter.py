"""
content/interfaces/spellbook_filter.py — magic tab filter toggles (Phase 5d of
magic port).

Mirrors OpenRune content/interfaces/spellbook/tab/
MagicTabFilterScript.kt: login IF_SETEVENTS(Op1) on
magic_spellbook:filtermenu subs 0-7, plus one button handler that
toggles the filter varbit for the clicked comsub. The client's
spellbook-rebuild CS2 reads these varbits to hide/show spell groups.

Grounded ids (osrs-dumps varbit.sym / component.sym):
  magic_spellbook:filtermenu = 218:206
  comsub 0 magic_filter_blockcombat        = 6605
  comsub 1 magic_filter_blockteleport      = 6609
  comsub 2 magic_filter_blockutility       = 6606
  comsub 3 magic_filter_blocklacklevel     = 6607
  comsub 4 magic_filter_blocklackrunes     = 6608
  comsub 5 magic_filter_blocklocked        = 12137
  comsub 6 magic_spellbook_blockresizing   = 6548
Varbits are resolved by name at startup (revision-independent);
the literals above are the rev-239 values for reference.

Adaptation notes:
  - Player.ifSetEvents at onPlayerLogin -> COMPONENT_EVENTS entry
    (send_login_packets iterates it — same wire result, one packet).
  - boolVarBit toggle -> set_varbit(vb, 1 - get_varbit(vb)); the
    packet path (_handle_if_button) flushes the varp to the client.
  - OpenRune throws on an unhandled comsub; we log instead (a bad
    comsub from a modified client shouldn't kill the handler).
"""

__all__ = ["SpellbookFilterPlugin"]

import logging

from api.parsers.component_names import COMPONENT_EVENTS
from engine.plugin.scripts.plugin_script import PluginScript
from api.player_output.interfaces import IfEvent
from api.script.script_dsl import on_if_button_id
from api.config.refs import components, varbits as refs_varbits

logger = logging.getLogger("rsprox.magic")

_FILTERMENU = components.magic_spellbook_filtermenu

# comsub -> varbit sym (MagicTabFilterScript.kt toggleFilter order)
_FILTER_VARBITS = {
    0: "magic_filter_blockcombat",
    1: "magic_filter_blockteleport",
    2: "magic_filter_blockutility",
    3: "magic_filter_blocklacklevel",
    4: "magic_filter_blocklackrunes",
    5: "magic_filter_blocklocked",
    6: "magic_spellbook_blockresizing",
}


class SpellbookFilterPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        loader = getattr(server, "dumps_loader", None)
        if loader is None:
            logger.warning("spellbook_filter: no dumps_loader — disabled")
            return

        comp = _FILTERMENU

        varbits = {}
        for sub, sym in _FILTER_VARBITS.items():
            vb = loader.varbit_names.get(sym)
            if vb is None:
                logger.warning(f"spellbook_filter: varbit {sym!r} "
                               f"unresolved — sub {sub} disabled")
                continue
            varbits[sub] = vb

        # onPlayerLogin { ifSetEvents(filtermenu, 0..7, IfEvent.Op1) }
        COMPONENT_EVENTS.setdefault(comp, (0, 7, IfEvent.Op1))

        def toggle_filter(session, sub=-1, **_):
            vb = varbits.get(sub)
            if vb is None:
                logger.info(f"spellbook_filter: unhandled comsub {sub}")
                return
            session.varps.set_varbit(vb, 1 - session.varps.get_varbit(vb))

        on_if_button_id(bus, *_FILTERMENU, toggle_filter)
        logger.info(f"spellbook_filter: {len(varbits)} filters on "
                    f"{comp[0]}:{comp[1]}")
