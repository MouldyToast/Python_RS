"""Packed current/max HP storage, legacy slots and owner/guest isolation."""
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from api.cache.cache_store import CacheStore
from api.config import refs
from api.sailing.sailing_state import boat_hp_varbits, current_boat_hp, store_boat_hp, sync_boat_hp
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
        packed_layout = ((5140, 0, 15), (5140, 16, 31), (5141, 0, 15), (5141, 16, 31),
                         (5142, 0, 15), (5142, 16, 31), (5143, 0, 15), (5143, 16, 31),
                         (5144, 0, 15), (5144, 16, 31))
        pairs = [boat_hp_varbits(slot) for slot in range(1, 6)]
        hp_bits, max_hp_bits = zip(*pairs, strict=True)
        self.assertEqual(tuple(self.store.get(bit) for bit in (*hp_bits, *max_hp_bits)), packed_layout)
        for slot in range(1, 6):
            expected = 50 + slot
            self.assertEqual(sync_boat_hp(varps, slot, expected), expected)
            store_boat_hp(varps, slot, expected - slot, expected)
        for slot, (hp_bit, max_hp_bit) in enumerate(pairs, 1):
            self.assertEqual(varps.get_varbit(hp_bit), 50)
            self.assertEqual(varps.get_varbit(max_hp_bit), 50 + slot)
        saved = PlayerVarps(self.store)
        varps.set_varbit(refs.varbits.boat_repair_cost_warning_dismissed, 1)
        saved.varps.update(varps.varps)
        self.assertEqual(saved.get_varbit(refs.varbits.boat_repair_cost_warning_dismissed), 1)
        self.assertEqual(sync_boat_hp(saved, 3, 60), 57)
        self.assertEqual(saved.get_varbit(pairs[0][0]), 50)
        legacy = PlayerVarps(self.store)
        hp_bit, max_hp_bit = boat_hp_varbits(3)
        legacy.set_varbit(hp_bit, 12)
        self.assertEqual(sync_boat_hp(legacy, 3, 20), 12)
        self.assertEqual(legacy.get_varbit(max_hp_bit), 20)

    def test_explicit_zero_health_is_not_a_legacy_uninitialized_slot(self):
        varps = PlayerVarps(self.store)
        store_boat_hp(varps, 2, 0, 20)
        self.assertEqual(current_boat_hp(varps, 2, 20), 0)
        self.assertEqual(sync_boat_hp(varps, 2, 20), 0)
        self.assertEqual(sync_boat_hp(varps, 2, 20, new_boat=True), 20)

    def test_invalid_slot_cannot_overwrite_another_boats_health(self):
        varps = PlayerVarps(self.store)
        store_boat_hp(varps, 1, 14, 20)
        store_boat_hp(varps, 5, 26, 35)
        saved = varps.varps.copy()
        for slot in (0, 6):
            with self.subTest(slot=slot):
                with self.assertRaisesRegex(ValueError, "invalid boat slot"):
                    store_boat_hp(varps, slot, 1, 30)
                self.assertEqual(varps.varps, saved)
