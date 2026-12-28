import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_scripts.combat_nvp import _npc_chase_step, _npc_step_away
from api.instances.instance_region import InstanceRegionManager
from content.pets.pet import PetState, process_follower
from content.skills.hunter.hunter import HunterPlugin
from engine.game.npc_type_decoder import NpcTypeData, decode_npc
from engine.game.npc_world import NpcWorld
from engine.game.step_factory import validated_step
from engine.interact.interaction_state import NpcTarget
from engine.routefinder.collision_flags import (
    BLOCK_NPCS, BLOCK_PLAYERS, BLOCK_WALK, LOC, LOC_PROJ_BLOCKER, ROOF, WALL_WEST,
)
from engine.routefinder.collision_map import CollisionFlagMap


class NpcOccupancyTests(unittest.TestCase):
    def setUp(self):
        self.map = CollisionFlagMap()
        for level in (0, 1):
            self.map.set(100, 100, level, 0)
        types = {
            1: NpcTypeData(1),
            2: decode_npc(2, bytes([202, 2, 0])),
            3: NpcTypeData(3, block_walk=0),
            4: decode_npc(4, bytes([200, 6, 202, 1, 0])),
        }
        defs = SimpleNamespace(npcs={2: SimpleNamespace(size=3)})
        self.world = NpcWorld(self.map, defs, types)
        self.server = SimpleNamespace(npc_world=self.world)

    def test_route_stops_then_resumes_after_blocker_despawns(self):
        npc = self.world.spawn(1, 100, 100, 0)
        other = self.world.spawn(4, 101, 100, 0)
        npc.route_destination = (102, 100)
        self.world._process_route(npc)
        self.assertEqual(npc.cur_x, 100)
        self.assertEqual(self.map.get(101, 100, 0), BLOCK_NPCS)
        self.world.despawn(other, 1)
        self.world._process_route(npc)
        self.assertEqual(npc.cur_x, 101)
        self.assertEqual(self.map.get(100, 100, 0), 0)
        self.world.process_world_main(1)
        self.world._process_respawns()
        self.world.delete(npc)
        self.assertEqual(self.map.get(101, 100, 0), BLOCK_NPCS)
        self.world.delete(other)
        self.assertEqual(self.map.get(101, 100, 0), 0)

    def test_overlap_transform_plane_change_and_stale_removal(self):
        big = self.world.spawn(2, 98, 98, 0)
        small = self.world.spawn(1, 100, 100, 0)
        self.assertEqual(self.map.get(100, 100, 0), BLOCK_NPCS | BLOCK_PLAYERS)
        self.assertIsNone(validated_step(self.map, 0, 101, 100, 100, 100, BLOCK_PLAYERS))
        self.assertTrue(self.world.step_toward(big, 99, 98))
        self.assertEqual(self.map.get(98, 98, 0), 0)
        self.assertEqual(self.map.get(101, 100, 0), BLOCK_NPCS | BLOCK_PLAYERS)
        self.world.telejump(big, 99, 98, level=1)
        self.assertEqual(self.map.get(100, 100, 0), BLOCK_NPCS)
        self.assertEqual(self.map.get(100, 100, 1), BLOCK_NPCS | BLOCK_PLAYERS)
        self.world.change_type(big, 3)
        self.assertEqual(self.map.get(100, 100, 1), 0)
        self.assertEqual(self.map.get(99, 98, 1), 0)
        self.world.delete(small)
        self.world._next_index = small.index
        replacement = self.world.spawn(1, 100, 100, 0)
        self.world.delete(small)
        self.assertFalse(self.world.step_toward(small, 101, 100))
        self.assertEqual(self.map.get(100, 100, 0), BLOCK_NPCS)
        self.world.delete(replacement)
        self.assertEqual(self.map.get(100, 100, 0), 0)

    def test_unloaded_zone_scenery_edits_and_instance_copy(self):
        npc = self.world.spawn(1, 65, 65, 0)
        self.assertFalse(self.map.is_zone_allocated(65, 65, 0))
        self.map.set(65, 65, 0, LOC | ROOF)
        self.map.remove(65, 65, 0, LOC)
        self.assertEqual(self.map.get(65, 65, 0), ROOF | BLOCK_NPCS)
        loader = Mock(collision=self.map, loc_angles={}, static_locs={})
        manager = InstanceRegionManager(loader)
        region = manager.allocate([257])
        self.addCleanup(manager.free, region)
        self.assertEqual(self.map.get(*region.to_instance(65, 65), 0), ROOF)
        self.world.delete(npc)
        self.assertEqual(self.map.get(65, 65, 0), ROOF)

    def test_step_modes_and_forced_movement(self):
        npc = self.world.spawn(1, 100, 100, 0)
        other = self.world.spawn(1, 101, 100, 0)
        for mode, terrain, allowed in (
            (0, 0, False), (1, BLOCK_WALK, True), (1, 0, False),
            (1, BLOCK_WALK | WALL_WEST, False), (2, LOC, True),
            (2, LOC_PROJ_BLOCKER, False), (6, 0, True), (6, LOC, False),
            (7, LOC, True),
        ):
            with self.subTest(mode=mode, terrain=terrain):
                self.world.npc_types[1].move_restrict = mode
                self.map.set(101, 100, 0, terrain)
                self.assertEqual(self.world.can_step(npc, 1, 0), allowed)
        self.world.delete(other)
        for mode, terrain, allowed in ((3, ROOF, True), (3, 0, False),
                                       (4, ROOF, False), (4, 0, True), (5, 0, False)):
            self.world.npc_types[1].move_restrict = mode
            self.map.set(101, 100, 0, terrain)
            self.assertEqual(self.world.can_step(npc, 1, 0), allowed)
        self.assertFalse(self.world.step_toward(npc, 101, 100))
        self.world.step_npc(npc, 1, 0)
        self.assertEqual(self.map.get(101, 100, 0), BLOCK_NPCS)
        with self.assertRaises(ValueError):
            self.world.exact_move(npc, 300, 300)
        self.assertEqual(self.map.get(101, 100, 0), BLOCK_NPCS)
        self.world.exact_move(npc, 102, 100)
        self.assertEqual(self.map.get(101, 100, 0), 0)
        self.assertEqual(self.map.get(102, 100, 0), BLOCK_NPCS)

    def test_combat_pet_and_trap_share_blocked_step(self):
        npc = self.world.spawn(1, 100, 100, 0)
        other = self.world.spawn(1, 101, 100, 0)
        target = NpcTarget(npc)
        player = SimpleNamespace(cur_x=103, cur_z=100, _pet=PetState(target=target))
        _npc_chase_step(self.server, player, npc, 10)
        with patch("api.combat.combat_scripts.combat_nvp.random.choice", return_value=(1, 0)):
            _npc_step_away(self.server, npc, 10)
        process_follower(player, self.server)
        self.assertEqual(npc.cur_x, 100)
        hunter = HunterPlugin()
        hunter.server = self.server
        engagement = dict(target=target, phase="walk", start=10, blocked=0)
        trap = SimpleNamespace(style="net", scan_tile=(102, 100), engagement=engagement)
        hunter._process_engagement(player, trap, 10)
        self.assertEqual(engagement["blocked"], 1)
        self.world.delete(other)
        hunter._process_engagement(player, trap, 11)
        self.assertEqual((npc.cur_x, engagement["blocked"]), (101, 0))

    def test_pass_through_keeps_combat_target_exclusion(self):
        npc = self.world.spawn(4, 100, 100, 0)
        self.world.spawn(1, 101, 100, 0)
        player = SimpleNamespace(cur_x=101, cur_z=100)
        _npc_chase_step(self.server, player, npc, 10)
        self.assertEqual(npc.cur_x, 100)
        self.assertTrue(self.world.step_toward(npc, 101, 100))
        self.world.teleport_in_view(npc, 102, 100)
        self.assertEqual(self.map.get(101, 100, 0), BLOCK_NPCS)
        self.assertEqual(self.map.get(102, 100, 0), BLOCK_NPCS)
