from collections import deque
from tests.movement_fixture import movement_processor, session_player
from engine.game.movement.move_speed import MoveSpeed
from engine.map.coord_grid import CoordGrid
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.player.player_extensions import clear_route
from engine.game.npc_world import NpcWorld
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.game.map_clock import MapClock
from api.game_process.game_cycle import GameCycle
from api.game_process.player.player_input_process import PlayerInputProcess
from engine.game.movement.route_request import RouteRequestCoord
from net.protocol_defs_r243 import ClientProt


class ClientRoutePhaseTest(unittest.IsolatedAsyncioTestCase):
    async def test_last_client_route_is_resolved_between_input_and_npc_main(self):
        calls = []
        player = session_player(logged_in=True, fully_ready=True,
                                 cur_x=3200, cur_z=3200, cur_level=0,
                                 player_info_state=Mock(),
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
        clock = MapClock()
        inputs = PlayerInputProcess(clock, None, interactions, None, None, logout)

        def read_input(session):
            calls.append("input")
            inputs.process(session)

        flags = CollisionFlagMap()
        flags.allocate_if_absent(3200, 3200, 0)
        movement = movement_processor(flags)
        create = movement.route_factory.create

        def resolve(source, request):
            calls.append(("route", request.destination.x, request.destination.z))
            self.assertTrue(request.client_request)
            self.assertIsNone(player.route_request)
            self.assertEqual((player.cur_x, player.cur_z), (3200, 3200))
            return create(source, request)

        movement.route_factory.create = resolve

        async def player_main(session):
            calls.append("player")
            self.assertEqual(session.follow_coord, CoordGrid.from_coords(3199, 3200))
            self.assertEqual(session.route_destination.to_list(), [CoordGrid.from_coords(3203, 3200)])
            self.assertIsNone(session.route_request)
            self.assertIs(session.temp_move_speed, MoveSpeed.Run)
            movement.process(session)
            self.assertEqual(session.coords, CoordGrid.from_coords(3202, 3200))
            self.assertEqual(session.last_processed_coord, CoordGrid.from_coords(3201, 3200))

        cycle = GameCycle(
            clock,
            npc_world=Mock(process_tick=lambda: calls.append("npc")),
            loc_world=Mock(), logout_process=logout,
            input_process=Mock(process=read_input),
            main_process=SimpleNamespace(
                movement=movement, process=player_main),
            post_tick_process=Mock(process=AsyncMock()),
            players={1: player},
        )
        with (
            patch("api.player_output.ui_api.clear_pending_action"),
            patch("api.combat.combat_commons.cancel"),
        ):
            await cycle.tick()
        logout.queue_logout.assert_not_called()
        self.assertEqual(calls, ["input", ("route", 3203, 3200), "npc", "player"])

    def test_clear_and_server_routes_cancel_pending_client_requests(self):
        from engine.interact.interaction_state import request_route
        player = session_player()
        click = RouteRequestCoord(player.coords.translate_x(1), client_request=True)
        request_route(player, click)
        clear_route(player)
        self.assertIsNone(player.route_request)
        request_route(player, click)
        request_route(player, RouteRequestCoord(player.coords.translate_x(2)))
        self.assertFalse(player.route_request.client_request)

    async def test_input_schedules_npc_respawn_from_current_cycle(self):
        player = session_player(logged_in=True, fully_ready=True)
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
