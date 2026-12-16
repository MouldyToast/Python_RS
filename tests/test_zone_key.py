"""OpenRune ZoneKey and ZoneGrid vectors through world and observer lifetimes."""
from unittest import TestCase
from unittest.mock import Mock, patch

from api.player.player import Player
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game import loc_world
from engine.game.npc_world import NpcWorld
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey
from tests.zone_fixture import zone_processor


class ZoneKeyTest(TestCase):
    def test_doc_examples_and_asymmetric_bit_layout(self):
        coords = CoordGrid.from_coords(3220, 3205, 2)
        zone = ZoneKey.from_coords(coords)
        local = ZoneGrid.from_coords(coords)
        self.assertEqual(tuple(zone), (402, 400, 2))
        self.assertEqual(zone.packed, (2 << 22) | (402 << 11) | 400)
        self.assertEqual(tuple(ZoneGrid.from_absolute(3220, 3205, 0)), (4, 5, 0))
        self.assertEqual(local.packed, (2 << 6) | (4 << 3) | 5)
        self.assertEqual(zone.to_coords().translate(local.x, local.z), coords)
        self.assertEqual(ZoneKey.NULL.packed, -1)
        self.assertNotEqual(ZoneKey.NULL, ZoneKey.from_absolute(16383, 16383, 3))

    def test_local_arithmetic_and_boundaries(self):
        for packed in range(256):
            grid = ZoneGrid(packed)
            self.assertEqual(ZoneGrid.from_local(*grid), grid)
            self.assertEqual(grid - grid, ZoneGrid.ZERO)
            self.assertEqual(ZoneGrid.ZERO + grid, grid)
        self.assertEqual(ZoneGrid.from_absolute(-1, -1, -1), ZoneGrid(255))
        self.assertEqual(ZoneKey.from_absolute(-7, 0, 0), ZoneKey(0))
        for start, end in ((ZoneKey(0), ZoneKey(0xffffff)), (ZoneGrid.ZERO, ZoneGrid(255))):
            self.assertEqual(start.translate_x(1).translate_z(1).translate_level(1),
                             start.translate(1, 1, 1))
            for axis in ("translate_x", "translate_z", "translate_level"):
                with self.assertRaises(ValueError):
                    getattr(start, axis)(-1)
                with self.assertRaises(ValueError):
                    getattr(end, axis)(1)

    def test_movement_snapshot_respawn_and_separate_worlds(self):
        a, b = NpcWorld(), NpcWorld()
        for world in (a, b):
            world._spawn(42, 7, 2, 1, stationary=True)
        npc = a.get(1)
        snapshot = a.prepare_updates()
        a.step_npc(npc, 1, 0)
        self.assertEqual(npc.last_processed_zone, ZoneKey.from_zone(1, 0, 1))
        self.assertEqual(a.npcs_in_range(7, 2, 1, 0), [])
        self.assertEqual(a.npcs_in_range(8, 2, 1, 0), [npc])
        self.assertEqual(a.npcs_in_range(8, 2, 0), [])
        self.assertEqual(b.npcs_in_range(7, 2, 1, 0), [b.get(1)])
        self.assertEqual(snapshot.npcs_in_range(7, 2, 1, 0), [snapshot.get(1)])
        npc.level = 2
        a.telejump(npc, 8, 2)
        self.assertNotIn(ZoneKey.from_zone(1, 0, 1).packed, a._zone_index)
        self.assertEqual(a.npcs_in_range(8, 2, 2), [npc])
        npc.level = 1
        a.telejump(npc, 16383, 16383)
        self.assertEqual(a.npcs_in_range(16383, 16383, 1), [npc])
        a.despawn(npc, 1)
        self.assertEqual(a.npcs_in_range(16383, 16383, 1), [])
        a.pre_tick(1)
        a.process_tick()
        self.assertEqual(a.npcs_in_range(0, 0, 1), [npc])
        self.assertEqual(npc.last_processed_zone, ZoneKey.from_zone(0, 0, 1))
        a.delete(npc)
        self.assertFalse(a._zone_index)

    def test_stale_delete_or_respawn_cannot_replace_a_reused_slot(self):
        for delete in (True, False):
            world = NpcWorld()
            world.on_delete = Mock()
            world._spawn(42, 40, 40, 0, stationary=True)
            old = world.get(1)
            world.despawn(old, 1)
            world._next_index = 1
            world._spawn(43, 40, 40, 0, stationary=True)
            current = world.get(1)
            world.telejump(old, 80, 80)
            self.assertEqual(set(world._zone_index), {current.last_processed_zone.packed})
            if delete:
                world.delete(old)
            world.pre_tick(1)
            world.process_tick()
            world.delete(old)
            world.on_delete.assert_not_called()
            self.assertIs(world.get(1), current)
            self.assertEqual(world.npcs_in_range(40, 40, 0), [current])

    def test_player_view_clips_to_map_and_build_area(self):
        processor = zone_processor(Mock())
        for tile, first in ((0, 0), (16383, 2044)):
            player = Player("edge", build_center_x=tile, build_center_z=tile)
            center = ZoneKey.from_absolute(tile, tile, 3)
            expected = [ZoneKey.from_zone(x, z, 3).packed
                        for x in range(first, first + 4) for z in range(first, first + 4)]
            self.assertEqual(processor._visible_zones(player, center), expected)
        player = Player("edge", build_center_x=3200, build_center_z=3200)
        clipped = processor._visible_zones(player, ZoneKey.from_zone(405, 405, 2))
        self.assertEqual(len(clipped), 25)
        self.assertEqual(ZoneKey(clipped[-1]), ZoneKey.from_zone(406, 406, 2))

    def test_new_zone_replay_retained_zone_transients_and_boat_anchor(self):
        player = Player("probe", cur_x=3200, cur_z=3200, build_center_x=3200, build_center_z=3200)
        self.assertEqual(player.last_processed_zone, ZoneKey.NULL)
        self.assertNotIn("last_processed_zone", player.to_save_dict())
        self.assertNotIn("visible_zone_keys", player.to_save_dict())
        terrain = loc_world.LocWorld(Mock(), {}, updates=ZoneUpdateMap())
        terrain.place_loc(3200, 3200, 0, 42, 10, 0)
        processor = zone_processor(terrain)
        processor.compute_enclosed_buffers()
        with (patch.object(processor, "_send_zone_reset") as reset,
              patch("api.game_process.player.player_zone_update_processor.send") as send):
            processor.process(player)
            self.assertEqual(reset.call_count, 49)
            self.assertEqual(player.visible_zone_keys, sorted(set(player.visible_zone_keys)))
            send.assert_called_once_with(player, (4, -2), bytes.fromhex("61802a000028"), "ZONE_PERSISTENT_LOC")
            reset.reset_mock()
            send.reset_mock()
            player.cur_x += 8
            processor.process(player)
            self.assertEqual(reset.call_count, 7)
            send.assert_called_once()
            # A second observer still gets the retained-zone update before cleanup.
            other = Player("second", cur_x=3200, cur_z=3200,
                           build_center_x=3200, build_center_z=3200)
            other.last_processed_zone = ZoneKey.from_absolute(3200, 3200, 0)
            other.visible_zone_keys.append(other.last_processed_zone.packed)
            processor.process(other)
            self.assertEqual(send.call_count, 2)
            send.assert_called_with(other, (40, -2), bytes.fromhex("d0d0000961802a000028"), "ZONE_ENCLOSED")
            send.reset_mock()
            player.worldentity_ride = (1024, 3200, 3200, 1)
            player.cur_x, player.cur_z = 6435, 35
            processor.process(player)
            self.assertEqual(player.last_processed_zone, ZoneKey.from_zone(400, 400, 1))
            self.assertEqual({ZoneKey(key).level for key in player.visible_zone_keys}, {1})
            send.assert_not_called()
            processor.clear_enclosed_buffers()
            processor.clear_pending_zone_updates()
            processor.process(other)
            send.assert_not_called()
            self.assertFalse(terrain.updates.updated_zones)
