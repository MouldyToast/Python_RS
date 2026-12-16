from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.invtx.inv_change_events_script import InvChangeEventsScript
from api.invtx.inv_transaction_extensions import inv_add
from api.invtx.player_inv_changed_event import InvChangeInterceptor, InvDelta, PlayerInvChangedEvent
from content.skills.cooking.wine_creation import WineCreationPlugin
from engine.events.event_bus import EventBus
from engine.game.inv import Inv
from engine.game.obj_type_decoder import ObjTypeData
from engine.plugin.scripts.script_context import script_context


class InvTransactionsTest(unittest.TestCase):
    def setUp(self):
        self.bus = EventBus()
        self.interceptor = InvChangeInterceptor()
        self.script = InvChangeEventsScript(self.bus, self.interceptor)
        self.context = script_context(self.bus)
        self.script.startup(self.context)
        self.inv = Inv(93, 3)
        self.player = SimpleNamespace(invs={93: self.inv})
        self.events = Mock()
        self.bus.subscribe_unbound("player_inv_changed", self.events)

    def add(self, obj, count=1, auto_commit=True):
        return inv_add(self.player, self.inv, ObjTypeData(obj), count,
                       interceptor=self.interceptor, auto_commit=auto_commit)

    def test_committed_once_and_only_after_inventory_write(self):
        result = self.add(1995, auto_commit=False)
        self.events.assert_not_called()
        self.assertTrue(self.inv.is_empty())
        observed = []
        self.bus.subscribe_unbound("player_inv_changed", lambda event: observed.append(self.inv[0]))
        result.commit_all()
        self.assertEqual(observed, [(1995, 1)])
        self.assertEqual(self.events.call_args.kwargs["event"].acquired, {1995: 1})
        with self.assertRaises(RuntimeError):
            result.commit_all()
        self.events.assert_called_once()

    def test_failed_batch_does_not_publish(self):
        result = self.add(42, 4)
        self.assertFalse(result.success)
        with self.assertRaises(RuntimeError):
            result.commit_all()
        self.assertTrue(self.inv.is_empty())
        self.events.assert_not_called()

    def test_nested_changes_commit_without_reentering_listeners(self):
        self.bus.subscribe_unbound("player_inv_changed", lambda event: self.add(43))
        self.add(42)
        self.assertEqual(self.inv.slots, [(42, 1), (43, 1), None])
        self.events.assert_called_once()

    def test_moving_wine_does_not_restart_timer_but_acquiring_it_does(self):
        wine = WineCreationPlugin(ProtectedAccessLauncher())
        wine._by_unfermented = {1995: None, 20752: None}
        self.bus.subscribe_unbound("player_inv_changed", wine._on_inventory_change)
        self.player.wine_ferment_tick = 4
        wine._on_inventory_change(PlayerInvChangedEvent(self.player, (
            InvDelta(Inv(95, 1), 1995, -1), InvDelta(self.inv, 1995, 1))))
        self.assertEqual(self.player.wine_ferment_tick, 4)
        self.add(20752)
        self.assertEqual(self.player.wine_ferment_tick, 20)

    def test_shutdown_detaches_the_world(self):
        self.script.shutdown(self.context)
        self.add(42)
        self.events.assert_not_called()
