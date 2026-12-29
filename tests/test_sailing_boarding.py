from engine.world import current_world
from collections import deque
import json
import unittest
from contextlib import ExitStack
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.combat.death.player_death import player_death
from api.config.refs import varbits, varps
from api.player_output import dialogs
from api.player_output.ui_api import if_open_main_modal, if_open_overlay, overlay_at
from api.player_output.interfaces import IfEvent, InterfaceState
from api.sailing import boat_lifecycle, boat_scene, deck_entry
from api.cache.world_entity_repository import WorldEntityType
from api.sailing.boat_definitions import SailingBoatDefinition
from api.sailing.boat import BoatState
from api.sailing.boat_collision import BoatHull
from api.sailing.boat_manager import BoatRecord, integrate_boats
from api.sailing.boat_part_definitions import BoatStats, SailingBoatParts, SailingPartDefinition
from api.sailing.boarding import detach_deck, guest_refusal, moor_boat, reattach_moored_boat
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
from engine.events.event_bus import EventBus
from engine.game.movement import telejump
from engine.game.player_queue import delay, is_delayed, process_queues
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_session import PlayerSession
from net import player_codecs as player_packets
from net.browser_widget_actions import BrowserWidgetActions
from net.messages import MoveGameClick
from net.player_info import PlayerInfoState
from net.protocol import encode_game_click
from net.client_encoders import if_buttonx, resume_namedialog, resume_pause_button
from net.interface_codecs import decode_string_dialog
from net.protocol_defs_r243 import ClientProt, ServerProt
from net.worldentity_codecs import encode_worldentity_info
from net.worldentity_info import WorldEntityTracker, build_worldentity_packets, select_boats
from tests.fixtures import loaded_dumps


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
        self.enterContext(patch.object(current_world(), "live_boats", {1024: self.record}))

    def moving_boat(self, speed=192):
        owner, other, record = self.owner, self.guest, self.record
        x, z = self.dock.ret
        boat = owner.sailing_boat = record.state = BoatState(
            1024, x * 128 + 21, z * 128 + 67, 0, 1536, 192, 64, BoatHull(128, 384))
        boat.speed = boat.target_speed = speed
        boat.target_angle = 512
        sail = replace(RAFT_TYPE.sail, wood_tile=(3843, 6462), linen_tile=(3843, 6461), linen_loc_id=29506)
        owner.sailing_boat_type = replace(RAFT_TYPE, helm_tile=(3843, 6460), sail=sail)
        owner.sailing_region = record.region = SimpleNamespace(base_x=6400, base_z=32)
        owner.worldentity_ride = (1024, x, z, 0)
        owner.sailing_data_slot = 2
        owner.varps = Mock()
        owner.varps.get_varbit.return_value = 0
        for player in (owner, other):
            player.build_center_x, player.build_center_z = x, z
            player.player_info_state = PlayerInfoState(1)
            tracker = player.we_tracker = WorldEntityTracker()
            tracker.order.append(1024)
            tracker.last[1024] = boat.fine_x, boat.fine_z, 0, boat.angle
        owner.we_tracker.own_index = 1024
        other.we_tracker.allocations[1024] = record.allocation
        gangplank._remember_dock(owner, self.dock)
        return boat

    def test_disembark_coasts_in_both_scenes_then_reboards_at_rest(self):
        owner, other, record = self.owner, self.guest, self.record
        boat = self.moving_boat()
        start = boat.fine_x
        # Leave while under sail, after letting go of the helm.
        owner.cur_x, owner.cur_z, owner.cur_level = 6403, 36, 1
        owner.we_exit_cleanup = gangplank._forced_disembark
        with ExitStack() as stack:
            for name in ("mes", "_flush_varps", "run_client_script", "_synth_sound", "_restore_shore_ui"):
                stack.enter_context(patch.object(gangplank, name))
            for name in ("_fade_to_black", "_fade_from_black", "_flush_varps"):
                stack.enter_context(patch("api.sailing.sailing_ui_helpers." + name))
            stack.enter_context(patch.object(boat_scene, "_send_now"))
            gangplank._disembark(owner, {"base_id": self.dock.gangplank_loc_id}, Mock())
            self.assertIs(owner.sailing_boat, boat)
            process_queues(owner)
            self.assertEqual((owner.cur_x, owner.cur_z, owner.cur_level), self.dock.return_coords)
            process_queues(owner)
        self.assertEqual((boat.speed, boat.target_speed, boat.target_angle), (192, 0, 1536))
        self.assertEqual(record.sail_op_flags, RAFT_TYPE.sail.opflags_down)
        self.assertIsNone(owner.worldentity_ride)
        self.assertIsNone(record.rider_session)
        state = get_sailing_state(owner)
        state.record(1, "raft", BoatLocation("docked", "Rimmington"))
        after_move = Mock()
        for tick, (speed, distance) in enumerate(((128, 128), (64, 192), (0, 192), (0, 192)), 1):
            integrate_boats([other, owner], tick, after_move=after_move)
            self.assertEqual((boat.speed, boat.fine_x), (speed, start + distance))
            self.assertEqual(state.boats[2].location.pose, (boat.fine_x, boat.fine_z, 1536))
            self.assertEqual(state.active_boat_slot, 1)
            expected = encode_worldentity_info([{"op": 2, "dx": speed} if speed else {"op": 1}], [], 0, 0)
            for player in (owner, other):
                select_boats(player)
                self.assertEqual(build_worldentity_packets(player)[0][1], expected)
                self.assertFalse(player.player_info_state._we_sections)
                self.assertEqual(len(player.player_info_state._we_events), int(player is other and tick == 1))
        after_move.assert_not_called()
        self.assertEqual(guest_refusal(other, owner, self.dock, self.boats), ("not-aboard", None))
        self.assertIs(reattach_moored_boat(owner, self.dock), record)
        self.assertEqual(owner.we_tracker.own_index, 1024)
        self.assertEqual(owner.sailing_boat.fine_x, start + 192)
        select_boats(other)
        self.assertEqual(build_worldentity_packets(other)[0][1], bytes([1, 1, 0]))

    def test_moored_boat_range_late_observer_and_logout(self):
        owner, other, record = self.owner, self.guest, self.record
        self.moving_boat(0)
        moor_boat(owner, record)
        detach_deck(owner)
        late = SimpleNamespace(build_center_x=owner.build_center_x, build_center_z=owner.build_center_z,
                               player_info_state=PlayerInfoState(3))
        select_boats(late)
        self.assertEqual(late.we_tracker.pending_adds, [1024])
        self.assertEqual(len(late.player_info_state._we_sections), 1)
        build_worldentity_packets(late)
        owner.build_center_x += 160
        select_boats(owner)
        self.assertEqual(build_worldentity_packets(owner)[0][1], bytes([1, 0]))
        self.assertIsNone(reattach_moored_boat(owner, self.dock))
        select_boats(other)
        self.assertEqual(build_worldentity_packets(other)[0][1], bytes([1, 1, 0]))
        with patch("api.sailing.boat_manager.get_region_manager") as manager:
            gangplank._logout_free_region(owner)
            manager.return_value.free.assert_called_once_with(record.region)
        for player in (other, late):
            select_boats(player)
            self.assertEqual(build_worldentity_packets(player)[0][1], bytes([1, 0]))

    def test_reboard_during_coast_advances_once_and_ignores_recycled_index(self):
        owner, record = self.owner, self.record
        boat = self.moving_boat()
        start = boat.fine_x
        moor_boat(owner, record)
        detach_deck(owner)
        integrate_boats([owner], 1)
        self.assertIs(reattach_moored_boat(owner, self.dock), record)
        integrate_boats([owner], 2)
        self.assertEqual((boat.speed, boat.fine_x), (64, start + 192))
        moor_boat(owner, record)
        detach_deck(owner)
        current_world().live_boats[1024] = Mock()
        integrate_boats([owner], 3)
        self.assertEqual(boat.speed, 64)

    def test_coast_stops_against_jetty_and_saves_last_clear_position(self):
        from tests.test_sailing_movement import load_map

        loader = load_map({(x, 3201, 0): (6, True) for x in range(3045, 3049)}, (47, 49), (47, 50))
        owner = self.owner
        boat = self.moving_boat(320)
        boat.fine_x, boat.fine_z, boat.angle = 3047 * 128, 3199 * 128, 1024
        gangplank._remember_dock(owner, self.dock)
        moor_boat(owner, self.record)
        detach_deck(owner)
        integrate_boats([owner], 1, map_loader=loader)
        self.assertEqual(boat.speed, 0)
        self.assertEqual(boat.fine_z, 3199 * 128 + 64)
        saved = get_sailing_state(owner).boats[2].location.pose
        self.assertEqual(saved, (boat.fine_x, boat.fine_z, 1024))

    def test_reversing_hull_brakes_with_signed_speed_and_saves_for_relogin(self):
        owner = self.owner
        boat = self.moving_boat()
        boat.speed, boat.reverse = -128, True
        start = boat.fine_x
        moor_boat(owner, self.record)
        detach_deck(owner)
        for tick, expected in enumerate((-64, 0), 1):
            integrate_boats([owner], tick)
            self.assertEqual(boat.speed, expected)
        persistence = gangplank.SailingPersistence()
        data = json.loads(json.dumps(persistence.save(owner)))
        restored = SimpleNamespace(varps=owner.varps)
        persistence.load(restored, data)
        self.assertEqual(get_sailing_state(restored).boats[2].location,
                         BoatLocation("docked", self.dock.name, (start - 64, boat.fine_z, 1536)))

    def test_forced_exit_remains_private(self):
        boat = self.moving_boat()
        moor_boat(self.owner, self.record, docked=False)
        detach_deck(self.owner)
        integrate_boats([self.owner], 1)
        self.assertEqual(boat.speed, 0)
        select_boats(self.guest)
        self.assertEqual(build_worldentity_packets(self.guest)[0][1], bytes([1, 0]))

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
        self.guest.varps = Mock()
        self.guest.cur_x, self.guest.cur_z = self.dock.ret
        self.guest.cur_level = self.dock.level
        self.owner.logged_in = True
        self.owner.fully_ready = True
        server = SimpleNamespace(_players={1: self.owner}, sailing_content=SimpleNamespace(boats=self.boats))
        for model, capacity in ((RAFT_TYPE, 2), (SKIFF_TYPE, 5), (SLOOP_TYPE, 10)):
            with (
                self.subTest(boat=model.key),
                patch("api.sailing.sailing_ui_helpers._fade_to_black"),
                patch("api.sailing.sailing_ui_helpers._fade_from_black"),
                patch("api.sailing.sailing_ui_helpers._flush_varps"),
                patch.object(gangplank, "_enter_guest_deck") as enter,
                patch("api.player_output.dialogs.mesbox") as message,
            ):
                self.owner.sailing_boat_type = model
                self.record.guests = {object() for _ in range(capacity - 2)}
                gangplank._board_boat_of(self.guest, self.dock, server, "Owner")
                process_queues(self.guest)
                enter.assert_called_once_with(self.guest, self.owner, self.record, self.dock)
                gangplank._board_boat_of(self.guest, self.dock, server, "Owner")
                self.record.guests.add(object())
                process_queues(self.guest)
                message.assert_called_once_with(self.guest, gangplank._GUEST_REFUSALS["full"], None)
                enter.assert_called_once()

    def test_guest_leave_follows_drifting_hull_but_rejects_recycled_deck(self):
        guest = self.guest
        guest.varps = Mock()
        guest.sailing_guest_boat = self.record
        guest.worldentity_ride = (1024, 3050, 3193, 0)
        with (patch("api.sailing.sailing_ui_helpers._fade_to_black"),
              patch("api.sailing.sailing_ui_helpers._fade_from_black") as reveal,
              patch("api.sailing.sailing_ui_helpers._flush_varps"),
              patch.object(gangplank, "_leave_guest") as leave,
              patch.object(gangplank, "telejump"), patch.object(gangplank, "_synth_sound"),
              patch.object(gangplank, "mes")):
            gangplank._disembark_guest(guest, self.record, self.dock, Mock())
            self.assertFalse(is_delayed(guest))
            guest.worldentity_ride = (1024, 3051, 3193, 0)
            process_queues(guest)
            leave.assert_called_once_with(guest)
            process_queues(guest)
            gangplank._disembark_guest(guest, self.record, self.dock, Mock())
            with patch.object(current_world(), "live_boats", {1024: SimpleNamespace(allocation=object())}):
                process_queues(guest)
            leave.assert_called_once()
            self.assertEqual(reveal.call_count, 2)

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
            varps=SimpleNamespace(get_varbit=lambda bit: int(bit == boat_slot_varbit(2, _SLOT_OWNED)), set_varbit=Mock()),
        )
        state = get_sailing_state(session)
        state.record(2, "raft", BoatLocation("docked", dock.name))
        server = Mock()
        with (
            patch("api.player_output.dialogs.mesbox") as message,
            patch("api.sailing.sailing_ui_helpers._fade_to_black"),
            patch("api.sailing.sailing_ui_helpers._fade_from_black") as reveal,
            patch.object(gangplank, "_set_varbit"),
            patch.object(gangplank, "_flush_varps"),
            patch("api.sailing.sailing_ui_helpers._flush_varps"),
            patch.object(gangplank, "_board_owner", return_value=None) as board,
        ):
            gangplank._resolve_and_start_board(session, dock, 2, server)
            message.assert_called_once()
            self.assertFalse(is_delayed(session))
            session.cur_x = dock.ret[0]
            gangplank._resolve_and_start_board(session, dock, 2, server)
            session.cur_level += 1
            process_queues(session)
            board.assert_not_called()
            reveal.assert_called_once_with(session)
            self.assertFalse(hasattr(session, "sailing_dock"))
            self.assertEqual(state.boats[2].location, BoatLocation("docked", dock.name))
            session.cur_level = dock.level
            gangplank._resolve_and_start_board(session, dock, 2, server)
            process_queues(session)
            board.assert_called_once_with(session, server)
            self.assertEqual(session.sailing_data_slot, 2)
            self.assertIs(session.sailing_dock, dock)
            process_queues(session)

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
                                  _shipyard_boat_slot=2, _shipyard_region=object(), ui=InterfaceState(),
                                  varps=SimpleNamespace(get_varbit=lambda key: int(key == boat_slot_varbit(2, _SLOT_OWNED))))
        server = SimpleNamespace(
            sailing_content=SimpleNamespace(
                boats={1: SailingBoatDefinition(9998, 1, "Fixture", 15, 5, 3750)},
                boat_parts={1: SimpleNamespace(upgrades={"sails": (1, 2), "keel": (3,)})},
            ),
        )
        with ExitStack() as stack:
            stack.enter_context(patch("api.player_output.ui_api._send_now"))
            for name in ("_set_varbit", "_flush_varps", "run_client_script"):
                stack.enter_context(patch.object(shipyard, name))
            set_varp = stack.enter_context(patch.object(shipyard, "_set_varp"))
            shipyard._open_customisation(session, server)
            self.assertTrue(session.ui.has_event(939, 17, 1, IfEvent.IfScriptTrigger))
            self.assertFalse(session.ui.has_event(939, 17, 2, IfEvent.IfScriptTrigger))
            set_varp.assert_called_once_with(session, shipyard.VP_CUST_BOAT, 9998)
            shipyard._set_varbit.assert_any_call(session, shipyard.VB_CUST_BOAT_SLOT, 2)

    def test_placeholder_click_requires_the_current_empty_hotspot_and_owner(self):
        from api.instances.instance_region import InstanceRegion
        from api.sailing.facility_definitions import SailingFacilityDefinitions, SailingHotspotDefinition

        region = InstanceRegion(0, 0, 6400, 64, 0, 0, 8, 8)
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
        session.ui = InterfaceState()
        session.varps.set_varbit = values.__setitem__
        session.varps.set_varp = Mock()
        server.sailing_content.boats = {1: SimpleNamespace(row_id=9998)}
        with (patch("api.player_output.ui_api._send_now"), patch.object(shipyard, "_flush_varps")):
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
            self.assertFalse(getattr(session, "open_modal_ifaces", None))
            values[boat_slot_varbit(2, _SLOT_OWNED)] = 1
            shipyard._handle_placeholder_click(session, info, server)
            self.assertEqual(session.main_modal_data.edit.index, 0)
            session._shipyard_region = InstanceRegion(1, 0, 6400, 64, 0, 0, 8, 8)
            process_queues(session)
            self.assertFalse(values.get(shipyard.VB_BUSY))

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
        session.varps = PlayerVarps(VarbitStore())
        session.varps.store.defs.update(loaded_dumps().varbit_defs)
        session.varps.set_varbit(boat_slot_varbit(2, _SLOT_OWNED), 1)
        get_sailing_state(session).record(2, "skiff", BoatLocation("docked", self.dock.name))
        session.player_info_state = PlayerInfoState(1)
        with (patch("api.sailing.sailing_ui_helpers._fade_to_black"),
              patch("api.sailing.sailing_ui_helpers._fade_from_black"),
              patch("api.sailing.sailing_ui_helpers._flush_varps"),
              patch.object(shipyard, "_shipyard_teleport") as transfer):
            shipyard._shipyard_boat_selected(session, self.dock, 2, Mock())
            telejump(session, 3200, 3200, 0)
            process_queues(session)
            transfer.assert_not_called()
            self.assertFalse(is_delayed(session))
            self.assertIsNone(getattr(session, "_shipyard_return_coords", None))
            telejump(session, *self.dock.return_coords)
            shipyard._shipyard_boat_selected(session, self.dock, 2, Mock())
            process_queues(session)
            self.assertIs(session._shipyard_boat_type, SKIFF_TYPE)
            transfer.assert_called_once()
            telejump(session, 3200, 3200, 0)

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
        self.enterContext(patch.object(current_world(), "live_boats", live))

        with ExitStack() as stack:
            for name in ("mes", "_set_aboard_varbits", "_flush_varps", "_remember_dock",
                         "telejump", "_synth_sound", "open_sidepanel", "run_client_script",
                         "_play_music", "queue_action"):
                stack.enter_context(patch.object(gangplank, name))
            stack.enter_context(patch.object(gangplank, "_instance_coord", return_value=(6201, 41)))
            alloc = stack.enter_context(patch.object(boat_scene, "alloc_boat_instance"))
            alloc.return_value = SimpleNamespace(base_x=6300, base_z=40)
            embark = stack.enter_context(patch.object(gangplank, "enter_owner_deck", wraps=deck_entry.enter_owner_deck))
            stack.enter_context(patch.object(boat_scene, "next_we_index", side_effect=[1026, 1027, 1028, 1029]))
            stack.enter_context(patch("api.player_output.dialogs.mesbox"))
            stack.enter_context(patch.object(boat_scene, "place_deck_locs", return_value=()))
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
                world_id=387, world_entity_types={1: WorldEntityType(1, bounds_width=128, bounds_height=256)},
                sailing_content=SimpleNamespace(
                    boats=self.boats,
                    facilities=object(),
                    boat_parts={0: parts},
                    appearance=SimpleNamespace(name_word_limits=(0, 200, 100)),
                ),
            )

            owner.varps.get_varbit.side_effect = lambda key: 4 if key == boat_slot_varbit(1, _SLOT_SAIL) else 0
            gangplank._board_owner(owner, server)
            self.assertEqual(self.record.state.acceleration, 128)
            self.assertEqual(self.record.state.max_speed, 256)
            self.assertEqual(gangplank._set_aboard_varbits.call_args.kwargs["fitted_parts"].tier("sails"), 4)
            self.assertIs(gangplank._set_aboard_varbits.call_args.kwargs["boat_definition"], self.boats[0])
            self.assertIs(owner.sailing_region, self.record.region)
            self.assertEqual(tracker.own_index, 1024)
            alloc.assert_not_called()
            self.assertEqual(list(live), [1024])
            embark.reset_mock()

            # The remembered allocation is gone even though its numerical index is tracked.
            replacement = BoatRecord(1024, self.record.state, None, self.record.region, 0,
                                     1, 1, b"", None, lambda _: ())
            live[1024] = replacement
            tracker.own_index = None
            tracker.allocations[1024] = replacement.allocation
            owner.sailing_moored_boat = self.record
            owner.sailing_moored_slot = 1
            owner.sailing_boat = owner.sailing_region = owner.worldentity_ride = None
            owner.player_info_state = SimpleNamespace(_we_pending=None)
            owner.build_center_x, owner.build_center_z = self.dock.ret
            with (patch.object(boat_scene, "get_region_manager") as manager,
                  patch.object(server, "world_entity_types", {})):
                self.assertIsNone(gangplank._board_owner(owner, server))
                manager.return_value.free.assert_called_once_with(alloc.return_value)
                self.assertIsNone(owner.sailing_region)
                self.assertIsNone(owner.worldentity_ride)
                self.assertIsNone(owner.sailing_boat)
                self.assertIsNone(owner.player_info_state._we_pending)
                self.assertIsNone(tracker.seed)
                self.assertEqual((owner.build_center_x, owner.build_center_z), self.dock.ret)
                self.assertIs(live[1024], replacement)
                self.assertEqual(list(live), [1024])
            alloc.reset_mock()
            embark.reset_mock()
            gangplank._board_owner(owner, server)
            self.assertIs(live[1024], replacement)
            self.assertIsNone(tracker.own_index)
            self.assertEqual(owner.worldentity_ride[0], 1026)
            fitted = parts.spec_for(RAFT_TYPE, parts.fitted(owner.varps, 1))
            self.assertEqual(owner.sailing_boat_type.sail.linen_loc_id, 29507)
            alloc.assert_called_once_with(fitted)
            embark.assert_called_once_with(
                owner, fitted, self.dock, server.sailing_content.facilities, slot=1, restoring=False, starter=True,
                acceleration=128, base_speed=256, pose=None, world_entity_types=server.world_entity_types,
            )

            rimmington = DOCK_BY_NAME["Rimmington"]
            owner.sailing_dock = rimmington
            saved = get_sailing_state(owner)
            saved.record(1, "raft", BoatLocation("docked", rimmington.name, (2927 * 128, 3175 * 128, 0)))
            gangplank._board_owner(owner, server)
            self.assertIsNone(embark.call_args.kwargs["pose"])

            nearby_pose = (2902 * 128, 3225 * 128, 512)
            saved.record(1, "raft", BoatLocation("docked", rimmington.name, nearby_pose))
            gangplank._board_owner(owner, server)
            self.assertEqual(embark.call_args.kwargs["pose"], nearby_pose)

            # The last legal disembark tile plus a full braking step.
            x, z = rimmington.ret
            coasted = ((x + 16) * 128 + 63, z * 128 + 33, 1536)
            self.assertFalse(gangplank.pose_at_dock(rimmington, *coasted[:2], rimmington.level))
            saved.record(1, "raft", BoatLocation("docked", rimmington.name, coasted))
            persisted = json.loads(json.dumps(saved.to_save()))
            owner.sailing_state = type(saved).from_save(owner, persisted)
            gangplank._board_owner(owner, server)
            self.assertEqual(embark.call_args.kwargs["pose"], coasted)
            self.assertEqual(owner.sailing_boat.fine_x, coasted[0])


