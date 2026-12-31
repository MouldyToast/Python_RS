from collections import deque
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.combat.combat_commons.types import CombatState
from api.config.gameframe_loader import GameframeLoader
from api.player_output.interfaces import IfEvent, InterfaceState
from api.player_output.ui_api import if_open_overlay
from api.stats.stats import STAT_DEFENCE, STAT_PRAYER, init_stats, xp_for_level
from content.interfaces import welcome_screen
from net.session_codecs import LoginDisplay
from content.interfaces.gameframe import move_gameframe
from content.interfaces.prayer_plugin import PrayerTabScript
from content.skills.prayer.ectofuntus_defs import LOC_GRINDER_LOADER
from content.skills.prayer.prayer_defs import ALL_BONE_DEFS, PRAYERS_BY_BIT
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game.inv import INV_INVENTORY, _get_inv, inv_remove
from engine.game.item import item_meta, item_stack
from engine.game.player_queue import delay
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.game_cycle import GameCycle
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_login_process import send_login_packets
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from net.player_session import PlayerSession
from net import client_encoders, effect_codecs, player_codecs, social_codecs
from net.browser_server import _UI_PACKET_TYPES
from net.browser_widget_actions import BrowserWidgetActions
from net.player_info import PlayerInfoState
from net.protocol import encode_if_set_events, encode_inv_full, encode_inv_partial, encode_varp

from tests.bank_fixture import BankPacketTestCase
from tests.fixtures import item_definitions


