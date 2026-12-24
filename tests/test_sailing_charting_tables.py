import os
from collections import Counter, deque
from pathlib import Path
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.cache.cache_store import ArchiveIndex, CacheStore
from api.cache.db_repository import DbColumn, DbRepository, DbRow
from api.combat.combat_commons.types import CombatState
from api.config.gameframe_loader import GameframeLoader
from api.inv_plugin.held_op_script import HeldOpScript
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import IfEvent
from api.sailing.charting_tables import ChartInteraction, ChartType, load_sailing_charting_tables, load_spyglass_views
from content.bosses.toa import toa_party
from content.interfaces import worldmap
from content.interfaces.settings_plugin import SettingsPlugin
from content.interfaces.skill_guides import SkillGuidesPlugin
from content.skills.farming.bottomless_bucket import BottomlessBucketPlugin
from content.skills.sailing import sailing_charting as charting
from content.skills.sailing import sailing_spyglass
from content.skills.sailing.sailing_charting_defs import CHART_INTERACTIONS
from engine.events.event_bus import EventBus
from engine.game.player_queue import delay, process_queues, process_timers, queue_action
from net.player_info import PlayerInfoState
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders, interface_output
from net.browser_widget_actions import BrowserWidgetActions
from net.messages import MoveGameClick
from net.script_codecs import run_client_script
from net.protocol import encode_game_click
from net.protocol_defs_r243 import ServerProt
from tests.bank_fixture import BankPacketTestCase
from tests.test_sailing_progress_tables import fixture_db, build_row


