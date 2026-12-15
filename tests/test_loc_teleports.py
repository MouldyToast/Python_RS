"""Pinned TSPS catalog identity and packed cache audit regressions."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from api.cache.cache_store import CacheStore
from content.world.loc_teleports import DATA_DIR, LocTeleports
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from tools.import_tsps_loc_teleports import audit
from web.cache_transport import validate_cache


class LocTeleportCatalogTests(unittest.TestCase):
    def test_lookup_requires_tile_plane_slot_and_object(self):
        catalog = LocTeleports()
        entry = catalog.entry_for(2328, 3494, 0, 1, 19790)
        self.assertEqual(entry["to"], [1994, 4983, 3])
        for args in (
            (2329, 3494, 0, 1, 19790),
            (2328, 3495, 0, 1, 19790),
            (2328, 3494, 1, 1, 19790),
            (2328, 3494, 0, 2, 19790),
            (2328, 3494, 0, 1, 19791),
        ):
            with self.subTest(args=args):
                self.assertIsNone(catalog.entry_for(*args))

    def test_duplicate_tile_and_slot_are_rejected_even_with_different_ids(self):
        row = {"x": 2328, "y": 3494, "z": 0, "op": 1, "id": 19790}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "loc-teleports.json"
            path.write_text(json.dumps({"locs": [row, {**row, "id": 19791}]}),
                            encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate loc teleport"):
                LocTeleports(path)


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class PackedLocTeleportAuditTests(unittest.TestCase):
    def test_audit_validates_pilots_and_multiloc_options(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        validate_cache(cache)
        swaps = json.loads((DATA_DIR / "loc-swaps.json").read_text(encoding="utf-8"))
        report = audit(cache, LocTeleports(), swaps)
        rows = {(r["id"], r["placement"], r["op"]): r for r in report["rows"]}
        self.assertEqual(report["entries"], len(rows))
        expected = {
            (19790, (2328, 3494, 0), 1): (1994, 4983, 3),
            (8930, (2542, 3740, 0), 1): (2545, 10143, 0),
            (42594, (3656, 3408, 0), 1): (3679, 9797, 0),
            (34514, (1311, 10185, 0), 1): (1311, 3808, 0),
        }
        for key, destination in expected.items():
            with self.subTest(loc=key):
                row = rows[key]
                self.assertEqual(row["source"], "placed")
                self.assertEqual(row["cache_review"], [])
                self.assertIn({"role": "destination", "tile": destination,
                               "collision": "clear_floor"}, row["tiles"])

        tunnel = rows[54161, (3655, 9814, 0), 1]
        self.assertIsNone(tunnel["cache_option"])
        self.assertTrue(tunnel["matching_option_ids"])
        self.assertNotIn("active_option", tunnel["cache_review"])
