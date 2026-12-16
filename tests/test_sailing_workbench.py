"""Workbench runtime tests over genuine packed revision-243 item definitions."""

from engine.plugin.scripts.script_context import script_context
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from api.player.player import Player
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.cache.cache_store import CacheStore
from api.config import refs
from api.player_output.dialogs import handle_resume_pausebutton
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import if_close
from api.sailing.workbench_definitions import load_workbench_definitions
from api.stats.stats import STAT_CONSTRUCTION
from content.skills.sailing import sailing_shipyard_workbench as wb
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, INV_WORN, Inv, get_inv, inv_add, inv_count, inv_remove
from engine.game.obj_type_decoder import decode_all_objs


@skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class WorkbenchTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cls.cache.close)
        cls.types = decode_all_objs(cls.cache)
        cls.dumps = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        cls.definitions = load_workbench_definitions(cls.cache, cls.types, cls.dumps)

    def setUp(self):
        self.enterContext(patch("engine.game.inv._STACKABLE", None))
        self.enterContext(patch("api.skills.production_task._TASK_ATTRS", []))
        self.server = SimpleNamespace(cache=self.cache, obj_types=self.types,
                                      dumps_loader=SimpleNamespace(path=self.dumps),
                                      sailing_content=SimpleNamespace(workbench=self.definitions))
        self.bus = EventBus()
        self.plugin = wb.SailingWorkbenchPlugin(ProtectedAccessLauncher())
        self.plugin.startup(script_context(self.bus), self.server)
        self.session = Player(
            username="fixture", invs={},
            slot_id=1,
            varps=Mock(flush_changed=lambda: ()), cur_x=100, cur_z=200, combat=Mock(),
        )
        self.session.stat_map.set_base_level(STAT_CONSTRUCTION, 99)
        self.session.stat_map.set_current_level(STAT_CONSTRUCTION, 99)
        self.session.ui = InterfaceState()
        self.session.logged_in = True
        self.inv = get_inv(self.session, INV_INVENTORY)
        self.worn = get_inv(self.session, INV_WORN)
        self.worn[3] = (25644, 1)
        self.worn[5] = (29774, 1)
        self.xp = self.enterContext(patch.object(wb, "stat_advance"))
        self.enterContext(patch.object(wb, "inv_send"))
        self.enterContext(patch.object(wb, "mes"))
        self.enterContext(patch.object(wb, "mesbox"))
        self.enterContext(patch("api.player_output.ui_api._send_now"))
        self.scripts = self.enterContext(patch("content.skills.skilling_menu.run_client_script"))
        self.enterContext(patch("api.player_output.output._play_player_anim"))
        self.enterContext(patch("api.player_output.output._synth_sound"))

    def give(self, recipe, sets=1):
        for item, amount in recipe.materials:
            self.assertEqual(inv_add(self.inv, self.server, item, amount * sets), amount * sets)

    def ticks(self, count):
        for _ in range(count):
            self.bus.publish_unbound("player_tick", session=self.session)

    def test_packed_recipe_identity_and_levels(self):
        definitions = self.definitions
        self.assertEqual((len(definitions.hull), len(definitions.kits)), (14, 7))
        all_recipes = definitions.hull + definitions.kits
        self.assertEqual(len({r.product for r in all_recipes}), 21)
        for recipe in all_recipes:
            with self.subTest(product=recipe.product):
                obj = self.types[recipe.product]
                self.assertEqual((recipe.name, recipe.level), (obj.name, obj.params[436]))
                self.assertEqual(obj.params[434], STAT_CONSTRUCTION)
                self.assertTrue(all(i in self.types and n > 0 for i, n in recipe.materials))
        self.assertEqual((definitions.hull[5].level, definitions.hull[12].level), (75, 75))
        self.assertEqual([r.ticks for r in definitions.hull], [4] * 7 + [5] * 7)
        self.assertEqual([r.amount for r in definitions.kits], [2] * 5 + [3] * 2)

    def test_missing_packed_level_is_not_replaced_with_a_default(self):
        product = self.definitions.hull[0].product
        altered = dict(self.types)
        altered[product] = SimpleNamespace(name=self.types[product].name, params={434: STAT_CONSTRUCTION})
        with self.assertRaisesRegex(ValueError, "invalid workbench level/skill"):
            load_workbench_definitions(self.cache, altered, self.dumps)

    def test_startup_routes_both_workbench_variants_and_category_modes(self):
        definitions = self.definitions
        for loc in definitions.workbenches:
            self.assertTrue(all(self.bus.keyed.contains(f"loc_op{op}", loc) for op in (2, 3, 4)))
        loc = definitions.workbenches[0]
        self.give(definitions.kits[0], 2)
        self.bus.publish("loc_op3", loc, session=self.session)
        setup = self.scripts.call_args.args
        self.assertEqual((setup[1], setup[2]), (refs.client_scripts.skillmulti_setup, 36))
        self.assertEqual(setup[5:19], tuple(r.product for r in definitions.hull))
        if_close(self.session, self.bus)
        self.bus.publish("loc_op4", loc, session=self.session)
        setup = self.scripts.call_args.args
        self.assertEqual((setup[2], setup[4]), (2, 2))
        self.assertEqual(setup[5:12], tuple(r.product for r in definitions.kits))

    def test_multi_material_recipe_uses_limiting_ingredient_and_gives_one_set(self):
        recipe = self.definitions.kits[0]
        self.give(recipe, 2)
        item, amount = recipe.materials[1]
        self.assertEqual(inv_remove(self.inv, item, amount), amount)
        self.assertEqual(wb._makeable(self.inv, recipe), 1)
        self.bus.publish("loc_op4", self.definitions.workbenches[0], session=self.session)
        button = refs.SKILLMULTI_ITEMS[0]
        handle_resume_pausebutton(self.session, (*button, 28), {1: self.session})
        self.assertIsNotNone(self.session.active_coroutine)
        handle_resume_pausebutton(self.session, (*button, 1), {1: self.session})
        task = self.session.workbench_task
        self.assertEqual(task.count, 1)
        self.ticks(recipe.ticks - 1)
        self.assertEqual(inv_count(self.inv, recipe.product), 0)
        self.xp.assert_not_called()
        self.ticks(1)
        self.assertEqual(inv_count(self.inv, recipe.product), recipe.amount)
        self.assertEqual(inv_count(self.inv, item), 0)
        self.xp.assert_called_once_with(self.session, STAT_CONSTRUCTION, recipe.xp)
        self.assertIsNone(self.session.workbench_task)

    def test_material_and_tool_loss_after_animation_refuses_atomically(self):
        recipe = self.definitions.kits[0]
        self.give(recipe)
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.ticks(1)
        self.worn[5] = None
        before = self.inv[:]
        self.ticks(recipe.ticks - 1)
        self.assertEqual(self.inv[:], before)
        self.assertIsNone(self.session.workbench_task)
        self.xp.assert_not_called()
        self.worn[5] = (29774, 1)
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.ticks(1)
        item, _ = recipe.materials[-1]
        inv_remove(self.inv, item, 1)
        before = self.inv[:]
        self.ticks(recipe.ticks - 1)
        self.assertEqual(self.inv[:], before)
        self.xp.assert_not_called()

    def test_large_part_cycle_and_movement_cancel(self):
        recipe = self.definitions.hull[7]
        self.give(recipe)
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.ticks(4)
        self.xp.assert_not_called()
        self.session.cur_x += 1
        self.ticks(1)
        self.assertEqual(inv_count(self.inv, recipe.product), 0)
        self.assertIsNone(self.session.workbench_task)
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.ticks(5)
        self.assertEqual(inv_count(self.inv, recipe.product), 1)
        self.xp.assert_called_once_with(self.session, STAT_CONSTRUCTION, recipe.xp)

    def test_full_inventory_exchange_cannot_lose_materials(self):
        recipe = self.definitions.kits[-1]
        self.give(recipe, 2)  # one plank freed, other ingredients still held
        while self.inv.has_free_space():
            self.inv[self.inv.first_free()] = (1323, 1)
        before = self.inv[:]
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.assertIsNone(getattr(self.session, wb.TASK_ATTR, None))
        self.assertEqual(self.inv[:], before)
        self.xp.assert_not_called()

    def test_full_inventory_can_use_slots_freed_by_all_ingredients(self):
        recipe = self.definitions.kits[-1]
        self.give(recipe)
        while self.inv.has_free_space():
            self.inv[self.inv.first_free()] = (1323, 1)
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.ticks(recipe.ticks)
        self.assertEqual(inv_count(self.inv, recipe.product), recipe.amount)
        self.assertTrue(all(inv_count(self.inv, item) == 0 for item, _ in recipe.materials))
        self.xp.assert_called_once_with(self.session, STAT_CONSTRUCTION, recipe.xp)

    def test_packed_level_and_tool_refusals(self):
        recipe = self.definitions.hull[5]
        self.give(recipe)
        self.session.stats[STAT_CONSTRUCTION][0] = 74
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.assertIsNone(getattr(self.session, wb.TASK_ATTR, None))
        self.session.stats[STAT_CONSTRUCTION][0] = 75
        self.worn[3] = None
        self.bus.publish("loc_op3", self.definitions.workbenches[0], session=self.session)
        wb.mesbox.assert_called_once()
        self.assertIsNone(getattr(self.session, "active_coroutine", None))
        self.assertEqual(inv_add(self.inv, self.server, 2347, 1), 1)
        wb._start_crafting(self.plugin, self.session, recipe, 1)
        self.assertIsNotNone(self.session.workbench_task)
