"""Clock boundaries exercised through the revision-243 player and NPC phases."""
from tests.movement_fixture import movement_processor
from collections import deque
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from api.game_process.game_cycle import GameCycle
from api.game_process.player.player_input_process import PlayerInputProcess
from api.game_process.player.player_main_process import PlayerMainProcess
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import MAINMODAL
from engine.events.event_bus import EventBus
from engine.game.entity.pathing_entity import delay, launch, launch_beside
from engine.game.map_clock import MapClock
from engine.game.npc_world import NpcWorld
from engine.game.player_queue import process_queues, queue_action
from engine.game.varbits import PlayerVarps, VarbitStore
from game_server import PlayerSession
from net.interface_codecs import pack_combined
from net.protocol_defs_r243 import ClientProt


def world(cycle):
    player = PlayerSession("guest", 1, None, None, None, Mock(), fully_ready=True,
                           ui=InterfaceState(), player_info_state=Mock())
    player.incoming_packets = deque()
    player.multiway_active = False
    player.varps = PlayerVarps(VarbitStore())
    clock = MapClock(cycle)
    bus = EventBus()
    logout = Mock()
    inputs = PlayerInputProcess(clock, None, Mock(handles=lambda _: False), bus, None, logout)
    main = PlayerMainProcess(clock, bus, Mock(), movement_processor(), Mock())
    npcs = NpcWorld()
    npcs._spawn(42, 3200, 3200, 0, stationary=True)
    game = GameCycle(clock, npcs, Mock(), logout, inputs, main, Mock(process=AsyncMock()),
                     {1: player}, bus=bus)
    return game, player, npcs.get(1)


class EntityClockTests(IsolatedAsyncioTestCase):
    def test_deadlines_are_transient_and_independent_of_queue_processing(self):
        _, session, npc = world(49)
        other = world(49)[1]
        for entity in (session.player, npc, other):
            self.assertEqual((entity.current_map_clock, entity.processed_map_clock, entity.delay),
                             (-1, -1, -(1 << 31)))
            self.assertFalse(entity.is_delayed)

        session.current_map_clock = session.processed_map_clock = 49
        delay(session, 4)
        delay(session, 1)
        process_queues(session)
        process_queues(session)
        self.assertEqual(session.player.delay, 50)
        self.assertTrue(session.player.is_delayed)
        self.assertFalse(other.is_delayed)
        self.assertFalse(npc.is_delayed)
        other.current_map_clock = (1 << 31) - 1
        delay(other)
        self.assertEqual(other.delay, -(1 << 31))
        delay(npc)
        session.pending_shutdown = True
        self.assertTrue(session.is_not_delayed)
        self.assertTrue(npc.is_delayed)
        for key in ("current_map_clock", "processed_map_clock", "delay", "pending_shutdown", "hidden"):
            self.assertNotIn(key, vars(session))
            self.assertNotIn(key, session.player.to_save_dict())

    async def test_click_on_expiry_cycle_cannot_cancel_resume_before_queue(self):
        game, player, npc = world(49)
        other_game, other, _ = world(107)
        order = []

        def climb(access):
            yield from access.delay()
            order.append(("resume", player.processed_map_clock))

        def start(session, tick):
            if tick == 49:
                self.assertTrue(ProtectedAccessLauncher().launch(session, climb))
                queue_action(session, 1, lambda p: order.append(("queue", p.processed_map_clock)))

        game.bus.subscribe_unbound("player_tick", start)
        await game.tick()
        self.assertEqual(player.delay, 50)
        active = player.active_coroutine
        self.assertTrue(active.is_suspended)
        self.assertFalse(launch_beside(player, lambda c: c.pause(int)))
        self.assertIs(player.active_coroutine, active)
        self.assertEqual(player.delay, 50)
        await other_game.tick()
        self.assertEqual(other.processed_map_clock, 107)
        self.assertEqual(player.processed_map_clock, 49)

        def blocked(session):
            order.append(("input", session.current_map_clock, session.processed_map_clock,
                          npc.current_map_clock, npc.processed_map_clock))
            delay(npc)

        player.incoming_packets.append((ClientProt.MOVE_GAMECLICK[0], bytes.fromhex("0c82000c80")))
        with patch("api.player_output.output.clear_map_flag", side_effect=blocked):
            await game.tick()
        game.logout_process.queue_logout.assert_not_called()
        self.assertIsNone(player.active_coroutine)
        self.assertTrue(player.is_not_delayed)
        self.assertEqual(npc.delay, 51)
        self.assertTrue(npc.is_delayed)
        await game.tick()
        self.assertEqual(order, [("input", 50, 49, 50, 49), ("resume", 50), ("queue", 50)])
        self.assertFalse(npc.is_delayed)

    async def test_protected_delay_rechecks_modal_and_rejects_invalid_durations(self):
        game, player, _ = world(0)
        trace = []

        def script(access):
            yield from access.delay(2)
            trace.append("resumed")

        await game.tick()
        launcher = ProtectedAccessLauncher()
        with self.assertRaises(ValueError):
            launcher.launch(player, lambda access: access.delay(0))
        self.assertTrue(launcher.launch(player, script))
        player.ui.open_modal(123, *MAINMODAL)
        self.assertIn(pack_combined(*MAINMODAL), player.ui.modals)
        await game.tick()
        self.assertTrue(player.active_coroutine.is_suspended)
        await game.tick()
        self.assertIsNone(player.active_coroutine)
        self.assertEqual(trace, [])

    async def test_hidden_npc_tracks_both_clocks_without_running_and_can_delay_again(self):
        game, _, npc = world(8)
        order = []
        await game.tick()

        def script(coroutine):
            delay(npc)
            yield from coroutine.pause(lambda: npc.is_not_delayed)
            order.append(npc.processed_map_clock)
            delay(npc, 2)
            yield from coroutine.pause(lambda: npc.is_not_delayed)
            order.append(npc.processed_map_clock)

        launch(npc, script)
        game.npc_world.despawn(npc, 2)
        await game.tick()
        self.assertTrue(npc.is_invisible)
        self.assertEqual((npc.current_map_clock, npc.processed_map_clock), (9, 9))
        self.assertEqual(order, [])
        regen = npc.regen_clock
        await game.tick()
        self.assertEqual(npc.regen_clock, regen)
        self.assertTrue(npc.is_visible)
        self.assertEqual(order, [10])
        await game.tick()
        await game.tick()
        self.assertEqual(order, [10, 12])
        self.assertIsNone(npc.active_coroutine)

    async def test_failed_continuations_do_not_abort_the_world_cycle(self):
        game, player, npc = world(0)
        game.npc_world._spawn(43, 3201, 3200, 0, stationary=True)
        other = game.npc_world.get(2)

        def broken(coroutine):
            yield from coroutine.pause(lambda: game.map_clock.cycle > 0)
            raise RuntimeError("script failure")

        launch(npc, broken)
        launch(player, broken)
        await game.tick()
        with self.assertLogs(level="ERROR") as errors:
            await game.tick()
        self.assertEqual(len(errors.records), 2)
        self.assertIsNone(game.npc_world.get(1))
        self.assertEqual(other.processed_map_clock, 1)
        game.logout_process.queue_logout.assert_called_once_with(player, reason="main_error")
        self.assertEqual(game.map_clock.cycle, 2)
