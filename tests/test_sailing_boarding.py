import json
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.player_output.interfaces import IfEvent, InterfaceState
from api.sailing.boat_definitions import SailingBoatDefinition
from api.sailing.boat_part_definitions import BoatStats, SailingBoatParts, SailingPartDefinition
from api.sailing.boarding import guest_refusal
from api.sailing.sailing_state import (
    BoatLocation, get_sailing_state, _SLOT_FACILITIES_UNALT, _SLOT_OWNED, _SLOT_SAIL, boat_slot_varbit,
    hotspot_varbit,
)
from content.skills.sailing import sailing_gangplank as gangplank, sailing_shipyard as shipyard
from api.sailing.dock_definitions import DOCK_BY_NAME
from content.skills.sailing.sailing_defs import (
    RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE, VB_LAST_PERSONAL_BOAT, VB_SIDEPANEL_HOTSPOT0,
)
from api.social.social import get_social, is_visible_to
from net.client_encoders import resume_namedialog
from net.interface_codecs import decode_string_dialog
from net.protocol_defs_r243 import ClientProt
from net.worldentity_info import WorldEntityTracker
from api.sailing.boat_manager import BoatRecord


class SailingBoardingTests(unittest.TestCase):
    def setUp(self):
        self.dock = DOCK_BY_NAME["Port Sarim"]
        self.guest = SimpleNamespace(username="Guest", worldentity_ride=None)
        boat = SimpleNamespace(we_index=1024, fine_x=self.dock.ret[0] << 7,
                               fine_z=self.dock.ret[1] << 7, level=0, angle=123)
        self.owner = SimpleNamespace(username="Owner", sailing_boat=boat,
                                     sailing_dock=self.dock, sailing_boat_type=RAFT_TYPE)
        self.boats = {
            0: SailingBoatDefinition(8110, 0, "Raft", 1, 2, 250),
            1: SailingBoatDefinition(8111, 1, "Skiff", 15, 5, 3750),
            2: SailingBoatDefinition(8112, 2, "Sloop", 50, 10, 50000),
        }
        self.record = BoatRecord(1024, boat, self.owner, None, 1, 1, 1, b"", None, lambda _: ())
        self.enterContext(patch("api.sailing.boat_manager._live_boats", {1024: self.record}))

    def test_guest_access_checks_capacity_dock_and_owner(self):
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock, self.boats), (None, self.record))
        self.record.guests.add(object())
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock, self.boats)[0], "full")
        self.record.guests.clear()
        self.owner.sailing_boat.fine_x += 16 << 7
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock, self.boats)[0], "not-here")
        self.record.rider_session = None
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock, self.boats)[0], "not-aboard")
        self.guest.worldentity_ride = (1024, 0, 0, 0)
        self.assertEqual(guest_refusal(self.guest, self.owner, self.dock, self.boats)[0], "aboard")

    def test_board_friend_rechecks_each_boat_capacity_after_fade(self):
        self.guest.cur_x, self.guest.cur_z = self.dock.ret
        self.guest.cur_level = self.dock.level
        self.owner.logged_in = True
        self.owner.fully_ready = True
        server = SimpleNamespace(_players={1: self.owner}, sailing_content=SimpleNamespace(boats=self.boats))
        for model, capacity in ((RAFT_TYPE, 2), (SKIFF_TYPE, 5), (SLOOP_TYPE, 10)):
            with (
                self.subTest(boat=model.key),
                patch.object(gangplank, "_fade_to_black"),
                patch.object(gangplank, "_fade_from_black"),
                patch.object(gangplank, "delay"),
                patch.object(gangplank, "queue_action") as queue,
                patch.object(gangplank, "_enter_guest_deck") as enter,
                patch("api.player_output.dialogs.mesbox") as message,
            ):
                self.owner.sailing_boat_type = model
                self.record.guests = {object() for _ in range(capacity - 2)}
                gangplank._board_boat_of(self.guest, self.dock, server, "Owner")
                _, _, board = queue.call_args.args
                board(self.guest)
                enter.assert_called_once_with(self.guest, self.owner, self.record, self.dock, server)
                self.record.guests.add(object())
                board(self.guest)
                message.assert_called_once_with(self.guest, gangplank._GUEST_REFUSALS["full"], None)
                enter.assert_called_once()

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

    def test_owned_boarding_refuses_stale_selection_but_allows_moored_boat(self):
        dock = DOCK_BY_NAME["Catherby"]
        session = SimpleNamespace(
            cur_x=dock.ret[0] + 20, cur_z=dock.ret[1], cur_level=dock.level,
            varps=SimpleNamespace(get_varbit=lambda bit: int(bit == boat_slot_varbit(2, _SLOT_OWNED))),
        )
        state = get_sailing_state(session)
        state.record(2, "raft", BoatLocation("docked", dock.name))
        server = Mock()
        with (
            patch("api.player_output.dialogs.mesbox") as message,
            patch.object(gangplank, "_fade_to_black"),
            patch.object(gangplank, "_fade_from_black") as reveal,
            patch.object(gangplank, "_set_varbit"),
            patch.object(gangplank, "_flush_varps"),
            patch.object(gangplank, "delay"),
            patch.object(gangplank, "queue_action") as queue,
            patch.object(gangplank, "_board_tick1") as board,
        ):
            gangplank._resolve_and_start_board(session, dock, 2, server)
            message.assert_called_once()
            queue.assert_not_called()
            session.cur_x = dock.ret[0]
            gangplank._resolve_and_start_board(session, dock, 2, server)
            session.cur_level += 1
            queue.call_args.args[2](session)
            board.assert_not_called()
            reveal.assert_called_once_with(session)
            self.assertFalse(hasattr(session, "sailing_dock"))
            self.assertEqual(state.boats[2].location, BoatLocation("docked", dock.name))
            session.cur_level = dock.level
            gangplank._resolve_and_start_board(session, dock, 2, server)
            queue.call_args.args[2](session)
            board.assert_called_once_with(session, server)
            self.assertEqual(session.sailing_data_slot, 2)
            self.assertIs(session.sailing_dock, dock)

    def test_boarding_projects_the_owned_facility_without_resetting_it(self):
        slot = 2
        values = {boat_slot_varbit(slot, _SLOT_OWNED): 1, hotspot_varbit(slot, 0): 16}
        session = SimpleNamespace(varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                                       set_varbit=values.__setitem__))
        with (patch.object(gangplank, "_set_varbit", side_effect=lambda _, key, value: values.update({key: value})),
              patch.object(gangplank, "_set_varp") as set_varp):
            gangplank._set_aboard_varbits(
                session, 387, RAFT_TYPE, self.dock, data_slot=slot, name_word_limits=(0, 200, 100),
                boat_definition=SailingBoatDefinition(9999, 0, "Fixture", 1, 2, 250),
                facility_definitions=SimpleNamespace(hotspots_for=lambda key: (SimpleNamespace(index=0, options=tuple(range(16))),)),
                fitted_parts=SimpleNamespace(
                    tier=lambda _: 0, stats=lambda: BoatStats(20, 0, 192, 320, 64, 20, 0, 0, 0, 0),
                ),
            )

        set_varp.assert_any_call(session, gangplank.VP_SIDEPANEL_BOAT_TYPE, 9999)
        self.assertEqual(values[gangplank.VB_BOARDED_BOAT_TYPE], 0)
        self.assertEqual(values[hotspot_varbit(slot, 0)], 16)
        self.assertEqual(values[VB_SIDEPANEL_HOTSPOT0], 16)
        self.assertNotIn(boat_slot_varbit(slot, _SLOT_FACILITIES_UNALT), values)

    def test_customisation_uses_the_loaded_row_not_the_saved_type_id(self):
        session = SimpleNamespace(username="Fixture", _shipyard_active=True, _shipyard_boat_type=SKIFF_TYPE,
                                  _shipyard_boat_slot=2, ui=InterfaceState(),
                                  varps=SimpleNamespace(get_varbit=lambda key: int(key == boat_slot_varbit(2, _SLOT_OWNED))))
        server = SimpleNamespace(
            sailing_content=SimpleNamespace(
                boats={1: SailingBoatDefinition(9998, 1, "Fixture", 15, 5, 3750)},
                facilities=SimpleNamespace(hotspots_for=lambda key: (
                    SimpleNamespace(options=(1, 2)), SimpleNamespace(options=(3,)),
                )),
            ),
        )
        with ExitStack() as stack:
            stack.enter_context(patch("api.player_output.ui_api._send_now"))
            for name in ("_set_varbit", "_flush_varps", "run_client_script"):
                stack.enter_context(patch.object(shipyard, name))
            set_varp = stack.enter_context(patch.object(shipyard, "_set_varp"))
            shipyard._handle_schematics_open(session, {}, server)
            self.assertTrue(session.ui.has_event(939, 17, 1, IfEvent.IfScriptTrigger))
            self.assertFalse(session.ui.has_event(939, 17, 2, IfEvent.IfScriptTrigger))
            set_varp.assert_called_once_with(session, shipyard.VP_CUST_BOAT, 9998)
            shipyard._set_varbit.assert_any_call(session, shipyard.VB_CUST_BOAT_SLOT, 2)

    def test_placeholder_click_requires_the_current_empty_hotspot_and_owner(self):
        from api.instances.instance_region import InstanceRegion
        from api.sailing.facility_definitions import SailingFacilityDefinitions, SailingHotspotDefinition

        region = InstanceRegion(0, 0, 6400, 64, 0, 0, 0, 8, 8)
        x, z = SKIFF_TYPE.subscene_base
        hotspot = SailingHotspotDefinition(0, 123, x + 3, z + 3, 1, 1, 0, 1, 199, ())
        values = {boat_slot_varbit(2, _SLOT_OWNED): 1}
        session = SimpleNamespace(username="Fixture", _shipyard_active=True,
                                  _shipyard_boat_type=SKIFF_TYPE, _shipyard_boat_slot=2,
                                  _shipyard_region=region, cur_x=6403, cur_z=68, cur_level=1,
                                  varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0)))
        server = SimpleNamespace(sailing_content=SimpleNamespace(
            facilities=SailingFacilityDefinitions({1: (hotspot,)}, {}),
        ))
        info = {"id": 123, "x": 6403, "z": 67}
        with (patch.object(shipyard, "_open_customisation") as open_modal,
              patch.object(shipyard, "queue_action") as queue,
              patch.object(shipyard, "_set_varbit") as set_varbit):
            for bad in ({"id": 123}, {**info, "id": 124}, {**info, "x": 6404},
                        {**info, "z": 75}):
                shipyard._handle_placeholder_click(session, bad, server)
            session.cur_level = 0
            shipyard._handle_placeholder_click(session, info, server)
            session.cur_level = 1
            session.cur_x = 3200
            shipyard._handle_placeholder_click(session, info, server)
            session.cur_x = 6403
            values[boat_slot_varbit(2, _SLOT_OWNED)] = 0
            shipyard._handle_placeholder_click(session, info, server)
            open_modal.assert_not_called()
            queue.assert_not_called()

            values[boat_slot_varbit(2, _SLOT_OWNED)] = 1
            shipyard._handle_placeholder_click(session, info, server)
            open_modal.assert_called_once_with(session, SKIFF_TYPE, 2, 0, 1, server)
            queue.assert_called_once()
            # An old preview must not set busy on a new one.
            session._shipyard_region = InstanceRegion(1, 0, 6400, 64, 0, 0, 0, 8, 8)
            queue.call_args.args[2](session)
            set_varbit.assert_not_called()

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
        session.cur_x, session.cur_z, session.cur_level = self.dock.return_coords
        session.varps = SimpleNamespace(get_varbit={boat_slot_varbit(2, _SLOT_OWNED): 1}.get)
        get_sailing_state(session).record(2, "skiff", BoatLocation("docked", self.dock.name))
        with (patch("api.sailing.sailing_ui_helpers._fade_to_black"),
              patch.object(shipyard, "_set_varbit"), patch.object(shipyard, "_flush_varps"),
              patch.object(shipyard, "delay"), patch.object(shipyard, "queue_action") as queue):
            shipyard._shipyard_boat_selected(session, self.dock, 2, Mock())
        self.assertIs(session._shipyard_boat_type, SKIFF_TYPE)
        queue.assert_called_once()


    def test_board_tick_reuses_live_moored_deck_or_stages_fresh_embark(self):
        owner = self.owner
        owner.varps = Mock()
        owner.sailing_data_slot = 1
        owner.sailing_moored_slot = 1
        owner.sailing_moored_boat = self.record
        self.record.rider_session = None
        self.record.region = SimpleNamespace(base_x=6200, base_z=40)
        owner.we_tracker = tracker = WorldEntityTracker()
        tracker.last[1024] = (self.record.state.fine_x, self.record.state.fine_z, 0, 123)
        tracker.allocations[1024] = self.record.allocation
        live = {1024: self.record}
        self.enterContext(patch("api.sailing.boat_manager._live_boats", live))

        with ExitStack() as stack:
            for name in ("mes", "_set_aboard_varbits", "_flush_varps", "_remember_dock",
                         "telejump", "_synth_sound", "open_sidepanel", "run_client_script",
                         "_play_music", "queue_action"):
                stack.enter_context(patch.object(gangplank, name))
            stack.enter_context(patch.object(gangplank, "_instance_coord", return_value=(6201, 41)))
            alloc = stack.enter_context(patch.object(gangplank, "_alloc_boat_instance"))
            alloc.return_value = SimpleNamespace(base_x=6300, base_z=40)
            embark = stack.enter_context(patch.object(gangplank, "_prepare_worldentity_embark"))
            stack.enter_context(patch.object(gangplank, "_next_we_index", return_value=1026))
            wooden = SailingPartDefinition(
                8299, 1, 1, (), 20, loc_id=59530, placement=(3843, 6459, 1, 10, 0),
                cloth_loc_id=29506, boost_ticks=20,
            )
            camphor = SailingPartDefinition(
                8303, 68, 60, (), 85, loc_id=59534, placement=(3843, 6459, 1, 10, 0),
                cloth_loc_id=29507, extra_acceleration=64, boost_ticks=30, storm_resistance=2,
            )
            helm = SailingPartDefinition(8320, 1, 1, (), 76, loc_id=59554, placement=(3843, 6460, 1, 10, 0))
            hull = SailingPartDefinition(8264, 1, 1, (), 19, hitpoints=20, base_speed=256, speed_cap=320)
            pattern = SailingPartDefinition(16257, 1, 1, (), 0, loc_id=29506, placement=(3843, 6461, 1, 10, 0))
            parts = SailingBoatParts({"hull": (hull,), "keel": (), "steering": (helm,), "sail_pattern": (pattern,),
                                      "sails": (wooden,) * 4 + (camphor,), "trim": (), "flag": (), "brazier": ()})
            server = SimpleNamespace(
                world_id=387, world_entity_types=object(),
                sailing_content=SimpleNamespace(
                    boats=self.boats,
                    facilities=object(),
                    boat_parts={0: parts},
                    appearance=SimpleNamespace(name_word_limits=(0, 200, 100)),
                ),
            )

            owner.varps.get_varbit.side_effect = lambda key: 4 if key == boat_slot_varbit(1, _SLOT_SAIL) else 0
            gangplank._board_tick1(owner, server)
            self.assertEqual(self.record.state.acceleration, 128)
            self.assertEqual(self.record.state.max_speed, 256)
            self.assertEqual(gangplank._set_aboard_varbits.call_args.kwargs["fitted_parts"].tier("sails"), 4)
            self.assertIs(gangplank._set_aboard_varbits.call_args.kwargs["boat_definition"], self.boats[0])
            self.assertIs(owner.sailing_region, self.record.region)
            self.assertEqual(tracker.own_index, 1024)
            alloc.assert_not_called()
            embark.assert_not_called()

            # The remembered allocation is gone even though its numerical index is tracked.
            replacement = BoatRecord(1024, self.record.state, None, self.record.region, 0,
                                     1, 1, b"", None, lambda _: ())
            live[1024] = replacement
            tracker.own_index = None
            tracker.allocations[1024] = replacement.allocation
            owner.sailing_moored_boat = self.record
            owner.sailing_moored_slot = 1
            gangplank._board_tick1(owner, server)
            self.assertIs(live[1024], replacement)
            self.assertIsNone(tracker.own_index)
            self.assertEqual(owner.worldentity_ride[0], 1026)
            fitted = parts.spec_for(RAFT_TYPE, parts.fitted(owner.varps, 1))
            self.assertEqual(owner.sailing_boat_type.sail.linen_loc_id, 29507)
            alloc.assert_called_once_with(fitted)
            embark.assert_called_once_with(
                owner, alloc.return_value, fitted, self.dock, server.sailing_content.facilities,
                acceleration=128, base_speed=256, pose=None, world_entity_types=server.world_entity_types,
            )

            rimmington = DOCK_BY_NAME["Rimmington"]
            owner.sailing_dock = rimmington
            saved = get_sailing_state(owner)
            saved.record(1, "raft", BoatLocation("docked", rimmington.name, (2927 * 128, 3175 * 128, 0)))
            gangplank._board_tick1(owner, server)
            self.assertIsNone(embark.call_args.kwargs["pose"])

            nearby_pose = (2902 * 128, 3225 * 128, 512)
            saved.record(1, "raft", BoatLocation("docked", rimmington.name, nearby_pose))
            gangplank._board_tick1(owner, server)
            self.assertEqual(embark.call_args.kwargs["pose"], nearby_pose)
