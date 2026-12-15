"""Packed current/max HP storage, legacy slots and owner/guest isolation."""
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from api.cache.cache_store import CacheStore
from api.config import refs
from api.sailing.boat_health import current_boat_hp, store_boat_hp, sync_boat_hp, stored_max_hp_varbit
from content.skills.sailing.sailing_defs import stored_boat_hp_varbit
from engine.game.varbits import PlayerVarps, VarbitStore


@skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedBoatHealthTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        cls.store = VarbitStore(cache)

    def test_current_and_max_storage_all_slots_and_legacy_migration(self):
        varps = PlayerVarps(self.store)
        for slot in range(1, 6):
            self.assertIsNotNone(self.store.get(stored_boat_hp_varbit(slot)))
            self.assertIsNotNone(self.store.get(stored_max_hp_varbit(slot)))
            expected = 50 + slot
            self.assertEqual(sync_boat_hp(varps, slot, expected), expected)
            store_boat_hp(varps, slot, expected - slot, expected)
        for slot in range(1, 6):
            self.assertEqual(varps.get_varbit(stored_boat_hp_varbit(slot)), 50)
            self.assertEqual(varps.get_varbit(stored_max_hp_varbit(slot)), 50 + slot)
        saved = PlayerVarps(self.store)
        varps.set_varbit(refs.varbits.boat_repair_cost_warning_dismissed, 1)
        saved.varps.update(varps.varps)
        self.assertEqual(saved.get_varbit(refs.varbits.boat_repair_cost_warning_dismissed), 1)
        self.assertEqual(sync_boat_hp(saved, 3, 60), 57)
        self.assertEqual(saved.get_varbit(stored_boat_hp_varbit(1)), 50)
        legacy = PlayerVarps(self.store)
        legacy.set_varbit(stored_boat_hp_varbit(3), 12)
        self.assertEqual(sync_boat_hp(legacy, 3, 20), 12)
        self.assertEqual(legacy.get_varbit(stored_max_hp_varbit(3)), 20)

    def test_explicit_zero_health_is_not_a_legacy_uninitialized_slot(self):
        varps = PlayerVarps(self.store)
        store_boat_hp(varps, 2, 0, 20)
        self.assertEqual(current_boat_hp(varps, 2, 20), 0)
        self.assertEqual(sync_boat_hp(varps, 2, 20), 0)
        self.assertEqual(sync_boat_hp(varps, 2, 20, new_boat=True), 20)
