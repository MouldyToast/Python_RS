import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.sailing.boarding import guest_refusal
from api.sailing.sailing_state import BoatLocation, get_sailing_state
from content.skills.sailing import sailing_gangplank as gangplank, sailing_shipyard as shipyard
from content.skills.sailing.sailing_defs import (
    DOCK_BY_NAME, RAFT_TYPE, SKIFF_TYPE, VB_LAST_PERSONAL_BOAT, VB_SIDEPANEL_HOTSPOT0,
    _SLOT_FACILITIES_UNALT, _SLOT_OWNED, boat_slot_varbit, hotspot_varbit,
)
from content.social.social import get_social, is_visible_to
from net.client_encoders import resume_namedialog
from net.interface_codecs import decode_string_dialog
from net.protocol_defs_r243 import ClientProt
from api.sailing.boat_manager import BoatRecord


class SailingBoardingTests(unittest.TestCase):
    def setUp(self):
        self.dock = DOCK_BY_NAME["Port Sarim"]
        self.guest = SimpleNamespace(username="Guest", worldentity_ride=None)
        boat = SimpleNamespace(we_index=1024, fine_x=self.dock.ret[0] << 7,
                               fine_z=self.dock.ret[1] << 7, level=0, angle=123)
        self.owner = SimpleNamespace(username="Owner", sailing_boat=boat,
                                     sailing_dock=self.dock, sailing_boat_type=RAFT_TYPE)
        self.record = BoatRecord(1024, boat, self.owner, None, 1, 1, 1, b"", None, lambda _: ())
        self.enterContext(patch("api.sailing.boat_manager._live_boats", {1024: self.record}))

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

    def test_boarding_projects_the_owned_facility_without_resetting_it(self):
        slot = 2
        values = {boat_slot_varbit(slot, _SLOT_OWNED): 1, hotspot_varbit(slot, 0): 16}
        session = SimpleNamespace(varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0)))
        with (patch.object(gangplank, "_set_varbit", side_effect=lambda _, key, value: values.update({key: value})),
              patch.object(gangplank, "_set_varp")):
            gangplank._set_aboard_varbits(session, 387, RAFT_TYPE, self.dock, data_slot=slot)

        self.assertEqual(values[hotspot_varbit(slot, 0)], 16)
        self.assertEqual(values[VB_SIDEPANEL_HOTSPOT0], 16)
        self.assertNotIn(boat_slot_varbit(slot, _SLOT_FACILITIES_UNALT), values)

    def test_previous_boat_uses_last_owned_slot_and_restores_persisted_pose(self):
        session = self.guest
        session.sailing_data_slot = 2
        session.sailing_boat = self.owner.sailing_boat
        session.sailing_boat_type = RAFT_TYPE
        session.cur_x, session.cur_z, session.cur_level = self.dock.return_coords
        session.varps = SimpleNamespace(get_varbit={
            VB_LAST_PERSONAL_BOAT: 1, boat_slot_varbit(2, _SLOT_OWNED): 1,
        }.get)
        gangplank._remember_dock(session, self.dock)
        persistence = gangplank.SailingPersistence()
        with patch("content.skills.sailing.sailing_static_ships.leave"):
            saved = json.loads(json.dumps(persistence.save(session)))
        restored = SimpleNamespace(varps=session.varps, cur_x=session.cur_x,
                                   cur_z=session.cur_z, cur_level=session.cur_level)
        persistence.load(restored, saved)
        state = get_sailing_state(restored)
        self.assertEqual(state, get_sailing_state(session))
        self.assertEqual(state.boats[2].location.pose[-1], 123)
        server = Mock()
        with patch.object(gangplank, "_resolve_and_start_board") as board:
            gangplank._board_previous(restored, {"id": self.dock.gangplank_loc_id}, server)
        board.assert_called_once_with(restored, self.dock, 2, server)

    def test_legacy_logout_pose_replaces_only_the_matching_slot(self):
        session = self.guest
        session.varps = SimpleNamespace(get_varbit={
            VB_LAST_PERSONAL_BOAT: 2,
            boat_slot_varbit(1, _SLOT_OWNED): 1,
            boat_slot_varbit(2, _SLOT_OWNED): 1,
        }.get)
        persistence = gangplank.SailingPersistence()
        persistence.load(session, {
            "docked_boats": {
                "1": {"dock": self.dock.name, "pose": [1000, 2000, 4]},
                "2": {"dock": self.dock.name, "pose": [1001, 2001, 5]},
            },
            "aboard": True, "boat_type_key": "skiff", "data_slot": 2,
            "dock_name": self.dock.name,
            "boat_fine_x": 1200, "boat_fine_z": 2200, "boat_angle": 123,
        })
        state = get_sailing_state(session)
        self.assertEqual(state.boats[1].location, BoatLocation("docked", self.dock.name, (1000, 2000, 4)))
        self.assertEqual(gangplank._saved_sea_boat(session).type, "skiff")
        self.assertEqual(state.boats[2].location, BoatLocation("at_sea", self.dock.name, (1200, 2200, 123)))

        # Logging out again before deferred embark preserves both boats.
        with patch("content.skills.sailing.sailing_static_ships.leave"):
            saved = json.loads(json.dumps(persistence.save(session)))
        restored = SimpleNamespace()
        persistence.load(restored, saved)
        self.assertEqual(get_sailing_state(restored), state)

    def test_shipyard_refuses_a_boat_docked_elsewhere(self):
        session = self.guest
        session.varps = SimpleNamespace(get_varbit={boat_slot_varbit(2, _SLOT_OWNED): 1}.get)
        other_dock = next(name for name in DOCK_BY_NAME if name != self.dock.name)
        get_sailing_state(session).record(2, "skiff", BoatLocation("docked", other_dock))
        with patch.object(shipyard, "mes") as message:
            shipyard._shipyard_boat_selected(session, self.dock, 2, Mock())
        message.assert_called_once_with(session, "You can't choose that boat at the moment.")
        self.assertFalse(hasattr(session, "_shipyard_boat_slot"))

    def test_shipyard_uses_recorded_hull_for_boat_moored_here(self):
        session = self.guest
        session.varps = SimpleNamespace(get_varbit={boat_slot_varbit(2, _SLOT_OWNED): 1}.get)
        get_sailing_state(session).record(2, "skiff", BoatLocation("docked", self.dock.name))
        with (patch("api.sailing.sailing_ui_helpers._fade_to_black"),
              patch.object(shipyard, "_set_varbit"), patch.object(shipyard, "_flush_varps"),
              patch.object(shipyard, "delay"), patch.object(shipyard, "queue_action") as queue):
            shipyard._shipyard_boat_selected(session, self.dock, 2, Mock())
        self.assertIs(session._shipyard_boat_type, SKIFF_TYPE)
        queue.assert_called_once()
