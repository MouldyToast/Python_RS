"""TSPS sailing vectors through the revision-243 map loader and boat step."""

from functools import partial
from struct import pack
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.sailing.boat_collision import BoatHull, hull_tiles
from api.sailing.boat_manager import is_sailable
from api.sailing.boat_movement import angle_to_fine_delta, tick_boat
from content.skills.sailing.sailing_boat import BoatState, integrate_boats
from content.skills.sailing.sailing_defs import RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE
from engine.map.map_loader import GameMapLoader
from engine.routefinder.collision_flags import LOC


def terrain_group(mx, mz, tiles):
    """Make a rev243 terrain file containing the supplied water/clipping fixture."""
    data = bytearray()
    for level in range(4):
        for x in range(mx * 64, mx * 64 + 64):
            for z in range(mz * 64, mz * 64 + 64):
                overlay, blocked = tiles.get((x, z, level), (6 if level == 0 else 0, False))
                if overlay:
                    data.extend(pack(">HH", 2, overlay))
                if blocked:
                    data.extend(pack(">H", 50))
                data.extend(b"\x00\x00")
    return b"\x00" + pack(">I", len(data)) + data


def load_map(tiles, *squares):
    groups = {(mx << 8) | mz: terrain_group(mx, mz, tiles) for mx, mz in squares}
    cache = Mock()
    cache.read_group.side_effect = lambda _archive, group: groups.get(group)
    with patch("engine.map.map_loader.ArchiveIndex.parse",
               return_value=SimpleNamespace(group_file_ids={}, name_to_group={})):
        loader = GameMapLoader(cache)
    for mx, mz in squares:
        loader.load_square(mx, mz)
    return loader


def boat_at(x, z, angle, boat_type=RAFT_TYPE, speed=192):
    boat = BoatState(1, round(x * 128), round(z * 128), 0, angle, speed, 64, boat_type.hull)
    boat.speed = boat.target_speed = speed
    return boat


class SailingMovementTests(TestCase):
    def test_sailability_uses_overlay_plane_and_clipping(self):
        loader = load_map({
            (3046, 3201, 0): (6, True),
            (3051, 3203, 0): (444, True),
            (3046, 3205, 0): (196, False),  # Ice
            (3047, 3203, 0): (443, False),
            (3053, 3203, 0): (625, False),
            (3056, 3203, 1): (6, False),
        }, (47, 50))
        loader.collision.add(3054, 3203, 0, LOC)
        for x, z in ((3046, 3201), (3051, 3203), (3046, 3205), (3047, 3203), (3054, 3203)):
            self.assertFalse(is_sailable(loader, x, z, 0), (x, z))
        self.assertTrue(is_sailable(loader, 3053, 3203, 0))
        self.assertTrue(is_sailable(loader, 3055, 3203, 0))
        self.assertFalse(is_sailable(loader, 3056, 3203, 1))
        self.assertFalse(is_sailable(loader, 3020, 3199, 0))

    def test_port_sarim_raft_stops_before_jetty_fixture(self):
        # TSPS sailing.test.cjs starts this run at 3047,3199 with the jetty edge at 3201.
        loader = load_map({(x, 3201, 0): (6, True) for x in range(3045, 3049)},
                          (47, 49), (47, 50))
        raft = boat_at(3047, 3199, 1024)
        for _ in range(10):
            tick_boat(raft, partial(is_sailable, loader))
        self.assertLess(max(z for _, z in hull_tiles(raft.hull, raft.fine_x, raft.fine_z, raft.angle)), 3201)
        self.assertEqual(raft.speed, 0)

    def test_wizards_tower_raft_cannot_cross_bridge_fixture(self):
        loader = load_map({(3111, z, 0): (6, True) for z in range(3183, 3200)},
                          (48, 49))
        raft = boat_at(3100.4296875, 3193.6640625, 1536)
        for _ in range(20):
            tick_boat(raft, partial(is_sailable, loader))
        self.assertLess(max(x for x, _ in hull_tiles(raft.hull, raft.fine_x, raft.fine_z, raft.angle)), 3111)
        self.assertEqual(raft.speed, 0)

    def test_wizards_tower_skiff_keeps_full_north_component(self):
        # rsprox 00983 via TSPS. Start before the west railing at x=3111.
        loader = load_map({(3111, z, 0): (6, True) for z in range(3183, 3200)},
                          (48, 49))
        skiff = boat_at(3108.25, 3186.5, 1408, SKIFF_TYPE, speed=320)
        start = skiff.fine_x, skiff.fine_z
        rider = SimpleNamespace(
            sailing_boat=skiff, worldentity_ride=(1, 3108, 3186, 0),
            build_center_x=3108, build_center_z=3186, varps=Mock(), username="Skiff",
        )
        with (patch("content.skills.sailing.sailing_boat._map_loader", loader),
              patch("content.skills.sailing.sailing_boat._flush_varps")):
            for tick in range(1, 6):
                integrate_boats([rider], tick)
                self.assertEqual((skiff.fine_x, skiff.fine_z), (start[0], start[1] + tick * 122))
                self.assertEqual(skiff.speed, 320)
        self.assertEqual(rider.worldentity_ride, (1, 3108, 3191, 0))

    def test_north_south_slide_wins_when_both_axes_are_clear(self):
        boat = boat_at(100.5, 100.5, 1280)
        boat.hull = BoatHull(64, 64)
        tick_boat(boat, lambda x, z, _level: (x, z) != (101, 101))
        self.assertEqual((boat.fine_x, boat.fine_z), (12864, 13000))
        self.assertEqual(boat.speed, 192)

    def test_turn_checks_newly_covered_tiles(self):
        boat = boat_at(100.5, 100.5, 0, speed=0)
        boat.target_angle = 1024
        tick_boat(boat, lambda x, z, _level: (x, z) != (101, 101))
        self.assertEqual(boat.angle, 0)
        tick_boat(boat, lambda _x, _z, _level: True)
        self.assertEqual(boat.angle, 128)

    def test_reverse_backs_off_an_overlap_without_moving_bow(self):
        boat = boat_at(100.5, 100.5, 1024, speed=64)
        boat.reverse = True
        boat.speed = 0
        tick_boat(boat, lambda _x, z, _level: z < 101)
        self.assertEqual((boat.fine_z, boat.angle), (12800, 1024))

    def test_cache_hulls_and_open_water_vectors(self):
        self.assertEqual(SLOOP_TYPE.hull, BoatHull(384, 1280, offset_z=-256))
        self.assertEqual(angle_to_fine_delta(1408, 320), (296, 122))
        self.assertEqual(angle_to_fine_delta(1664, 192), (177, -73))