class BoatSelectionPackets(unittest.TestCase):
    def setUp(self):
        self.bus = EventBus()
        self.server = SimpleNamespace(packet_registry=PacketHandlerRegistry())
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        self.board = self.enterContext(patch.object(gangplank, "_resolve_and_start_board",
                                                    wraps=gangplank._resolve_and_start_board))
        boat_lifecycle.BoatSelectionPlugin().startup(self.bus, self.server)
        self.inputs = PlayerInputProcess(Mock(), InteractionDispatcher(None, None), self.bus, None, Mock(),
                                         packet_registry=self.server.packet_registry)
        self.dock = DOCK_BY_NAME["Port Sarim"]
        self.player = player = PlayerSession("Sailor", 1, None, None, None, Mock(),
                                             fully_ready=True, packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.incoming_packets = deque()
        player.ui = InterfaceState(self.bus)
        player.combat = CombatState()
        store = VarbitStore()
        store.defs.update(loaded_dumps().varbit_defs)
        player.varps = PlayerVarps(store)
        player.cur_x, player.cur_z = self.dock.ret
        player.cur_level = self.dock.level
        for slot in (1, 5):
            player.varps.set_varbit(boat_slot_varbit(slot, _SLOT_OWNED), 1)

    def open_board(self):
        x, z = self.dock.loc
        gangplank._select_boat(self.player, dict(x=x, z=z), self.server)
        self.assertEqual(self.player.open_modal_ifaces, [934])

    def send(self, packet):
        opcode, payload = packet
        self.player.incoming_packets.append((opcode[0], payload))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def test_revoked_boat_events_leave_selection_open(self):
        uid = 934 << 16 | 5
        for packet in (resume_pause_button(uid, 1), if_buttonx(uid, 1, 1)):
            with self.subTest(packet=packet[0]):
                self.open_board()
                self.player.ui.clear_events(934)
                self.send(packet)
                self.assertEqual(self.player.open_modal_ifaces, [934])
                self.board.assert_not_called()
                self.assertEqual(len(self.player.inv_transmitted), 6)

    def contexts(self):
        return [call.kwargs["context"] for call in self.player.packet_writer.send_raw.call_args_list]

    def assert_stopped(self, count=1):
        player = self.player
        self.assertIsNone(player.main_modal_data)
        self.assertNotIn(934, player.ui.events)
        self.assertFalse(player.inv_transmitted)
        self.assertEqual(player.varps.get_varbit(varbits.sailing_boat_selection_type), 0)
        self.assertEqual(player.varps.get_varp(varps.sailing_boat_selection_current_dock), -1)
        self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 2)
        output = self.contexts()
        # Logout still tears down inventory subscriptions but has no chat to restore.
        self.assertEqual(output.count("CS2_2158"), count if player.logged_in else count - 1)
        self.assertFalse(player.ui.keyboard_owners)
        for inv in (95, 963, 964, 965, 966, 967):
            self.assertEqual(output.count(f"UPDATE_INV_STOPTRANSMIT(inv={inv})"), count)

    def test_failed_scene_from_registered_selection_restores_shore_ui(self):
        player = self.player
        self.server.sailing_content = Mock(boat_parts={0: Mock()})
        self.server.sailing_content.boat_parts[0].spec_for.return_value = RAFT_TYPE
        self.server.world_entity_types = {}
        self.open_board()
        self.send(resume_pause_button(934 << 16 | 5, 5))
        self.assert_stopped()
        with (patch.object(boat_scene, "alloc_boat_instance") as allocate,
              patch.object(boat_scene, "get_region_manager") as manager):
            process_queues(player)
            manager.return_value.free.assert_called_once_with(allocate.return_value)
        self.assertIsNone(getattr(player, "worldentity_ride", None))
        self.assertIsNone(getattr(player.player_info_state, "_we_pending", None))
        self.assertEqual(player.varps.get_varbit(gangplank.VB_BUSY), 0)
        self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 0)
        self.open_board()

    def test_checked_slot_routes_consume_once_before_boarding_tick(self):
        player = self.player
        self.open_board()
        uid = 934 << 16 | 5
        resume = resume_pause_button(uid, 5)
        click = if_buttonx(uid, 1, 5)
        delay(player, 1)
        self.send(resume)
        self.send(click)
        process_queues(player)
        for invalid in (if_buttonx(uid, 2, 5), if_buttonx(uid, 1, 0), resume_pause_button(uid, 6),
                        resume_pause_button(uid + 1, 5), if_buttonx(uid + 1, 1, 5)):
            self.send(invalid)
        player.ui.set_events(934, 5, 5, 5, IfEvent.PauseButton)
        self.send(click)
        self.board.assert_not_called()
        self.assertEqual(player.open_modal_ifaces, [934])
        self.send(resume)
        delay(player, 0)
        self.send(click)
        self.send(resume)
        self.board.assert_called_once_with(player, self.dock, 5, self.server, restore_minimap=0)
        self.assertEqual(player.open_modal_ifaces, [])
        self.assert_stopped()
        output = self.contexts()
        close = next(i for i, name in enumerate(output) if name.startswith("IF_CLOSESUB"))
        self.assertEqual(output[close - 1], "CS2_2158")
        self.assertTrue(output[close + 1].startswith("IF_SETTEXT"))
        with patch.object(gangplank, "_board_owner", return_value=None) as board:
            process_queues(player)
            board.assert_called_once_with(player, self.server)
            self.assertEqual(player.sailing_data_slot, 5)

    def test_reopen_as_shipyard_replaces_grants_and_queues_only_customisation(self):
        player = self.player
        self.open_board()
        npc_id, dock = next(iter(shipyard.DOCK_BY_SHIPWRIGHT_ID.items()))
        shipyard._handle_shipwright_customise(player, {}, self.server, SimpleNamespace(type_id=npc_id))
        self.assertEqual(player.varps.get_varbit(varbits.sailing_boat_selection_type), 2)
        self.assertEqual(player.varps.get_varp(varps.sailing_boat_selection_current_dock), dock.dbrow)
        self.assertEqual(len(player.inv_transmitted), 6)
        self.assertFalse(player.ui.has_event(934, 8, -1, IfEvent.Op1))
        self.send(if_buttonx(934 << 16 | 8, 1))
        player.ui.set_events(934, 5, 1, 1, IfEvent.Op1)
        self.send(resume_pause_button(934 << 16 | 5, 1))
        self.assertEqual(player.open_modal_ifaces, [934])
        self.send(if_buttonx(934 << 16 | 5, 1, 1))
        self.assert_stopped(2)
        self.board.assert_not_called()
        with patch.object(shipyard, "_shipyard_teleport") as teleport:
            process_queues(player)
            teleport.assert_called_once_with(player, self.server)
            self.assertIs(player._shipyard_dock, dock)
            self.assertEqual(player._shipyard_boat_slot, 1)
            telejump(player, 3200, 3200)

    def test_shipyard_fade_restores_ui_and_holds_input_for_three_ticks(self):
        player = self.player
        with (patch.object(shipyard, "_shipyard_teleport") as transfer,
              patch.object(shipyard, "_play_music") as music):
            shipyard._shipyard_boat_selected(player, self.dock, 1, self.server)
            for tick in range(4):
                self.assertEqual(is_delayed(player), tick < 3)
                self.assertEqual(player.varps.get_varbit(varbits.busy), int(tick < 2))
                self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 2 if tick < 2 else 0)
                self.assertEqual(transfer.call_count, int(tick >= 1))
                self.assertEqual(music.call_count, int(tick >= 2))
                process_queues(player)

    def test_death_during_fade_cancels_transfer_and_preserves_other_delay(self):
        player = self.player
        with patch.object(shipyard, "_shipyard_teleport") as transfer:
            shipyard._shipyard_boat_selected(player, self.dock, 1, self.server)
            delay(player, 5)
            player_death(player, player.combat)
            process_queues(player)
            transfer.assert_not_called()
            self.assertTrue(is_delayed(player))
            self.assertEqual(player.varps.get_varbit(varbits.busy), 0)
            self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 0)
            self.assertIsNone(player._movement_script)

    def test_logout_during_fade_releases_state_without_reveal(self):
        player = self.player
        with (patch.object(shipyard, "_shipyard_teleport") as transfer,
              patch("api.sailing.sailing_ui_helpers._fade_from_black") as reveal):
            shipyard._shipyard_boat_selected(player, self.dock, 1, self.server)
            PlayerLogoutProcess({}, Mock()).queue_logout(player)
            process_queues(player)
            transfer.assert_not_called()
            reveal.assert_not_called()
            self.assertFalse(is_delayed(player))
            self.assertEqual(player.varps.get_varbit(varbits.busy), 0)
            self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 0)

    def test_interrupt_after_transfer_preserves_new_modal_and_previous_minimap(self):
        player = self.player
        player.varps.set_varbit(varbits.minimap_state, 1)
        with (patch.object(shipyard, "_shipyard_teleport"),
              patch.object(shipyard, "_play_music") as music,
              patch("api.sailing.sailing_ui_helpers.player_packets.minimap", wraps=player_packets.minimap) as minimap):
            shipyard._shipyard_boat_selected(player, self.dock, 1, self.server)
            process_queues(player)
            from content.skills.sailing.sailing_defs import SLOT_OVERLAY_ATMO
            if_open_overlay(player, 123, SLOT_OVERLAY_ATMO)
            player.busy_modal = other = object()
            telejump(player, 3200, 3200)
            process_queues(player)
            music.assert_not_called()
            self.assertIs(player.busy_modal, other)
            self.assertEqual(overlay_at(player, SLOT_OVERLAY_ATMO), 123)
            self.assertEqual(player.varps.get_varbit(varbits.busy), 1)
            self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 1)
            minimap.assert_called_with(1)

    def test_shipyard_rechecks_ownership_and_cancels_replaced_visit(self):
        player = self.player
        with patch.object(shipyard, "_shipyard_teleport") as transfer:
            shipyard._shipyard_boat_selected(player, self.dock, 1, self.server)
            shipyard._shipyard_boat_selected(player, self.dock, 5, self.server)
            player.varps.set_varbit(boat_slot_varbit(5, _SLOT_OWNED), 0)
            process_queues(player)
            transfer.assert_not_called()
            self.assertEqual(player.varps.get_varbit(varbits.busy), 0)
            self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 0)
            self.assertIsNone(getattr(player, "_shipyard_return_coords", None))

    def test_friend_requires_static_grant_and_opens_name_input_once(self):
        player = self.player
        self.open_board()
        uid = 934 << 16 | 8
        friend = if_buttonx(uid, 1)
        self.send(if_buttonx(uid, 1, 0))
        self.send(if_buttonx(uid, 2))
        self.send(resume_pause_button(uid, -1))
        delay(player, 1)
        self.send(friend)
        process_queues(player)
        player.ui.clear_events(934)
        self.send(friend)
        self.assertEqual(player.open_modal_ifaces, [934])
        self.assertNotIn("CS2_109", self.contexts())
        player.ui.set_events(934, 8, -1, -1, IfEvent.Op1)
        self.send(friend)
        self.send(friend)
        self.assert_stopped()
        self.assertEqual(self.contexts().count("CS2_109"), 1)
        self.assertEqual(player.pending_input.kind, "name")
        with patch.object(gangplank, "_board_boat_of") as board:
            if_open_main_modal(player, 212)
            self.send(resume_namedialog("Owner"))
            board.assert_not_called()
        self.assertIsNone(player.pending_input)
        self.assertEqual(player.open_modal_ifaces, [212])
        self.board.assert_not_called()

    def test_walk_replacement_and_logout_discard_selection(self):
        player = self.player
        self.open_board()
        self.send(encode_game_click(MoveGameClick(player.cur_x + 1, player.cur_z, 0)))
        self.assert_stopped()
        self.open_board()
        other = object()
        if_open_main_modal(player, 212, data=other)
        self.send(resume_pause_button(934 << 16 | 5, 1))
        self.send(if_buttonx(934 << 16 | 8, 1))
        self.assertIs(player.main_modal_data, other)
        self.assertEqual(player.open_modal_ifaces, [212])
        self.open_board()
        logout = PlayerLogoutProcess({}, Mock())
        logout.queue_logout(player)
        logout.queue_logout(player)
        self.assert_stopped(3)
        self.board.assert_not_called()

    def test_browser_replays_selection_grants_and_close(self):
        browser = BrowserWidgetActions()
        packets = {ServerProt.IF_OPENSUB: "if_open_sub", ServerProt.IF_SETEVENTS_V2: "if_set_events_v2",
                   ServerProt.IF_CLOSESUB: "if_close_sub"}

        def record(prot, payload, **_):
            if prot in packets:
                browser.record(packets[prot], payload)

        self.player.packet_writer.send_raw.side_effect = record
        self.open_board()
        uid = 934 << 16 | 5
        self.assertTrue(browser.allows_resume(uid, 1, self.bus))
        self.assertTrue(browser.allows_action(uid, 1, 5, self.bus, self.player))
        self.assertTrue(browser.allows_action(uid + 3, 1, -1, self.bus, self.player))
        self.assertFalse(browser.allows_resume(uid, 0, self.bus))
        self.send(if_buttonx(uid + 3, 1))
        self.assertFalse(browser.allows_resume(uid, 1, self.bus))
        self.assertFalse(browser.allows_action(uid + 3, 1, -1, self.bus, self.player))
