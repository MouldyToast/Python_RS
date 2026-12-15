"""Verify shared event ranges through the existing sidepanel entry points."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import call, patch

from api.player_output.interfaces import IfEvent
from content.skills.sailing import sailing_shipyard as shipyard, sailing_sidepanel as panel
from content.skills.sailing.sailing_defs import RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE


class SailingSidepanelTests(TestCase):
    def expected(self, session, end, *, preview=False, npc=True):
        calls = [
            call(session, panel.COMP_SIDEPANEL_SWITCH_BUTTON, 0, 12, IfEvent.Op1),
            call(session, panel.COMP_SIDEPANEL_FACILITIES_CLICKLAYER, 0, end,
                 IfEvent.Op1 if preview else IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4),
        ]
        if npc:
            calls.append(call(session, panel.COMP_SIDEPANEL_FACILITIES_NPC_TARGET, 0, end, IfEvent.TgtNpc))
        return calls + [
            call(session, panel.COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER, 0, end, IfEvent.Op1),
            call(session, panel.COMP_SIDEPANEL_CREW_ASSIGN_BACK, 0, 11, IfEvent.Op1),
            call(session, panel.COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER, 0, 1, IfEvent.TgtPlayer),
            call(session, panel.COMP_SIDEPANEL_CREW_RADIO_BUTTONS, 0, 3, IfEvent.Op1),
        ]

    def test_boarding_and_guest_use_the_owners_range(self):
        session = SimpleNamespace(username="Guest", sailing_boat_type=RAFT_TYPE)
        for boat, end in ((RAFT_TYPE, 16), (SKIFF_TYPE, 40), (SLOOP_TYPE, 52)):
            owner = SimpleNamespace(username="Owner", sailing_boat_type=boat)
            with (self.subTest(boat=boat.key),
                  patch.object(panel, "run_client_script") as script,
                  patch.object(panel, "_open_sub"),
                  patch.object(panel, "if_set_events") as events):
                panel.open_sidepanel(session, owner)
                script.assert_any_call(session, panel.CS2_SCRIPT8776, "Owner", 1, "", 1)
                self.assertEqual(events.call_args_list, [
                    call(session, panel.SLOT_STONE0, -1, -1, IfEvent.Op1),
                    *self.expected(session, end),
                ])

    def test_initial_preview_uses_selected_hull_not_raft_range(self):
        for boat, end in ((RAFT_TYPE, 16), (SKIFF_TYPE, 40), (SLOOP_TYPE, 52)):
            session = SimpleNamespace(_shipyard_boat_type=boat)
            with (self.subTest(boat=boat.key),
                  patch.object(shipyard, "_pkt"),
                  patch.object(shipyard, "_if_setevents"),
                  patch.object(shipyard, "run_client_script"),
                  patch("api.player_output.ui_api.translate_target", return_value=(100, 1)),
                  patch.object(panel, "if_set_events") as events):
                shipyard._open_sidepanel(session)
                self.assertEqual(events.call_args_list, self.expected(session, end, preview=True))

    def test_disembark_narrow_mask_and_exit_capture_range(self):
        session = object()
        with patch.object(panel, "if_set_events") as events:
            panel.set_sidepanel_events(session, SLOOP_TYPE, preview=True, include_npc_target=False)
            self.assertEqual(events.call_args_list, self.expected(session, 52, preview=True, npc=False))
            events.reset_mock()
            panel.set_sidepanel_events(session, last_slot=40)
            self.assertEqual(events.call_args_list, self.expected(session, 40))