class CaptainsLogTests(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.server.loc_world = None
        tools = ((31986,), (31803,), (31805,), (31807,), (7534, 7535))
        tables = SimpleNamespace(
            by_id={}, charts_by_loc={}, charts_by_type={}, charts_by_npc={},
            tools_by_slot={slot: SimpleNamespace(items=items) for slot, items in enumerate(tools)},
        )
        self.server.sailing_content = SimpleNamespace(charting=tables)
        charting.register_charting(self.bus, self.server)
        self.server.combat_system = SimpleNamespace(
            inv_comp=(149, 0), equip_ctx=SimpleNamespace(server=self.server))
        HeldOpScript().startup(self.bus, self.server)
        self.player.ui.bus = self.bus
        self.player.logged_in = True
        self.player.hp = 10
        self.player.combat = CombatState()
        self.backpack[0] = (31986, 1)

    def test_read_spyglass_releases_only_its_own_busy_state(self):
        self.server.packet_registry = self.inputs.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        sailing_spyglass.register_spyglass(self.bus, self.server)
        self.backpack[0] = (31803, 1)
        busy = sailing_spyglass.VB_BUSY
        for initial in (0, 1):
            with self.subTest(initial=initial):
                self.player.varps.set_varbit(busy, initial)
                self.button((149, 0), 3, 0, 31803)
                self.assertTrue(self.player.ui.contains_modal(193))
                self.assertEqual(self.player.varps.get_varbit(busy), 1)
                delay(self.player, 2)
                self.packet(client_encoders.resume_pause_button(193 << 16, 1))
                delay(self.player, 0)
                self.assertFalse(self.player.ui.contains_modal(193))
                self.assertEqual(self.player.varps.get_varbit(busy), initial)

    def test_closed_log_rejects_tab(self):
        self.button((935, 7), 2, 12)
        self.assertEqual(self.player.varps.get_varbit(18572), 0)

    def test_stale_close_preserves_raid_hud(self):
        toa_party.open_raid_hud(self.player, 0)
        self.button((935, 8), 1, 0)
        self.assertTrue(self.player.ui.contains_overlay(481))

    def test_held_actions_and_live_controls(self):
        self.button((149, 0), 4, 0, 31986)
        ui = self.player.ui
        self.assertTrue(ui.contains_overlay(935))
        self.assertEqual(self.player.varps.get_varbit(18572), 0)
        self.assertFalse(ui.has_event(935, 7, 11, IfEvent.Op1))
        self.assertFalse(ui.has_event(935, 8, 0, IfEvent.Op1))
        self.assertFalse(ui.has_event(935, 16, 5, IfEvent.Op1))
        for child, op, slot in ((7, 2, 12), (7, 1, 11), (16, 1, 0), (8, 1, 0), (8, 2, -1)):
            with self.subTest(child=child, op=op, slot=slot):
                self.button((935, child), op, slot)
                self.assertTrue(ui.contains_overlay(935))
                self.assertEqual(self.player.varps.get_varbit(18572), 0)
                self.assertEqual(self.player.varps.get_varbit(19135), 0)
        self.button((935, 7), 1, 12)
        self.assertEqual(self.player.varps.get_varbit(18572), 1)
        self.button((935, 16), 1, 4)
        self.assertEqual(self.player.varps.get_varbit(19135), 5)
        self.button((935, 16), 1, 5)
        self.button((935, 16), 2, 1)
        self.assertEqual(self.player.varps.get_varbit(19135), 5)
        self.button((935, 7), 1, 10)
        self.assertEqual(self.player.varps.get_varbit(18572), 0)
        self.button((149, 0), 6, 0, 31986)
        self.assertEqual(self.player.varps.get_varbit(18572), 1)
        ui.clear_events(935)
        self.button((935, 7), 1, 10)
        self.assertEqual(self.player.varps.get_varbit(18572), 1)
        self.button((935, 8), 1)
        self.assertFalse(ui.contains_overlay(935))

    def test_raid_cleanup_and_log_clicks_leave_main_quantity_intact(self):
        amounts = []
        toa_party.open_raid_hud(self.player, 5)
        self.button((149, 0), 4, 0, 31986)
        self.assertTrue(self.player.ui.contains_overlay(935))
        ui_api.if_open_main(self.player, 100)
        ui_api.count_dialog(self.player, "Amount", amounts.append)
        toa_party.close_raid_hud(self.player)
        self.button((935, 7), 1, 12)
        self.button((935, 8), 1)
        self.reply(3)
        self.assertEqual(amounts, [3])
        self.assertEqual(self.player.varps.get_varbit(18572), 1)
        self.assertEqual(self.player.open_modal_ifaces, [100])

    def test_fill_commits_to_selected_bucket_in_both_item_use_orders(self):
        bucket = BottomlessBucketPlugin()
        bucket.startup(self.bus, self.server)
        self.player.player_info_state = PlayerInfoState(1)
        for action in ("empty", "filled", "bucket_first", "compost_first"):
            with self.subTest(action=action):
                filled = action == "filled"
                bucket._write(self.player, 1 if filled else 0, 6 if filled else 0)
                obj = 22997 if filled else 22994
                self.backpack[:4] = [(22994, 1), (obj, 1), (6032, 1), (6032, 1)]
                if action in ("empty", "filled"):
                    self.button((149, 0), 4 if filled else 2, 1, obj)
                else:
                    a, b = (1, 2) if action == "bucket_first" else (2, 1)
                    self.packet(client_encoders.if_buttont(149 << 16, a, b, self.backpack[a][0], self.backpack[b][0]))
                self.assertIsNotNone(self.player.pending_input)
                self.reply(1)
                self.reply(1)
                self.assertEqual(self.backpack[:4], [(22994, 1), (22997, 1), (1925, 1), (6032, 1)])
                self.assertEqual(bucket._read(self.player), (1 << 16) | (8 if filled else 2))

    def test_stale_fill_cannot_consume_compost(self):
        bucket = BottomlessBucketPlugin()
        bucket.startup(self.bus, self.server)
        self.player.player_info_state = PlayerInfoState(1)
        for action in ("remove", "move", "replace", "supplies", "charges", "zero", "walk", "delay", "logout"):
            with self.subTest(action=action):
                delay(self.player, 0)
                bucket._write(self.player, 0, 0)
                self.backpack[:4] = [None, (22994, 1), (6032, 1), (6032, 1)]
                self.button((149, 0), 2, 1, 22994)
                self.assertIsNotNone(self.player.pending_input)
                if action in ("remove", "move", "replace"):
                    item = self.backpack[1]
                    self.backpack[1] = None
                    if action == "move":
                        self.backpack[0] = item
                    if action == "replace":
                        self.backpack[1] = tuple(list(item))
                elif action == "supplies":
                    self.backpack[3] = None
                elif action == "charges":
                    bucket._write(self.player, 1, 8)
                elif action == "walk":
                    self.packet(encode_game_click(MoveGameClick(3223, 3218, 0)))
                elif action == "delay":
                    delay(self.player, 1)
                elif action == "logout":
                    PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
                before = list(self.backpack), bucket._read(self.player)
                self.reply(0 if action == "zero" else 2)
                self.reply(1)
                self.assertEqual((list(self.backpack), bucket._read(self.player)), before)
                self.assertIsNone(self.player.pending_input)

    def test_empty_requires_exact_confirmation_and_uses_clicked_bucket(self):
        bucket = BottomlessBucketPlugin()
        bucket.startup(self.bus, self.server)
        for answer in (0, -1, 2, -2147483648, 2147483647, 1):
            with self.subTest(answer=answer):
                bucket._write(self.player, 1, 6)
                self.backpack[1] = self.backpack[2] = (22997, 1)
                self.button((149, 0), 7, 2, 22997)
                self.assertEqual(self.output[-2][0], ServerProt.RUNCLIENTSCRIPT)
                self.assertEqual(self.output[-1], interface_output.set_hide(289, 2, True))
                self.output.clear()
                self.reply(answer)
                self.reply(1)
                self.assertIsNone(self.player.pending_input)
                self.assertEqual(self.output.count(interface_output.close_sub(161, 18)), 1)
                self.assertEqual(self.backpack[1], (22997, 1))
                self.assertEqual(self.backpack[2], (22994 if answer == 1 else 22997, 1))
                self.assertEqual(bucket._read(self.player), 0 if answer == 1 else (1 << 16) | 6)

    def test_fixed_frame_confirmation_uses_the_mounted_host(self):
        bucket = BottomlessBucketPlugin()
        bucket.startup(self.bus, self.server)
        bucket._write(self.player, 1, 6)
        self.player.current_toplevel = 548
        self.backpack[1] = (22997, 1)
        self.button((149, 0), 7, 1, 22997)
        self.assertEqual(self.player.ui.get_overlay_target(289), 548 << 16 | 43)
        self.assertIn((548 << 16 | 43).to_bytes(4), self.output[-2][1])
        self.reply(0)
        self.assertEqual(self.output[-1], interface_output.close_sub(548, 43))

    def test_empty_rechecks_source_and_discarded_charges(self):
        bucket = BottomlessBucketPlugin()
        bucket.startup(self.bus, self.server)
        for change in ("slot", "charges", "walk", "logout"):
            with self.subTest(change=change):
                bucket._write(self.player, 1, 6)
                self.backpack[1] = (22997, 1)
                self.button((149, 0), 7, 1, 22997)
                self.assertTrue(self.player.ui.contains_overlay(289))
                self.output.clear()
                if change == "slot":
                    self.backpack[1] = (995, 1)
                elif change == "charges":
                    bucket._write(self.player, 2, 9)
                elif change == "walk":
                    self.player.player_info_state = SimpleNamespace()
                    self.packet(encode_game_click(MoveGameClick(3223, 3218, 0)))
                else:
                    PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
                before = self.backpack[1], bucket._read(self.player)
                self.reply(1)
                self.assertEqual((self.backpack[1], bucket._read(self.player)), before)
                self.assertFalse(self.player.ui.contains_overlay(289))
                self.assertEqual(self.output.count(interface_output.close_sub(161, 18)), int(change != "logout"))

    def test_confirmation_replacement_and_stale_reply(self):
        bucket = BottomlessBucketPlugin()
        bucket.startup(self.bus, self.server)
        bucket._write(self.player, 1, 6)
        self.backpack[1] = (22997, 1)
        self.button((149, 0), 4, 0, 31986)
        self.button((149, 0), 7, 1, 22997)
        prompt = self.player.pending_input
        self.button((935, 8), 1)
        self.assertTrue(self.player.ui.contains_overlay(289))
        toa_party.open_raid_hud(self.player, 0)
        self.assertIsNone(self.player.pending_input)
        prompt(1)
        self.assertTrue(self.player.ui.contains_overlay(481))
        self.assertEqual(self.backpack[1], (22997, 1))
        self.button((149, 0), 7, 1, 22997)
        self.reply(1)
        self.assertFalse(self.player.ui.contains_overlay(289))
        self.assertEqual(self.backpack[1], (22994, 1))

    def test_frames_and_browser_grants_follow_replacement(self):
        types = {ServerProt.IF_OPENSUB: "if_open_sub", ServerProt.IF_CLOSESUB: "if_close_sub",
                 ServerProt.IF_SETEVENTS_V2: "if_set_events_v2"}
        for frame, child in ((161, 18), (164, 18), (548, 43)):
            with self.subTest(frame=frame):
                mirror = BrowserWidgetActions()
                self.player.current_toplevel = frame
                self.output.clear()
                self.button((149, 0), 4, 0, 31986)
                for packet, payload in self.output:
                    if packet in types:
                        mirror.record(types[packet], payload)
                self.assertEqual(mirror.get_overlay_target(935), frame << 16 | child)
                self.assertEqual(mirror.events[935], self.player.ui.events[935])
                for comp, slot in ((7, 12), (16, 4), (8, -1)):
                    self.assertTrue(mirror.allows_action(935 << 16 | comp, 1, slot, self.bus, self.player))
                self.assertFalse(mirror.allows_action(935 << 16 | 7, 1, 11, self.bus, self.player))
                self.output.clear()
                toa_party.open_raid_hud(self.player, 0)
                for packet, payload in self.output:
                    if packet in types:
                        mirror.record(types[packet], payload)
                self.assertNotIn(935, self.player.ui.events)
                self.assertNotIn(935, mirror.events)
                self.assertFalse(mirror.allows_action(935 << 16 | 8, 1, -1, self.bus, self.player))
                toa_party.close_raid_hud(self.player)

    def test_tick_replacement_and_logout(self):
        self.player.ui.open_overlay(320, 161, 77)
        SkillGuidesPlugin().startup(self.bus, self.server)
        packets = [
            client_encoders.if_buttonx(149 << 16, 4, 0, 31986),
            client_encoders.if_buttonx(320 << 16 | 1, 2),
            client_encoders.if_buttonx(935 << 16 | 7, 1, 12),
            client_encoders.if_buttonx(935 << 16 | 8, 1),
        ]
        self.player.incoming_packets = deque((op, data) for (op, _), data in packets)
        self.inputs.process(self.player)
        self.assertTrue(self.player.ui.contains_overlay(860))
        self.assertEqual(self.player.varps.get_varbit(18572), 0)
        self.button((149, 0), 4, 0, 31986)
        self.button((860, 4), 1)
        self.assertTrue(self.player.ui.contains_overlay(935))
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
        self.button((935, 7), 1, 12)
        self.assertEqual(self.player.varps.get_varbit(18572), 0)
        self.assertFalse(self.player.ui.overlays)
        self.assertFalse(self.player.ui.events)

    def test_settings_replacement_releases_search_and_rejects_stale_controls(self):
        self.server.dumps_loader = self.loader
        SettingsPlugin().startup(self.bus, self.server)
        self.player.ui.open_overlay(116, 161, 87)
        self.player.ui.open_overlay(320, 161, 77)
        SkillGuidesPlugin().startup(self.bus, self.server)
        self.button((116, 32), 1)
        self.button((134, 11), 1)
        self.assertTrue(self.player.varps.get_varbit(16073))
        self.button((320, 1), 1)
        self.assertTrue(self.player.ui.contains_modal(134))
        self.button((320, 1), 2)
        self.assertFalse(self.player.varps.get_varbit(16073))
        self.assertEqual(self.player.varps.get_varbit(16074), 0)
        self.assertNotIn(134, self.player.ui.events)
        ui_api.if_open_main(self.player, 100)
        self.button((134, 11), 1)
        self.button((134, 4), 1)
        self.assertFalse(self.player.varps.get_varbit(16073))
        self.assertEqual(self.player.open_modal_ifaces, [100])
        self.assertTrue(self.player.ui.contains_overlay(860))
        self.button((860, 4), 1)
        self.assertFalse(self.player.ui.contains_overlay(860))

    def test_display_mode_drops_floater_and_moves_login_overlays(self):
        self.player._gameframe = GameframeLoader()
        self.server.dumps_loader = self.loader
        SettingsPlugin().startup(self.bus, self.server)
        for group, child, _ in self.player._gameframe.overlays:
            ui_api.if_open_overlay(self.player, group, (161, child))
        self.button((149, 0), 4, 0, 31986)
        self.button((116, 40), 1, 1)
        self.assertEqual(self.player.ui.top_level, 548)
        self.assertNotIn(935, self.player.ui.events)
        self.assertFalse(self.player.ui.contains_overlay(935))
        self.button((116, 32), 1)
        self.assertEqual(self.player.open_modal_ifaces, [134])
        self.button((134, 4), 2)
        self.assertFalse(self.player.open_modal_ifaces)
        self.output.clear()
        self.button((116, 40), 1, 3)
        self.assertEqual([data for packet, data in self.output if packet == ServerProt.IF_OPENTOP],
                         [interface_output.open_top(top)[1] for top in (161, 164)])
        self.assertEqual(self.player.ui.get_overlay_target(160), 164 << 16 | 33)
        self.assertEqual(self.player.varps.get_varbit(4607), 1)

    def setup_map(self):
        self.server.packet_registry = PacketHandlerRegistry()
        self.player._gameframe = GameframeLoader()
        self.player.cur_x = self.player.cur_z = 3200
        self.player.cur_level = 0
        self.player.current_toplevel = 548
        self.player.ui.open_overlay(149, 548, 84)
        self.player.ui.open_overlay(160, 548, 25)
        worldmap.WorldMapPlugin().startup(self.bus, self.server)
        self.player.incoming_packets = deque()

    def map_cycle(self, tick):
        self.inputs.process(self.player)
        process_queues(self.player)
        self.bus.publish_unbound("player_tick", session=self.player, tick=tick)
        process_timers(self.player)

    def markers(self):
        return [(packet, data) for packet, data in self.output
                if packet == ServerProt.RUNCLIENTSCRIPT and int.from_bytes(data[-4:], "big") == 1749]

    def test_map_samples_after_three_cycles_from_orb_input_even_while_delayed(self):
        self.setup_map()
        (opcode, _), payload = client_encoders.if_buttonx(160 << 16 | 55, 2)
        self.player.incoming_packets.append((opcode, payload))
        self.map_cycle(0)
        self.assertEqual(self.markers(), [run_client_script(1749, 3200 << 14 | 3200, -1, -1)])
        self.output.clear()
        delay(self.player, 10)
        for tick in (1, 2, 3):
            self.player.cur_x += 1
            self.map_cycle(tick)
            if tick < 3:
                self.assertFalse(self.markers())
        self.assertEqual(self.markers(), [run_client_script(1749, 3203 << 14 | 3200, -1, -1)])
        self.output.clear()
        for tick in (4, 5, 6):
            self.map_cycle(tick)
        self.player.cur_level = 1
        for tick in (7, 8):
            self.map_cycle(tick)
        self.assertFalse(self.markers())
        self.map_cycle(9)
        self.assertEqual(self.markers(), [run_client_script(1749, 1 << 28 | 3203 << 14 | 3200, -1, -1)])

    def test_fullscreen_map_ignores_working_area_and_reopen_restarts_interval(self):
        self.setup_map()
        self.button((160, 55), 4)
        self.player.cur_x = 6400
        queue_action(self.player, 1, lambda _: self.button((895, 53), 3))
        self.map_cycle(0)
        self.assertEqual(self.markers(), [run_client_script(1749, 6400 << 14 | 3200, -1, -1)])
        self.output.clear()
        self.player.cur_z += 1
        for tick in (1, 2, 3):
            self.map_cycle(tick)
        self.assertFalse(self.markers())
        self.player.cur_x = 6399
        for tick in (4, 5):
            self.map_cycle(tick)
        self.assertFalse(self.markers())
        self.map_cycle(6)
        self.assertEqual(self.markers(), [run_client_script(1749, 6399 << 14 | 3201, -1, -1)])
        self.map_cycle(7)
        self.button((595, 4), 1)
        self.assertEqual(self.player.current_toplevel, 548)
        self.button((895, 53), 2)
        self.assertEqual(self.markers(), [run_client_script(1749, 6399 << 14 | 3201, -1, -1)] * 2)
        self.output.clear()
        self.player.cur_z += 1
        for tick in (8, 9):
            self.map_cycle(tick)
        self.assertFalse(self.markers())
        self.map_cycle(10)
        self.assertEqual(self.markers(), [run_client_script(1749, 6399 << 14 | 3202, -1, -1)])

    def test_map_replacement_stops_markers_and_restores_frame(self):
        self.setup_map()
        self.button((149, 0), 4, 0, 31986)
        self.button((160, 55), 4)
        self.button((160, 55), 3)
        self.assertFalse(worldmap.is_open(self.player))
        self.button((895, 53), 3)
        self.assertEqual(self.player.current_toplevel, 165)
        self.assertTrue(worldmap.is_open(self.player))
        self.player.ui.bus = None
        self.assertNotIn(935, self.player.ui.events)
        self.button((149, 0), 4, 0, 31986)
        self.assertEqual(self.player.current_toplevel, 548)
        self.assertIsNone(self.player._worldmap_marker)
        self.assertEqual(self.player.ui.get_overlay_target(935), 548 << 16 | 43)
        self.output.clear()
        self.button((595, 38), 1)
        self.button((595, 24), 1)
        self.player.cur_x += 1
        for tick in (1, 2, 3):
            self.map_cycle(tick)
        self.assertFalse(self.output)
        self.button((895, 53), 2)
        self.assertTrue(worldmap.is_open(self.player))
        self.button((595, 4), 1)
        self.assertFalse(worldmap.is_open(self.player))
        self.assertIsNone(self.player._worldmap_marker)
        self.assertNotIn(worldmap.POSITION_TIMER, self.player._timers)
        self.button((895, 53), 3)
        self.assertEqual(self.player.current_toplevel, 165)
        self.output.clear()
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.assertIsNone(self.player._worldmap_marker)
        self.assertIsNone(self.player._worldmap_prev_toplevel)
        self.assertFalse(self.player._timers)
        self.assertFalse(self.output)


class ChartingValidationTests(unittest.TestCase):
    def fixture(self):
        cols = {
            154: {0:(0,), 1:(36,), 2:(74,), 3:(74,), 4:(1,), 5:(118,), 6:(74,), 7:(74,)},
            **{table:{0:(74,)} for table in range(155, 161)},
            161: {0:(36,), 2:(13,), 3:(0,)},
            200: {0:(0,), 1:(36,)},
            201: {0:(0,), 1:(0,), 2:(36,), 3:(0,), 4:(74,), 5:(0,), 6:(0,), 7:(22,)},
            194: {},
        }
        schemas = {table:{index:DbColumn(types) for index, types in fields.items()}
                   for table, fields in cols.items()}
        schemas[154][4] = DbColumn((1,), ((0,),))
        schemas[201][6] = DbColumn((0,), ((1,),))
        def row(id, table, values):
            return build_row(id, table, schemas[table],
                             {key:((value,),) for key, value in values.items()})
        rows = {
            154: (row(10, 154, {0:2, 1:"Example", 2:20, 5:155}),),
            155: (row(11, 155, {0:10}),),
            201: (row(20, 201, {0:0, 2:"Example region", 3:0, 4:21, 5:1}),
                  row(21, 201, {0:1, 1:0, 2:"Example parent", 3:1, 5:1})),
        }
        return fixture_db(schemas, rows)

    def test_defaults_and_omissions_remain_distinct(self):
        data = load_sailing_charting_tables(self.fixture())
        task = data.by_id[2]
        self.assertEqual((task.row_id, task.type_row), (10, 11))
        self.assertFalse(task.repeat_xp)
        self.assertIsNone(task.hazard_row)
        self.assertIsNone(task.secondary_sea_row)
        self.assertEqual(data.core.field(10, 4).source, "default")
        self.assertEqual(data.core.field(10, 6).source, "absent")

    def test_completion_uses_reader_metadata_and_preserves_word_bits(self):
        tables = load_sailing_charting_tables(
            self.fixture(), interactions={2: ChartInteraction(1, None, (100, 200), None, 1)},
        )
        # A neighboring sea bit is already set. Completing the fixture
        # must not overwrite it or replay the bonus on a second click.
        bits = {}
        words = {5016: 2, 5028: 4, 5029: 4}
        session = SimpleNamespace(
            username="Fixture", stats={charting.STAT_SAILING: (10, 10)},
            varps=SimpleNamespace(get_varbit=lambda key: bits.get(key, 0),
                                  set_varbit=bits.__setitem__,
                                  get_varp=lambda key: words.get(key, 0),
                                  set_varp=words.__setitem__),
            player_info_state=Mock(),
        )
        with ExitStack() as stack:
            mes = stack.enter_context(patch("api.player_output.ui_api.mes"))
            script = stack.enter_context(patch("api.player_output.ui_api.run_client_script"))
            stack.enter_context(patch("api.player_output.ui_api._open_sub"))
            for name in ("_flush_varps", "_synth_sound", "_send"):
                stack.enter_context(patch("api.player_output.output." + name))
            xp = stack.enter_context(patch("api.skills.skill_xp.stat_advance"))
            pet = stack.enter_context(patch("content.pets.pet.try_skilling_pet"))
            world = stack.enter_context(patch("engine.world.current_world"))
            charting._complete_chart_task(session, 2, tables=tables)
            self.assertEqual(bits, {})
            self.assertEqual(words, {5016: 6, 5028: 5, 5029: 5})
            self.assertTrue(any("Example region" in call.args[1] and "1/1" in call.args[1]
                                for call in mes.call_args_list))
            self.assertTrue(any("Example" in call.args for call in script.call_args_list))
            self.assertEqual(xp.call_count, 2)
            charting._complete_chart_task(session, 2, tables=tables)
            self.assertEqual(xp.call_count, 2)
            pet.assert_called_once_with(session, world.return_value, charting.STAT_SAILING, "sea_charting")

    def test_missing_and_duplicate_typed_links_rejected(self):
        db = self.fixture()
        db._rows_by_table[155] = ()
        with self.assertRaisesRegex(ValueError, "missing or mismatched typed row"):
            load_sailing_charting_tables(db)
        db = self.fixture()
        db._rows_by_table[156] = (DbRow(12, 156, {0:DbColumn((74,), ((10,),))}),)
        with self.assertRaisesRegex(ValueError, "duplicate typed link"):
            load_sailing_charting_tables(db)

    def test_runtime_interaction_join_requires_exact_keys_and_one_target(self):
        with self.assertRaisesRegex(ValueError, "do not match"):
            load_sailing_charting_tables(self.fixture(), interactions={})
        with self.assertRaisesRegex(ValueError, "exactly one interaction target"):
            load_sailing_charting_tables(
                self.fixture(), interactions={2: ChartInteraction(1, 2, (1, 2), None, 1)},
            )
        tables = load_sailing_charting_tables(
            self.fixture(), interactions={2: ChartInteraction(1, None, (1, 2), None, 10)},
        )
        self.assertEqual(tables.charts_by_loc, {1: (2,)})
        self.assertEqual(tables.charts_by_npc, {})
        self.assertEqual(tables.by_id[2].type_table, ChartType.GENERIC)
        self.assertEqual(tables.by_id[2].interaction.required_level, 10)

    def test_spyglass_join_rejects_view_for_non_spyglass(self):
        with self.assertRaisesRegex(ValueError, "spyglass IDs do not match"):
            load_sailing_charting_tables(self.fixture(), spyglass_views={2: load_spyglass_views()[2]})

    def test_wrong_table_reference_rejected(self):
        db = self.fixture()
        db._rows_by_table[155] = (DbRow(11, 155, {0:DbColumn((74,), ((20,),))}),)
        with self.assertRaisesRegex(ValueError, "missing table 154 row 20"):
            load_sailing_charting_tables(db)


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedChartingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        cls.data = load_sailing_charting_tables(DbRepository(cache), interactions=CHART_INTERACTIONS,
                                                  spyglass_views=load_spyglass_views())
        cls.varbit_store = VarbitStore(cache)
        cls.config_index = ArchiveIndex.parse(cache, 2)
        root = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        cls.symbols = {}
        for name in ("dbrow", "varbit"):
            cls.symbols[name] = dict((int(k), v) for k, v, *_ in
                                    (line.split("\t") for line in
                                     (root / "symbols" / (name + ".sym")).read_text().splitlines()))
        cls.varbits = {}
        for line in (root / "config/dump.varbit").read_text().splitlines():
            if line.startswith("["):
                fields = cls.varbits.setdefault(line[1:-1], {})
            elif "=" in line:
                k, v = line.split("=", 1)
                fields[k] = v

    def test_packed_metadata_counts_and_links(self):
        data = self.data
        self.assertEqual(set(data.by_id), set(range(358)))
        self.assertEqual({t:len(ids) for t, ids in data.charts_by_type.items()},
                         {155:94, 156:57, 157:54, 158:65, 159:31, 160:57})
        self.assertEqual(Counter(s.kind for s in data.seas_by_id.values()), {0:70, 1:6, 2:4, 3:1})
        self.assertEqual(len(data.hazards.integer_index(0)), 11)
        self.assertEqual(len(data.tools_by_slot), 5)
        self.assertEqual(sum(t.repeat_xp for t in data.by_id.values()), 54)
        self.assertEqual(sum(t.secondary_sea_row is not None for t in data.by_id.values()), 33)
        self.assertEqual(sum(t.hazard_row is not None for t in data.by_id.values()), 96)
        self.assertEqual(sum(t.required_dock_row is not None for t in data.by_id.values()), 6)
        self.assertEqual(set(data.hazards.schema), {0, 1})
        self.assertTrue(all(set(table.schema) == {0} for table in data.types.values()))
        self.assertNotIn(8, data.seas.schema)  # rapid-presence field is not shipped

    def test_existing_saved_bits_and_type_and_packed_sea_membership(self):
        data = self.data
        for uid, chart in data.by_id.items():
            with self.subTest(uid=uid):
                old_varbit = 18574 + uid
                bit = self.varbits[self.symbols["varbit"][old_varbit]]
                self.assertEqual(bit["basevar"], f"sailing_charting_completion_{uid >> 5}")
                self.assertEqual((int(bit["startbit"]), int(bit["endbit"])), (uid & 31, uid & 31))
                word, mask = chart.completion_flag
                self.assertEqual(self.varbit_store.get(old_varbit), (word, uid & 31, uid & 31))
                self.assertEqual(mask, 1 << (uid & 31))
                self.assertEqual(chart.interaction, CHART_INTERACTIONS[uid])
                self.assertIn(uid, data.charts_by_sea[chart.sea_row])
        self.assertEqual(sum(map(len, data.charts_by_sea.values())), len(data.by_id))
        # Verify both completion words against the decoded varbits for
        # every sea/group/ocean, not a legacy human-maintained ID list.
        by_word_bit = {(bit.get("basevar"), bit.get("startbit"), bit.get("endbit"))
                       for bit in self.varbits.values()}
        for sea in data.seas_by_id.values():
            uid = sea.unique_id
            for ever in (False, True):
                word, mask = charting._sea_completion_flag(uid, ever=ever)
                expected = 5028 + 2 * (uid >> 5) + int(ever)
                self.assertEqual((word, mask), (expected, 1 << (uid & 31)))
                field = "ever_complete" if ever else "completion"
                self.assertIn((f"sailing_charting_sea_{field}_{uid >> 5}",
                               str(uid & 31), str(uid & 31)), by_word_bit)

    def test_packed_word_writes_are_equivalent_to_saved_varbits(self):
        # Includes the signed bit 31 and transitions between varp words.
        for uid in (0, 31, 32, 63, 64, 351, 352, 357):
            with self.subTest(uid=uid):
                chart = self.data.by_id[uid]
                word, mask = chart.completion_flag
                before = 0xAAAAAAAA & ~mask
                old = PlayerVarps(self.varbit_store)
                new = PlayerVarps(self.varbit_store)
                for varps in (old, new):
                    varps.set_varp(word, before)
                    varps.flush_changed()
                self.assertFalse(chart.is_charted(new))
                old.set_varbit(18574 + uid, 1)
                chart.mark_charted(new)
                self.assertTrue(chart.is_charted(new))
                self.assertEqual(old.varps, new.varps)
                self.assertEqual(old.flush_changed(), new.flush_changed())
                chart.mark_charted(new)
                self.assertEqual(new.flush_changed(), [])

    def test_runtime_indexes_and_spyglass_use_the_packed_catalog(self):
        tables = self.data
        self.assertEqual(sum(map(len, tables.charts_by_loc.values())), 270)
        self.assertEqual(sum(map(len, tables.charts_by_npc.values())), 88)
        for index in (tables.charts_by_loc, tables.charts_by_npc):
            self.assertTrue(all(ids == tuple(sorted(ids)) for ids in index.values()))
        chart = tables.by_id[2]
        session = SimpleNamespace(
            worldentity_ride=(9, *chart.interaction.location, 0),
            varps=PlayerVarps(self.varbit_store),
        )
        uid, selected = sailing_spyglass._find_nearby_spyglass_task(session, tables)
        self.assertEqual(uid, 2)
        self.assertIs(selected, chart)
        chart.mark_charted(session.varps)
        self.assertNotEqual(sailing_spyglass._find_nearby_spyglass_task(session, tables)[0], 2)
        # A distinct per-interaction level must not be silently replaced
        # by the packed sea's recommended level.
        chart = tables.by_id[6]
        self.assertEqual(chart.interaction.required_level, 1)
        self.assertEqual(tables.seas_by_row[chart.sea_row].required_level, 5)

    def test_spyglass_views_join_every_packed_spyglass_and_no_other_chart(self):
        views = load_spyglass_views()
        self.assertEqual(len(views), 57)
        self.assertEqual(set(views), set(self.data.charts_by_type[ChartType.SPYGLASS]))
        for uid, chart in self.data.by_id.items():
            self.assertEqual(chart.view, views.get(uid))
        # Confirm exact captured first camera and independently timed views.
        shot = self.data.by_id[2].view.shots[0]
        self.assertEqual((shot.tick, shot.kind, shot.x, shot.z, shot.height, shot.rate, shot.rate2),
                         (0, "moveto", 3105, 3178, 2000, 232, 100))
        self.assertEqual(self.data.by_id[111].view.fade_out, 56)
        self.assertEqual(self.data.by_id[357].view.fade_out, 10)
        # The capture for 285 omits the initial look-at; do not synthesize it.
        self.assertEqual([s.kind for s in self.data.by_id[285].view.shots if s.tick == 0],
                         ["moveto"])

    def test_startup_registration_uses_joined_interactions(self):
        bus = EventBus()
        noticeboard = Mock()
        bus.subscribe("loc_op1", 60287, noticeboard)
        loc_world = Mock()
        server = SimpleNamespace(sailing_content=SimpleNamespace(charting=self.data), loc_world=loc_world)
        charting.register_charting(bus, server)
        self.assertFalse(bus.contains("loc_op1", 59281))  # spyglass item owns this
        for loc, ids in self.data.charts_by_loc.items():
            if any(self.data.by_id[uid].type_table != ChartType.SPYGLASS for uid in ids):
                self.assertTrue(bus.contains("loc_op1", loc))
        for npc in self.data.charts_by_npc:
            self.assertTrue(bus.contains("npc_op1", npc))
        self.assertTrue(bus.publish("loc_op1", 60287))
        noticeboard.assert_called_once()
        self.assertEqual(loc_world.loc_add.call_count, 175)
        self.assertEqual(Counter(call.args[3] for call in loc_world.loc_add.call_args_list),
                         {59281: 56, 59282: 54, 59283: 65})
        self.assertFalse(self.data.by_id[231].interaction.marker)
        self.assertTrue(all(call.args[2] == 0 and call.args[4:] == (10, 0)
                            for call in loc_world.loc_add.call_args_list))

    def test_tool_item_refs(self):
        items = set(self.config_index.group_file_ids[10])
        self.assertEqual({slot: tool.items for slot, tool in self.data.tools_by_slot.items()},
                         {0: (31986,), 1: (31803,), 2: (31805,),
                          3: (31807,), 4: (7534, 7535)})
        for slot, tool in self.data.tools_by_slot.items():
            self.assertEqual(tool.slot, slot)
            self.assertEqual(tool.name, self.data.tools.scalar(tool.row_id, 0))
            self.assertTrue(set(tool.items) <= items)

    def test_tool_actions_use_catalog_ids(self):
        from dataclasses import replace
        from content.skills.sailing import sailing_cargo_hold as hold
        from engine.game.inv import get_inv, INV_INVENTORY
        # A distinct fixture item proves registration and grant use the
        # catalog rather than a second inline slot->item table.
        tools = dict(self.data.tools_by_slot)
        tools[1] = replace(tools[1], items=(1234,))
        tables = replace(self.data, tools_by_slot=tools)
        server = SimpleNamespace(sailing_content=SimpleNamespace(charting=tables), obj_types={})
        bus = EventBus()
        sailing_spyglass.register_spyglass(bus, server)
        self.assertTrue(bus.contains("held_op1", 1234))
        self.assertFalse(bus.contains("held_op1", 31803))
        session = SimpleNamespace(username="Fixture", invs={})
        inv = get_inv(session, INV_INVENTORY)
        with patch.multiple(hold, mes=Mock(), inv_send=Mock(),
                            _refresh_side_whitelist=Mock(), _synth_sound=Mock()), \
                patch("engine.game.inv._STACKABLE", set()):
            hold._on_tool_op(session, server, sub=1)
            self.assertEqual(inv[0], (1234, 1))
            hold._on_tool_op(session, server, sub=4)
            self.assertEqual((inv[1], inv[2]), ((7534, 1), (7535, 1)))
            # Unfinished duck/crowbar reclaim is not silently enabled.
            hold._on_tool_op(session, server, sub=2)
            self.assertIsNone(inv[3])
            for i in range(3, inv.size - 1):
                inv[i] = (995, 1)
            hold._on_tool_op(session, server, sub=4)
            self.assertIsNone(inv[inv.size - 1])
