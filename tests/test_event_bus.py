from dataclasses import dataclass
from functools import partial
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from api.player.player import Player
from api.player.events.engine_queue_events import EngineQueueEvents
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.script_advanced.engine_queue_script_event_extensions import on_engine_queue
from engine.events.event import KeyedEvent, SuspendEvent, UnboundEvent
from engine.events.event_bus import EventBus
from engine.events.event_id_map import KeyedEventMap, SuspendEventMap
from engine.events.event_map import UnboundEventMap
from engine.game.entity.pathing_entity import cancel_active_coroutine, resume_active_coroutine
from engine.game.queue.engine_queue_type import EngineQueueType
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.plugin.scripts.script_context import ScriptContext
from server.app.game_server_module import GameServerModule


@dataclass
class Broadcast(UnboundEvent):
    value: int


@dataclass
class Click(KeyedEvent):
    id: int


@dataclass
class Prompt(SuspendEvent):
    id: int


def graph():
    return GameServerModule.create_injector(SimpleNamespace(), PluginClasspathScan("api.cheat"))


class EventBusTests(TestCase):
    def test_injector_owns_maps_and_context_views_share_registrations(self):
        a, b = graph(), graph()
        context = a.get(ScriptContext)
        second = a.get(ScriptContext)
        self.assertIsNot(context, second)
        self.assertIs(context.cheat_command_map, second.cheat_command_map)
        self.assertIs(context.engine_queue_cache, second.engine_queue_cache)
        bus = context.event_bus
        self.assertIs(bus, second.event_bus)
        self.assertIs(bus, a.get(EventBus))
        for events, kind in ((bus.unbound, UnboundEventMap), (bus.keyed, KeyedEventMap),
                             (bus.suspend, SuspendEventMap)):
            self.assertIs(events, a.get(kind))
            self.assertIsNot(events, b.get(kind))
        view = EventBus(bus.unbound, bus.keyed, bus.suspend)
        seen = []
        create = Mock(return_value=Broadcast(5))
        bus.publish_if_heard(Broadcast, create)
        create.assert_not_called()
        view.subscribe_unbound(Broadcast, lambda event: seen.append(event.value))
        bus.subscribe_unbound(Broadcast, lambda event: seen.append(-event.value))
        bus.publish_if_heard(Broadcast, create)
        create.assert_called_once_with()
        self.assertEqual(seen, [5, -5])
        self.assertFalse(b.get(EventBus).publish(Broadcast(6)))
        view.subscribe_keyed(Click, 0, seen.append)
        with self.assertRaises(ValueError):
            bus.subscribe_keyed(Click, 0, Mock())
        self.assertFalse(bus.contains(Click, 0))
        self.assertFalse(bus.publish(Click(1)))
        self.assertTrue(bus.publish(Click(0)))
        self.assertEqual(seen[-1], Click(0))

    def test_suspended_dispatch_resumes_in_order_and_cancels_with_owner(self):
        injector = graph()
        bus = injector.get(EventBus)
        launcher = injector.get(ProtectedAccessLauncher)
        player = Player()
        seen = []

        def answer(access, event):
            try:
                seen.append((access.player, event.id))
                seen.append((yield from access.coroutine.pause(int)))
            finally:
                seen.append("cleanup")

        def start(access):
            seen.append((yield from bus.publish_suspend(access, Prompt(2))))
            seen.append((yield from bus.publish_suspend(access, Prompt(1))))

        bus.subscribe_suspend(Prompt, 1, answer)
        with self.assertRaises(ValueError):
            bus.subscribe_suspend(Prompt, 1, Mock())
        self.assertTrue(bus.contains(Prompt, 1))
        self.assertFalse(bus.keyed.contains(Prompt, 1))
        self.assertTrue(launcher.launch(player, start))
        resume_active_coroutine(player, "wrong type")
        self.assertEqual(seen, [False, (player, 1)])
        resume_active_coroutine(player, 0)
        self.assertEqual(seen, [False, (player, 1), 0, "cleanup", True])
        self.assertIsNone(player.active_coroutine)
        self.assertTrue(launcher.launch(player, start))
        cancel_active_coroutine(player)
        self.assertEqual(seen[-3:], [False, (player, 1), "cleanup"])
        self.assertIsNone(player.active_coroutine)

    def unexpected_click(self, event):
        self.fail("Removed handler was called")

    def test_unload_and_reregister_default_and_label_zero(self):
        context = graph().get(ScriptContext)
        bus, cache = context.event_bus, context.engine_queue_cache
        kind = EngineQueueType.Area
        seen = []
        loader = sys.modules[__name__]

        def handle(label, receiver, event):
            seen.append((label, receiver, event))

        def register():
            on_engine_queue(context, kind, partial(handle, "default"))
            on_engine_queue(context, kind, partial(handle, "label"), label=0)

        register()
        bus.subscribe_unbound(Broadcast, seen.append)
        bus.subscribe_unbound(Broadcast, lambda event: None)
        bus.subscribe_keyed(Click, 0, self.unexpected_click)
        self.assertEqual(bus.remove_by_loader(loader), 4)
        self.assertEqual(cache.remove_by_loader(loader), 2)
        self.assertFalse(bus.publish(Click(0)))
        self.assertTrue(bus.publish(Broadcast(4)))
        self.assertEqual(seen, [Broadcast(4)])
        self.assertFalse(bus.contains(EngineQueueEvents.Labelled, kind))
        self.assertFalse(bus.contains(EngineQueueEvents.Default, kind))
        register()
        receiver = object()
        default = EngineQueueEvents.Default(42, kind)
        labelled = EngineQueueEvents.Labelled(EventBus.compose_long_key(0, kind))
        for event in (default, labelled):
            with self.assertRaises(StopIteration) as done:
                next(bus.publish_suspend(receiver, event))
            self.assertTrue(done.exception.value)
        self.assertEqual(seen[1:], [("default", receiver, default), ("label", receiver, labelled)])

    def test_signed_composite_keys(self):
        self.assertEqual(EventBus.compose_long_key(2, 3), (2 << 32) + 3)
        self.assertEqual(EventBus.compose_long_key(-1, 7), -(1 << 32) + 7)
        self.assertEqual(EventBus.compose_long_key(1, -1), -1)
