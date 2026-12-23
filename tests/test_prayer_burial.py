from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.inv_plugin.combat_equipment_ops import handle_inventory_click
from api.skills import production_task
from api.stats.stats import STAT_PRAYER
from content.skills.prayer import prayer
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv


class BurialTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(production_task, "_TASK_ATTRS", []))
        self.server = SimpleNamespace(bus=EventBus(), tick=0)
        self.ctx = SimpleNamespace(server=self.server)
        self.player = SimpleNamespace(
            invs={}, hp=10, combat=SimpleNamespace(dying_ticks=-1),
            ui=SimpleNamespace(modals={}), player_info_state=Mock(),
            packet_writer=Mock(), writer=Mock(),
        )
        self.inv = _get_inv(self.player)
        self.sound = self.enterContext(patch.object(prayer, "_synth_sound"))
        self.message = self.enterContext(patch.object(prayer, "mes"))
        self.xp = self.enterContext(patch.object(prayer, "stat_advance"))
        prayer.BoneBuryScript().startup(self.server.bus, self.server)

    def click(self, slot, obj):
        handle_inventory_click(self.ctx, self.player, 2, slot, obj)

    def test_bury_and_scatter_share_one_payment_per_input_tick(self):
        self.inv[:3] = [(526, 1), (526, 1), (25766, 1)]
        self.player.offering_task = object()
        self.click(1, 526)
        self.click(2, 25766)
        self.assertIsNone(self.player.offering_task)
        self.assertEqual(self.inv[:3], [(526, 1), None, (25766, 1)])
        self.player.player_info_state.set_sequence.assert_called_once_with(827, 0)
        self.sound.assert_called_once_with(self.player, 2738)
        self.message.assert_called_once_with(self.player, "You bury the bones.")
        self.xp.assert_called_once_with(self.player, STAT_PRAYER, 4.5)

        self.server.tick += 1
        self.server.bus.publish_unbound("start_cycle", tick=self.server.tick)
        self.click(2, 25766)
        self.click(0, 526)
        self.assertEqual(self.inv[:3], [(526, 1), None, None])
        self.player.player_info_state.set_sequence.assert_called_with(2295, 0)
        self.sound.assert_called_with(self.player, 2444)
        self.message.assert_called_with(self.player, "You scatter the fiendish ashes.")
        self.xp.assert_called_with(self.player, STAT_PRAYER, 10.0)
        self.assertEqual(self.xp.call_count, 2)
        self.assertEqual(self.player.writer.write.call_count, 2)

    def test_stale_held_event_does_not_spend_another_slot_or_start_delay(self):
        self.inv[:2] = [(526, 1), (25766, 1)]
        for obj, slot in ((526, 1), (25766, 0), (526, 2), (25766, -1), (526, 28)):
            self.assertTrue(self.server.bus.publish("held_op1", obj, session=self.player,
                                                    obj_id=obj, slot=slot))
        self.assertEqual(self.inv[:2], [(526, 1), (25766, 1)])
        self.player.writer.write.assert_not_called()
        self.player.player_info_state.set_sequence.assert_not_called()
        self.sound.assert_not_called()
        self.message.assert_not_called()
        self.xp.assert_not_called()
        self.click(1, 25766)
        self.assertIsNone(self.inv[1])

    def test_failed_inventory_write_does_not_allow_a_second_payment(self):
        self.inv[:2] = [(526, 1), (25766, 1)]
        self.player.writer.write.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            self.click(0, 526)
        self.player.writer.write.side_effect = None
        self.click(1, 25766)
        self.assertEqual(self.inv[:2], [None, (25766, 1)])
        self.player.writer.write.assert_called_once()
