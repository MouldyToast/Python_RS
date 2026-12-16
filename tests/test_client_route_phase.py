from collections import deque
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from engine.game.movement import clear_route, set_route
from engine.game.npc_world import NpcWorld
from engine.game.map_clock import MapClock
from api.game_process.game_cycle import GameCycle
from engine.process.player_input_process import PlayerInputProcess
from net.protocol_defs_r243 import ClientProt


class ClientRoutePhaseTest(unittest.IsolatedAsyncioTestCase):
    async def test_last_client_route_is_resolved_between_input_and_npc_main(self):
        calls = []
        player = SimpleNamespace(logged_in=True, fully_ready=True,
                                 cur_x=3200, cur_z=3200, cur_level=0,
                                 player_info_state=SimpleNamespace(),
                                 running=False, username="test")
        opcode = ClientProt.MOVE_GAMECLICK[0]
        # MOVE_GAMECLICK uses g2(x), g2_alt3(z), and g1_alt1(key_combo).
        player.incoming_packets = deque([
            (opcode, b"\x0c\x82\x00\x0c\x80"),
            (opcode, b"\x0c\x83\x00\x0c\x81"),
        ])

        logout = Mock()
        interactions = Mock()
        interactions.handles.return_value = False
        inputs = PlayerInputProcess(None, interactions, None, None, logout)

        def read_input(session):
            calls.append("input")
            inputs.process(session)

        def find_path(level, x, z, dest_x, dest_z, **strategy):
            calls.append(("route", dest_x, dest_z))
            self.assertEqual((player.cur_x, player.cur_z), (3200, 3200))
            return [(dest_x, dest_z)]

        async def player_main(session, tick):
            calls.append("player")
            self.assertEqual(list(session._route), [(3203, 3200)])
            self.assertFalse(session.client_route_requested)
            self.assertTrue(session.ctrl_run)

        cycle = GameCycle(
            MapClock(),
            npc_world=Mock(process_tick=lambda: calls.append("npc")),
            loc_world=Mock(), logout_process=logout,
            input_process=Mock(process=read_input),
            main_process=SimpleNamespace(
                map_loader=SimpleNamespace(find_path=find_path), process=player_main),
            post_tick_process=Mock(process=AsyncMock()),
            players={1: player},
        )
        with (
            patch("engine.game.player_queue.is_delayed", return_value=False),
            patch("api.player_output.ui_api.clear_pending_action"),
            patch("api.combat.combat_commons.cancel"),
        ):
            await cycle.tick()
        logout.queue_logout.assert_not_called()
        self.assertEqual(calls, ["input", ("route", 3203, 3200), "npc", "player"])

    def test_clear_and_server_routes_cancel_pending_client_requests(self):
        player = SimpleNamespace()
        set_route(player, 3201, 3200, client_request=True)
        clear_route(player)
        self.assertFalse(player.client_route_requested)
        set_route(player, 3201, 3200, client_request=True)
        set_route(player, 3202, 3200)
        self.assertFalse(player.client_route_requested)

    async def test_input_schedules_npc_respawn_from_current_cycle(self):
        player = SimpleNamespace(logged_in=True, fully_ready=True)
        world = NpcWorld()
        world._spawn(42, 3200, 3200, 0, stationary=True)
        npc = world.get(1)
        input_process = Mock()
        cycle = GameCycle(
            MapClock(),
            world, Mock(), Mock(), input_process, Mock(process=AsyncMock()),
            Mock(process=AsyncMock()), {1: player},
        )
        await cycle.tick()
        input_process.process.side_effect = lambda session: world.despawn(npc, 1)

        await cycle.tick()
        self.assertIsNone(world.get(1))

        input_process.process.side_effect = None
        await cycle.tick()
        self.assertIs(world.get(1), npc)