class PrayerPacketTests(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        player = self.player
        player.stats = init_stats()
        player.player_info_state = PlayerInfoState(1)
        player.logged_in = True
        player._gameframe = self.server.gameframe = GameframeLoader()
        player.ui.bus = self.bus
        self.server.combat_system = SimpleNamespace(equipment=Mock())
        PrayerTabScript().startup(self.bus, self.server)
        if_open_overlay(player, 541, (161, 81))
        if_open_overlay(player, 160, (161, 33))

    def test_minimised_orbs_replace_the_quick_prayer_button(self):
        if_open_overlay(self.player, 895, (161, 33))
        self.button((160, 20), 2)
        self.assertTrue(self.player.ui.contains_overlay(541))
        self.button((895, 18), 2)
        self.assertTrue(self.player.ui.contains_overlay(77))

    def test_closed_picker_ignores_selection(self):
        self.button((77, 4), 1, 0)
        self.assertEqual(self.player.varps.get_varbit(4102), 0)

    def test_picker_grants_and_static_operations_expire_on_replacement(self):
        player = self.player
        player.varps.set_varbit(4102, 1)
        for component, op, slot in (
            ((541, 9), 2, -1), ((541, 9), 1, 0), ((160, 20), 3, -1), ((160, 20), 2, 0),
        ):
            with self.subTest(component=component, op=op, slot=slot):
                self.button(component, op, slot)
        self.assertEqual(player.varps.get_varp(83), 0)
        self.assertTrue(player.ui.contains_overlay(541))
        self.button((160, 20), 2)
        self.assertNotIn(541, player.ui.events)
        self.assertEqual(len(player.ui.events[77]), 29)
        player.ui.set_events(77, 4, 0, 0, IfEvent.Op2)
        self.output.clear()
        for component, op, slot in (
            ((77, 4), 1, 0), ((77, 4), 2, 0), ((77, 4), 1, 29), ((77, 4), 1, -1),
            ((77, 5), 2, -1), ((77, 5), 1, 0), ((541, 9), 1, -1), ((541, 42), 1, 0),
        ):
            with self.subTest(component=component, op=op, slot=slot):
                self.button(component, op, slot)
        self.assertFalse(self.output)
        self.assertTrue(player.ui.contains_overlay(77))
        if_open_overlay(player, 320, (161, 81))
        self.output.clear()
        self.button((77, 4), 1, 0)
        self.button((77, 5), 1)
        self.button((160, 20), 2)
        self.assertFalse(self.output)
        self.assertTrue(player.ui.contains_overlay(320))
        self.assertNotIn(77, player.ui.events)
        self.assertEqual(player.varps.get_varbit(4102), 1)
        self.assertEqual(player.varps.get_varp(83), 0)
        self.assertEqual(player.varps.get_varbit(6574), 0)
        if_open_overlay(player, 77, (161, 18))
        self.button((77, 5), 1)
        self.assertTrue(player.ui.contains_overlay(320))

    def test_frame_moves_selection_collision_and_overhead(self):
        player = self.player
        player.stats[STAT_PRAYER] = [50, xp_for_level(50) * 100]
        move_gameframe(player, 548)
        self.button((160, 20), 2)
        self.assertEqual(player.ui.get_overlay_target(77), 548 << 16 | 86)
        self.button((77, 4), 1, 12)
        self.assertEqual(player.varps.get_varbit(4102), 1 << 12)
        move_gameframe(player, 164)
        self.button((77, 4), 1, 14)
        self.assertEqual(player.varps.get_varbit(4102), 1 << 14)
        self.button((77, 5), 1)
        self.assertEqual(player.ui.get_overlay_target(541), 164 << 16 | 78)
        self.assertNotIn(77, player.ui.events)
        self.button((160, 20), 1)
        self.assertEqual(player.player_info_state.overhead_icon, 0)
        self.assertEqual(player.varps.get_varbit(4103), 1)
        self.button((160, 20), 1)
        self.assertIsNone(player.player_info_state.overhead_icon)
        self.button((541, 21), 1)
        self.assertEqual(player.player_info_state.overhead_icon, 2)
        self.button((541, 23), 1)
        self.assertEqual(player.varps.get_varp(83), 1 << 14)
        self.assertEqual(player.player_info_state.overhead_icon, 0)
        move_gameframe(player, 161)
        self.button((541, 42), 1, 4)
        self.assertEqual(player.varps.get_varbit(6578), 1)

    def test_picker_rejection_tick_order_and_logout(self):
        self.button((160, 20), 2)
        self.button((77, 4), 1, 14)
        self.assertEqual(self.player.varps.get_varbit(4102), 0)
        self.assertIn(encode_varp(84, 0, "prayer1")[:2], self.output)
        packets = [client_encoders.if_buttonx(77 << 16 | 5, 1),
                   client_encoders.if_buttonx(77 << 16 | 4, 1, 0)]
        self.player.incoming_packets = deque((op, data) for (op, _), data in packets)
        self.inputs.process(self.player)
        self.assertEqual(self.player.varps.get_varbit(4102), 0)
        self.assertTrue(self.player.ui.contains_overlay(541))
        self.button((160, 20), 2)
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
        self.button((77, 4), 1, 0)
        self.button((77, 5), 1)
        self.assertEqual(self.player.varps.get_varbit(4102), 0)
        self.assertFalse(self.player.ui.overlays)
        self.assertFalse(self.player.ui.events)

    def test_login_welcome_filters_and_browser_replacement(self):
        player = self.player
        player.ui.clear()
        player.packet_writer.byte_offset = 0
        self.output.clear()
        send_login_packets(player, self.bus)
        grant = encode_if_set_events(541, 42, 0, 4, IfEvent.Op1)
        self.assertEqual(self.output.count(grant), 1)
        self.assertEqual(len(player.ui.events[541]), 5)
        self.output.clear()
        player.login_display = LoginDisplay.WEB
        welcome_screen.show_welcome_screen(player)
        self.assertTrue(welcome_screen.play(player, welcome_screen.PLAY, 1, -1))
        self.assertEqual(self.output.count(grant), 1)
        mirror = BrowserWidgetActions()

        def allows(group, child, op=1, slot=-1):
            for prot, payload in self.output:
                if kind := _UI_PACKET_TYPES.get(prot[0]):
                    mirror.record(kind, payload)
            self.output.clear()
            return mirror.allows_action(group << 16 | child, op, slot, self.bus, player)

        self.assertTrue(allows(541, 42, 1, 4))
        self.assertFalse(allows(541, 42, 1, 5))
        self.assertFalse(allows(541, 42))
        self.assertTrue(allows(541, 9))
        self.button((541, 42), 1, 1)
        self.assertEqual(player.varps.get_varbit(6575), 0)
        self.button((541, 42), 1, 0)
        self.button((541, 42), 1, 1)
        self.assertEqual(player.varps.get_varbit(6575), 1)
        self.assertTrue(allows(160, 20, 2))
        self.assertFalse(allows(160, 20, 3))
        self.button((160, 20), 2)
        self.assertFalse(allows(541, 9))
        self.assertTrue(allows(77, 4, 1, 28))
        self.assertFalse(allows(77, 4, 1, 29))
        self.assertTrue(allows(77, 5))
        self.button((77, 5), 1)
        self.assertFalse(allows(77, 5))
        self.assertTrue(allows(541, 42, 1, 0))

    def test_spyglass_revokes_picker_and_restores_filters(self):
        from content.skills.sailing import sailing_spyglass

        self.button((160, 20), 2)
        sailing_spyglass._close_cutscene_tabs(self.player)
        self.button((77, 4), 1, 0)
        self.button((77, 5), 1)
        self.assertFalse(self.player.ui.contains_overlay(541))
        self.assertEqual(self.player.varps.get_varbit(4102), 0)
        sailing_spyglass._reopen_all_tabs(self.player)
        self.button((541, 42), 1, 0)
        self.assertEqual(self.player.varps.get_varbit(6574), 1)


class PrayerInventoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bus = EventBus()
        player = self.player = PlayerSession(
            "tester", 1, None, None, None, Mock(), fully_ready=True,
            packet_writer=Mock(), player_info_state=PlayerInfoState(1),
        )
        player.varps = Mock(flush_changed=lambda: ())
        player.stats = init_stats()
        player.combat = CombatState()
        player.ui = InterfaceState()
        player.hp = 10
        player.music_mode = 1
        player.multiway_active = False
        player.incoming_packets = deque()
        player.inv_transmitted = {INV_INVENTORY}
        self.inv = _get_inv(player)
        self.inv[0] = self.inv[3] = (526, 1)
        self.inv[4] = (25766, 1)
        self.inv.clear_modified()
        combat = Mock(inv_comp=(149, 0), worn_slot_comps={})
        world = Mock()
        logout = Mock()
        inputs = PlayerInputProcess(Mock(), InteractionDispatcher(SimpleNamespace(), world), self.bus, None, logout)
        self.cycle = GameCycle(
            world, Mock(), logout, inputs, PlayerMainProcess(self.bus, combat, Mock(), Mock()),
            Mock(process=AsyncMock()), {1: player}, bus=self.bus, combat_system=combat,
        )
        self.cycle.entity_defs = item_definitions()
        combat.equip_ctx = SimpleNamespace(server=self.cycle)
        PluginScan(("api.inv_plugin", "content.skills.prayer")).start(self.bus, self.cycle)

    def click(self, slot, item, *, op=2):
        packet, payload = client_encoders.if_buttonx(149 << 16, op, slot, item)
        self.player.incoming_packets.append((packet[0], payload))

    def assert_result(self, slot, sequence, sound, message, centi_xp, *, before=()):
        self.assertIsNone(self.inv[slot])
        self.assertEqual(self.player.player_info_state.pending_seq, (sequence, 0))
        self.assertEqual(self.player.stats[STAT_PRAYER], [1, centi_xp])
        self.assertEqual(self.player.bury_delay_until, self.cycle.tick)
        self.cycle.logout_process.queue_logout.assert_not_called()
        self.assertEqual([call.args for call in self.player.packet_writer.send_raw.call_args_list], [
            *before, encode_inv_partial(INV_INVENTORY, self.inv, [slot])[:2],
            effect_codecs.synth_sound(sound),
            social_codecs.game_message(message),
            player_codecs.update_stat(STAT_PRAYER, 1, centi_xp // 100),
        ])
        self.player.packet_writer.reset_mock()

    async def test_bury_while_drained_does_not_restore_prayer_or_announce_a_level(self):
        xp = xp_for_level(50) * 100 + 1
        self.player.stats[STAT_PRAYER] = [4, xp]
        self.click(3, 526)
        await self.cycle.run_cycle()
        self.assertEqual(self.player.stats[STAT_PRAYER], [4, xp + 450])
        packets = [call.args for call in self.player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets[-1], player_codecs.update_stat(STAT_PRAYER, 4, (xp + 450) // 100))
        self.assertEqual(len(packets), 4)

    async def test_bury_at_threshold_announces_earned_level_even_when_boosted(self):
        threshold = xp_for_level(50) * 100
        self.player.stats[STAT_PRAYER] = [55, threshold - 450]
        self.click(3, 526)
        await self.cycle.run_cycle()
        self.assertEqual(self.player.stats[STAT_PRAYER], [55, threshold])
        packets = [call.args for call in self.player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets[-2:], [
            player_codecs.update_stat(STAT_PRAYER, 55, threshold // 100),
            social_codecs.game_message("Congratulations, you've just advanced a Prayer level. You are now level 50."),
        ])

    def test_piety_requires_earned_prayer_and_defence(self):
        script = PrayerTabScript()
        piety = PRAYERS_BY_BIT[26]
        self.player.varps.get_varbit.return_value = 8
        threshold = xp_for_level(70) * 100
        self.player.stats[STAT_PRAYER] = [80, threshold - 1]
        self.assertIn("Prayer level of 70", script._check_requirements(self.player, piety))
        self.player.stats[STAT_PRAYER] = [1, threshold]
        self.player.stats[STAT_DEFENCE] = [80, threshold - 1]
        self.assertIn("Defence level of 70", script._check_requirements(self.player, piety))
        self.player.stats[STAT_DEFENCE] = [5, threshold]
        self.assertIsNone(script._check_requirements(self.player, piety))

    def test_empty_registered_for_all_pots_and_slime_only_on_the_dump_option(self):
        pots = {obj.id for obj in item_definitions().objs.values()
                if obj.sym_name.startswith("pot_bonemeal")}
        self.assertEqual(len(pots), 33)
        for obj_id in pots | {4286}:
            with self.subTest(obj_id=obj_id):
                self.assertEqual(item_definitions().objs[obj_id].iops[4], "Empty")
                self.assertFalse(self.bus.contains("held_op1", obj_id))
                self.inv[3] = (obj_id, 1)
                self.assertTrue(self.bus.publish("held_op4", obj_id, session=self.player,
                                                 slot=3, obj_id=obj_id))
                self.assertEqual(self.inv[3], (1925 if obj_id == 4286 else 1931, 1))

    async def test_empty_keeps_clicked_slot_and_stale_repeat_only_resyncs(self):
        self.inv[0] = self.inv[3] = (4255, 1)
        self.inv.clear_modified()
        self.click(3, 4255, op=6)
        self.click(3, 4255, op=6)
        await self.cycle.run_cycle()
        self.assertEqual(self.inv[0], (4255, 1))
        self.assertIsNone(self.inv[1])
        self.assertEqual(self.inv[3], (1931, 1))
        self.assertEqual([c.args for c in self.player.packet_writer.send_raw.call_args_list], [
            encode_inv_partial(INV_INVENTORY, self.inv, [3])[:2],
            social_codecs.game_message("You empty the pot."),
            encode_inv_full(INV_INVENTORY, self.inv)[:2],
        ])

    async def test_empty_slime_keeps_remainder_and_returns_one_bucket(self):
        self.inv[3] = item_stack(4286, 2, {"source": 7})
        self.inv.clear_modified()
        self.click(3, 4286, op=6)
        await self.cycle.run_cycle()
        self.assertEqual(self.inv[3], (4286, 1))
        self.assertEqual(item_meta(self.inv[3]), {"source": 7})
        self.assertEqual(self.inv[1], (1925, 1))
        self.assertEqual([c.args for c in self.player.packet_writer.send_raw.call_args_list], [
            encode_inv_partial(INV_INVENTORY, self.inv, [1, 3])[:2],
            social_codecs.game_message("You empty the bucket."),
        ])

    async def test_full_backpack_refuses_stack_but_can_empty_a_single_pot(self):
        self.inv[:] = [(4255, 1)] * len(self.inv)
        stack = self.inv[3] = item_stack(4255, 2, {"source": 7})
        self.inv.clear_modified()
        self.click(3, 4255, op=6)
        await self.cycle.run_cycle()
        self.assertIs(self.inv[3], stack)
        self.assertFalse(self.inv.modified)
        self.player.packet_writer.send_raw.assert_called_once_with(
            *social_codecs.game_message("You don't have enough inventory space."), context="MESSAGE_GAME")
        self.click(2, 4255, op=6)
        await self.cycle.run_cycle()
        self.assertEqual(self.inv[2], (1931, 1))
        self.assertIs(self.inv[3], stack)

    def test_empty_rejects_stale_and_zero_count_slots_without_feedback(self):
        self.inv[0] = (4255, 1)
        self.inv[3] = (4255, 0)
        self.inv.clear_modified()
        for slot in (-1, 1, 3, 4, len(self.inv)):
            self.bus.publish("held_op4", 4255, session=self.player, slot=slot, obj_id=4255)
        self.assertFalse(self.inv.modified)
        self.player.packet_writer.send_raw.assert_not_called()

    def test_loader_preserves_remaining_stack_and_refuses_a_second_load(self):
        self.inv[0] = item_stack(526, 2, {"source": 7})
        for _ in range(2):
            self.bus.publish("loc_u", LOC_GRINDER_LOADER, session=self.player, info={"obj": 526})
        self.assertEqual(self.player.ecto_bone_status, 1)
        self.assertEqual(self.player.ecto_bone_id, 526)
        self.assertEqual(self.inv[0], (526, 1))
        self.assertEqual(item_meta(self.inv[0]), {"source": 7})
        self.assertEqual(self.inv[3], (526, 1))

    def test_loader_requires_a_payable_bone_before_storing_it(self):
        self.inv[0] = (526, 0)
        self.inv[3] = None
        self.bus.publish("loc_u", LOC_GRINDER_LOADER, session=self.player, info={"obj": 526})
        self.assertFalse(getattr(self.player, "ecto_bone_id", 0))
        self.assertFalse(getattr(self.player, "ecto_bone_status", 0))
        self.player.packet_writer.send_raw.assert_not_called()

    def test_superior_bones_loader_checks_earned_prayer_before_consumption(self):
        info = {"obj": 22124}
        self.inv[1] = (22124, 1)
        xp = xp_for_level(70) * 100
        self.player.stats[STAT_PRAYER] = [80, xp - 1]
        self.bus.publish("loc_u", LOC_GRINDER_LOADER, session=self.player, info=info)
        self.assertEqual(self.inv[1], (22124, 1))
        self.player.stats[STAT_PRAYER] = [1, xp]
        self.bus.publish("loc_u", LOC_GRINDER_LOADER, session=self.player, info=info)
        self.assertIsNone(self.inv[1])
        self.assertEqual(self.player.ecto_bone_id, 22124)

    def setup_prayer_tab(self):
        PrayerTabScript().startup(self.bus, Mock())
        store = VarbitStore()
        store.defs = {p.varbit: (83, p.bit, p.bit) for p in PRAYERS_BY_BIT.values()}
        store.defs[4102] = (84, 0, 28)
        store.defs[4103] = (375, 0, 0)
        player = self.player
        player.ui.open_overlay(541, 161, 81)
        player.ui.open_overlay(160, 161, 33)
        player.varps = PlayerVarps(store)

    async def test_rapid_heal_resets_on_buttons_quick_prayers_and_depletion(self):
        self.setup_prayer_tab()
        player = self.player
        player.worn = [None] * 14
        player.stats[STAT_PRAYER] = [50, xp_for_level(50) * 100]
        player.varps.set_varbit(4102, 1 << 7)
        for component, interval in (
            (541 << 16 | 16, 50), (541 << 16 | 16, 100),
            (160 << 16 | 20, 50), (160 << 16 | 20, 100), (160 << 16 | 20, 50),
        ):
            player.regen_clock = 1
            packet, payload = client_encoders.if_buttonx(component, 1)
            player.incoming_packets.append((packet[0], payload))
            await self.cycle.run_cycle()
            self.assertEqual(player.varps.get_varbit(4111), int(interval == 50))
            self.assertEqual(player.regen_clock, interval)
        player.stats[STAT_PRAYER][0] = 0
        await self.cycle.run_cycle()
        self.assertEqual(player.varps.get_varbit(4111), 0)
        self.assertEqual(player.regen_clock, 100)

    def test_vorkath_clears_rapid_heal_and_overhead_without_resetting_other_clocks(self):
        from content.bosses.vorkath.mechanics import corrupt_prayer

        self.setup_prayer_tab()
        player = self.player
        player.varps.set_varbit(4111, 1)
        player.varps.set_varbit(4118, 1)
        player.varps.set_varbit(4103, 1)
        player.player_info_state.overhead_icon = 0
        player.prayer_drain_counter = 40
        player.regen_clock = 5
        player.boost_restore_clock = 17
        corrupt_prayer(player, 100)
        self.assertEqual((player.regen_clock, player.boost_restore_clock), (100, 17))
        self.assertEqual(player.varps.get_varp(83), 0)
        self.assertEqual(player.varps.get_varbit(4103), 0)
        self.assertEqual(player.prayer_drain_counter, 0)
        self.assertIsNone(player.player_info_state.overhead_icon)
        player.regen_clock = 5
        corrupt_prayer(player, 101)
        self.assertEqual(player.regen_clock, 5)

    async def test_saved_prayers_resume_drain_and_forced_clear_stops_it(self):
        from content.bosses.vorkath.mechanics import corrupt_prayer

        self.setup_prayer_tab()
        player = self.player
        player.worn = [None] * 14
        player.stats[STAT_PRAYER] = [10, xp_for_level(10) * 100]
        player.varps.set_varp(83, 1)
        self.bus.publish_unbound("session_engine_login", session=player, players={1: player})
        delay(player, 5)
        for count in (1, 2):
            await self.cycle.run_cycle()
            self.assertEqual(player.prayer_drain_counter, count)
        corrupt_prayer(player, 100)
        await self.cycle.run_cycle()
        self.assertEqual(player.prayer_drain_counter, 0)
        self.assertFalse(player._timers)

    async def test_prayer_button_drain_depletion_and_altar_packet_order(self):
        self.setup_prayer_tab()
        player = self.player
        player.worn = [None] * 14
        xp = xp_for_level(71) * 100 - 1
        player.stats[STAT_PRAYER] = [1, xp]
        player.prayer_drain_counter = 60
        packet, payload = client_encoders.if_buttonx(541 << 16 | 9, 1)
        player.incoming_packets.append((packet[0], payload))
        await self.cycle.run_cycle()
        self.assertEqual(player.varps.get_varp(83), 1)
        self.assertEqual(player.stats[STAT_PRAYER], [1, xp])
        self.assertEqual(player.prayer_drain_counter, 60)
        player.packet_writer.reset_mock()
        await self.cycle.run_cycle()
        self.assertEqual(player.stats[STAT_PRAYER], [0, xp])
        self.assertEqual(player.varps.get_varp(83), 1)
        await self.cycle.run_cycle()
        self.assertEqual(player.varps.get_varp(83), 0)
        self.assertEqual(player.prayer_drain_counter, 0)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list[:3]], [
            player_codecs.update_stat(STAT_PRAYER, 0, xp // 100),
            social_codecs.game_message("You have run out of prayer points, you can recharge at an altar."),
            effect_codecs.synth_sound(2672),
        ])
        player.packet_writer.reset_mock()
        for current in (0, 75):
            player.stats[STAT_PRAYER] = [current, xp]
            self.bus.publish("loc_op1_text", hash("pray-at"), session=player, dispatcher=None, info={})
            self.assertEqual(player.stats[STAT_PRAYER], [max(70, current), xp])
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_PRAYER, 70, xp // 100),
            social_codecs.game_message("You recharge your Prayer."),
            social_codecs.game_message("You already have full Prayer points."),
        ])

    async def test_shared_cooldown_expires_on_next_input_cycle(self):
        self.cycle.tick = 37
        self.click(3, 526)
        self.click(0, 526)
        self.click(4, 25766)
        await self.cycle.run_cycle()
        self.assert_result(3, 827, 2738, "You bury the bones.", 450)
        self.assertEqual(self.inv[0], (526, 1))
        self.assertEqual(self.inv[4], (25766, 1))

        self.click(4, 25766)
        self.click(0, 526)
        await self.cycle.run_cycle()
        self.assert_result(4, 2295, 2444, "You scatter the fiendish ashes.", 1450)
        self.assertEqual(self.inv[0], (526, 1))

    async def test_stale_and_empty_slots_do_not_spend_the_action(self):
        self.click(3, 526)
        self.inv[3] = (25766, 1)
        self.inv.clear_modified()
        self.click(1, 526)
        snapshot = encode_inv_full(INV_INVENTORY, self.inv)[:2]
        self.click(28, 526)
        self.click(4, 25766)
        await self.cycle.run_cycle()
        self.assert_result(4, 2295, 2444, "You scatter the fiendish ashes.", 1000, before=[snapshot] * 2)
        self.assertEqual(self.inv[3], (25766, 1))

    async def test_only_clicked_stack_is_decremented_and_keeps_its_metadata(self):
        self.inv[3] = item_stack(526, 2, {"source": 7})
        self.player.xp_rate = 2
        self.click(3, 526)
        self.click(3, 526)
        await self.cycle.run_cycle()
        self.assertEqual(self.inv[0], (526, 1))
        self.assertEqual(self.inv[3], (526, 1))
        self.assertEqual(item_meta(self.inv[3]), {"source": 7})
        self.assertEqual(self.player.stats[STAT_PRAYER], [1, 900])

    def test_death_and_player_delay_block_both_actions(self):
        for hp, dying, ticks in ((0, -1, 0), (10, 0, 0), (10, -1, 1)):
            with self.subTest(hp=hp, dying=dying, ticks=ticks):
                self.player.hp = hp
                self.player.combat.dying_ticks = dying
                delay(self.player, ticks)
                self.click(3, 526)
                self.click(4, 25766)
                self.cycle.input_process.process(self.player)
                self.cycle.logout_process.queue_logout.assert_not_called()
                packets = self.player.packet_writer.send_raw
                self.assertEqual([c.args for c in packets.call_args_list], [encode_inv_full(INV_INVENTORY, self.inv)[:2]] * 2)
                packets.reset_mock()
                self.assertIsNone(self.player.player_info_state.pending_seq)
                self.assertEqual(self.player.stats[STAT_PRAYER], [1, 0])
                self.assertEqual(self.inv[3], (526, 1))
                self.assertEqual(self.inv[4], (25766, 1))

    def test_slot_removal_never_spills_into_a_matching_stack(self):
        for slot in (-1, 1, 4, len(self.inv)):
            self.assertEqual(inv_remove(self.inv, 526, slot=slot), 0)
        self.assertFalse(self.inv.modified)
        self.assertEqual(inv_remove(self.inv, 526, 2, slot=3), 1)
        self.assertEqual(self.inv.modified, {3})
        self.assertEqual(self.inv[0], (526, 1))
        self.inv[3] = (526, 2)
        self.assertEqual(inv_remove(self.inv, 526, 2), 2)
        self.assertIsNone(self.inv[0])
        self.assertEqual(self.inv[3], (526, 1))

    def test_all_definitions_have_a_first_inventory_option(self):
        for item in ALL_BONE_DEFS:
            self.assertTrue(self.bus.contains("held_op1", item), item)

    def test_failed_held_payment_does_not_fall_back_or_start_cooldown(self):
        self.bus.publish("held_op1", 526, session=self.player, slot=4, obj_id=526)
        self.assertEqual(self.inv[0], (526, 1))
        self.assertEqual(self.inv[4], (25766, 1))
        self.assertIsNone(self.player.player_info_state.pending_seq)
        self.player.packet_writer.send_raw.assert_not_called()
        self.bus.publish("held_op1", 25766, session=self.player, slot=4, obj_id=25766)
        self.assertIsNone(self.inv[4])
        self.assertEqual(self.player.stats[STAT_PRAYER], [1, 1000])

    def test_chaos_save_rewards_once_then_consumes_last_bone_on_repeat(self):
        self.player.cur_x, self.player.cur_z, self.player.cur_level = 2947, 3820, 0
        self.inv[0] = None
        with patch("content.skills.prayer.prayer.random.randint", side_effect=[0, 1]):
            self.bus.publish("loc_u", 411, session=self.player, info={"id": 411, "obj": 526})
            self.assertEqual(self.inv[3], (526, 1))
            self.assertEqual(self.player.stats[STAT_PRAYER], [1, 1575])
            for tick in range(1, 5):
                self.bus.publish_unbound("player_tick", session=self.player, tick=tick)
        self.assertIsNone(self.inv[3])
        self.assertEqual(self.player.stats[STAT_PRAYER], [1, 3150])
        self.assertIsNone(self.player.offering_task)

    def test_altar_still_offers_immediately_then_every_four_ticks(self):
        self.bus.publish("loc_u", 409, session=self.player, info={"id": 409, "obj": 526})
        self.assertIsNone(self.inv[0])
        self.assertEqual(self.player.stats[STAT_PRAYER], [1, 1575])
        for tick in range(1, 4):
            self.bus.publish_unbound("player_tick", session=self.player, tick=tick)
        self.assertEqual(self.inv[3], (526, 1))
        self.bus.publish_unbound("player_tick", session=self.player, tick=4)
        self.assertIsNone(self.inv[3])
        self.assertEqual(self.player.stats[STAT_PRAYER], [1, 3150])
