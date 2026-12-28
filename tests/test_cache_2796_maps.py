"""Fixed-cache audit for keyless archive 5 and authored chart placements."""
from collections import defaultdict
from pathlib import Path
import os
import struct
import unittest

from api.cache.cache_store import ArchiveIndex, CacheStore, decompress, split_group_files
from api.cache.db_repository import DbRepository
from api.sailing.charting_tables import ChartType, load_sailing_charting_tables
from content.skills.sailing.sailing_charting_defs import CHART_INTERACTIONS
from engine.game.loc_world import LocWorld
from engine.map.map_loader import GameMapLoader, _bridge_level, decode_locs, decode_terrain, load_loc_types
from engine.routefinder.collision_flags import (
    BLOCK_PLAYERS, BLOCK_TILE, LEVEL_COUNT, LOC, LOC_PROJ_BLOCKER, MAP_SQUARE_SIZE,
    TILE_LINK_BELOW, WALL_EAST, WALL_EAST_PROJ_BLOCKER, WALL_WEST, WALL_WEST_PROJ_BLOCKER,
)
from web.cache_transport import validate_cache


class BridgeLevelTests(unittest.TestCase):
    def test_only_plane_one_lowers_the_entire_column(self):
        area = MAP_SQUARE_SIZE ** 2
        for plane in range(LEVEL_COUNT):
            with self.subTest(plane=plane):
                tiles = bytearray(LEVEL_COUNT * area)
                tiles[plane * area] = TILE_LINK_BELOW
                levels = [_bridge_level(tiles, 0, 0, level) for level in range(LEVEL_COUNT)]
                self.assertEqual(levels, [-1, 0, 1, 2] if plane == 1 else [0, 1, 2, 3])


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class Cache2796MapTests(unittest.TestCase):
    def test_prifddinas_portal_and_cape_landing_remain_on_ground_level(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        loader = GameMapLoader(cache)
        loader.load_square(50, 94)
        self.assertEqual(loader.loc_angles[3237, 6077, 0, 34947], (10, 2))
        self.assertFalse(loader.collision.get(3239, 6076, 0) & BLOCK_TILE)
        self.assertTrue(loader.can_travel(0, 3239, 6076, 1, 0))
        self.assertFalse(loader.can_travel(0, 3239, 6076, 0, 1))
        loader.collision.add(3240, 6076, 0, BLOCK_PLAYERS)
        self.assertFalse(loader.can_travel(0, 3239, 6076, 1, 0, extra_flag=BLOCK_PLAYERS))

    def test_adjacent_map_collision_is_independent_of_load_order(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        definitions = load_loc_types(cache)
        # Actual cache 2796 edges where late terrain used to erase flags.
        for groups, checks in (
            ((7534, 7790), {(1920, 7056): WALL_WEST | WALL_WEST_PROJ_BLOCKER,
                            (1919, 7080): WALL_EAST | WALL_EAST_PROJ_BLOCKER}),
            ((12850, 12851), {(x, z): LOC | LOC_PROJ_BLOCKER
                              for x in (3206, 3207) for z in (3264, 3265)}),
        ):
            for order in (groups, groups[::-1]):
                with self.subTest(order=order):
                    loader = GameMapLoader(cache)
                    loader._loc_types = definitions
                    for group in order:
                        self.assertTrue(loader.load_square(*divmod(group, 256)))
                    for (x, z), mask in checks.items():
                        self.assertEqual(loader.collision.get_static(x, z, 0), mask, (x, z))

    def test_all_groups_and_charting_placements(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        validate_cache(cache)
        tables = load_sailing_charting_tables(DbRepository(cache), interactions=CHART_INTERACTIONS)
        runtime = {
            c.interaction.location: c
            for c in tables.by_id.values()
            if c.interaction.marker or c.type_table == ChartType.DRINK_CRATE
        }
        generic = [c for c in tables.by_id.values() if c.type_table == ChartType.GENERIC]
        target_ids = {c.interaction.loc_id for c in generic}
        self.assertEqual(len(runtime), 175)
        self.assertEqual(len(generic), 94)
        index = ArchiveIndex.parse(cache, 5)
        self.assertEqual(len(index.group_file_ids), 2964)
        native = defaultdict(list)
        occupied = set()
        non_maps = []
        loc_count = 0

        for group, ids in index.group_file_ids.items():
            with self.subTest(group=group):
                raw = cache.read_group(5, group)
                self.assertIsNotNone(raw)
                data = decompress(raw)
                self.assertIsNotNone(data)
                expected_size = struct.unpack_from(">I", raw, 5 if raw[0] else 1)[0]
                self.assertEqual(len(data), expected_size)
                files = split_group_files(data, ids)
                self.assertEqual(set(files), set(ids))
                if len(ids) > 1:
                    table_size = len(ids) * data[-1] * 4 + 1
                    self.assertEqual(sum(map(len, files.values())), len(data) - table_size)
                if len(files[0]) < LEVEL_COUNT * MAP_SQUARE_SIZE ** 2 * 2:
                    # Archive 5 also contains one group of tiny, non-map files.
                    non_maps.append(group)
                    self.assertEqual(len(files), 38)
                    self.assertTrue(all(len(f) == 3 for f in files.values()))
                    continue
                tiles = decode_terrain(files[0])
                locs = decode_locs(files[1]) if 1 in files else []
                loc_count += len(locs)
                for loc, lx, lz, plane, shape, angle in locs:
                    x, z = (group >> 8) * 64 + lx, (group & 255) * 64 + lz
                    if loc not in target_ids and (x, z) not in runtime:
                        continue
                    effective = _bridge_level(tiles, lx, lz, plane)
                    entry = (loc, x, z, plane, effective, shape, angle)
                    if loc in target_ids:
                        native[loc].append(entry)
                    if ((x, z) in runtime and 0 in (plane, effective)
                            and LocWorld._shape_to_layer(shape) == LocWorld._shape_to_layer(10)):
                        occupied.add((runtime[x, z].unique_id, entry))

        self.assertEqual(non_maps, [25287])
        self.assertEqual(loc_count, 5069551)
        # TSPS replaces three non-blocking same-slot effects. No base chart marker
        # already occupies an authored slot and all native generic sites stay native.
        conflicts = {
            (151, (60421, 2163, 3318, 0, 0, 10, 2)),
            (131, (60358, 2495, 2708, 0, 0, 10, 3)),
            (239, (60398, 2879, 4078, 0, 0, 10, 3)),
        }
        self.assertEqual(occupied, conflicts)
        loc_types = load_loc_types(cache)
        for _, entry in conflicts:
            self.assertEqual(loc_types[entry[0]]["block_walk"], 0)
            self.assertFalse(loc_types[entry[0]]["block_range"])
        for chart in generic:
            interaction = chart.interaction
            x, z = interaction.location
            with self.subTest(chart=chart.unique_id):
                self.assertTrue(any(abs(x - row[1]) <= 3 and abs(z - row[2]) <= 3 and row[4] == 0
                                    for row in native[interaction.loc_id]))
        for entry in (
            (59284, 3079, 3231, 0, 0, 10, 1),
            (60287, 3030, 3197, 1, 0, 10, 3),
            (60462, 3029, 3205, 1, 0, 10, 1),
        ):
            self.assertIn(entry, native[entry[0]])

        loader = GameMapLoader(cache)
        loader.load_square(98, 199)
        self.assertFalse(loader.loc_angles)
        self.assertFalse(loader.static_locs)
