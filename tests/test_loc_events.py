from collections.abc import Set
from unittest import TestCase

from or_cache.types.object_server_type import ObjectServerType
from api.player.events.interact.interact_events import ApEvent, OpEvent
from api.player.events.interact.loc_events import (
    LocCategoryEvents, LocContentEvents, LocDefaultEvents, LocEvents, LocUnimplementedEvents,
)
from api.player.hook.player_loc_op_hook import PlayerLocOpHook
from api.player.player import Player
from api.player.protect.protected_access import ProtectedAccess
from engine.events.event_bus import EventBus
from engine.game.interact.interaction import InteractionLocOp
from engine.game.interact.interaction_op import InteractionOp
from engine.game.loc.bound_loc_info import BoundLocInfo
from engine.game.loc.loc_info import LocInfo
from engine.map.coord_grid import CoordGrid
from tests.test_zone_player_map import world


class LocEventsTests(TestCase):
    def setUp(self):
        coords = CoordGrid.from_coords(3200, 3200)
        self.base = BoundLocInfo.from_info(LocInfo.from_parts(coords, 100, 10, 1), 1, 2, 4)
        self.vis = BoundLocInfo.from_info(LocInfo.from_parts(coords, 101, 10, 1), 1, 2, 4)
        self.definition = ObjectServerType(101, name="test_variant")

    def test_op_intent_and_injected_hook_order(self):
        graph = world()
        calls = []

        class Claim:
            def claims(self, player, loc, op):
                calls.append((loc, op.slot))
                return op == InteractionOp.Op2

            def op(self, access, loc, op):
                calls.append((access.player, loc, op))

        class Second(Claim):
            pass

        graph.add_set_binding(PlayerLocOpHook, Claim)
        graph.add_set_binding(PlayerLocOpHook, Second)
        hooks = graph.get(Set[PlayerLocOpHook])
        self.assertEqual([type(h) for h in hooks], [Claim, Second])
        self.assertFalse(world().get(Set[PlayerLocOpHook]))
        intent = InteractionLocOp(InteractionOp.Op2, self.base, True, False)
        self.assertEqual((intent.ap_range, intent.interacted, intent.ap_range_called), (10, False, False))
        player = Player()
        hook = next(h for h in hooks if h.claims(player, intent.target, intent.op))
        hook.op(ProtectedAccess(player, None), intent.target, intent.op)
        self.assertEqual(calls, [(self.base, 2), (player, self.base, InteractionOp.Op2)])

    def test_suspend_event_keys_and_receiver_for_every_slot(self):
        graph = world()
        bus = graph.get(EventBus)
        access = ProtectedAccess(Player(), None)
        received = []
        for op in InteractionOp:
            for group, extra, key in (
                (LocEvents, (), 101), (LocContentEvents, (301,), 301),
                (LocCategoryEvents, (201,), 201), (LocDefaultEvents, (), -1),
                (LocUnimplementedEvents, (), 101),
            ):
                for kind, parent in (("Op", OpEvent), ("Ap", ApEvent)):
                    if group is LocUnimplementedEvents and kind == "Ap":
                        continue
                    cls = getattr(group, f"{kind}{op.slot}")
                    event = cls(self.base, self.vis, self.definition, *extra)
                    self.assertIsInstance(event, parent)
                    expected = 101 if group is LocDefaultEvents and kind == "Ap" else key
                    self.assertEqual(event.id, expected)
                    self.assertIs(event.loc, self.base)
                    self.assertIs(event.vis, self.vis)
                    self.assertIs(event.type, self.definition)
                    bus.subscribe_suspend(cls, expected, lambda receiver, ev: received.append((receiver, ev)))
                    self.assertTrue(bus.contains(cls, event.id))
                    list(bus.publish_suspend(access, event))
                    self.assertEqual(received[-1], (access, event))
        self.assertEqual(len(received), 45)
        self.assertFalse(world().get(EventBus).contains(LocDefaultEvents.Op1, -1))
