import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.sailing.boarding import guest_refusal
from content.skills.sailing import sailing_gangplank as gangplank
from content.skills.sailing.sailing_defs import (
    DOCK_BY_NAME, RAFT_TYPE, VB_LAST_PERSONAL_BOAT, _SLOT_OWNED, boat_slot_varbit,
)
from content.social.social import get_social, is_visible_to
from net.client_encoders import resume_namedialog
from net.interface_codecs import decode_string_dialog
from net.protocol_defs_r243 import ClientProt
from net.worldentity_info import BoatRecord


class SailingBoardingTests(unittest.TestCase):
    def setUp(self):
        self.dock = DOCK_BY_NAME["Port Sarim"]
        self.guest = SimpleNamespace(username="Guest", worldentity_ride=None)
        boat = SimpleNamespace(we_index=1024, fine_x=self.dock.ret[0] << 7,
                               fine_z=self.dock.ret[1] << 7, level=0, angle=123)
        self.owner = SimpleNamespace(username="Owner", sailing_boat=boat,
                                     sailing_dock=self.dock, sailing_boat_type=RAFT_TYPE)
        self.record = BoatRecord(1024, boat, self.owner, None, 1, 1, 1, b"", None, lambda _: ())
        self.enterContext(patch("net.worldentity_info._live_boats", {1024: self.record}))

    def test_guest_access_checks_capacity_dock_and_owner(self):
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock), (None, self.record))
        self.record.guests.add(object())
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock)[0], "full")
        self.record.guests.clear()
        self.owner.sailing_boat.fine_x += 16 << 7
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock)[0], "not-here")
        self.record.rider_session = None
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock)[0], "not-aboard")
        self.guest.worldentity_ride = (1024, 0, 0, 0)
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock)[0], "aboard")

    def test_name_prompt_enforces_private_chat_and_round_trips_native_string(self):
        social = get_social(self.owner)
        social.private_filter = 1
        self.assertFalse(is_visible_to(self.owner, self.guest))
        social.friends["gUeSt"] = True
        self.assertTrue(is_visible_to(self.owner, self.guest))
        social.ignores["Guest"] = True
        self.assertFalse(is_visible_to(self.owner, self.guest))
        packet, payload = resume_namedialog("Owner")
        self.assertEqual(packet, ClientProt.RESUME_P_NAMEDIALOG)
        self.assertEqual(payload, b"Owner\x00")
        self.assertEqual(decode_string_dialog(payload), "Owner")

    def test_previous_boat_uses_last_owned_slot_and_restores_persisted_pose(self):
        session = self.guest
        session.sailing_data_slot = 2
        session.sailing_boat = self.owner.sailing_boat
        session.cur_x, session.cur_z, session.cur_level = self.dock.return_coords
        session.varps = SimpleNamespace(get_varbit={
            VB_LAST_PERSONAL_BOAT: 2, boat_slot_varbit(2, _SLOT_OWNED): 1,
        }.get)
        gangplank._remember_dock(session, self.dock)
        persistence = gangplank.SailingPersistence()
        with patch("content.skills.sailing.sailing_static_ships.leave"):
            saved = json.loads(json.dumps(persistence.save(session)))
        restored = SimpleNamespace()
        persistence.load(restored, saved)
        self.assertEqual(restored.sailing_docked_boats, session.sailing_docked_boats)
        self.assertEqual(restored.sailing_docked_boats[2]["pose"][-1], 123)
        server = Mock()
        with patch.object(gangplank, "_resolve_and_start_board") as board:
            gangplank._board_previous(session, {"id": self.dock.gangplank_loc_id}, server)
        board.assert_called_once_with(session, self.dock, 2, server)
