"""Exercise Follow through packet input, routing, shuffled player main and real steps."""
from collections import deque
from copy import copy
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from api.combat.combat_commons import CombatState
from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from engine.game.movement import telejump
from engine.game_cycle import GameCycle
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.map.map_loader import GameMapLoader
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_main_process import PlayerMainProcess
from engine.routefinder.collision_flags import BLOCK_TILE
from engine.routefinder.collision_map import CollisionFlagMap
from engine.world import WorldState, world_scope
from net.client_encoders import opplayer
from net.messages import MoveGameClick
from net.player_info import PlayerInfoState
from net.player_session import PlayerSession
from net.protocol import encode_game_click


def click(player, packet):
    (opcode, _), payload = packet
    player.incoming_packets.append((opcode, payload))


def walk(player, x, z):
    click(player, encode_game_click(MoveGameClick(3240 + x, 3218 + z, 0)))


def position(player):
    return player.cur_x - 3240, player.cur_z - 3218


class PlayerFollowTests(IsolatedAsyncioTestCase):
    def setup_players(self, *offsets, running=False):
        self.world = WorldState()
        loader = GameMapLoader.__new__(GameMapLoader)
        self.collision = loader.collision = CollisionFlagMap()
        for x in range(3200, 3280, 8):
            for z in range(3184, 3256, 8):
                self.collision.set(x, z, 0, 0)
        players = self.world._players
        for slot, (x, z) in enumerate(offsets, 1):
            p = players[slot] = PlayerSession(
                f"player{slot}", slot, None, None, None, Mock(), packet_writer=Mock(),
                fully_ready=True, cur_x=3240 + x, cur_z=3218 + z, running=running,
                combat=CombatState(), ui=InterfaceState(), player_info_state=PlayerInfoState(slot),
                varps=Mock())
            p.varps.flush_changed.return_value = []
            p._collision_ref = self.collision
            p.player_info_state._high_res_set.update(range(1, len(offsets) + 1))
            p.incoming_packets = deque()
            if slot > 1:
                click(p, opplayer(3, slot - 1))
        bus = EventBus()
        dispatcher = InteractionDispatcher(None, {}, players=players)
        dispatcher.bus = bus
        logout = Mock()
        inputs = PlayerInputProcess(None, dispatcher, bus, None, logout, players)
        main = PlayerMainProcess(bus, Mock(), loader, Mock(), players)
        self.cycle = GameCycle(Mock(), Mock(), logout, inputs, main, Mock(), players, world=self.world)
        return tuple(players.values())

    async def tick(self, reverse=False):
        players = self.world._players
        self.cycle.player_shuffle._slots = sorted(players, reverse=reverse)
        self.cycle.player_shuffle._next_shuffle = 100
        self.world.tick = self.cycle.tick
        with world_scope(self.world):
            await self.cycle._pre_tick()
        self.cycle.logout_process.queue_logout.assert_not_called()
        self.cycle.tick += 1
        for p in players.values():
            p.player_info_state.clear_pending()
        return tuple(map(position, players.values()))

    async def test_walk_run_diagonal_and_chain_ignore_player_order(self):
        for speed in (1, 2):
            for diagonal in (0, 1):
                for order in ("front", "back", "alternate"):
                    with self.subTest(speed=speed, diagonal=diagonal, order=order):
                        a, b, c = self.setup_players((0, 0), (1, diagonal), (2, 2 * diagonal),
                                                     running=speed == 2)
                        walk(a, -8, -8 * diagonal)
                        for tick in range(1, 8 // speed + 4):
                            reverse = order == "back" or (order == "alternate" and tick % 2 == 0)
                            actual = await self.tick(reverse)
                            expected = []
                            for i in range(3):
                                x = i - min(8, speed * max(0, tick - i))
                                expected.append((x, x * diagonal))
                            self.assertEqual(actual, tuple(expected), tick)
                        self.assertIs(b.follow_target, a)
                        self.assertIs(c.follow_target, b)

    async def test_redirect_resets_trail_before_either_player_moves(self):
        for reverse in (True, False):
            a, b = self.setup_players((0, 0), (1, 0), running=True)
            walk(a, -10, 0)
            await self.tick(reverse)
            await self.tick(reverse)
            walk(a, -4, 6)
            self.assertEqual(await self.tick(reverse), ((-4, 2), (-3, 0)))
            self.assertEqual(await self.tick(reverse), ((-4, 4), (-4, 1)))

    async def test_no_history_uses_nearest_free_side_with_tsps_ties(self):
        for blocked, expected in enumerate(((0, -1), (0, 1), (-1, 0), (1, 0), (0, 0))):
            a, b = self.setup_players((0, 0), (0, 0))
            for dx, dz in ((0, -1), (0, 1), (-1, 0), (1, 0))[:blocked]:
                self.collision.add(a.cur_x + dx, a.cur_z + dz, 0, BLOCK_TILE)
            self.assertEqual((await self.tick())[1], expected)
            self.assertEqual((await self.tick())[1], expected)
            self.assertIs(b.follow_target, a)

    async def test_stationary_diagonal_neighbour_waits_and_manual_walk_replaces(self):
        a, b = self.setup_players((0, 0), (1, 1))
        self.assertEqual((await self.tick())[1], (1, 1))
        self.assertEqual(b.target_x, -1)
        walk(b, 4, 1)
        walk(a, -5, -5)
        self.assertEqual((await self.tick())[1], (2, 1))
        self.assertIsNone(b.follow_target)

    async def test_detour_uses_real_pathfinder_and_respects_blocked_tile(self):
        a, b = self.setup_players((0, 0), (5, 0))
        self.collision.add(3243, 3218, 0, BLOCK_TILE)
        path = [(await self.tick())[1] for _ in range(7)]
        self.assertNotIn((3, 0), path)
        self.assertTrue(any(z for x, z in path))
        self.assertEqual(path[-1], (1, 0))

    async def test_telejump_discards_the_old_trail_before_new_follow(self):
        a, b = self.setup_players((0, 0), (5, 0))
        walk(a, -1, 0)
        await self.tick()
        telejump(a, 3240, 3219)
        click(b, opplayer(3, 1))
        await self.tick()
        self.assertEqual((b.target_x, b.target_z), (3241, 3219))

    async def test_run_around_a_corner_uses_intermediate_tile_even_after_arrival(self):
        for reverse in (False, True):
            a, b = self.setup_players((0, 0), (-1, 0), running=True)
            self.collision.add(3241, 3218, 0, BLOCK_TILE)
            walk(a, 1, 1)
            self.assertEqual(await self.tick(reverse), ((1, 1), (-1, 0)))
            self.assertEqual(a.last_step_from, (3240, 3219))
            self.assertEqual(a.target_x, -1)
            self.assertEqual(await self.tick(reverse), ((1, 1), (0, 1)))

    async def test_new_click_drops_old_trail_even_when_it_is_still_adjacent(self):
        for reverse in (False, True):
            a, b = self.setup_players((0, 0), (-1, 5))
            walk(a, -4, 0)
            await self.tick(reverse)
            walk(a, -1, 6)
            await self.tick(reverse)
            # The old trail at (0, 0) is east. The nearest free side is north.
            self.assertEqual((b.target_x, b.target_z), (3239, 3219))

    async def test_stationary_trail_persists_for_a_late_follower(self):
        a, b = self.setup_players((0, 0), (-1, 5))
        b.incoming_packets.clear()
        walk(a, -1, 0)
        await self.tick()
        await self.tick()
        click(b, opplayer(3, 1))
        await self.tick()
        self.assertEqual((b.target_x, b.target_z), (3240, 3218))
        self.assertEqual(b.route_loc_shape, -1)

    async def test_follow_faces_player_through_steps_then_resets_on_walk(self):
        leader, follower = self.setup_players((0, 0), (1, 0))
        info = follower.player_info_state
        walk(leader, -8, 0)
        for turn in range(4):
            await self.tick(reverse=bool(turn % 2))
            self.assertEqual(info.active_face_entity, 0x10001)
        walk(follower, 3, 0)
        await self.tick()
        self.assertIsNone(info.active_face_entity)
        self.assertIsNone(follower.follow_target)

    async def test_follow_switches_leaders_and_releases_on_target_loss_or_jump(self):
        for cause in ("jump", "visibility", "slot reuse", "death"):
            a, b, c = self.setup_players((0, 0), (1, 0), (2, 0))
            info = c.player_info_state
            await self.tick()
            self.assertEqual(info.active_face_entity, 0x10002)
            click(c, opplayer(3, 1))
            await self.tick()
            self.assertEqual(info.active_face_entity, 0x10001)
            if cause == "jump":
                telejump(c, 3243, 3218)
            else:
                if cause == "visibility":
                    info._high_res_set.remove(a.player_index)
                elif cause == "slot reuse":
                    self.world._players[a.player_index] = copy(a)
                else:
                    a.hp = 0
                await self.tick()
            self.assertIsNone(c.follow_target)
            self.assertIsNone(info.active_face_entity)
