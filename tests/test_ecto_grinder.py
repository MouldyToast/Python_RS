from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from api.skills import production_task
from content.skills.prayer.ectofuntus import EctofuntusScript
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv, inv_count


class GrinderTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(production_task, "_TASK_ATTRS", []))
        self.enterContext(patch("engine.game.inv._STACKABLE", set()))
        self.send = self.enterContext(patch("content.skills.prayer.ectofuntus.inv_send"))
        self.message = self.enterContext(patch("content.skills.prayer.ectofuntus.mes"))
        self.player = SimpleNamespace(invs={})
        self.inv = _get_inv(self.player)
        self.bus = EventBus()
        script = EctofuntusScript()
        self.animate = self.enterContext(patch.object(script, "_play_anim"))
        script.startup(self.bus, SimpleNamespace(entity_defs=SimpleNamespace(objs_by_sym={})))

    def test_collect_once_after_winding_and_replacing_missing_pot(self):
        self.inv[:2] = [(526, 1), (1931, 1)]
        self.assertTrue(self.bus.publish("loc_u", 16654, session=self.player, info={"obj": 526}))
        self.assertEqual(inv_count(self.inv, 526), 0)
        self.assertTrue(self.bus.publish("loc_op1", 16656, session=self.player))
        self.assertEqual(self.inv[1], (1931, 1))
        self.assertTrue(self.bus.publish("loc_op1", 16655, session=self.player))
        self.inv[1] = None
        self.animate.reset_mock()
        self.send.reset_mock()
        self.bus.publish("loc_op1", 16656, session=self.player)
        self.message.assert_called_with(self.player, "You need an empty pot to collect the bonemeal.")
        self.assertEqual(self.player.ecto_bone_id, 526)
        self.send.assert_not_called()
        self.animate.assert_not_called()

        self.inv[:] = [(1931, 1)] * 28
        for _ in range(2):
            self.bus.publish("loc_op1", 16656, session=self.player)
        self.assertEqual(inv_count(self.inv, 4255), 1)
        self.assertEqual(inv_count(self.inv, 1931), 27)
        self.assertEqual(self.player.ecto_bone_id, 0)
        self.animate.assert_called_once_with(self.player, 1650)
        self.send.assert_called_once()

    def test_failed_refresh_cannot_charge_two_bones_or_collect_twice(self):
        self.inv[:4] = [(526, 1), (526, 1), (1931, 1), (1931, 1)]
        self.send.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            self.bus.publish("loc_u", 16654, session=self.player, info={"obj": 526})
        self.send.side_effect = None
        self.bus.publish("loc_u", 16654, session=self.player, info={"obj": 526})
        self.assertEqual(inv_count(self.inv, 526), 1)
        self.assertEqual(self.player.ecto_bone_status, 1)
        self.bus.publish("loc_op1", 16655, session=self.player)
        self.send.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            self.bus.publish("loc_op1", 16656, session=self.player)
        self.send.side_effect = None
        self.bus.publish("loc_op1", 16656, session=self.player)
        self.assertEqual(inv_count(self.inv, 4255), 1)
        self.assertEqual(inv_count(self.inv, 1931), 1)
        self.assertEqual(self.player.ecto_bone_id, 0)
        self.assertEqual(self.send.call_count, 2)

    def test_full_bin_exchange_preserves_grind_and_pots_for_retry(self):
        self.player.ecto_bone_id = 526
        self.inv[:] = [(1931, 2)] + [(385, 1)] * 27
        before = self.inv[:]
        self.bus.publish("loc_op1", 16656, session=self.player)
        self.assertEqual(self.inv[:], before)
        self.assertEqual(self.player.ecto_bone_id, 526)
        self.animate.assert_not_called()
        self.send.assert_not_called()
        self.message.assert_called_once_with(self.player, "You don't have enough inventory space.")

        self.inv[1] = None
        self.bus.publish("loc_op1", 16656, session=self.player)
        self.assertEqual(self.inv[:2], [(1931, 1), (4255, 1)])
        self.assertEqual(self.player.ecto_bone_id, 0)

    def test_stale_recipe_releases_loader_even_without_a_pot(self):
        self.player.ecto_bone_id = -1
        self.bus.publish("loc_op1", 16656, session=self.player)
        self.message.assert_called_once_with(self.player, "There's no bonemeal in the bin right now.")
        self.animate.assert_not_called()
        self.send.assert_not_called()
        self.inv[0] = (526, 1)
        self.bus.publish("loc_u", 16654, session=self.player, info={"obj": 526})
        self.assertEqual(self.player.ecto_bone_id, 526)
        self.assertEqual(self.player.ecto_bone_status, 1)
