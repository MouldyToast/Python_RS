"""Helm inputs, one-tick sail animation settles and revision-243 settings."""

from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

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
            username="Skipper", cur_x=6435, cur_z=43,
            sailing_boat_type=fitted, sailing_boat=self.boat,
            sailing_region=SimpleNamespace(base_x=6432, base_z=32),
            worldentity_ride=(1, 3046, 3187, 0), player_info_state=Mock(),
            varps=SimpleNamespace(get_varbit=lambda key: self.values.get(key, 0),
                                  set_varbit=self.values.__setitem__),
        )
        self.ops = self.enterContext(patch.object(helm, "_we_sail_block"))
        self.down_idle = self.enterContext(patch.object(helm, "_play_sail_anims"))
        self.sound = self.enterContext(patch.object(helm, "_synth_sound"))
        for name in ("_flush_varps", "_send_reset_interaction_mode",
                     "_send_set_interaction_mode", "run_client_script"):
            self.enterContext(patch.object(helm, name))

    def use_button(self, slot):
        helm.handle_speed_button(self.session, op=1, sub=slot)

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
