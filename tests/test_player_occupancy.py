from collections import deque
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.cheat import bot
from api.combat.combat_scripts.combat_nvp import _npc_chase_step
from api.player.player import Player
from engine.game.movement import (
    clear_route, exact_move, force_walk, occupy_player_tile, process_movement,
    release_player_tile, telejump,
)
from engine.game.npc_type_decoder import NpcTypeData
from engine.game.npc_world import NpcWorld
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.routefinder.collision_flags import BLOCK_NPCS, BLOCK_PLAYERS, LOC
from engine.routefinder.collision_map import CollisionFlagMap
from net.player_registry import PlayerRegistry


class PlayerOccupancyTests(unittest.TestCase):
    def setUp(self):
        self.collision = CollisionFlagMap()
        self.loader = SimpleNamespace(collision=self.collision, loc_angles={})
        for level in (0, 1):
            self.collision.set(100, 100, level, 0)
        self.world = NpcWorld(self.collision, npc_types={2: NpcTypeData(2, move_restrict=6)})
        self.server = SimpleNamespace(map_loader=self.loader, npc_world=self.world,
                                      player_registry=PlayerRegistry(), entity_defs=SimpleNamespace(locs={}))
        self.player = self.admit(1)

    def admit(self, index):
        player = Player(player_index=index, cur_x=100, cur_z=100, varps=Mock())
        player.logged_in = player.fully_ready = True
        player.varps.flush_changed.return_value = []
        player.player_info_state = Mock()
        player.writer = Mock()
        player._collision_ref = self.collision
        occupy_player_tile(player)
        return player

    def test_shared_tile_relogin_and_stale_logout(self):
        other = self.admit(2)
        occupy_player_tile(self.player)
        players = {1: self.player, 2: other}
        logout = PlayerLogoutProcess(players, self.server.player_registry)
        logout.save_before_relogin(self.player)
        self.assertEqual(self.collision.get(100, 100, 0), BLOCK_NPCS)
        replacement = players[1] = self.admit(1)
        logout.queue_logout(other)
        logout.process()
        self.assertEqual(self.collision.get(100, 100, 0), BLOCK_NPCS)
        telejump(self.player, 101, 100)
        self.assertEqual(self.collision.get(101, 100, 0), 0)
        logout.queue_logout(replacement)
        self.assertEqual(self.collision.get(100, 100, 0), 0)

    def test_run_through_player_then_blocked_walk_and_forced_arrival(self):
        other = self.admit(2)
        telejump(other, 101, 100)
        p = self.player
        p.packet_writer = Mock()
        p.running = True
        p.target_x, p.target_z = 103, 100
        p._route = deque([(103, 100)])
        process_movement(p, self.loader)
        self.assertEqual(p.cur_x, 102)
        self.assertEqual(p.run_energy_units, 9941)
        self.assertEqual(self.collision.get(100, 100, 0), 0)
        release_player_tile(other)
        self.assertEqual(self.collision.get(101, 100, 0), 0)
        self.collision.add(103, 100, 0, BLOCK_PLAYERS)
        p.running = False
        process_movement(p, self.loader)
        self.assertEqual(self.collision.get(102, 100, 0), BLOCK_NPCS)
        clear_route(p)
        force_walk(p, 103, 100)
        process_movement(p, self.loader)
        self.assertEqual(self.collision.get(102, 100, 0), 0)
        self.assertEqual(self.collision.get(103, 100, 0), BLOCK_NPCS | BLOCK_PLAYERS)

    def test_exact_move_transfers_before_interrupt_and_preserves_terrain(self):
        p = self.player
        self.collision.add(100, 100, 0, LOC)
        seen = []
        walk = force_walk(p, 101, 100)
        walk.on_end = lambda player, arrived: seen.append((arrived, self.collision.get(100, 100, 1)))
        exact_move(p, 100, 100, 100, 100, 0, 30, 0, level=1)
        self.assertEqual(seen, [(False, BLOCK_NPCS)])
        self.assertEqual(self.collision.get(100, 100, 0), LOC)
        telejump(p, 100, 100, 1)
        release_player_tile(p)
        self.assertEqual(self.collision.get(100, 100, 1), 0)

    def test_bystander_blocks_chase_but_pass_through_still_avoids_target(self):
        target = self.admit(2)
        telejump(target, 101, 100)
        npc = self.world.spawn(1, 99, 100, 0)
        _npc_chase_step(self.server, target, npc, 10)
        self.assertEqual(npc.cur_x, 99)
        self.world.change_type(npc, 2)
        _npc_chase_step(self.server, target, npc, 11)
        self.assertEqual(npc.cur_x, 100)
        self.world.post_tick()
        _npc_chase_step(self.server, target, npc, 12)
        self.assertEqual(npc.cur_x, 100)
        self.world.delete(npc)
        self.assertEqual(self.collision.get(100, 100, 0), BLOCK_NPCS)

    def test_large_npc_checks_whole_leading_edge_after_player_walks(self):
        self.world.entity_defs = SimpleNamespace(npcs={3: SimpleNamespace(size=3)})
        npc = self.world.spawn(3, 97, 99, 0)
        self.assertFalse(self.world.can_step(npc, 1, 0))
        p = self.player
        p.target_x, p.target_z = 101, 100
        p._route = deque([(101, 100)])
        process_movement(p, self.loader)
        self.assertEqual(self.collision.get(100, 100, 0), 0)
        self.assertTrue(self.world.step_toward(npc, 101, 99))
        self.assertFalse(self.world.can_step(npc, 1, 0))
        telejump(p, 100, 100)
        self.world.delete(npc)
        self.assertEqual(self.collision.get(100, 100, 0), BLOCK_NPCS)

    def test_bot_registration_and_clear_share_the_session_rules(self):
        self.enterContext(patch.object(self.server, "bots", [], create=True))
        for name in ("_init_combat", "equip_bot", "_msg"):
            self.enterContext(patch.object(bot, name))
        actor = bot.spawn_bot(self.server, "Bot", 100, 100)
        release_player_tile(self.player)
        self.assertEqual(self.collision.get(100, 100, 0), BLOCK_NPCS)
        telejump(actor, 101, 100)
        self.assertEqual(self.collision.get(100, 100, 0), 0)
        self.assertEqual(self.collision.get(101, 100, 0), BLOCK_NPCS)
        bot.cmd_botclear(self.player, self.server, [])
        self.assertEqual(self.collision.get(101, 100, 0), 0)
