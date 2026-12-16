"""Synthetic charting actions and cutscene lifecycle regression coverage."""

import unittest
from dataclasses import replace
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch

from or_cache.types.object_server_type import ObjectServerType
from api.sailing.boat_manager import RideContext
from api.sailing.charting_tables import ChartDescriptor, ChartInteraction, ChartType, SpyglassShot, SpyglassView
from content.skills.sailing import sailing_charting as chart, sailing_spyglass as spy
from content.skills.sailing.sailing_gangplank import SailingPersistence
from engine.map.zone.zone_key import ZoneKey


class ChartingLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tables = SimpleNamespace()
        self.record = SimpleNamespace(allocation=object())
        self.records = {9: self.record}
        self.bits = {spy.VB_FOV_CLAMP: 2, spy.VB_ROOFTOP_OVERRIDE: 1}
        self.varps = {spy.VP_OPT_AREASOUNDS_OVERRIDE: 42}
        self.session = SimpleNamespace(
            username="Fixture", worldentity_ride=(9, 100, 200, 0),
            player_info_state=Mock(), stats={spy.STAT_SAILING: (30, 0)},
            varps=SimpleNamespace(get_varbit=lambda key: self.bits.get(key, 0),
                                  set_varbit=self.bits.__setitem__,
                                  get_varp=lambda key: self.varps.get(key, 0),
                                  set_varp=self.varps.__setitem__))
        self.task = ChartDescriptor(10, 10, "Fixture", 20, None, False, ChartType.SPYGLASS,
                                    11, None, None, ChartInteraction(1, None, (100, 200), None, 10),
                                    SpyglassView((
                                        SpyglassShot(0, "moveto", 1, 2, 3, 232, 100),
                                        SpyglassShot(0, "lookat", 4, 5, 6, 232, 100),
                                        SpyglassShot(4, "lookat", 7, 8, 9, 1, 20),
                                        SpyglassShot(9, "moveto", 10, 11, 12, 50, 30),
                                        SpyglassShot(13, "lookat", 13, 14, 15, 5, 10),
                                    ), 22))
        self.stack = self.enterContext(ExitStack())
        self.stack.enter_context(patch("api.sailing.boat_manager._live_boats", self.records))
        self.stack.enter_context(patch("api.player_output.output._flush_varps"))
        self.complete = self.stack.enter_context(patch.object(chart, "_complete_chart_task"))
        self.chart_queue = self.stack.enter_context(patch("engine.game.player_queue.queue_action"))
        self.spy_queue = self.stack.enter_context(patch.object(spy, "queue_action"))
        self.stack.enter_context(patch.object(spy, "_find_nearby_spyglass_task", return_value=(10, self.task)))
        for name in ("_pkt", "_open_sub", "_flush", "_synth_sound", "_if_set_hide",
                     "run_client_script", "_cam_moveto_v3", "_cam_lookat_v3",
                     "_cam_shake_reset", "_cam_reset", "_cam_unlock",
                     "_close_cutscene_tabs", "_minimap_toggle", "mes"):
            self.stack.enter_context(patch.object(spy, name))
        self.restore_tabs = self.stack.enter_context(patch.object(spy, "_reopen_all_tabs"))
        self.hide = self.stack.enter_context(patch.object(spy, "_hide_ops"))
        self.close = self.stack.enter_context(patch.object(spy, "_if_close"))

    def chart_start(self):
        chart._start_chart_completion(self.session, 10, 100, 200, self.tables)
        return self.chart_queue.call_args.args[2]

    def spy_start(self):
        spy._on_spyglass_use(self.session, tables=self.tables)
        self.assertIsNotNone(self.session._spyglass_sequence)
        return self.spy_queue.call_args.args[2]

    def advance(self):
        callback = self.spy_queue.call_args.args[2]
        callback(self.session)

    def enter_cutscene(self):
        self.spy_start()
        for _ in range(3):
            self.advance()
        self.assertTrue(self.session._spyglass_sequence.entered)

    def test_ride_context_rejects_recycled_index_and_changed_level(self):
        context = RideContext.capture(self.session)
        self.assertTrue(context.matches(self.session))
        self.session.worldentity_ride = (9, 101, 200, 0)
        self.assertTrue(context.matches(self.session))
        self.session.worldentity_ride = (9, 101, 200, 1)
        self.assertFalse(context.matches(self.session))
        self.session.worldentity_ride = (9, 101, 200, 0)
        self.records[9] = SimpleNamespace(allocation=object())
        self.assertFalse(context.matches(self.session))

    def test_loc_and_npc_handlers_use_the_same_guard(self):
        loc = replace(self.task, type_table=ChartType.GENERIC)
        npc = replace(self.task, unique_id=11, type_table=ChartType.MERMAID_GUIDE,
                      interaction=ChartInteraction(None, 2, (100, 200), None, 10))
        tables = SimpleNamespace(by_id={10: loc, 11: npc},
                                 charts_by_loc={1: (10,)}, charts_by_npc={2: (11,)})
        chart._on_chart_loc_click(self.session, tables=tables, info={"id": 1, "x": 100, "z": 200})
        callback = self.chart_queue.call_args.args[2]
        chart._on_chart_npc_click(self.session, tables=tables, info={"id": 2, "x": 100, "z": 200})
        self.chart_queue.assert_called_once()
        callback(self.session)
        self.complete.assert_called_once_with(self.session, 10, tables=tables, loc_x=100, loc_z=200)
        chart._on_chart_npc_click(self.session, tables=tables, info={"id": 2, "x": 100, "z": 200})
        self.assertEqual(self.chart_queue.call_count, 2)
        self.session.worldentity_ride = None
        self.chart_queue.call_args.args[2](self.session)
        self.complete.assert_called_once()

    def test_deferred_charting_is_consume_once(self):
        callback = self.chart_start()
        callback(self.session)
        callback(self.session)
        self.complete.assert_called_once_with(self.session, 10, tables=self.tables, loc_x=100, loc_z=200)
        self.assertEqual(self.bits[spy.VB_BUSY], 0)

    def test_deferred_charting_rejects_deck_transfer(self):
        callback = self.chart_start()
        self.records[9] = SimpleNamespace(allocation=object())
        callback(self.session)
        self.complete.assert_not_called()
        self.assertEqual(self.bits[spy.VB_BUSY], 0)

    def test_cancelled_charting_does_not_consume_a_new_action(self):
        old = self.chart_start()
        chart.cancel_charting_for_save(self.session)
        current = self.chart_start()
        old(self.session)
        self.complete.assert_not_called()
        self.assertEqual(self.bits[spy.VB_BUSY], 1)
        current(self.session)
        self.complete.assert_called_once()

    def test_spyglass_full_sequence_restores_original_settings_and_commits_once(self):
        self.spy_start()
        for _ in range(9):
            self.advance()
        # The view has restored settings; the last callback commits.
        last = self.spy_queue.call_args.args[2]
        last(self.session)
        last(self.session)
        self.complete.assert_called_once_with(self.session, 10, tables=self.tables, loc_x=100, loc_z=200)
        self.assertIsNone(self.session._spyglass_sequence)
        self.assertEqual(self.bits[spy.VB_FOV_CLAMP], 2)
        self.assertEqual(self.bits[spy.VB_ROOFTOP_OVERRIDE], 1)
        self.assertEqual(self.varps[spy.VP_OPT_AREASOUNDS_OVERRIDE], 42)
        self.assertEqual(self.bits[spy.VB_BUSY], 0)
        self.restore_tabs.assert_called_once()
        self.close.assert_called_once()

    def test_spyglass_uses_per_view_ticks_and_exact_packets(self):
        self.spy_start()
        ticks = []
        for _ in range(10):
            ticks.append(self.spy_queue.call_args.args[1])
            self.advance()
        self.assertEqual(ticks, [1, 1, 2, 2, 2, 5, 4, 9, 3, 2])
        self.assertEqual([c.args[1:] for c in spy._cam_moveto_v3.call_args_list],
                         [(1, 2, 3, 232, 100), (10, 11, 12, 50, 30)])
        self.assertEqual([c.args[1:] for c in spy._cam_lookat_v3.call_args_list],
                         [(4, 5, 6, 232, 100), (7, 8, 9, 1, 20), (13, 14, 15, 5, 10)])
        self.complete.assert_called_once()

    def test_spyglass_aborts_after_ride_changes_mid_cutscene(self):
        self.enter_cutscene()
        self.session.worldentity_ride = None
        self.advance()
        self.complete.assert_not_called()
        self.assertIsNone(self.session._spyglass_sequence)
        self.assertEqual(self.bits[spy.VB_CUTSCENE_STATUS], 0)
        self.assertEqual(self.bits[spy.VB_BUSY], 0)
        self.restore_tabs.assert_called_once()
        self.hide.assert_called_with(self.session, False)
        self.close.assert_called_once()

    def test_spyglass_aborts_when_the_same_index_is_reallocated(self):
        self.enter_cutscene()
        self.records[9] = SimpleNamespace(allocation=object())
        self.advance()
        self.complete.assert_not_called()
        self.assertIsNone(self.session._spyglass_sequence)
        self.assertEqual(self.bits[spy.VB_BUSY], 0)
        self.assertEqual(self.bits[spy.VB_FOV_CLAMP], 2)
        self.restore_tabs.assert_called_once()

    def test_spyglass_aborts_if_hull_moves_out_of_original_range(self):
        self.spy_start()
        self.session.worldentity_ride = (9, 121, 200, 0)
        self.advance()
        self.complete.assert_not_called()
        self.assertIsNone(self.session._spyglass_sequence)
        self.assertEqual(self.bits[spy.VB_BUSY], 0)
        self.restore_tabs.assert_not_called()

    def test_spyglass_save_restores_cutscene_flags_without_packets(self):
        self.enter_cutscene()
        self.assertEqual(self.bits[spy.VB_CUTSCENE_STATUS], 1)
        pending = self.spy_queue.call_args.args[2]
        SailingPersistence().save(self.session)
        self.assertIsNone(self.session._spyglass_sequence)
        self.assertEqual(self.bits[spy.VB_CUTSCENE_STATUS], 0)
        self.assertEqual(self.bits[spy.VB_FOV_CLAMP], 2)
        self.assertEqual(self.varps[spy.VP_OPT_AREASOUNDS_OVERRIDE], 42)
        self.assertEqual(self.bits[spy.VB_BUSY], 0)
        self.restore_tabs.assert_not_called()
        pending(self.session)
        self.complete.assert_not_called()


