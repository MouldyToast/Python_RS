from api.config.refs import components, interfaces, varbits
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_set_events
from api.script.script_dsl import on_if_open_id, on_overlay_button
from engine.events.event_bus import PluginScript


FILTERS = (
    varbits.magic_filter_blockcombat,
    varbits.magic_filter_blockteleport,
    varbits.magic_filter_blockutility,
    varbits.magic_filter_blocklacklevel,
    varbits.magic_filter_blocklackrunes,
    varbits.magic_filter_blocklocked,
    varbits.magic_spellbook_blockresizing,
)


def _grant_filters(session, send):
    if_set_events(session, components.magic_spellbook_filtermenu, 0, len(FILTERS) - 1, IfEvent.Op1, send=send)


def _toggle_filter(session, sub):
    bit = FILTERS[sub]
    session.varps.set_varbit(bit, 1 - session.varps.get_varbit(bit))


class SpellbookFilterPlugin(PluginScript):
    def startup(self, bus, server):
        on_if_open_id(bus, interfaces.magic_spellbook, _grant_filters)
        on_overlay_button(bus, components.magic_spellbook_filtermenu, _toggle_filter, dynamic=True)
