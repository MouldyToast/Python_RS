"""Startup boundaries for the revision 243 production tables."""

from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.cache.cache_store import CacheStore
from api.cache.enum_type import load_enum
from api.parsers import sym_resolve
from api.skills.skill_registry import SkillRegistry
from content.skills.fletching import fletching
from content.skills.smithing import smithing
from engine.events.event_bus import EventBus
from tests.fixtures import item_definitions, loaded_dumps
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


class RecipeDefinitionTests(unittest.TestCase):
    def setUp(self):
        loader = loaded_dumps()
        self.enterContext(patch.object(sym_resolve, "_loader", loader))
        enums = {key: {"str_values": loader.enums[key]["str_values"].copy()}
                 for key in (844, 845, 846)}
        self.server = SimpleNamespace(
            entity_defs=SimpleNamespace(objs=dict(item_definitions().objs)),
            dumps_loader=SimpleNamespace(enums=enums), skill_registry=SkillRegistry())

    def reject(self, plugin, reason):
        bus = EventBus()
        with self.assertRaisesRegex(ValueError, reason):
            plugin().startup(bus, self.server)
        self.assertEqual(bus.stats(), (0, 0))
        self.assertEqual(self.server.skill_registry.tables(), {})

    def test_grid_requires_all_three_enums_and_valid_values(self):
        for key, value in ((844, None), (845, None), (846, None), (844, "0"),
                           (845, "-1"), (846, "-1"), (844, "many")):
            with self.subTest(key=key, value=value):
                rows = self.server.dumps_loader.enums[key]["str_values"]
                with patch.dict(rows):
                    if value is None:
                        del rows["nails_bronze"]
                    else:
                        rows["nails_bronze"] = value
                    self.reject(smithing.SmithingPlugin, f"{key}.*nails_bronze")

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_grid_matches_packed_quantities_costs_and_levels(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        yields, costs, levels = (load_enum(cache, key) for key in (844, 845, 846))
        plugin = smithing.SmithingPlugin()
        plugin._resolve_data(self.server)
        products = [p for bar in plugin._bars.values() for p in bar.products.values()]
        self.assertEqual(len(products), 156)
        for product in products:
            obj = product.obj_id
            with self.subTest(obj=obj):
                self.assertEqual((product.qty, product.bars, product.level),
                                 (yields[obj], costs[obj], max(1, levels[obj])))

    def test_grid_preserves_level_zero_and_set_yields(self):
        plugin = smithing.SmithingPlugin()
        plugin._resolve_data(self.server)
        bronze = plugin._bars[1].products
        self.assertEqual((bronze[9].level, bronze[14].level), (1, 1))
        self.assertEqual((bronze[23].bars, bronze[23].qty), (1, 15))

    def test_smelting_requires_inputs_and_both_cannonball_yields(self):
        for costs in ((), (("tin_ore", 0),)):
            with self.subTest(costs=costs), patch.object(
                    smithing, "SMELTABLE", (("bronze_bar", 1, 6.25, costs),)):
                self.reject(smithing.SmithingPlugin, "bronze_bar")
        for field in ("CANNONBALL_QTY", "CANNONBALL_DOUBLE_QTY"):
            with self.subTest(field=field), patch.object(smithing, field, 0):
                self.reject(smithing.SmithingPlugin, "mcannonball")

    def test_missing_symbol_fails_before_smithing_registration(self):
        with patch.object(smithing, "SMELTABLE", (("unknown_recipe_bar", 1, 1, (("tin_ore", 1),)),)):
            with self.assertRaisesRegex(KeyError, "unknown_recipe_bar"):
                smithing.SmithingPlugin().startup(EventBus(), self.server)
        self.assertEqual(self.server.skill_registry.tables(), {})

    def test_missing_and_unnamed_objects_fail_before_binding(self):
        for plugin, item in ((smithing.SmithingPlugin, 4819), (smithing.SmithingPlugin, 2),
                             (fletching.FletchingPlugin, 52), (fletching.FletchingPlugin, 1755),
                             (fletching.FletchingPlugin, 4827)):
            with self.subTest(item=item), patch.dict(self.server.entity_defs.objs):
                del self.server.entity_defs.objs[item]
                self.reject(plugin, str(item))
                self.server.entity_defs.objs[item] = SimpleNamespace(name="null")
                self.reject(plugin, str(item))

    def test_log_cost_output_and_tool_are_checked_before_binding(self):
        log = fletching.LOG_CUTTING[0]
        for change in (dict(materials=((1511, 0),)), dict(product_qty=-1),
                       dict(product=999999), dict(tool=None), dict(materials=())):
            bad = replace(log, **change)
            with self.subTest(change=change), patch.object(fletching, "LOG_CUTTING", (bad,)):
                self.reject(fletching.FletchingPlugin, str(bad.product))

    def test_pairs_follow_materials_and_keep_first_order_and_alternatives(self):
        log = replace(fletching.LOG_CUTTING[0], materials=((1521, 2),))
        ammo = fletching.ALL_AMMO[0]
        other = replace(ammo, materials=ammo.materials[::-1])
        self.assertEqual(list(fletching.pairs_for(self.server, (log,))), [((946, 1521), [log])])
        self.assertEqual(list(fletching.pairs_for(self.server, (ammo, other))),
                         [((52, 314), [ammo, other])])

    def test_ammo_alternatives_and_tip_yields_are_checked(self):
        ammo = fletching.ALL_AMMO[0]
        for change in (dict(materials=((52, 1), (314, 0))), dict(product_qty=0),
                       dict(materials=((52, 1), (52, 1))), dict(materials=((52, 1),))):
            rows = (ammo, replace(ammo, **change))
            with self.subTest(change=change), patch.object(fletching, "ALL_AMMO", rows):
                self.reject(fletching.FletchingPlugin, "53")
        tip = replace(fletching.BOLT_TIP_CUTTING[0], product_qty=0)
        with patch.object(fletching, "BOLT_TIP_CUTTING", (tip,)):
            self.reject(fletching.FletchingPlugin, str(tip.product))
