from engine.world import current_world
from collections import deque
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, call, patch

from api.obj_plugin.obj_take import ObjTakePlugin
from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import _get_inv
from engine.game.movement import set_route
from engine.game_cycle import GameCycle
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.process.player_id_shuffle_process import PlayerIdShuffleProcess
from engine.process.player_input_process import PlayerInputProcess
from net import client_encoders
from net.player_info import PlayerInfoState
from net.player_registry import PROTOCOL_CAPACITY


class PlayerOrderTests(IsolatedAsyncioTestCase):
    def test_first_cycle_and_inclusive_shuffle_boundaries(self):
        order = PlayerIdShuffleProcess()
        order._random = Mock()
        order._random.randint.side_effect = [100, 150, 100]
        changes = []
        for tick in range(251):
            order.process()
            if order._random.shuffle.call_count > len(changes):
                changes.append(tick)
        self.assertEqual(changes, [0, 100, 250])
        self.assertEqual(order._random.randint.call_args_list, [call(100, 150)] * 3)
        self.assertEqual(order._random.shuffle.call_args.args[0], list(range(1, PROTOCOL_CAPACITY)))

    async def test_admission_joins_output_in_slot_order_and_reuse_keeps_no_session(self):
        first = SimpleNamespace(logged_in=True, fully_ready=True, username="first")
        arriving = SimpleNamespace(logged_in=True, fully_ready=False, username="arriving")
        players = {1: first, 2: arriving}
        events = []

        def read(player):
            events.append(("input", player.username))
            set_route(player, 3200, 3200, shape=10, client_request=True)

        def admit():
            if arriving.fully_ready:
                return []
            arriving.fully_ready = True
            return [arriving]

        async def post(active, tick, updates):
            events.append(("post", tick, [p.username for p in active]))

        cycle = GameCycle(
            Mock(process_world_main=lambda tick: events.append(("pre", tick))), Mock(), Mock(),
            Mock(process=read),
            Mock(process=AsyncMock()), Mock(process=post), players, Mock(process=admit),
            boat_tick=lambda active, tick: events.append(("boats", tick, [p.username for p in active])),
        )

        def reverse(slots):
            events.append("shuffle")
            slots.reverse()

        self.enterContext(patch("engine.process.player_route_request_process.resolve_route",
                                side_effect=lambda p, _: events.append(("route", p.username))))
        with patch.object(cycle.player_shuffle._random, "shuffle", reverse):
            await cycle.run_cycle()
            players[2] = SimpleNamespace(logged_in=True, fully_ready=True, username="replacement")
            await cycle.run_cycle()
        self.assertEqual(events, [
            ("pre", 0), "shuffle", ("input", "first"), ("route", "first"), ("boats", 0, ["first"]),
            ("post", 1, ["arriving", "first"]),
            ("pre", 1), ("input", "replacement"), ("input", "first"),
            ("route", "replacement"), ("route", "first"),
            ("boats", 1, ["replacement", "first"]), ("post", 2, ["replacement", "first"]),
        ])
        self.assertEqual(list(players), [1, 2])

    async def test_contested_pickup_follows_shuffled_input_and_main_order(self):
        bus = EventBus()
        objects = GroundObjRegistry()
        ObjTakePlugin().startup(bus, SimpleNamespace(ground_objs=objects))
        dispatcher = InteractionDispatcher(SimpleNamespace(objs={}), None, ground_objs=objects)
        dispatcher.bus = bus
        logout = Mock()
        inputs = PlayerInputProcess(None, dispatcher, bus, None, logout)
        events = []

        def read(player):
            events.append(("input", player.player_index))
            inputs.process(player)

        async def main(player, tick):
            events.append(("main", player.player_index))
            process_interaction(player, None, bus, tick)

        players = {}
        for slot in (1, 2):
            players[slot] = SimpleNamespace(
                player_index=slot, username=str(slot), logged_in=True, fully_ready=True,
                cur_x=3200, cur_z=3200, cur_level=0, invs={}, ui=InterfaceState(),
                player_info_state=PlayerInfoState(slot), packet_writer=Mock(), writer=Mock(),
                incoming_packets=deque(),
            )
        cycle = GameCycle(Mock(), Mock(), logout, Mock(process=read),
                          Mock(process=main), Mock(process=AsyncMock()), players)
        self.enterContext(patch("engine.game.inv._STACKABLE", set()))
        self.enterContext(patch("engine.interact.interaction_processor.process_movement"))
        self.enterContext(patch("api.obj_plugin.obj_take.inv_send"))
        self.enterContext(patch("api.obj_plugin.obj_take._synth_sound"))
        updates = self.enterContext(patch.object(current_world(), "zone_updates"))
        self.enterContext(patch.object(cycle.player_shuffle._random, "shuffle", list.reverse))
        self.enterContext(patch.object(cycle.player_shuffle._random, "randint", return_value=100))

        for tick in range(101):
            events.clear()
            if tick in (0, 99, 100):
                objects.add(42, 1, 3201, 3200)
                (opcode, _), payload = client_encoders.opobj(3, 42, 3201, 3200)
                for player in players.values():
                    player.incoming_packets.append((opcode, payload))
            await cycle.run_cycle()
            if tick in (0, 99, 100):
                order = (2, 1) if tick < 100 else (1, 2)
                self.assertEqual(events, [(phase, slot) for phase in ("input", "main")
                                          for slot in order])
                self.assertFalse(objects.find_at(3201, 3200, 0))
                self.assertTrue(all(p.interaction is None for p in players.values()))
                self.assertEqual(_get_inv(players[order[0]])[int(tick == 99)], (42, 1))
        self.assertEqual([c.args[0] for c in updates.queue_obj.call_args_list], ["obj_add", "obj_del"] * 3)
        self.assertEqual(_get_inv(players[1])[0], (42, 1))
        self.assertEqual(_get_inv(players[2])[1], (42, 1))
        logout.queue_logout.assert_not_called()
