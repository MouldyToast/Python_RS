from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.skills import production_task
from content.skills.prayer.ectofuntus import EctofuntusScript
from engine.events.event_bus import EventBus
from engine.game.inv import MAX_STACK_SIZE, _get_inv, inv_count


class EctoClaimTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(production_task, "_TASK_ATTRS", []))
        self.enterContext(patch("engine.game.inv._STACKABLE", {4278}))
        self.message = self.enterContext(patch("content.skills.prayer.ectofuntus.mes"))
        self.player = SimpleNamespace(invs={}, username="Disciple", writer=Mock(), packet_writer=Mock())
        self.inv = _get_inv(self.player)
        self.bus = EventBus()
        server = SimpleNamespace(tick=0, entity_defs=SimpleNamespace(objs_by_sym={}))
        EctofuntusScript().startup(self.bus, server)

    def claim(self):
        self.assertTrue(self.bus.publish("npc_op1", 2988, session=self.player))

    def test_paid_worship_stacks_once_in_full_backpack(self):
        self.claim()
        self.player.writer.write.assert_not_called()
        self.inv[:] = [(4286, 1), (4256, 1), (4278, 7)] + [(385, 1)] * 25
        with patch("content.skills.prayer.ectofuntus.stat_advance"):
            self.assertTrue(self.bus.publish("loc_op1", 16648, session=self.player))
        self.assertEqual(self.player.ecto_tokens, 5)
        self.player.writer.write.reset_mock()
        self.claim()
        self.claim()
        self.assertEqual(self.player.ecto_tokens, 0)
        self.assertEqual(inv_count(self.inv, 4278), 12)
        self.player.writer.write.assert_called_once()
        self.message.assert_called_with(self.player, "You haven't got any unclaimed ecto-tokens right now.")

    def test_refusal_keeps_all_credit_until_the_whole_grant_fits(self):
        self.player.ecto_tokens = 10
        self.inv[:] = [(385, 1)] * 28
        for item in ((385, 1), (4278, MAX_STACK_SIZE - 9)):
            with self.subTest(item=item):
                self.inv[0] = item
                before = self.inv[:]
                self.claim()
                self.assertEqual(self.inv[:], before)
                self.assertEqual(self.player.ecto_tokens, 10)
                self.player.writer.write.assert_not_called()
                self.message.assert_called_with(self.player, "You need some more free inventory space to do this.")

        self.inv[0] = None
        self.claim()
        self.assertEqual(self.inv[0], (4278, 10))
        self.assertEqual(self.player.ecto_tokens, 0)
        self.player.writer.write.assert_called_once()

    def test_failed_inventory_write_cannot_reopen_a_paid_claim(self):
        self.player.ecto_tokens = 5
        self.player.writer.write.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            self.claim()
        self.player.writer.write.side_effect = None
        self.claim()
        self.assertEqual(inv_count(self.inv, 4278), 5)
        self.assertEqual(self.player.ecto_tokens, 0)
        self.player.writer.write.assert_called_once()
