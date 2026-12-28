"""Helm inputs, one-tick sail animation settles and revision-243 settings."""

from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

from api.sailing.boat_movement import tick_boat
from content.skills.sailing import sailing_helm as helm
from api.sailing.boat import BoatState
from api.sailing.boat_collision import BoatHull
from content.skills.sailing.sailing_boat import handle_set_heading
from content.skills.sailing.sailing_defs import (
    FACILITY_LOCKEDIN_NAVIGATING, MOVE_MODE_FULL, MOVE_MODE_HALF,
    MOVE_MODE_HELM_IDLE, MOVE_MODE_REVERSE, MOVE_MODE_STOPPED, SLOOP_TYPE,
    VB_BOAT_FACILITY_LOCKEDIN, VB_BUSY, VB_KEEP_SAILING_WHEN_LEAVING_HELM,
    VB_SIDEPANEL_MOVE_MODE, VB_SIDEPANEL_SAIL_BUTTON,
    VB_START_BOAT_WHEN_SETTING_HEADING,
)
from content.skills.sailing.sailing_spyglass import release_helm_for_charting
from engine.game.player_queue import process_queues


class SailingHelmTests(TestCase):
    def setUp(self):
        self.values = {
            VB_BOAT_FACILITY_LOCKEDIN: FACILITY_LOCKEDIN_NAVIGATING,
            VB_SIDEPANEL_MOVE_MODE: MOVE_MODE_HELM_IDLE,
        }
        # Supply fitted anchors explicitly in this cache-independent fixture.
        self.sail = replace(SLOOP_TYPE.sail, wood_tile=(3844, 6442), linen_tile=(3844, 6443), linen_loc_id=29526)
        fitted = replace(SLOOP_TYPE, sail=self.sail, helm_tile=(3843, 6443))
        self.boat = BoatState(1, 390000, 408000, 0, 0, 192, 64, BoatHull(384, 1280, offset_z=-256))
        self.boat.at_helm = True
        self.session = SimpleNamespace(
            username="Skipper", player_index=0x123, cur_x=6435, cur_z=43,
            sailing_boat_type=fitted, sailing_boat=self.boat,
            sailing_region=SimpleNamespace(base_x=6432, base_z=32),
            worldentity_ride=(1, 3046, 3187, 0), player_info_state=Mock(),
            varps=SimpleNamespace(get_varbit=lambda key: self.values.get(key, 0),
                                  set_varbit=self.values.__setitem__),
        )
        self.packets = self.enterContext(patch.object(helm, "_pkt"))
        self.ops = self.enterContext(patch.object(helm, "_we_sail_block"))
        self.down_idle = self.enterContext(patch.object(helm, "_play_sail_anims"))
        self.sound = self.enterContext(patch.object(helm, "_synth_sound"))
        for name in ("_flush_varps", "_send_reset_interaction_mode",
                     "_send_set_interaction_mode", "run_client_script"):
            self.enterContext(patch.object(helm, name))

    def test_camera_targets_only_the_occupied_boat_then_the_player(self):
        self.values[VB_BOAT_FACILITY_LOCKEDIN] = 0
        self.boat.at_helm = False
        ride = self.session.worldentity_ride
        self.session.worldentity_ride = (2, *ride[1:])
        helm._navigate(self.session, {})
        self.packets.assert_not_called()
        self.session.worldentity_ride = ride
        helm._navigate(self.session, {})
        helm._navigate(self.session, {})
        self.assertEqual(self.packets.call_count, 1)
        self.assertEqual(self.packets.call_args.args[1:3], ((93, 5), bytes.fromhex("fe 01 00 00 00")))
        helm._stop_navigating(self.session, {}, transferring=True)
        self.assertEqual(self.packets.call_args.args[1:3], ((93, 5), bytes.fromhex("00 23 01 00 00")))

    def use_button(self, slot):
        helm.handle_speed_button(self.session, slot)

    def last_sequences(self):
        return [seq for op, _, seq, *_ in self.ops.call_args.args[2] if op == "anim"]

    def test_half_speed_unset_uses_half_to_down_and_discards_stale_settle(self):
        self.use_button(2)
        self.assertEqual(self.boat.target_speed, 96)
        self.assertEqual(self.last_sequences(), list(self.sail.anim_down_to_half))
        helm.handle_sail_unset(self.session, None, {})
        self.assertEqual(self.boat.target_speed, 0)
        self.assertEqual(self.last_sequences(), list(self.sail.anim_half_to_down))
        self.sound.assert_called_with(self.session, self.sail.synth_stop)
        process_queues(self.session)
        self.assertEqual(self.ops.call_count, 2)
        self.down_idle.assert_called_once_with(self.session, self.session.sailing_region)

    def test_reverse_keeps_cloth_down_and_unset_stops_it(self):
        self.use_button(1)
        self.assertEqual(self.values[VB_SIDEPANEL_MOVE_MODE], MOVE_MODE_REVERSE)
        self.assertEqual(self.values[VB_SIDEPANEL_SAIL_BUTTON], 1)
        self.assertEqual(self.last_sequences(), list(self.sail.anim_down_idle))
        tick_boat(self.boat)
        self.assertEqual(self.boat.speed, -64)
        helm.handle_sail_unset(self.session, None, {})
        self.assertEqual(self.values[VB_SIDEPANEL_MOVE_MODE], MOVE_MODE_STOPPED)
        self.assertEqual(self.values[VB_SIDEPANEL_SAIL_BUTTON], 0)
        self.assertEqual(self.ops.call_args.args[2][0][-1], self.sail.opflags_down)

    def test_heading_settings_use_requested_heading_on_departure(self):
        for move_mode, option, expected in (
            (MOVE_MODE_HELM_IDLE, 0, MOVE_MODE_FULL),
            (MOVE_MODE_HELM_IDLE, 2, MOVE_MODE_HELM_IDLE),
            (MOVE_MODE_STOPPED, 1, MOVE_MODE_FULL),
            (MOVE_MODE_STOPPED, 0, MOVE_MODE_STOPPED),
        ):
            with self.subTest(mode=move_mode, option=option):
                self.values[VB_SIDEPANEL_MOVE_MODE] = move_mode
                self.values[VB_START_BOAT_WHEN_SETTING_HEADING] = option
                handle_set_heading(self.session, 12, {})
                self.assertEqual(self.boat.target_angle, 1536)
                self.assertEqual(self.values[VB_SIDEPANEL_MOVE_MODE], expected)

    def test_helm_release_preserves_requested_under_sail_setting(self):
        self.use_button(0)
        self.values[VB_KEEP_SAILING_WHEN_LEAVING_HELM] = 1
        helm._stop_navigating(self.session, {})
        process_queues(self.session)
        self.assertEqual(self.packets.call_args.args[1:3], ((93, 5), bytes.fromhex("00 23 01 00 00")))
        self.assertFalse(self.boat.at_helm)
        self.assertEqual(self.values[VB_SIDEPANEL_MOVE_MODE], MOVE_MODE_FULL)
        self.assertEqual(self.boat.target_speed, 192)
        self.assertEqual(self.last_sequences(), [SLOOP_TYPE.helm.loc_inactive, *self.sail.anim_full_loop])
        self.down_idle.assert_not_called()

    def test_normal_release_delays_stop_and_charting_stops_immediately(self):
        self.use_button(2)
        helm._stop_navigating(self.session, {})
        self.assertEqual(self.boat.target_speed, 96)
        self.assertEqual(self.last_sequences(), [*self.sail.anim_half_to_down, SLOOP_TYPE.helm.loc_inactive])
        process_queues(self.session)
        self.assertEqual(self.boat.target_speed, 0)

        self.boat.at_helm = True
        self.values[VB_BOAT_FACILITY_LOCKEDIN] = FACILITY_LOCKEDIN_NAVIGATING
        self.values[VB_KEEP_SAILING_WHEN_LEAVING_HELM] = 1
        self.use_button(1)
        release_helm_for_charting(self.session)
        self.assertEqual(self.packets.call_count, 2)
        self.assertEqual(self.packets.call_args.args[1:3], ((93, 5), bytes.fromhex("00 23 01 00 00")))
        self.assertEqual(self.values[VB_BUSY], 1)
        self.assertEqual(self.values[VB_SIDEPANEL_MOVE_MODE], MOVE_MODE_STOPPED)
        self.assertEqual(self.boat.target_speed, 0)
        self.assertEqual(self.ops.call_args.args[2][0][-1], self.sail.opflags_down)

    def test_mid_sail_gust_uses_half_speed_loop_and_retains_trim_on_raise(self):
        from content.skills.sailing import sailing_trim as trim

        self.use_button(2)
        with (patch.object(trim, "_we_sail_block", self.ops), patch.object(trim, "mes"),
              patch.object(trim, "_synth_sound"), patch.object(trim, "run_client_script")):
            trim._fire_gust(self.session)
        self.assertEqual(self.ops.call_count, 2)
        ops = self.ops.call_args.args[2]
        self.assertEqual([op[2] for op in ops if op[0] == "anim"], list(self.sail.anim_half_loop))
        self.use_button(2)
        self.assertEqual(self.ops.call_args.args[2][0][-1], self.sail.opflags_trim)

    def prepare_trim(self):
        from api.sailing.boat_manager import BoatRecord
        from content.skills.sailing.sailing_gangplank import SailingGangplankScript
        from engine.events.event_bus import EventBus
        from engine.packet_handler_registry import PacketHandlerRegistry
        from engine.world import WorldState, world_scope
        from net.player_info import PlayerInfoState

        world = WorldState()
        self.enterContext(world_scope(world))
        session = self.session
        session.build_center_x, session.build_center_z = 3046, 3187
        session.player_info_state = PlayerInfoState(1)
        session.player_info_state.needs_appearance = False
        session.varps.set_varp = Mock()
        self.values[VB_SIDEPANEL_MOVE_MODE] = MOVE_MODE_FULL
        self.record = world.live_boats[1] = BoatRecord(
            1, self.boat, session, session.sailing_region, 2, 1, 1, b"", b"", Mock())
        self.bus = EventBus()
        server = MagicMock(packet_registry=PacketHandlerRegistry())
        self.pet = self.enterContext(patch("content.pets.pet.try_skilling_pet"))
        self.trim_server = server
        mast = SimpleNamespace(trim_xp=64, boost_ticks=9)
        server.sailing_content.boat_parts[2].fitted_part.return_value = (4, mast)
        with (patch("content.skills.sailing.sailing_charting.register_charting"),
              patch("content.skills.sailing.sailing_spyglass.register_spyglass")):
            SailingGangplankScript().startup(self.bus, server)
        self.sent = self.enterContext(patch("api.sailing.boat_scene._send_now"))
        for target in ("api.player_output.output._send", "api.skills.skill_xp.stat_advance",
                       "api.sailing.boat_manager._flush_varps", "content.skills.sailing.sailing_trim.mes",
                       "content.skills.sailing.sailing_trim._synth_sound"):
            self.enterContext(patch(target))

    def trim(self):
        self.session._trim_gust_active = True
        self.assertTrue(self.bus.publish("loc_op1_text", hash("trim"), session=self.session,
                                         dispatcher=None, info={}))

    def test_trim_rolls_once_per_active_gust(self):
        from api.stats.stats import STAT_SAILING

        self.prepare_trim()
        self.trim()
        self.bus.publish("loc_op1_text", hash("trim"), session=self.session, dispatcher=None, info={})
        self.pet.assert_called_once_with(self.session, self.trim_server, STAT_SAILING, "trimming_sails")

    def test_trim_player_and_tracked_helm_output(self):
        from api.sailing.boat_manager import integrate_boats
        from net.player_masks import EXT_SEQUENCE, encode_sequence, pending_blocks
        from net.worldentity_info import WorldEntityTracker, select_boats

        self.prepare_trim()
        tracker = WorldEntityTracker()
        tracker.order.append(1)
        tracker.allocations[1] = self.record.allocation
        tracker.last[1] = (self.boat.fine_x, self.boat.fine_z, 0, 0)
        observer = SimpleNamespace(build_center_x=3046, build_center_z=3187,
                                   we_tracker=tracker, player_info_state=SimpleNamespace())
        pis = self.session.player_info_state
        sail = self.sail
        player, rider, tracked = {}, [], []
        for tick in range(11):
            process_queues(self.session)
            if tick == 0:
                self.trim()
            integrate_boats([self.session], tick, after_move=helm.tick_helm)
            select_boats(observer)
            if EXT_SEQUENCE in (blocks := pending_blocks(pis, None)):
                player[tick] = blocks[EXT_SEQUENCE]
            pis.clear_pending()
            prefix = f"WE_LOC_ANIM({sail.trim_loop_loc}@"
            rider.extend(tick for call in self.sent.call_args_list if call.args[-1].startswith(prefix))
            self.sent.reset_mock()
            tracked.extend(tick for _, packets in observer.player_info_state._we_events
                           for _, _, context in packets if context.startswith(prefix))
        self.assertEqual(player, {tick: encode_sequence((seq, 0)) for tick, seq in (
            (0, sail.trim_start_player), (3, sail.trim_loop_player), (4, sail.trim_loop_player),
            (7, sail.trim_loop_player), (9, sail.trim_end_player))})
        self.assertEqual(rider, [4])
        self.assertEqual(tracked, [4])
        self.assertFalse(self.session._trim_boosting)

    def test_lowering_and_retrimming_cannot_replay_the_previous_start(self):
        self.prepare_trim()
        self.trim()
        process_queues(self.session)
        helm.handle_sail_unset(self.session, None, {})
        helm.handle_sail_set(self.session, None, {})
        self.trim()
        self.sent.reset_mock()
        for _ in range(3):
            process_queues(self.session)
        self.sent.assert_not_called()
        process_queues(self.session)
        self.assertTrue(any(f"WE_LOC_ANIM({self.sail.trim_loop_loc}@" in call.args[-1]
                            for call in self.sent.call_args_list))

    def assert_trim_cancelled(self, leave, *args):
        from content.skills.sailing.sailing_trim import _TRIM_LOOP_START
        from engine.game.player_queue import has_action

        self.trim()
        self.assertTrue(has_action(self.session, _TRIM_LOOP_START))
        leave(self.session, *args)
        self.assertFalse(has_action(self.session, _TRIM_LOOP_START))
        self.assertFalse(self.session._trim_boosting)

    def test_trim_cancelled_on_release(self):
        self.prepare_trim()
        self.assert_trim_cancelled(helm._stop_navigating, {})

    def test_trim_cancelled_on_transfer(self):
        from content.skills.sailing.sailing_static_ship_hooks import _release_helm

        self.prepare_trim()
        self.assert_trim_cancelled(_release_helm)

    def test_trim_cancelled_on_disembark(self):
        from content.skills.sailing.sailing_gangplank import _clear_boat_state
        from net.worldentity_info import WorldEntityTracker

        self.prepare_trim()
        self.session.we_tracker = WorldEntityTracker()
        self.session.sailing_dock = None
        with patch("content.skills.sailing.sailing_gangplank._flush_varps"):
            self.assert_trim_cancelled(_clear_boat_state)
        self.assertEqual(self.packets.call_args.args[1:3], ((93, 5), bytes.fromhex("00 23 01 00 00")))
        self.assertIsNone(self.session.sailing_boat)

    def test_logout_retires_pending_trim_start(self):
        from engine.process.player_logout_process import PlayerLogoutProcess

        self.prepare_trim()
        self.trim()
        self.session.player_index = 1
        self.session.writer = Mock()
        logout = PlayerLogoutProcess({1: self.session}, Mock(), bus=self.bus)
        logout.queue_logout(self.session)
        logout.process()
        self.packets.assert_not_called()
        self.assertIsNone(self.session.sailing_boat)
        self.assertFalse(self.session._action_queue)
