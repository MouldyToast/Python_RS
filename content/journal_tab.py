"""
content/journal_tab.py — journal tab Summary/Quests/Tasks switching.

Phase 4 of the event-bus migration. Ported verbatim from
tab_content._install_journal(); journal_login moved from
LOGIN_UI_ACTIONS → on_player_login.

OpenRune equivalent: content/interfaces/journal-tab/
(JournalTabScript + PlayerExtensions).

The side2 tab slot holds side_journal (629), a header-tab shell. The
actual pages are nested subs opened into side_journal:tab_container
(629:43):  Summary → account_summary_sidepanel (712)
           Quests  → questlist (399)
           Tasks   → area_task (259)
varbit 8168 side_journal_tab tracks the active page (0/1/2).
Summary needs CS2 3970 (time played) + 3954 (combat level) after open.
"""

import logging

from api.config import refs
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id, on_player_login
from api.player_output.interfaces import build_if_open_sub
from api.player_output.ui_api import _send_now, _open_sub, _close_sub, \
    SUB_OVERLAY
from api.config.refs import components, interfaces, varbits as refs_varbits
from api.player_output.ui_api import run_client_script

logger = logging.getLogger("rsprox.tabs")

CS2_SUMMARY_TIME_PLAYED = refs.client_scripts.summary_sidepanel_age_transmit
CS2_SUMMARY_COMBAT_LVL = refs.client_scripts.summary_sidepanel_combat_level_transmit
CS2_PLAYER_MEMBER = refs.client_scripts.playermember
IFACE_SUMMARY = interfaces.account_summary
IFACE_QUESTLIST = interfaces.questlist
IFACE_AREA_TASK = interfaces.area_task


class JournalTabPlugin(PluginScript):
    def startup(self, bus, server):
        loader = getattr(server, "dumps_loader", None)
        tab_container = components.side_journal_tab_container
        vb_tab = refs_varbits.side_journal_tab
        summary_contents = components.account_summary_sidepanel_summary_contents
        summary_click = components.account_summary_sidepanel_summary_click_layer

        def _packed(comp):
            return (comp[0] << 16) | comp[1]

        def open_page(session, page):
            # page: 0=Summary, 1=Quests, 2=Tasks — rsmod SideJournalTab
            _close_sub(session, tab_container[0], tab_container[1],
                       "journal page")
            session.varps.set_varbit(vb_tab, page)
            # flush the varbit before the open so the shell's header
            # CS2 highlights the right tab when the page loads
            for prot, payload, desc in session.varps.flush_changed():
                _send_now(session, prot, payload, desc)
            iface = (IFACE_SUMMARY, IFACE_QUESTLIST,
                     IFACE_AREA_TASK)[page]
            _open_sub(session, iface, tab_container[0],
                      tab_container[1], SUB_OVERLAY,
                      f"journal page {page}")
            if page == 0 and summary_contents and summary_click:
                # rsmod updateSummaryTimePlayed / updateSummaryCombatLevel
                run_client_script(session, CS2_SUMMARY_TIME_PLAYED,
                                  _packed(summary_contents),
                                  _packed(summary_click), 0)  # 0 min
                run_client_script(session, CS2_SUMMARY_COMBAT_LVL,
                                  _packed(summary_contents),
                                  _packed(summary_click), 3)  # cb 3
            elif page == 1:
                # rsmod prepareQuestTab → ClientScripts.playerMember
                run_client_script(session, CS2_PLAYER_MEMBER, 1)
            logger.info(f"[{session.username}] journal page → {page}")

        for comp, page in ((components.side_journal_summary_list, 0),
                           (components.side_journal_quest_list, 1),
                           (components.side_journal_task_list, 2)):
            def h(session, op, sub=-1, _p=page, **_):
                open_page(session, _p)
            h.__name__ = f"journal_page_{page}"
            on_if_button_id(bus, *comp, h)

        def journal_login(session, send, **_):
            # Default page: Quests (1). Opened as a nested sub inside
            # the side_journal shell that the gameframe put in the
            # side2 slot.
            from net.protocol_defs_r243 import ServerProt
            session.varps.set_varbit(vb_tab, 1)
            session.ui.open_overlay(IFACE_QUESTLIST, *tab_container)
            send(ServerProt.IF_OPENSUB,
                 build_if_open_sub(IFACE_QUESTLIST, tab_container[0],
                                   tab_container[1], SUB_OVERLAY),
                 f"IF_OPENSUB({IFACE_QUESTLIST}→629:"
                 f"{tab_container[1]} questlist)")

        on_player_login(bus, journal_login)
