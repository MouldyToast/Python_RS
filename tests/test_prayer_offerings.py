from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.skills import production_task
from api.stats.stats import STAT_PRAYER
from content.skills.prayer import prayer
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv, inv_count


class AltarOfferingTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(production_task, "_TASK_ATTRS", []))
        self.bus = EventBus()
        prayer.BoneBuryScript().startup(self.bus, SimpleNamespace())
        self.player = SimpleNamespace(
            username="Altar", invs={}, combat=SimpleNamespace(dying_ticks=-1), hp=10,
            cur_x=2947, cur_z=3820, cur_level=0, player_info_state=Mock(),
        )
        self.inv = _get_inv(self.player)
        self.send = self.enterContext(patch("engine.game.inv.inv_send"))
        self.effect = self.enterContext(patch.object(prayer, "_send_player_spotanim"))
        self.message = self.enterContext(patch.object(prayer, "mes"))
        self.xp = self.enterContext(patch.object(prayer, "stat_advance"))

    def offer(self, altar=409, item=526):
        self.assertTrue(self.bus.publish("loc_u", altar, session=self.player,
                                         info={"obj": item, "id": altar}))

    def ticks(self, count):
        for _ in range(count):
            self.bus.publish_unbound("player_tick", session=self.player)

    def test_payment_precedes_effects_and_repeat_uses_live_bone(self):
        self.inv[:2] = [(526, 1), (526, 1)]
        remaining = []
        self.player.player_info_state.set_sequence.side_effect = (
            lambda *args: remaining.append(inv_count(self.inv, 526)))
        self.offer()
        self.inv[7], self.inv[1] = self.inv[1], None
        self.ticks(3)
        self.assertEqual(remaining, [1])
        self.xp.assert_called_once_with(self.player, STAT_PRAYER, 15.75)
        self.ticks(1)
        self.assertEqual(remaining, [1, 0])
        self.assertEqual(self.xp.call_count, 2)
        self.assertEqual(self.effect.call_count, 2)
        self.assertIsNone(self.player.offering_task)

    def test_late_loss_stops_normal_repeat_without_spending_replacement(self):
        self.inv[:2] = [(526, 1), (526, 1)]
        self.offer()
        self.ticks(3)
        self.inv[1] = (532, 1)
        self.ticks(1)
        self.assertEqual(self.inv[1], (532, 1))
        self.assertIsNone(self.player.offering_task)
        self.send.assert_called_once()
        self.effect.assert_called_once()
        self.xp.assert_called_once()

    def test_refused_payment_stops_before_effects_or_xp(self):
        self.inv[0] = (526, 1)
        with patch.object(prayer, "inv_exchange", return_value=False) as exchange:
            self.offer()
            self.ticks(4)
            exchange.assert_called_once()
        self.assertEqual(self.inv[0], (526, 1))
        self.assertIsNone(self.player.offering_task)
        self.player.player_info_state.set_sequence.assert_not_called()
        self.effect.assert_not_called()
        self.message.assert_not_called()
        self.xp.assert_not_called()

    def test_chaos_save_keeps_last_bone_for_next_roll(self):
        self.inv[0] = (526, 1)
        with patch.object(prayer.random, "randint", side_effect=[0, 1]) as roll:
            self.offer(411)
            self.send.assert_not_called()
            self.assertEqual(self.inv[0], (526, 1))
            self.xp.assert_called_once_with(self.player, STAT_PRAYER, 15.75)
            self.ticks(4)
            self.assertEqual(roll.call_count, 2)
        self.send.assert_called_once()
        self.assertIsNone(self.inv[0])
        self.assertEqual(self.xp.call_count, 2)
        self.assertIsNone(self.player.offering_task)

    def test_interrupted_chaos_repeat_cannot_roll_or_reward(self):
        for field, value in (("cur_level", 1), ("cur_x", 2948), ("hp", 0), ("bone", None)):
            with self.subTest(field=field), patch.object(prayer.random, "randint", return_value=0) as roll:
                self.inv[0] = (526, 1)
                self.xp.reset_mock()
                self.offer(411)
                self.ticks(3)
                if field == "bone":
                    self.inv[0] = (532, 1)
                    self.ticks(1)
                    self.assertEqual(self.inv[0], (532, 1))
                else:
                    with patch.object(self.player, field, value):
                        self.ticks(1)
                self.ticks(4)
                roll.assert_called_once()
                self.xp.assert_called_once()
                self.assertIsNone(self.player.offering_task)

    def test_ashes_are_not_altar_payments(self):
        self.inv[0] = (25766, 1)
        self.offer(item=25766)
        self.assertEqual(self.inv[0], (25766, 1))
        self.message.assert_called_once_with(self.player, "You can only offer bones to the gods.")
        self.send.assert_not_called()
        self.effect.assert_not_called()
        self.xp.assert_not_called()
