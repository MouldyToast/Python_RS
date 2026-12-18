from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.bank import bank_storage, bank_transactions
from api.combat.combat_commons.types import CombatState
from api.inv_plugin.held_op_script import HeldOpScript
from api.script import script_dsl
from api.skills import production_task
from api.stats.stats import STAT_COOKING, STAT_CRAFTING, init_stats, xp_for_level
from content.skills.cooking.wine_creation import WineCreationPlugin
from engine.game.inv import inv_count
from engine.game.player_queue import process_queues
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders
from net.player_info import PlayerInfoState
from tests.bank_fixture import BankTestCase


class RecipeTests(BankTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(production_task, "_TASK_ATTRS", []))
        self.enterContext(patch("engine.game.inv._STACKABLE", None))
        script_dsl.init_resolver(self.loader, self.server.entity_defs)
        self.server.combat_system = SimpleNamespace(inv_comp=(149, 0))
        HeldOpScript().startup(self.bus, self.server)
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda opcode: False), self.bus, None, None)
        self.player.player_info_state = PlayerInfoState(1)
        self.player.combat = CombatState()
        self.player.stats = init_stats()
        self.player.stats[STAT_COOKING] = [99, xp_for_level(99) * 100]
        self.wine = WineCreationPlugin()
        self.wine.startup(self.bus, self.server)

    def use(self, first, second):
        self.backpack[:2] = [(first, 1), (second, 1)]
        (opcode, _), payload = client_encoders.if_buttont(149 << 16, 0, 1, first, second)
        self.inputs._handle_client_packet(self.player, opcode, payload)

    def ticks(self, count):
        for _ in range(count):
            process_queues(self.player)
            self.bus.publish_unbound("player_tick", session=self.player)

    def mix(self, grapes=1987):
        self.use(grapes, 1937)
        self.ticks(2)
        self.assertEqual(self.backpack[0], (1995 if grapes == 1987 else 20752, 1))

    def test_only_matching_wine_restarts_and_first_decrement_is_next_tick(self):
        self.mix()
        self.backpack[4], self.backpack[0] = self.backpack[0], None
        self.mix(20749)
        self.backpack[5], self.backpack[0] = self.backpack[0], None
        self.mix()
        self.open()
        self.ticks(17)
        self.assertEqual(inv_count(self.backpack, 1995), 2)
        self.assertEqual(inv_count(self.backpack, 20752), 1)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 245), 1)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 1995), 2)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 1993), 2)

    def test_missing_water_during_delay_and_logout(self):
        self.use(1987, 1937)
        self.ticks(1)
        self.backpack[1] = None
        self.ticks(1)
        self.assertEqual(self.backpack[0], (1987, 1))
        self.mix()
        self.player.player_index = 1
        logout = PlayerLogoutProcess({1: self.player}, Mock(), None, self.bus)
        logout.queue_logout(self.player)
        logout.process()
        self.ticks(20)
        self.assertEqual(self.backpack[0], (1995, 1))

    def test_full_bank_mixed_rolls_rollback_then_retry_with_placeholder(self):
        self.mix()
        self.bank[0] = (1995, 1)
        self.bank[1] = (995, 1)
        self.player.bank_capacity = 2
        bank_storage.set_tab_size(self.player, 1, 1)
        self.assertTrue(bank_transactions.deposit(self.player, self.server, 0, 1).refresh_both)
        self.mix()
        self.player.stats[STAT_COOKING] = [35, xp_for_level(35) * 100]
        self.wine.rng.random = Mock(side_effect=[0, 0, 1, 1, 0, 1])
        self.open()
        with patch("engine.game.inv.inv_send") as send:
            self.ticks(20)
            self.assertEqual(send.call_count, 1)
        self.assertEqual(self.bank[:2], [(1995, 2), (995, 1)])
        self.assertEqual(self.backpack[0], (1993, 1))
        self.assertEqual(self.player.stats[STAT_COOKING][1], (xp_for_level(35) + 200) * 100)
        self.bank[1] = (self.server.entity_defs.objs_by_sym["placeholder_jug_wine"].id, 0)
        self.backpack[4], self.backpack[0] = self.backpack[0], None
        self.mix()
        with patch("engine.game.inv.inv_send") as send:
            self.ticks(40)
            self.assertEqual(send.call_count, 2)
        self.assertEqual(self.bank[:2], [(1991, 1), (1993, 1)])
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)
        self.assertEqual(self.player.stats[STAT_COOKING][1], (xp_for_level(35) + 400) * 100)

    def test_bank_overflow_and_full_stack_conversion_survive_save(self):
        self.player.bank_capacity = 2
        self.bank[:2] = [(1995, 100), (1993, 2147483647)]
        bank_storage.set_tab_size(self.player, 1, 1)
        self.mix()
        self.ticks(20)
        self.assertEqual(self.bank[:2], [(1995, 100), (1993, 2147483647)])
        self.bank[1] = (995, 1)
        self.backpack.clear()
        self.mix()
        self.ticks(20)
        self.assertEqual(self.bank[:2], [(1993, 100), (995, 1)])
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)
        self.assertEqual(self.player.stats[STAT_COOKING][1], (xp_for_level(99) + 20400) * 100)
        saved = self.player.to_save_dict()["invs"]
        rows = next(row["objs"] for row in saved if row["type"] == 95)
        self.assertEqual(rows[0], {"slot": 0, "obj": 1993, "count": 100})

    def test_bank_merge_closes_empty_tab_and_preserves_neighbours(self):
        self.bank[:3] = [(1995, 4), (995, 1), (1993, 2)]
        bank_storage.set_tab_size(self.player, 1, 1)
        bank_storage.set_tab_size(self.player, 2, 1)
        self.mix()
        self.backpack.clear()
        self.ticks(20)
        self.assertEqual(self.bank[:3], [(995, 1), (1993, 6), None])
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)
        self.assertEqual(bank_storage.tab_size(self.player, 2), 0)

    def test_cake_returns_tin_on_burn_and_success_or_keeps_everything(self):
        from content.skills.cooking.cooking import CookingPlugin

        plugin = CookingPlugin()
        plugin.server = self.server
        cake = next(food for food in plugin._resolve_nodes(self.server).values() if food.byproduct_id)
        surface = next(s for s in plugin._surfaces.values() if s.kind == "range")
        self.bus.subscribe_unbound("player_tick", plugin._production_tick)
        for burned, full in [(False, True), (True, False), (False, False)]:
            with self.subTest(burned=burned, full=full):
                self.backpack[:] = [(cake.raw_id, 1)] + [(385, 1)] * 26 + [None]
                before = self.player.stats[STAT_COOKING][1]
                plugin._begin(self.player, cake, surface, 1)
                self.ticks(3)
                if full:
                    self.backpack[27] = (385, 1)
                with patch.object(plugin, "_is_burned", return_value=burned):
                    self.ticks(1)
                product = cake.burnt_id if burned else cake.cooked_id
                self.assertEqual(self.backpack[0], (cake.raw_id if full else product, 1))
                self.assertEqual(self.backpack[27], (385 if full else cake.byproduct_id, 1))
                xp = 0 if burned or full else cake.food.xp
                self.assertEqual(self.player.stats[STAT_COOKING][1], before + xp * 100)

    def test_churn_cannot_replace_butter_with_milk_during_short_cycle(self):
        from content.skills.cooking.milk_churning import MilkChurningPlugin

        plugin = MilkChurningPlugin()
        plugin.startup(self.bus, self.server)
        self.backpack[:2] = [(6697, 1), (1927, 1)]
        plugin._begin(self.player, 3, 1)
        self.ticks(1)
        self.backpack[0] = None
        self.ticks(7)
        self.assertEqual(self.backpack[:2], [None, (1927, 1)])
        plugin._begin(self.player, 1, 1)
        self.ticks(8)
        self.assertEqual(self.backpack[:2], [(2130, 1), (1925, 1)])

    def test_cocktail_mix_pour_and_missing_garnish(self):
        from content.skills.cooking.gnome_cocktails import GnomeCocktailPlugin

        plugin = GnomeCocktailPlugin()
        plugin.startup(self.bus, self.server)
        drink = next(rt for rt in plugin._cocktails if rt.cocktail.garnish_at_pour)
        items = [(obj, 1) for obj, qty in drink.ingredient_ids for _ in range(qty)]
        self.backpack[:len(items) + 1] = [(plugin._shaker_id, 1), *items]
        plugin._mix(self.player, drink)
        self.assertEqual(self.backpack[0], (drink.mixed_id, 1))
        self.backpack[1] = (plugin._glass_id, 1)
        self.bus.publish("held_op1", drink.mixed_id, session=self.player)
        self.assertEqual(self.backpack[:2], [(drink.mixed_id, 1), (plugin._glass_id, 1)])
        for i, garnish in enumerate(drink.garnish_ids, 2):
            self.backpack[i] = (garnish, 1)
        self.bus.publish("held_op1", drink.mixed_id, session=self.player)
        self.assertEqual(self.backpack[:2], [(plugin._shaker_id, 1), (drink.poured_id, 1)])

    def test_delayed_leather_rechecks_studs_and_rolls_thread_once(self):
        from content.skills.crafting.crafting import CraftingPlugin
        from content.skills.crafting.crafting_defs import LEATHER_CATEGORIES, LEATHER_ITEMS

        plugin = CraftingPlugin()
        plugin.server = self.server
        self.bus.subscribe_unbound("player_tick", plugin._production_tick)
        self.player.stats[STAT_CRAFTING] = [99, xp_for_level(99) * 100]
        self.backpack[:2] = [(1129, 1), (2370, 1)]
        plugin._start_leather(self.player, LEATHER_ITEMS[2][0], (2, LEATHER_CATEGORIES[2], ()), 1)
        self.ticks(3)
        self.backpack[1] = None
        self.ticks(1)
        self.assertEqual(self.backpack[0], (1129, 1))
        item = LEATHER_ITEMS[0][0]
        for roll in (0, 1):
            with self.subTest(roll=roll):
                self.backpack[:3] = [(item.material, 1), (1733, 1), (1734, 2)]
                with patch.object(plugin.rng, "randint", return_value=roll) as rng:
                    plugin._start_leather(self.player, item, (0, LEATHER_CATEGORIES[0], ()), 1)
                    self.ticks(4)
                    rng.assert_called_once_with(0, 5)
                self.assertEqual(self.backpack[:3], [(item.product, 1), (1733, 1), (1734, 1 + roll)])

    def test_chemistry_last_charge_only_spent_after_successful_exchange(self):
        from api.combat.combat_weapon.combat_equipment import WEARPOS_FRONT
        from content.skills.herblore.herblore import HerblorePlugin
        from content.skills.herblore.herblore_defs import FINISHED_POTIONS

        plugin = HerblorePlugin()
        plugin.server = self.server
        self.player.stats[plugin.STAT] = [99, xp_for_level(99) * 100]
        self.player.varps.set_varbit(plugin._CHEM_VARBIT, 1)
        self.worn[WEARPOS_FRONT] = (21163, 1)
        self.backpack[:2] = [(91, 1), (221, 1)]
        with patch.object(plugin.rng, "randint", return_value=1):
            with patch("engine.game.inv.inv_plan_exchange", return_value=None):
                plugin._begin_finished(self.player, FINISHED_POTIONS[0], 1)
            self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 1)
            self.assertEqual(self.worn[WEARPOS_FRONT], (21163, 1))
            self.assertEqual(self.backpack[:2], [(91, 1), (221, 1)])
            plugin._begin_finished(self.player, FINISHED_POTIONS[0], 1)
        self.assertEqual(self.backpack[:2], [(2428, 1), None])
        self.assertIsNone(self.worn[WEARPOS_FRONT])
        self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 0)

    def test_recipe_steps_require_all_materials_and_commit_once(self):
        from content.skills.crafting import crafting_defs as craft
        from content.skills.crafting.crafting import CraftingPlugin
        from content.skills.herblore import herblore_defs as herbs
        from content.skills.herblore.herblore import HerblorePlugin

        crafting = CraftingPlugin()
        herblore = HerblorePlugin()
        crafting.server = herblore.server = self.server
        for stat in (STAT_CRAFTING, herblore.STAT):
            self.player.stats[stat] = [99, xp_for_level(99) * 100]
        for step, recipe, inputs, product in (
            (crafting._glass_step, craft.GLASS_ITEMS[0], [(1785, 1), (1775, 1)], 1919),
            (crafting._pottery_shape_step, craft.POTTERY_SHAPES[0], [(1761, 1)], 1787),
            (crafting._pottery_fire_step, craft.POTTERY_FIRES[0], [(1787, 1)], 1931),
            (crafting._spin_step, craft.SPIN_ITEMS[0], [(1737, 1)], 1759),
            (crafting._weave_step, craft.WEAVE_ITEMS[0], [(5933, 1)] * 6, 5376),
            (crafting._lshield_step, craft.LEATHER_SHIELDS[0],
             [(2347, 1), (22251, 1), (1743, 1), (1743, 1), (4819, 15)], 22269),
            (herblore._clean_step, herbs.CLEANING_HERBS[0], [(199, 1)], 249),
            (herblore._unf_step, herbs.UNF_POTIONS[0], [(249, 1), (227, 1)], 91),
            (herblore._complex_step, herbs.COMPLEX_POTIONS[0],
             [(269, 1), (2436, 1), (2440, 1), (2442, 1)], 12695),
        ):
            with self.subTest(step=step.__name__), patch("engine.game.inv.inv_send") as send:
                self.backpack.clear()
                self.backpack[:len(inputs) - 1] = inputs[:-1]
                before = self.backpack[:]
                self.assertFalse(step(self.player, recipe))
                self.assertEqual(self.backpack[:], before)
                send.assert_not_called()
                self.backpack[len(inputs) - 1] = inputs[-1]
                self.assertTrue(step(self.player, recipe))
                self.assertEqual(inv_count(self.backpack, product), 1)
                send.assert_called_once_with(self.player, self.backpack)

    def test_movement_stops_squeezing_but_preserves_fermentation(self):
        self.mix()
        self.backpack[4], self.backpack[0] = self.backpack[0], None
        self.use(1987, 1937)
        self.ticks(1)
        self.player.cur_x += 1
        self.ticks(19)
        self.assertEqual(self.backpack[:3], [(1987, 1), (1937, 1), (1993, 1)])
        self.assertIsNone(self.player.wine_task)
