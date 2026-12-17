from collections import deque
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.combat.combat_commons.types import CombatState
from api.player_output.interfaces import InterfaceState
from api.stats.stats import STAT_DEFENCE, STAT_PRAYER, init_stats, xp_for_level
from content.interfaces.prayer_plugin import PrayerTabScript
from content.skills.prayer.ectofuntus import EctofuntusScript
from content.skills.prayer.prayer_defs import ALL_BONE_DEFS, PRAYERS_BY_BIT
from engine.events.event_bus import EventBus, PluginScan
from engine.game.inv import INV_INVENTORY, _get_inv, inv_remove
from engine.game.item import item_meta, item_stack
from engine.game.player_queue import delay
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.game_cycle import GameCycle
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_main_process import PlayerMainProcess
from game_server import PlayerSession
from net import client_encoders, effect_codecs, player_codecs, social_codecs
from net.player_info import PlayerInfoState
from net.protocol import encode_inv_full, encode_inv_partial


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
        server = SimpleNamespace(bus=self.bus, combat_system=combat)
        combat.equip_ctx = SimpleNamespace(server=server)
        PluginScan(("api.inv_plugin", "content.skills.prayer")).start(self.bus, server)

    def click(self, slot, item):
        packet, payload = client_encoders.if_buttonx(149 << 16, 2, slot, item)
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

    def test_superior_bones_loader_checks_earned_prayer_before_consumption(self):
        loader = EctofuntusScript()
        self.inv[1] = (22124, 1)
        xp = xp_for_level(70) * 100
        self.player.stats[STAT_PRAYER] = [80, xp - 1]
        loader._on_loader_use(self.player, {"obj": 22124})
        self.assertEqual(self.inv[1], (22124, 1))
        self.player.stats[STAT_PRAYER] = [1, xp]
        loader._on_loader_use(self.player, {"obj": 22124})
        self.assertIsNone(self.inv[1])
        self.assertEqual(self.player.ecto_bone_id, 22124)

    def setup_prayer_tab(self):
        from api.parsers.component_names import COMPONENT_EVENTS

        with patch.dict(COMPONENT_EVENTS):
            PrayerTabScript().startup(self.bus, Mock())
        store = VarbitStore()
        store.defs = {p.varbit: (83, p.bit, p.bit) for p in PRAYERS_BY_BIT.values()}
        store.defs[4102] = (84, 0, 28)
        store.defs[4103] = (375, 0, 0)
        player = self.player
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

    async def test_prayer_button_drain_depletion_and_altar_packet_order(self):
        self.setup_prayer_tab()
        player = self.player
        player.worn = [None] * 14
        xp = xp_for_level(71) * 100 - 1
        player.stats[STAT_PRAYER] = [1, xp]
        player.prayer_drain_counter = 59
        packet, payload = client_encoders.if_buttonx(541 << 16 | 9, 1)
        player.incoming_packets.append((packet[0], payload))
        await self.cycle.run_cycle()
        self.assertEqual(player.varps.get_varp(83), 1)
        self.assertEqual(player.stats[STAT_PRAYER], [1, xp])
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