class ChartingStartupReplayTests(unittest.TestCase):
    def test_startup_markers_and_crates_are_replayed_but_generic_is_native(self):
        from content.skills.sailing.charting.markers import place_markers
        from content.skills.sailing.charting.drink_crate import place_crates
        from api.registry.zone.zone_update_map import ZoneUpdateMap
        from engine.game.loc_world import LocWorld
        from tests.zone_fixture import zone_processor
        from net.zone_codecs import build_loc_add_change
        from engine.routefinder.collision.collision_flag_map import CollisionFlagMap

        def task(uid, loc, position, marker=False):
            return SimpleNamespace(interaction=ChartInteraction(loc, None, position, None, 1, marker))

        tables = SimpleNamespace(
            by_id={
                2: task(2, 59281, (3104, 3181), True),
                3: task(3, 59282, (2645, 2974), True),
                4: task(4, 59283, (3013, 2998)),
                5: task(5, 59284, (3079, 3231)),
                231: task(231, 59281, (2366, 3777)),
            },
            charts_by_type={ChartType.SPYGLASS: (2, 231), ChartType.CURRENT_DUCK: (3,),
                            ChartType.DRINK_CRATE: (4,), ChartType.GENERIC: (5,)},
        )
        world = LocWorld(CollisionFlagMap(), {
            loc: ObjectServerType(loc, block_walk=0, block_range=False)
            for loc in (59281, 59282, 59283)
        }, updates=ZoneUpdateMap())
        place_markers(world, tables)
        place_crates(world, tables)
        self.assertEqual(world.loc_zones.spawned_loc_count(), 3)
        processor = zone_processor(world)
        player = Mock()
        with patch("api.game_process.player.player_zone_update_processor.send") as send:
            for uid in (2, 3, 4, 5, 231):
                interaction = tables.by_id[uid].interaction
                x, z = interaction.location
                zone = ZoneKey.from_absolute(x, z, 0)
                processor._send_zone_persistent(player, zone)
            self.assertEqual(send.call_count, 3)
            for uid in (2, 3, 4):
                interaction = tables.by_id[uid].interaction
                x, z = interaction.location
                send.assert_any_call(player, *build_loc_add_change(interaction.loc_id, x, z, 10, 0),
                                     "ZONE_PERSISTENT_LOC")


