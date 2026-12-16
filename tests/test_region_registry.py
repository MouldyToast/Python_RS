from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.instances.boss_instance_registry import BossInstanceRegistry
from api.registry.region.region_registry import RegionRegistry
from api.repo.region.region_repository import RegionRepository
from content.bosses.kbd.instance import KbdInstanceScript
from engine.events.event_bus import EventBus
from engine.game.map_clock import MapClock
from engine.plugin.scripts.script_context import script_context
from engine.routefinder.collision_flags import BLOCK_WALK, ROOF
from engine.routefinder.collision_map import CollisionFlagMap


def world():
    loader = SimpleNamespace(collision=CollisionFlagMap(), load_square=Mock(),
                             loc_angles={}, static_locs={})
    return loader, RegionRepository(RegionRegistry(loader))


class RegionIsolationTests(TestCase):
    def test_foreign_release_and_reused_slot_preserve_other_world(self):
        first, a = world()
        second, b = world()
        first.collision.set(800, 800, 0, BLOCK_WALK)
        second.collision.set(1600, 800, 0, ROOF)
        left = a.add_zoned([(0, 0, 0, 100, 100, 0, 0)], 1, 1)
        right = b.add_zoned([(0, 0, 0, 200, 100, 0, 0)], 1, 1)
        self.assertEqual((left.uid, left.slot), (right.uid, right.slot))
        self.assertFalse(a.is_valid(right))
        x, z = left.base_x, left.base_z
        key = (x >> 3, z >> 3, 0)
        self.assertEqual(a.registry.zone_copy_at(*key), (100, 100, 0, 0))
        self.assertEqual(first.collision.get(x, z, 0), BLOCK_WALK)
        with self.assertLogs("rsprox.instances.region", level="WARNING"):
            b.registry.unregister(left)
        left.release()
        self.assertFalse(first.collision.is_zone_allocated(x, z, 0))
        self.assertIsNone(a.registry.zone_copy_at(*key))
        replacement = a.add_zoned([(0, 0, 0, 101, 101, 0, 1)], 1, 1)
        self.assertEqual(left.slot, replacement.slot)
        with self.assertLogs("rsprox.instances.region", level="WARNING"):
            left.release()
        self.assertTrue(a.is_valid(replacement))
        self.assertEqual(a.registry.zone_copy_at(*key), (101, 101, 0, 1))
        self.assertTrue(b.is_valid(right))
        self.assertEqual(b.registry.zone_copy_at(*key), (200, 100, 0, 0))
        self.assertEqual(second.collision.get(x, z, 0), ROOF)

    def test_failed_copy_releases_partial_collision_and_slot(self):
        loader, repo = world()
        original = repo.registry._compose_zone
        copied = []

        def copy_then_fail(*args):
            original(*args)
            copied.append(args[7])
            raise RuntimeError("abort copy")

        with patch.object(repo.registry, "_compose_zone", side_effect=copy_then_fail):
            with self.assertRaisesRegex(RuntimeError, "abort copy"):
                repo.add_zoned([(0, 0, 0, 100, 100, 0, 0)], 1, 1)
        region, = copied
        self.assertEqual(repo.registry.region_count, 0)
        self.assertFalse(loader.collision.is_zone_allocated(region.base_x, region.base_z, 0))
        self.assertIsNone(repo.registry.zone_copy_at(region.base_x >> 3, region.base_z >> 3, 0))
        self.assertEqual(repo.add([9033]).slot, region.slot)

    def test_preview_swap_rejects_stale_handle_and_clears_new_zone(self):
        _, repo = world()
        room = repo.add_zoned([(0, 0, 0, 100, 100, 0, 0)], 2, 1)
        key = (1 + (room.base_x >> 3), room.base_z >> 3, 0)
        self.assertIsNone(repo.registry.replace_zone(room, key, (10, 20, 0, 3)))
        room.release()
        self.assertIsNone(repo.registry.zone_copy_at(*key))
        with self.assertRaises(ValueError):
            repo.registry.replace_zone(room, key, (20, 30, 0, 0))

    def test_boss_specs_are_built_during_each_world_startup(self):
        a, b = BossInstanceRegistry(), BossInstanceRegistry()
        for registry in (a, b):
            self.assertIsNone(registry.first())
            KbdInstanceScript(Mock(), registry, MapClock()).startup(script_context(EventBus()))
        a.get("kbd").region_ids.clear()
        self.assertEqual(b.get("kbd").region_ids, [9033])
