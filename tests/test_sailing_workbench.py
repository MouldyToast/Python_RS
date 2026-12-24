"""Workbench runtime tests over genuine packed revision-243 item definitions."""

from engine.world import current_world
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from api.cache.cache_store import CacheStore
from engine.packet_handler_registry import PacketHandlerRegistry
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from api.config import refs
from api.sailing.workbench_definitions import load_workbench_definitions
from api.stats.stats import STAT_CONSTRUCTION
from content.skills.sailing import sailing_shipyard_workbench as wb
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, INV_WORN, Inv, get_inv, inv_add, inv_count, inv_remove
from tests.fixtures import packed_objects


@skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class WorkbenchTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cls.cache.close)
        cls.types = packed_objects(cls.cache.cache_dir)
        cls.dumps = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        cls.definitions = load_workbench_definitions(cls.cache, cls.types, cls.dumps)

    def setUp(self):
        self.enterContext(patch("engine.game.inv._STACKABLE", None))
        self.enterContext(patch("api.skills.production_task._TASK_ATTRS", []))
        self.server = SimpleNamespace(cache=self.cache, obj_types=self.types,
                                      dumps_loader=SimpleNamespace(path=self.dumps),
                                      sailing_content=SimpleNamespace(workbench=self.definitions))
        self.bus = EventBus()
        dialogs.register_dialog_packets(self.bus, PacketHandlerRegistry())
        self.plugin = wb.SailingWorkbenchPlugin()
        self.plugin.startup(self.bus, self.server)
        self.session = SimpleNamespace(
            username="fixture", ui=InterfaceState(self.bus), invs={}, stats={STAT_CONSTRUCTION: [99, 0]},
            varps=Mock(), cur_x=100, cur_z=200, combat=Mock(),
        )
        self.inv = get_inv(self.session, INV_INVENTORY)
        self.worn = get_inv(self.session, INV_WORN)
        self.worn[3] = (25644, 1)
        self.worn[5] = (29774, 1)
        self.xp = self.enterContext(patch("api.skills.skilling_products.stat_advance"))
        self.send = self.enterContext(patch("engine.game.inv.inv_send"))
        self.enterContext(patch.object(wb, "mes"))
        self.enterContext(patch.object(wb, "mesbox"))
        self.enterContext(patch.object(ui_api, "_send_now"))
        self.enterContext(patch.object(dialogs, "_flush_varps"))
        self.scripts = self.enterContext(patch.object(ui_api, "run_client_script"))
        self.enterContext(patch("api.player_output.output._play_player_anim"))
        self.enterContext(patch("api.player_output.output._synth_sound"))

    def give(self, recipe, sets=1):
        for item, amount in recipe.materials:
            self.assertEqual(inv_add(self.inv, self.server, item, amount * sets), amount * sets)

    def select(self, recipe):
        category = "kits" if recipe in self.definitions.kits else "hull"
        wb._select_recipe(self.session, self.plugin, category, recipe, 1)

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
            self.assertTrue(all(self.bus.contains(f"loc_op{op}", loc) for op in (2, 3, 4)))
        loc = definitions.workbenches[0]
        self.give(definitions.kits[0], 2)
        self.bus.publish("loc_op3", loc, session=self.session)
        setup = self.scripts.call_args.args
        self.assertEqual((setup[1], setup[2]), (refs.client_scripts.skillmulti_setup, 36))
        self.assertEqual(setup[5:19], tuple(r.product for r in definitions.hull))
        self.bus.publish("loc_op4", loc, session=self.session)
        setup = self.scripts.call_args.args
        self.assertEqual((setup[2], setup[4]), (2, 2))
        self.assertEqual(setup[5:12], tuple(r.product for r in definitions.kits))

    def test_reply_cannot_borrow_another_recipes_maximum_after_restock(self):
        first, second = self.definitions.kits[:2]
        self.give(first)
        self.give(second, 3)
        self.bus.publish("loc_op4", self.definitions.workbenches[0], session=self.session)
        self.assertEqual(self.session.pending_skill_menu.max_quantity, 3)
        self.give(first, 2)
        reply = (270, refs.SKILLMULTI_ITEMS[0].child, 28)
        dialogs.handle_resume_pausebutton(self.bus, self.session, reply, {})
        self.assertEqual(self.session.workbench_task.count, 1)
        self.ticks(first.ticks)
        self.assertIsNone(self.session.workbench_task)
        self.assertEqual(inv_count(self.inv, first.product), first.amount)

    def test_unavailable_choice_refreshes_after_restock_then_rechecks_supply(self):
        recipe = self.definitions.kits[0]
        self.bus.publish("loc_op4", self.definitions.workbenches[0], session=self.session)
        self.give(recipe, 2)
        reply = (270, refs.SKILLMULTI_ITEMS[0].child, 28)
        dialogs.handle_resume_pausebutton(self.bus, self.session, reply, {})
        self.assertIsNone(self.session.workbench_task)
        self.assertEqual(self.session.pending_skill_menu.max_quantity, 2)
        item, amount = recipe.materials[1]
        self.assertEqual(inv_remove(self.inv, item, amount), amount)
        dialogs.handle_resume_pausebutton(self.bus, self.session, reply, {})
        self.assertEqual(self.session.workbench_task.count, 1)

    def test_multi_material_recipe_uses_limiting_ingredient_and_gives_one_set(self):
        recipe = self.definitions.kits[0]
        self.give(recipe, 2)
        item, amount = recipe.materials[1]
        self.assertEqual(inv_remove(self.inv, item, amount), amount)
        self.bus.publish("loc_op4", self.definitions.workbenches[0], session=self.session)
        self.assertEqual(self.session.pending_skill_menu.options[0].max_quantity, 1)
        dialogs.handle_resume_pausebutton(self.bus, self.session, (270, refs.SKILLMULTI_ITEMS[0].child, 28), {})
        self.assertIsNone(self.session.pending_skill_menu)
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
        self.select(recipe)
        self.ticks(1)
        self.worn[5] = None
        before = self.inv[:]
        self.ticks(recipe.ticks - 1)
        self.assertEqual(self.inv[:], before)
        self.assertIsNone(self.session.workbench_task)
        self.xp.assert_not_called()
        self.worn[5] = (29774, 1)
        self.select(recipe)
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
        self.select(recipe)
        self.ticks(4)
        self.xp.assert_not_called()
        self.session.cur_x += 1
        self.ticks(1)
        self.assertEqual(inv_count(self.inv, recipe.product), 0)
        self.assertIsNone(self.session.workbench_task)
        self.select(recipe)
        self.ticks(5)
        self.assertEqual(inv_count(self.inv, recipe.product), 1)
        self.xp.assert_called_once_with(self.session, STAT_CONSTRUCTION, recipe.xp)

    def test_workbench_uses_deck_position_and_live_vessel_identity(self):
        recipe = self.definitions.hull[7]
        boats = {9: SimpleNamespace(allocation=object())}
        self.enterContext(patch.object(current_world(), "live_boats", boats))
        for change in ("board", "leave", "deck", "reallocate", "sail"):
            with self.subTest(change=change):
                self.session.invs[INV_INVENTORY] = self.inv = Inv(INV_INVENTORY, len(self.inv))
                self.give(recipe)
                self.session.worldentity_ride = None if change == "board" else (9, 100, 200, 0)
                self.select(recipe)
                self.ticks(4)
                if change == "leave":
                    self.session.worldentity_ride = None
                elif change == "reallocate":
                    boats[9] = SimpleNamespace(allocation=object())
                else:
                    self.session.worldentity_ride = (9, 101, 200, int(change == "deck"))
                self.ticks(1)
                self.assertIsNone(self.session.workbench_task)
                self.assertEqual(inv_count(self.inv, recipe.product), int(change == "sail"))
        self.xp.assert_called_once_with(self.session, STAT_CONSTRUCTION, recipe.xp)

    def test_space_lost_during_animation_cancels_without_spending_or_replay(self):
        recipe = self.definitions.kits[-1]
        self.give(recipe, 2)
        self.select(recipe)
        self.ticks(1)
        while self.inv.has_free_space():
            self.inv[self.inv.first_free()] = (1323, 1)
        self.inv.clear_modified()
        before = self.inv[:]
        self.ticks(recipe.ticks - 1)
        self.assertIsNone(self.session.workbench_task)
        self.assertEqual(self.inv[:], before)
        self.assertFalse(self.inv.modified)
        self.inv[-1] = self.inv[-2] = None
        self.ticks(recipe.ticks)
        self.xp.assert_not_called()
        self.send.assert_not_called()
        wb.mes.assert_not_called()

    def test_reopening_and_level_loss_cancel_before_payment(self):
        recipe = self.definitions.hull[5]
        self.give(recipe)
        before = self.inv[:]
        self.select(recipe)
        self.ticks(1)
        self.bus.publish("loc_op4", self.definitions.workbenches[1], session=self.session)
        self.assertIsNone(self.session.workbench_task)
        self.ticks(recipe.ticks)
        self.select(recipe)
        self.ticks(1)
        self.session.stats[STAT_CONSTRUCTION][0] = recipe.level - 1
        self.ticks(recipe.ticks - 1)
        self.assertIsNone(self.session.workbench_task)
        self.assertEqual(self.inv[:], before)
        self.xp.assert_not_called()
        self.send.assert_not_called()

    def test_each_set_commits_before_xp_then_refreshes_and_reports_once(self):
        recipe = self.definitions.kits[0]
        self.give(recipe, 2)
        events = []
        self.xp.side_effect = lambda *_: events.append(("xp", inv_count(self.inv, recipe.product)))
        self.send.side_effect = lambda *_: events.append("inventory")
        wb.mes.side_effect = lambda *_: events.append("message")
        wb._select_recipe(self.session, self.plugin, "kits", recipe, 2)
        self.ticks(2 * recipe.ticks + 1)
        self.assertEqual(events, [
            ("xp", recipe.amount), "inventory", "message",
            ("xp", 2 * recipe.amount), "inventory", "message",
        ])
        self.assertIsNone(self.session.workbench_task)

    def test_failed_refresh_after_xp_stops_without_replaying_the_paid_set(self):
        recipe = self.definitions.kits[0]
        self.give(recipe, 2)
        wb._select_recipe(self.session, self.plugin, "kits", recipe, 2)
        self.send.side_effect = ConnectionError
        with self.assertLogs("rsprox.skills", level="ERROR"):
            self.ticks(recipe.ticks)
        self.send.side_effect = None
        self.ticks(recipe.ticks * 2)
        self.assertIsNone(self.session.workbench_task)
        self.assertEqual(inv_count(self.inv, recipe.product), recipe.amount)
        for item, amount in recipe.materials:
            self.assertEqual(inv_count(self.inv, item), amount)
        self.xp.assert_called_once()
        self.send.assert_called_once()
        wb.mes.assert_not_called()

    def test_full_inventory_exchange_cannot_lose_materials(self):
        recipe = self.definitions.kits[-1]
        self.give(recipe, 2)  # one plank freed, other ingredients still held
        while self.inv.has_free_space():
            self.inv[self.inv.first_free()] = (1323, 1)
        before = self.inv[:]
        self.select(recipe)
        self.assertIsNone(getattr(self.session, wb.TASK_ATTR, None))
        self.assertEqual(self.inv[:], before)
        self.xp.assert_not_called()

    def test_full_inventory_can_use_slots_freed_by_all_ingredients(self):
        recipe = self.definitions.kits[-1]
        self.give(recipe)
        while self.inv.has_free_space():
            self.inv[self.inv.first_free()] = (1323, 1)
        self.select(recipe)
        self.ticks(recipe.ticks)
        self.assertEqual(inv_count(self.inv, recipe.product), recipe.amount)
        self.assertTrue(all(inv_count(self.inv, item) == 0 for item, _ in recipe.materials))
        self.xp.assert_called_once_with(self.session, STAT_CONSTRUCTION, recipe.xp)

    def test_packed_level_and_tool_refusals(self):
        recipe = self.definitions.hull[5]
        self.give(recipe)
        self.session.stats[STAT_CONSTRUCTION][0] = 74
        self.select(recipe)
        self.assertIsNone(getattr(self.session, wb.TASK_ATTR, None))
        wb.mesbox.assert_called_once()
        wb.mesbox.reset_mock()
        self.session.stats[STAT_CONSTRUCTION][0] = 75
        self.worn[3] = None
        self.bus.publish("loc_op3", self.definitions.workbenches[0], session=self.session)
        wb.mesbox.assert_called_once()
        self.assertIsNone(getattr(self.session, "pending_skill_menu", None))
        self.assertEqual(inv_add(self.inv, self.server, 2347, 1), 1)
        self.select(recipe)
        self.assertIsNotNone(self.session.workbench_task)