class SpyglassMountTests(unittest.TestCase):
    def test_cutscene_restores_overlay_tabs_without_blocking_access(self):
        from api.player.player import Player
        from api.player_output.interfaces import IfEvent
        from net.interface_codecs import pack_combined
        from net.protocol_defs_r243 import ServerProt

        send = self.enterContext(patch("api.player_output.output._send"))
        self.enterContext(patch("api.player_output.ui_api._send_now", send))
        self.enterContext(patch.object(spy, "_pkt", send))
        side0 = pack_combined(161, spy.SIDE_SLOTS[0])
        for ride, tab in ((None, 593), ((9, 100, 200, 0), 937)):
            with self.subTest(tab=tab):
                player = Player()
                player.worldentity_ride = ride
                player.ui.mount(side0, tab, overlay=True)
                spy._close_cutscene_tabs(player)
                self.assertNotIn(side0, player.ui.overlays)
                self.assertFalse(player.is_busy)
                send.reset_mock()
                spy._reopen_all_tabs(player)
                self.assertEqual(player.ui.overlays[side0], tab)
                self.assertTrue(player.ui.contains_overlay(160))
                self.assertTrue(player.ui.contains_overlay(122))
                self.assertFalse(player.is_access_protected)
                self.assertTrue(player.ui.has_event(*spy.refs.components.inventory_items, 27, IfEvent.Op1))
                opens = [c.args[2] for c in send.call_args_list if c.args[1] == ServerProt.IF_OPENSUB]
                self.assertEqual(len(opens), len(player.ui.overlays))
                self.assertTrue(all(packet[-1] == 0x7f for packet in opens))


if __name__ == "__main__":
    unittest.main()
