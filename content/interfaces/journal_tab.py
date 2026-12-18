from functools import partial

from api.combat.combat_formulas.combat_formulas import combat_level
from api.config.refs import client_scripts, components, interfaces, varbits
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close_sub, if_open_overlay, if_set_events, overlay_at, run_client_script
from api.script.script_dsl import on_if_open_id, on_overlay_button
from engine.events.event_bus import PluginScript


SUMMARY, QUESTS, TASKS = range(3)
PAGES = (interfaces.account_summary, interfaces.questlist, interfaces.area_task)
CONTAINER = components.side_journal_tab_container
SUMMARY_ROWS = components.account_summary_sidepanel_summary_click_layer


def _show_page(session, *, page=None, send=None, **_):
    if not session.ui.contains_overlay(interfaces.side_journal):
        return
    selected = session.varps.get_varbit(varbits.side_journal_tab)
    if page is None:
        page = selected if selected < len(PAGES) else QUESTS
    current = overlay_at(session, CONTAINER)
    if current == PAGES[page] and selected == page:
        return
    if current is not None:
        if_close_sub(session, CONTAINER)
    if selected != page:
        session.varps.set_varbit(varbits.side_journal_tab, page)
        _flush_varps(session)
    if_open_overlay(session, PAGES[page], CONTAINER, send=send)


def _open_summary(session, send):
    contents = pack_combined(*components.account_summary_sidepanel_summary_contents)
    rows = pack_combined(*SUMMARY_ROWS)
    run_client_script(session, client_scripts.summary_sidepanel_age_transmit, contents, rows, 0)
    run_client_script(session, client_scripts.summary_sidepanel_combat_level_transmit,
                      contents, rows, combat_level(session.stats))
    if_set_events(session, SUMMARY_ROWS, 3, 4, IfEvent.Op1, send=send)


def _open_quests(session, send):
    if send is None:
        run_client_script(session, client_scripts.playermember, 1)
    ops = IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4 | IfEvent.Op5
    if_set_events(session, components.questlist_list, 0, 214, ops, send=send)


def _select_summary_row(session, row):
    _show_page(session, page=QUESTS if row == 3 else TASKS)


class JournalTabPlugin(PluginScript):
    def startup(self, bus, server):
        bus.subscribe_unbound("session_engine_login", _show_page)
        on_if_open_id(bus, interfaces.side_journal, _show_page)
        on_if_open_id(bus, interfaces.account_summary, _open_summary)
        on_if_open_id(bus, interfaces.questlist, _open_quests)
        on_overlay_button(bus, components.side_journal_summary_list, partial(_show_page, page=SUMMARY))
        on_overlay_button(bus, components.side_journal_quest_list, partial(_show_page, page=QUESTS))
        on_overlay_button(bus, components.side_journal_task_list, partial(_show_page, page=TASKS))
        on_overlay_button(bus, SUMMARY_ROWS, _select_summary_row, dynamic=True)
