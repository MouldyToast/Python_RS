from collections import deque
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from api.combat.combat_commons.types import CombatState
from api.stats.stats import STAT_PRAYER, init_stats
from content.skills.prayer.prayer_defs import ALL_BONE_DEFS
from engine.events.event_bus import EventBus, PluginScan
from engine.game.inv import INV_INVENTORY, _get_inv, inv_remove
from engine.game.item import item_meta, item_stack
from engine.game.player_queue import delay
from engine.game_cycle import GameCycle
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_main_process import PlayerMainProcess
from game_server import PlayerSession
from net import client_encoders, effect_codecs, player_codecs, social_codecs
from net.player_info import PlayerInfoState
from net.protocol import encode_inv_partial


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

    def assert_result(self, slot, sequence, sound, message, centi_xp):
        self.assertIsNone(self.inv[slot])
        self.assertEqual(self.player.player_info_state.pending_seq, (sequence, 0))
        self.assertEqual(self.player.stats[STAT_PRAYER], [1, centi_xp])
        self.assertEqual(self.player.bury_delay_until, self.cycle.tick)
        self.cycle.logout_process.queue_logout.assert_not_called()
        self.assertEqual([call.args for call in self.player.packet_writer.send_raw.call_args_list], [
            encode_inv_partial(INV_INVENTORY, self.inv, [slot])[:2],
            effect_codecs.synth_sound(sound),
            social_codecs.game_message(message),
            player_codecs.update_stat(STAT_PRAYER, 1, centi_xp // 100),
        ])
        self.player.packet_writer.reset_mock()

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
        self.click(28, 526)
        self.click(4, 25766)
        await self.cycle.run_cycle()
        self.assert_result(4, 2295, 2444, "You scatter the fiendish ashes.", 1000)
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
                self.player.packet_writer.send_raw.assert_not_called()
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
