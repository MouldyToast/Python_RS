from engine.world import current_world
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.bank import bank_storage, bank_transactions
from api.combat.combat_commons.types import CombatState
from api.combat.death.player_death import player_death
from api.config import refs
from api.player_output import dialogs
from api.player_output.ui_api import if_close
from engine.packet_handler_registry import PacketHandlerRegistry
from api.inv_plugin.held_op_script import HeldOpScript
from api.parsers import sym_resolve
from api.skills import production_task
from api.stats.stats import STAT_COOKING, STAT_CRAFTING, STAT_PRAYER, init_stats, xp_for_level
from content.skills.prayer.ectofuntus import EctofuntusScript
from content.skills.cooking.cooking_combo import CookingComboPlugin
from content.skills.cooking.wine_creation import ANIM_MAKE_WINE, GFX_MAKE_WINE, WineCreationPlugin
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import INV_BANK, ExchangePlan, ExchangeResult, _get_inv, get_inv, inv_count
from engine.game.player_queue import delay, process_queues, process_timers
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from net import client_encoders
from net.player_info import PlayerInfoState
from net.state_codecs import encode_inv_full, encode_inv_partial
from tests.bank_fixture import BankTestCase


class RecipeTests(BankTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("engine.game.inv._STACKABLE", None))
        self.server.combat_system = SimpleNamespace(inv_comp=(149, 0))
        HeldOpScript().startup(self.bus, self.server)
        self.server.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda opcode: False), self.bus, None, None,
                                         packet_registry=self.server.packet_registry)
        self.player.player_info_state = PlayerInfoState(1)
        self.player.combat = CombatState()
        self.player.stats = init_stats()
        self.player.stats[STAT_COOKING] = [99, xp_for_level(99) * 100]
        self.wine = WineCreationPlugin()
        self.wine.startup(self.bus, self.server)

    def use(self, first, second, first_count=1, second_count=1):
        self.backpack[:2] = [(first, first_count), (second, second_count)]
        (opcode, _), payload = client_encoders.if_buttont(149 << 16, 0, 1, first, second)
        self.inputs._handle_client_packet(self.player, opcode, payload)

    def ticks(self, count):
        for _ in range(count):
            process_queues(self.player)
            self.bus.publish_unbound("player_tick", session=self.player)
            process_timers(self.player)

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

    def test_ground_pickup_restarts_fermentation_after_a_successful_take(self):
        self.mix()
        self.ticks(19)
        self.addCleanup(current_world().zone_updates.clear_pending)
        registry = self.server.ground_objs = GroundObjRegistry()
        x, z = self.player.cur_x, self.player.cur_z
        self.player.prev_x, self.player.prev_z = x, z
        registry.add(1995, 1, x, z)
        dispatcher = InteractionDispatcher(self.server.entity_defs, None, ground_objs=registry)
        dispatcher.bus = self.bus
        (opcode, _), payload = client_encoders.opobj(3, 1995, x, z)
        self.assertTrue(dispatcher.handle(self.player, opcode, payload))
        process_interaction(self.player, None, self.bus, 21)
        self.assertEqual(inv_count(self.backpack, 1995), 2)
        self.ticks(19)
        self.assertEqual(inv_count(self.backpack, 1995), 2)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 1993), 2)

    def test_walk_cancels_supplies_setup_but_keeps_wine_due_same_tick(self):
        from content.interfaces.tournament_supplies import tournament_supplies as supplies
        from net.protocol_defs_r243 import ClientProt

        self.mix()
        self.ticks(18)
        self.server._tournament_supplies_items = [385]
        supplies.open_supplies(self.player, self.server)
        self.ticks(1)
        self.inputs._handle_client_packet(self.player, ClientProt.MOVE_GAMECLICK[0],
                                          bytes.fromhex("0c 84 00 0c 80"))
        self.ticks(1)
        self.assertEqual(self.player.target_x, 3204)
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertIsNone(self.player.main_modal_data)
        self.assertEqual(self.backpack[0], (1993, 1))

    def test_logout_on_expiry_cancels_wine_before_save_and_event_dispatch(self):
        self.mix()
        self.ticks(19)
        process_queues(self.player)
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
        process_timers(self.player)
        self.assertEqual(self.backpack[0], (1995, 1))

    def test_saved_wine_waits_for_a_new_batch_and_pays_once_after_reconnect(self):
        self.mix()
        self.ticks(19)
        self.bank[0], self.backpack[0] = self.backpack[0], None
        old = self.player
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(old)
        self.player, self.output = self.new_player(old.username)
        self.player.combat = CombatState()
        self.player.player_info_state = PlayerInfoState(1)
        self.player.stats = init_stats()
        self.player.stats[STAT_COOKING] = old.stats[STAT_COOKING].copy()
        self.backpack = _get_inv(self.player)
        self.bank = get_inv(self.player, INV_BANK)
        self.bank[0] = get_inv(old, INV_BANK)[0]
        self.bus.publish_unbound("session_engine_login", session=self.player)
        self.ticks(20)
        self.assertEqual(self.bank[0], (1995, 1))
        self.mix()
        delay(self.player, 50)
        with patch("content.skills.cooking.wine_creation.stat_advance") as award:
            self.ticks(19)
            award.assert_not_called()
            self.ticks(1)
            self.assertEqual(inv_count(self.bank, 1993), 1)
            self.assertEqual(inv_count(self.backpack, 1993), 1)
            self.ticks(20)
            award.assert_called_once_with(self.player, STAT_COOKING, 400)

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

    def test_wine_uses_each_no_fail_level_and_rolls_at_expiry(self):
        for grapes, threshold, product in ((1987, 68, 1993), (20749, 75, 245)):
            for level in (threshold - 1, threshold):
                with self.subTest(grapes=grapes, level=level):
                    self.player.stats[STAT_COOKING][0] = 99
                    self.mix(grapes)
                    self.ticks(19)
                    self.player.stats[STAT_COOKING][0] = level
                    xp = self.player.stats[STAT_COOKING][1]
                    with (patch.object(self.wine.rng, "random", return_value=0.99) as roll,
                          patch("content.skills.cooking.wine_creation.mes") as message):
                        self.ticks(2)
                    if level == threshold:
                        roll.assert_not_called()
                        message.assert_not_called()
                        self.assertEqual(self.backpack[0], (product, 1))
                        self.assertEqual(self.player.stats[STAT_COOKING][1], xp + 20000)
                    else:
                        roll.assert_called_once_with()
                        message.assert_called_once_with(self.player, "The wine has turned bad.")
                        self.assertEqual(self.backpack[0], (1991, 1))
                        self.assertEqual(self.player.stats[STAT_COOKING][1], xp)

    def test_wine_rounds_xp_once_for_both_containers_then_reports_bad_wine_once(self):
        from api.skills import skill_xp

        self.mix()
        self.backpack[1] = (1995, 1)
        self.bank[0] = (1995, 2)
        self.player.stats[STAT_COOKING][0] = 35
        xp = self.player.stats[STAT_COOKING][1]
        # At level 35 the success threshold is 122/256. Each success
        # contributes 20000.4 centi-XP, so rounding twice loses one unit.
        with (patch.object(self.wine.rng, "random", side_effect=[0.47, 0.48] * 2),
              patch.object(skill_xp, "XP_RATE", 1.00002),
              patch("content.skills.cooking.wine_creation.mes") as message):
            self.ticks(40)
        for inv in (self.backpack, self.bank):
            self.assertEqual(inv_count(inv, 1995), 0)
            self.assertEqual(inv_count(inv, 1993), 1)
            self.assertEqual(inv_count(inv, 1991), 1)
        self.assertEqual(self.player.stats[STAT_COOKING][1] - xp, 40001)
        message.assert_called_once_with(self.player, "The wine has turned bad.")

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
        with (patch("engine.game.inv.inv_send") as send,
              patch("content.skills.cooking.wine_creation.mes") as message):
            self.ticks(20)
            self.assertEqual(send.call_count, 1)
            message.assert_not_called()
        self.assertEqual(self.bank[:2], [(1995, 2), (995, 1)])
        self.assertEqual(self.backpack[0], (1993, 1))
        self.assertEqual(self.player.stats[STAT_COOKING][1], (xp_for_level(35) + 200) * 100)
        self.bank[1] = (self.server.entity_defs.objs_by_sym["placeholder_jug_wine"].id, 0)
        self.backpack[4], self.backpack[0] = self.backpack[0], None
        self.mix()
        self.assertNotIn(INV_BANK, self.player.inv_transmitted)
        with patch("engine.game.inv.inv_send") as send:
            self.ticks(40)
            send.assert_called_once_with(self.player, self.backpack)
        self.assertEqual(self.bank[:2], [(1991, 1), (1993, 1)])
        self.output.clear()
        self.open()
        self.assertIn(encode_inv_full(INV_BANK, self.bank)[:2], self.output)
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)
        self.assertEqual(self.player.stats[STAT_COOKING][1], (xp_for_level(35) + 400) * 100)

    def test_fermentation_refreshes_the_open_bank(self):
        self.mix()
        self.assertTrue(bank_transactions.deposit(self.player, self.server, 0, 1).refresh_both)
        self.open()
        self.output.clear()
        self.ticks(20)
        self.assertEqual(self.bank[0], (1993, 1))
        self.assertIn(encode_inv_partial(INV_BANK, self.bank, [0])[:2], self.output)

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

    def start_cooking(self):
        from api.skills.skill_registry import SkillRegistry
        from api.skills.skill_xp import InvisibleLevels
        from content.skills.cooking.cooking import CookingPlugin

        self.enterContext(patch.object(current_world(), "invisible_levels", InvisibleLevels()))
        self.server.skill_registry = SkillRegistry()
        plugin = CookingPlugin()
        plugin.startup(self.bus, self.server)
        return plugin

    def test_fire_cook_burn_counts_once_then_success_commits_before_xp(self):
        from api.skills.skill_xp import stat_advance
        from engine.interact.interaction_ops import resolve_op

        plugin = self.start_cooking()
        fire = sym_resolve.resolve_sym("loc", "fire_cook")
        burnt = sym_resolve.resolve_sym("obj", "burnt_shrimp")
        self.backpack[:2] = [(317, 1), (317, 1)]
        before = self.player.stats[STAT_COOKING][1]
        event, key = resolve_op(self.bus, "loc", 1, fire, "Cook")
        self.assertTrue(self.bus.publish(event, key, session=self.player, info={"id": fire}))
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.reply(2)
        awards = []

        def award(player, stat, xp):
            awards.append((stat, xp, self.backpack[:2]))
            return stat_advance(player, stat, xp)

        with (patch.object(plugin, "_is_burned", side_effect=[True, False]),
              patch("api.skills.skilling_products.stat_advance", side_effect=award)):
            self.ticks(3)
            self.assertEqual(self.backpack[:2], [(317, 1), (317, 1)])
            self.ticks(1)
            self.assertEqual(self.backpack[:2], [(burnt, 1), (317, 1)])
            self.assertEqual(awards, [])
            self.ticks(4)
        self.assertEqual(awards, [(STAT_COOKING, 30, [(burnt, 1), (315, 1)])])
        self.assertEqual(self.player.stats[STAT_COOKING][1], before + 3000)
        self.assertIsNone(self.player.cooking_task)

    def test_one_karambwan_still_requires_choice_and_pays_selected_recipe(self):
        self.start_cooking()
        raw = sym_resolve.resolve_sym("obj", "tbwt_raw_karambwan")
        rushed = sym_resolve.resolve_sym("obj", "tbwt_poorly_cooked_karambwan")
        before = self.player.stats[STAT_COOKING][1]
        self.backpack[0] = (raw, 1)
        self.use_on_loc(0, sym_resolve.resolve_sym("loc", "range"))
        self.assertEqual(self.player.pending_skill_menu.options[1].item_id, rushed)
        self.close_modal()
        self.reply(1, slot=1)
        self.ticks(4)
        self.assertEqual(self.backpack[0], (raw, 1))
        self.use_on_loc(0, sym_resolve.resolve_sym("loc", "range"))
        self.reply(1, slot=1)
        self.ticks(4)
        self.assertEqual(self.backpack[0], (rushed, 1))
        self.assertEqual(self.player.stats[STAT_COOKING][1], before + 8000)
        self.assertIsNone(self.player.cooking_task)

    def test_single_food_stops_before_roll_on_loss_drain_or_walk(self):
        plugin = self.start_cooking()
        before = self.player.stats[STAT_COOKING][1]
        for failure in ("missing", "drain", "walk"):
            with self.subTest(failure=failure), patch.object(plugin, "_is_burned") as roll:
                self.player.stats[STAT_COOKING][0] = 99
                self.backpack[0] = (377, 1)
                self.use_on_loc(0, sym_resolve.resolve_sym("loc", "fire"))
                self.ticks(3)
                self.assertIsNotNone(self.player.cooking_task)
                if failure == "missing":
                    self.backpack[0] = (317, 1)
                elif failure == "drain":
                    self.player.stats[STAT_COOKING][0] = 1
                else:
                    self.walk_click()
                inventory = self.backpack[:]
                self.ticks(2)
                roll.assert_not_called()
                self.assertIsNone(self.player.cooking_task)
                self.assertEqual(self.backpack[:], inventory)
                self.assertEqual(self.player.stats[STAT_COOKING][1], before)

    def test_cake_returns_tin_on_burn_and_success_or_keeps_everything(self):
        plugin = self.start_cooking()
        cake = next(food for food in plugin._nodes.values() if food.byproduct_id)
        stove = sym_resolve.resolve_sym("loc", "range")
        for burned, full in [(False, True), (True, True), (True, False), (False, False)]:
            with self.subTest(burned=burned, full=full):
                self.backpack[:] = [(cake.raw_id, 1)] * 2 + [(385, 1)] * 25 + [None]
                before = self.player.stats[STAT_COOKING][1]
                self.use_on_loc(0, stove)
                self.reply(1)
                self.ticks(3)
                if full:
                    self.backpack[27] = (385, 1)
                with patch.object(plugin, "_is_burned", return_value=burned):
                    self.ticks(1)
                self.assertIsNone(self.player.cooking_task)
                product = cake.burnt_id if burned else cake.cooked_id
                self.assertEqual(self.backpack[0], (cake.raw_id if full else product, 1))
                self.assertEqual(self.backpack[1], (cake.raw_id, 1))
                self.assertEqual(self.backpack[27], (385 if full else cake.byproduct_id, 1))
                xp = 0 if burned or full else cake.food.xp
                self.assertEqual(self.player.stats[STAT_COOKING][1], before + xp * 100)

    def test_churn_routes_pay_only_the_difference_after_both_outputs_fit(self):
        from api.skills.skill_xp import stat_advance
        from content.skills.cooking.milk_churning import MilkChurningPlugin

        MilkChurningPlugin().startup(self.bus, self.server)
        for loc, source, slot, product, ticks, xp in (
            (11695, 1927, 0, 2130, 8, 18),
            (11696, 1927, 1, 6697, 16, 41),
            (25720, 1927, 2, 1985, 25, 64),
            (35937, 2130, 1, 6697, 8, 23),
            (11695, 2130, 2, 1985, 16, 46),
            (11696, 6697, 2, 1985, 8, 23),
        ):
            with self.subTest(source=source, product=product):
                self.backpack[:] = [(source, 1)] + [(385, 1)] * 27
                expected = [(product, 1)] + [(385, 1)] * 27
                if source == 1927:
                    self.backpack[27] = None
                    expected[27] = (1925, 1)
                before = self.player.stats[STAT_COOKING][1]
                self.assertTrue(self.bus.publish("loc_op1", loc, session=self.player))
                self.reply(1, slot=slot)
                self.ticks(ticks - 1)
                self.assertEqual(self.backpack[0], (source, 1))
                self.assertEqual(self.player.stats[STAT_COOKING][1], before)
                awards = []

                def award(player, stat, amount):
                    awards.append((stat, amount, self.backpack[:]))
                    return stat_advance(player, stat, amount)

                with patch("api.skills.skilling_products.stat_advance", side_effect=award):
                    self.ticks(1)
                self.assertEqual(awards, [(STAT_COOKING, xp, expected)])
                self.assertEqual(self.player.stats[STAT_COOKING][1], before + xp * 100)
                self.assertIsNone(self.player.churn_task)

    def test_churn_rechecks_level_and_bucket_space_without_switching_source(self):
        from content.skills.cooking.milk_churning import MilkChurningPlugin

        MilkChurningPlugin().startup(self.bus, self.server)
        before = self.player.stats[STAT_COOKING][1]
        for failure in ("level at selection", "level at payment", "bucket space"):
            with self.subTest(failure=failure):
                self.backpack[:] = [(1927, 1)] + [(385, 1)] * 26 + [None]
                self.player.stats[STAT_COOKING][0] = 47 if failure == "level at selection" else 48
                self.bus.publish("loc_op1", 11695, session=self.player)
                self.reply(2, slot=2)
                if failure == "level at selection":
                    self.assertIsNone(getattr(self.player, "churn_task", None))
                else:
                    self.ticks(24)
                    self.assertIsNotNone(self.player.churn_task)
                    if failure == "level at payment":
                        self.player.stats[STAT_COOKING][0] = 47
                    else:
                        self.backpack[27] = (6697, 1)
                inventory = self.backpack[:]
                self.ticks(30)
                self.assertIsNone(getattr(self.player, "churn_task", None))
                self.assertEqual(self.backpack[:], inventory)
                self.assertEqual(self.player.stats[STAT_COOKING][1], before)

    def test_churn_uses_live_source_when_cycle_begins(self):
        from content.skills.cooking.milk_churning import MilkChurningPlugin

        MilkChurningPlugin().startup(self.bus, self.server)
        self.backpack[0] = (1927, 1)
        before = self.player.stats[STAT_COOKING][1]
        self.bus.publish("loc_op1", 11695, session=self.player)
        self.reply(1, slot=2)
        self.backpack[1] = (6697, 1)
        self.ticks(8)
        self.assertEqual(self.backpack[:2], [(1927, 1), (1985, 1)])
        self.assertEqual(self.player.stats[STAT_COOKING][1], before + 2300)
        self.assertIsNone(self.player.churn_task)

    def test_churn_cannot_replace_butter_with_milk_during_short_cycle(self):
        from content.skills.cooking.milk_churning import MilkChurningPlugin

        plugin = MilkChurningPlugin()
        plugin.startup(self.bus, self.server)
        self.backpack[:2] = [(6697, 1), (1927, 1)]
        plugin._begin_churning(self.player, 3, 1)
        self.ticks(1)
        self.backpack[0] = None
        self.ticks(7)
        self.assertEqual(self.backpack[:2], [None, (1927, 1)])
        plugin._begin_churning(self.player, 1, 1)
        self.ticks(8)
        self.assertEqual(self.backpack[:2], [(2130, 1), (1925, 1)])

    def test_cocktail_mix_pour_and_missing_garnish(self):
        from content.skills.cooking.gnome_cocktails import GnomeCocktailPlugin

        plugin = GnomeCocktailPlugin()
        plugin.startup(self.bus, self.server)
        drink = next(drink for drink in plugin._cocktails if drink.cocktail.garnish_at_pour)
        items = [(obj, 1) for obj, qty in drink.ingredient_ids for _ in range(qty)]
        before = self.player.stats[STAT_COOKING][1]
        self.backpack[:len(items) + 1] = [(plugin._shaker_id, 1), *items]
        self.bus.publish("held_op1", plugin._shaker_id, session=self.player)
        self.reply(0, slot=plugin._cocktails.index(drink))
        self.assertEqual(self.backpack[0], (drink.mixed_id, 1))
        self.backpack[1] = (plugin._glass_id, 1)
        self.bus.publish("held_op1", drink.mixed_id, session=self.player)
        self.assertEqual(self.backpack[:2], [(drink.mixed_id, 1), (plugin._glass_id, 1)])
        self.assertEqual(self.player.stats[STAT_COOKING][1], before + 900)
        for i, garnish in enumerate(drink.garnish_ids, 2):
            self.backpack[i] = (garnish, 1)
        self.bus.publish("held_op1", drink.mixed_id, session=self.player)
        self.assertEqual(self.backpack[:2], [(plugin._shaker_id, 1), (drink.poured_id, 1)])
        self.assertEqual(self.player.stats[STAT_COOKING][1], before + 5900)

    def test_cocktail_mix_cancel_and_full_pour_keep_inputs_and_xp(self):
        from content.skills.cooking.gnome_cocktails import GnomeCocktailPlugin

        plugin = GnomeCocktailPlugin()
        plugin.startup(self.bus, self.server)
        before = self.player.stats[STAT_COOKING][1]
        drink = plugin._cocktails[0]
        items = [(plugin._shaker_id, 1), *drink.ingredient_ids]
        self.backpack[:len(items)] = items
        self.bus.publish("held_op1", plugin._shaker_id, session=self.player)
        self.close_modal()
        self.reply(1)
        self.assertEqual(self.backpack[:len(items)], items)
        # Stacked inputs leave only one slot for the drink and returned shaker.
        full = [(drink.mixed_id, 1), (plugin._glass_id, 2), (drink.garnish_ids[0], 2)] + [(385, 1)] * 25
        self.backpack[:] = full
        with patch("api.player_output.ui_api._message") as message:
            self.bus.publish("held_op1", drink.mixed_id, session=self.player)
            message.assert_called_once_with(self.player, "You don't have enough inventory space.")
        self.assertEqual(self.backpack[:], full)
        self.assertEqual(self.player.stats[STAT_COOKING][1], before)

    def test_cocktail_garnish_returns_shaker_before_or_after_zero_xp_heat(self):
        from content.skills.cooking.cooking import CookingPlugin
        from content.skills.cooking.gnome_cocktails import GnomeCocktailPlugin

        plugin = GnomeCocktailPlugin()
        plugin.startup(self.bus, self.server)
        cooking = CookingPlugin()
        cooking.server = self.server
        foods = cooking._resolve_nodes(self.server)
        surface = next(s for s in cooking._surfaces.values() if s.kind == "range")
        production_task.bind(self.bus, "cooking_task")

        def heat(raw, cooked):
            cooking._begin_cooking(self.player, foods[raw], surface, 1)
            self.ticks(3)
            self.assertEqual(self.backpack[0], (raw, 1))
            self.ticks(1)
            self.assertEqual(self.backpack[0], (cooked, 1))

        for mixed, poured, source, result, xp in ((9574, 9575, 9575, 9576, 160),
                                                  (9571, 9572, 9573, 9518, 170)):
            with self.subTest(mixed=mixed):
                self.backpack.clear()
                before = self.player.stats[STAT_COOKING][1]
                drink = next(d for d in plugin._cocktails if d.mixed_id == mixed)
                self.backpack[0] = (mixed, 1)
                self.bus.publish("held_op1", mixed, session=self.player)
                self.assertEqual(self.backpack[0], (mixed, 1))
                self.backpack[1] = (plugin._glass_id, 1)
                self.bus.publish("held_op1", mixed, session=self.player)
                self.assertEqual(self.backpack[:2], [(poured, 1), None])
                if poured != source:
                    heat(poured, source)
                self.assertEqual(self.player.stats[STAT_COOKING][1], before)
                self.backpack[1:3] = [(item, 1) for item in drink.garnish_ids]
                self.bus.publish("held_op1", source, session=self.player)
                self.assertEqual(self.backpack[:3], [(result, 1), (plugin._shaker_id, 1), None])
                self.assertEqual(self.player.stats[STAT_COOKING][1], before + xp * 100)
                if result != drink.button_id:
                    heat(result, drink.button_id)
                self.assertEqual(self.player.stats[STAT_COOKING][1], before + xp * 100)

    def test_delayed_leather_rechecks_studs_and_rolls_thread_once(self):
        plugin = self.start_crafting()
        self.use(1129, 2370)
        self.reply(1)
        self.ticks(3)
        self.backpack[1] = None
        self.ticks(1)
        self.assertEqual(self.backpack[0], (1129, 1))
        self.assertIsNone(self.player.crafting_task)
        for roll in (0, 1):
            with self.subTest(roll=roll):
                self.backpack[2] = (1734, 2)
                with patch.object(plugin.rng, "randint", return_value=roll) as rng:
                    self.use(1741, 1733)
                    self.reply(1)
                    self.ticks(4)
                    rng.assert_called_once_with(0, 5)
                self.assertEqual(self.backpack[:3], [(1059, 1), (1733, 1), (1734, 1 + roll)])

    def test_leather_partner_is_paid_once_or_retained_as_a_tool(self):
        plugin = self.start_crafting()
        with patch.object(plugin.rng, "randint") as roll:
            for partner, material, slot, product, xp in (
                (10113, 1063, 0, 10077, 600), (10113, 2491, 4, 10085, 600),
                (2370, 1095, 1, 1097, 4200), (1755, 7536, 1, 7537, 3250),
            ):
                with self.subTest(product=product):
                    before = self.player.stats[STAT_CRAFTING][1]
                    self.use(partner, material)
                    self.reply(1, slot)
                    self.ticks(3)
                    self.assertEqual(self.backpack[:2], [(partner, 1), (material, 1)])
                    self.ticks(1)
                    self.assertEqual(inv_count(self.backpack, partner), int(partner == 1755))
                    self.assertEqual(inv_count(self.backpack, product), 1)
                    self.assertEqual(inv_count(self.backpack, material), 0)
                    self.assertEqual(self.player.stats[STAT_CRAFTING][1], before + xp)
                    self.assertIsNone(self.player.crafting_task)
            roll.assert_not_called()

    def test_leather_rechecks_before_start_and_before_rolling(self):
        plugin = self.start_crafting()
        before = self.player.stats[STAT_CRAFTING][1]
        with patch.object(plugin.rng, "randint") as roll:
            for lost in (0, 1, 2):
                for delayed in (False, True):
                    with self.subTest(lost=lost, delayed=delayed):
                        self.backpack[2] = (1734, 1)
                        self.use(1733, 1741)
                        if delayed:
                            self.reply(1)
                            self.ticks(3)
                        self.backpack[lost] = None
                        unchanged = list(self.backpack)
                        if delayed:
                            self.ticks(1)
                        else:
                            self.reply(1)
                        self.assertIsNone(getattr(self.player, "crafting_task", None))
                        self.assertEqual(list(self.backpack), unchanged)
            roll.assert_not_called()
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before)

    def test_leather_refused_output_keeps_thread_and_material(self):
        plugin = self.start_crafting()
        before = self.player.stats[STAT_CRAFTING][1]
        self.backpack[2] = (1734, 2)
        self.use(1733, 1741)
        self.reply(2)
        unchanged = list(self.backpack)
        with (patch.object(plugin.rng, "randint", return_value=0) as roll,
              patch("engine.game.inv.inv_add", return_value=0) as add):
            self.ticks(4)
            add.assert_called_once()
            roll.assert_called_once_with(0, 5)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(list(self.backpack), unchanged)
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before)

    def test_leather_last_thread_stops_repeat_before_next_animation(self):
        plugin = self.start_crafting()
        self.backpack[2:4] = [(1734, 1), (1741, 1)]
        self.use(1733, 1741)
        self.reply(2)
        with (patch.object(plugin.rng, "randint", return_value=0) as roll,
              patch("api.player_output.output._play_player_anim") as animate):
            self.ticks(5)
            animate.assert_called_once()
            roll.assert_called_once_with(0, 5)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(self.backpack[:4], [(1733, 1), (1059, 1), None, (1741, 1)])

    def test_replacing_leather_run_pays_only_selected_product(self):
        plugin = self.start_crafting()
        self.backpack[2] = (1734, 1)
        self.use(1741, 1733)
        self.reply(1)
        with patch.object(plugin.rng, "randint", return_value=1) as roll:
            self.ticks(3)
            self.use(1741, 1733)
            self.reply(1, slot=1)
            self.ticks(4)
            roll.assert_called_once_with(0, 5)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(self.backpack[:3], [(1061, 1), (1733, 1), (1734, 1)])

    def test_leather_interrupted_repeat_keeps_first_product_only(self):
        plugin = self.start_crafting()
        before = self.player.stats[STAT_CRAFTING][1]
        self.backpack[2:4] = [(1734, 1), (1741, 1)]
        self.use(1733, 1741)
        self.reply(2)
        with patch.object(plugin.rng, "randint", return_value=1) as roll:
            self.ticks(7)
            self.assertIsNotNone(self.player.crafting_task)
            self.player.cur_x += 1
            self.ticks(2)
            roll.assert_called_once_with(0, 5)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(self.backpack[:4], [(1733, 1), (1059, 1), (1734, 1), (1741, 1)])
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before + 1380)

    def wear_chemistry(self, charges):
        from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_FRONT
        from api.inv_plugin.combat_equipment_ops import EquipCtx
        from content.skills.herblore.herblore import HerblorePlugin

        plugin = HerblorePlugin()
        plugin.startup(self.bus, self.server)
        self.server.combat_system.equip_ctx = EquipCtx(
            EquipmentDefs(self.server.entity_defs), self.server, None, None, None)
        self.player.stats[plugin.STAT] = [99, xp_for_level(99) * 100]
        self.player.varps.set_varbit(plugin._CHEM_VARBIT, charges)
        self.worn[WEARPOS_FRONT] = (21163, 1)
        self.player.player_info_state.worn_objs[WEARPOS_FRONT] = 21163
        return plugin

    def test_chemistry_last_charge_only_spent_after_successful_exchange(self):
        from api.combat.combat_weapon.combat_equipment import WEARPOS_FRONT
        from api.skills import skill_xp

        plugin = self.wear_chemistry(1)
        xp = self.player.stats[plugin.STAT][1]
        events = []
        add_xp = skill_xp._add_xp

        def award(player, stat, amount):
            events.append(("xp", self.backpack[0], self.worn[WEARPOS_FRONT]))
            add_xp(player, stat, amount)

        def message(player, text):
            events.append((text, player.stats[plugin.STAT][1] - xp, self.worn[WEARPOS_FRONT]))

        with (patch.object(plugin.rng, "randint", return_value=1),
              patch.object(skill_xp, "_add_xp", side_effect=award),
              patch("content.skills.herblore.herblore.mes", side_effect=message)):
            refused = ExchangePlan(ExchangeResult.NO_SPACE, None)
            with patch("engine.game.inv.inv_plan_exchange", return_value=refused):
                self.use(91, 221)
            self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 1)
            self.assertEqual(self.worn[WEARPOS_FRONT], (21163, 1))
            self.assertEqual(self.backpack[:2], [(91, 1), (221, 1)])
            self.assertEqual(events, [])
            self.assertIsNone(self.player.herblore_task)
            self.use(91, 221)
        self.assertEqual(self.backpack[:2], [(2428, 1), None])
        self.assertIsNone(self.worn[WEARPOS_FRONT])
        self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 0)
        self.assertIsNone(self.player.player_info_state.worn_objs[WEARPOS_FRONT])
        self.assertEqual(events, [
            ("xp", (2428, 1), (21163, 1)),
            ("You mix the eye of newt into your potion.", 2500, None),
            ("Your amulet of chemistry crumbles away.", 2500, None),
        ])

    def test_chemistry_fresh_amulet_only_spends_on_bonus_at_repeat_tick(self):
        plugin = self.wear_chemistry(0)
        xp = self.player.stats[plugin.STAT][1]
        self.backpack[2:6] = [(91, 1), (221, 1)] * 2
        self.use(221, 91)
        with patch.object(plugin.rng, "randint", side_effect=[2, 1]) as roll:
            self.reply(3)
            self.ticks(3)
            self.assertEqual(inv_count(self.backpack, 121), 1)
            self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 0)
            self.ticks(1)
            self.assertEqual(inv_count(self.backpack, 2428), 1)
            self.walk_click()
            self.ticks(4)
            self.assertEqual(roll.call_count, 2)
        self.assertIsNone(self.player.herblore_task)
        self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 4)
        self.assertEqual(self.player.stats[plugin.STAT][1] - xp, 5000)
        self.assertEqual(inv_count(self.backpack, 91), 1)

    def test_chemistry_repeat_after_crumble_makes_an_ordinary_potion(self):
        plugin = self.wear_chemistry(1)
        self.backpack[2:4] = [(91, 1), (221, 1)]
        self.use(91, 221)
        with patch.object(plugin.rng, "randint", return_value=1) as roll:
            self.reply(2)
            self.assertEqual(inv_count(self.backpack, 2428), 1)
            self.ticks(4)
            self.assertEqual(inv_count(self.backpack, 121), 1)
            roll.assert_called_once_with(1, 20)
        self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 0)
        self.assertIsNone(self.player.herblore_task)

    def test_chemistry_skips_ineligible_output_and_expired_boost(self):
        plugin = self.wear_chemistry(2)
        with patch.object(plugin.rng, "randint", return_value=2) as roll:
            self.use(105, 241)
            self.assertEqual(inv_count(self.backpack, 187), 1)
            roll.assert_not_called()
            self.backpack[2:4] = [(91, 1), (221, 1)]
            self.use(91, 221)
            self.reply(2)
            self.player.stats[plugin.STAT][0] = 2
            self.ticks(4)
            roll.assert_called_once_with(1, 20)
        self.assertIsNone(self.player.herblore_task)
        self.assertEqual(inv_count(self.backpack, 121), 1)
        self.assertEqual(self.player.varps.get_varbit(plugin._CHEM_VARBIT), 2)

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
            (crafting._leather_shield_step, craft.LEATHER_SHIELDS[0],
             [(2347, 1), (22251, 1), (1743, 1), (1743, 1), (4819, 15)], 22269),
            (herblore._clean_step, herbs.CLEANING_HERBS[0], [(199, 1)], 249),
            (herblore._unfinished_potion_step, herbs.UNF_POTIONS[0], [(249, 1), (227, 1)], 91),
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

    def test_product_result_distinguishes_missing_input_from_a_refused_second_output(self):
        from api.skills.skilling_products import award_skilling_product

        def award():
            return award_skilling_product(self.player, self.server, STAT_COOKING, 1,
                                          [(1987, 1), (1987, 1)], [(1935, 1), (2283, 1)])

        self.backpack[:] = [(1987, 1), None] + [(385, 1)] * 26
        with (patch("engine.game.inv.inv_send") as send,
              patch("api.skills.skilling_products.stat_advance") as xp):
            for quantity, result in ((1, ExchangeResult.MISSING_INPUT), (3, ExchangeResult.NO_SPACE)):
                self.backpack[0] = (1987, quantity)
                self.backpack.clear_modified()
                before = self.backpack[:]
                self.assertIs(award(), result)
                self.assertEqual(self.backpack[:], before)
                self.assertFalse(self.backpack.modified)
                send.assert_not_called()
                xp.assert_not_called()
            self.backpack[2] = None
            self.assertIs(award(), ExchangeResult.SUCCESS)
            self.assertEqual(self.backpack[:3], [(1987, 1), (1935, 1), (2283, 1)])
            send.assert_called_once()
            xp.assert_called_once_with(self.player, STAT_COOKING, 1)

    def test_failed_inventory_output_stops_ordinary_production_after_one_commit(self):
        plugin = self.start_crafting()
        self.backpack[2] = (1625, 1)
        self.use(1625, 1755)
        self.reply(2)
        before = self.player.stats[STAT_CRAFTING][1]
        with (patch.object(plugin, "_gem_success", return_value=True),
              patch("engine.game.inv.inv_send", side_effect=ConnectionError) as send,
              patch("content.skills.crafting.crafting.mes") as message,
              self.assertLogs("rsprox.skills", level="ERROR")):
            self.ticks(2)
        self.ticks(4)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(inv_count(self.backpack, 1625), 1)
        self.assertEqual(inv_count(self.backpack, 1609), 1)
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before)
        send.assert_called_once()
        message.assert_not_called()

    def test_wine_run_cannot_grow_after_open_or_reply(self):
        for first, second, remaining in ((1987, 1937, 2), (1937, 1987, 1)):
            with self.subTest(first=first):
                self.backpack.clear()
                self.backpack[2:4] = [(1987, 1), (1937, 1)]
                self.use(first, second)
                self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
                if remaining == 1:
                    self.backpack[3] = None
                else:
                    self.backpack[4:6] = [(1987, 1), (1937, 1)]
                self.reply(28)
                self.assertEqual(self.player.wine_task.count, remaining)
                self.backpack[3] = (1937, 1)
                self.ticks(4)
                self.assertEqual(inv_count(self.backpack, 1995), remaining)
                self.assertIsNone(self.player.wine_task)

    def test_wine_quantity_packet_and_exact_repeat_ticks(self):
        self.backpack[2:6] = [(1987, 1), (1937, 1)] * 2
        self.use(1987, 1937)
        self.reply(2)
        with (patch("api.player_output.output._play_player_anim") as animate,
              patch("api.player_output.output._send_player_spotanim") as effect):
            for expected, starts in ((0, 1), (1, 1), (2, 2), (2, 2)):
                self.ticks(1)
                self.assertEqual(inv_count(self.backpack, 1995), expected)
                self.assertEqual(animate.call_count, starts)
                self.assertEqual(effect.call_count, starts)
                animate.assert_called_with(self.player, self.player.combat, ANIM_MAKE_WINE, prio=0)
                effect.assert_called_with(self.player, GFX_MAKE_WINE)
        self.assertIsNone(self.player.wine_task)

    def test_death_stops_production_before_the_next_exchange(self):
        self.use(1987, 1937)
        self.ticks(1)
        player_death(self.player, self.player.combat)
        self.assertIsNone(self.player.wine_task)
        self.ticks(1)
        self.assertEqual(self.backpack[:2], [(1987, 1), (1937, 1)])

    def test_floor_change_stops_repeat_but_preserves_fermentation(self):
        self.backpack[2:4] = [(1987, 1), (1937, 1)]
        self.use(1987, 1937)
        self.reply(2)
        self.ticks(2)
        self.assertEqual(inv_count(self.backpack, 1995), 1)
        self.player.cur_level += 1
        self.ticks(1)
        self.assertIsNone(self.player.wine_task)
        self.assertEqual(inv_count(self.backpack, 1987), 1)
        self.assertEqual(inv_count(self.backpack, 1937), 1)
        self.ticks(19)
        self.assertEqual(inv_count(self.backpack, 1993), 1)

    def test_worship_uses_recipe_order_once_per_tick_including_tick_zero(self):
        EctofuntusScript().startup(self.bus, self.server)
        self.backpack[:4] = [(4261, 1), (4256, 1), (4286, 1), (4286, 1)]
        for tick, xp in ((0, 2100), (1, 30900)):
            self.server.tick = tick
            for _ in range(2):
                self.assertTrue(self.bus.publish("loc_op1", 16648, session=self.player))
            self.assertEqual(self.player.stats[STAT_PRAYER][1], xp)
            self.assertEqual(self.player.ecto_tokens, 5 * (tick + 1))
            self.assertEqual(inv_count(self.backpack, 4261), 1 - tick)
            self.assertEqual(inv_count(self.backpack, 4256), 0)
            for empty in (1931, 1925):
                self.assertEqual(inv_count(self.backpack, empty), tick + 1)
        self.bus.publish("npc_op1", 2988, session=self.player)
        self.assertEqual(inv_count(self.backpack, 4278), 10)
        self.assertEqual(self.player.ecto_tokens, 0)

    def test_worship_commits_both_empties_before_animation_xp_and_credit(self):
        from api.skills.skill_xp import stat_advance

        plugin = EctofuntusScript()
        plugin.startup(self.bus, self.server)
        self.server.tick = 1
        self.backpack[:2] = [(4286, 1), (30975, 1)]  # Alan's bonemeal
        self.player.ecto_tokens = 5
        self.player.xp_rate = 2

        def award(player, stat, xp):
            self.assertEqual(self.backpack[:2], [(1931, 1), (1925, 1)])
            animate.assert_called_once_with(player, 1651)
            self.assertEqual(player.ecto_tokens, 5)
            return stat_advance(player, stat, xp)

        with patch.object(plugin, "_play_anim") as animate, \
             patch("content.skills.prayer.ectofuntus.stat_advance", side_effect=award):
            self.bus.publish("loc_op1", 16648, session=self.player)
        self.assertEqual(self.player.stats[STAT_PRAYER][1], 2400)
        self.assertEqual(self.player.ecto_tokens, 10)

    def test_worship_refusal_keeps_inputs_and_credit_until_next_tick(self):
        plugin = EctofuntusScript()
        plugin.startup(self.bus, self.server)
        self.player.ecto_tokens = 5
        for tick, items in enumerate(([(4255, 1)], [(4286, 1), (4268, 1)],
                                      [(4286, 2), (4255, 1)] + [(385, 1)] * 26), 1):
            self.server.tick = tick
            self.backpack.clear()
            self.backpack[:len(items)] = items
            before = self.backpack[:]
            with patch.object(plugin, "_play_anim") as animate:
                self.bus.publish("loc_op1", 16648, session=self.player)
                self.assertEqual(self.backpack[:], before)
                self.backpack[:2] = [(4286, 1), (4255, 1)]
                self.bus.publish("loc_op1", 16648, session=self.player)
                animate.assert_not_called()
            self.assertEqual(self.player.stats[STAT_PRAYER][1], 0)
            self.assertEqual(self.player.ecto_tokens, 5)
        self.server.tick += 1
        self.bus.publish("loc_op1", 16648, session=self.player)
        self.assertEqual(self.player.stats[STAT_PRAYER][1], 1800)
        self.assertEqual(self.player.ecto_tokens, 10)

    def test_slime_pools_override_water_and_animate_only_after_payment(self):
        from content.items.containers import ContainerPlugin

        ContainerPlugin().startup(self.bus, self.server)
        plugin = EctofuntusScript()
        plugin.startup(self.bus, self.server)
        before = tuple(self.player.stats[STAT_PRAYER])
        for pool in (17116, 17117, 17118, 17119):
            with self.subTest(pool=pool):
                self.backpack[:] = [(385, 1)] * 27 + [(1925, 1)]
                paid = []
                with (patch.object(plugin, "_play_anim", side_effect=lambda player, seq:
                                   paid.append((seq, self.backpack[27]))),
                      patch("content.skills.prayer.ectofuntus.mes") as message):
                    self.use_on_loc(27, pool)
                self.assertEqual(paid, [(4471, (4286, 1))])
                message.assert_called_once_with(self.player, "You fill the bucket from the pool of slime.")
                self.assertIsNone(self.player.slime_task)
                self.assertEqual(tuple(self.player.stats[STAT_PRAYER]), before)

    def test_slime_space_refusal_keeps_the_unpaid_bucket_and_stops(self):
        plugin = EctofuntusScript()
        plugin.startup(self.bus, self.server)
        for repeat in (False, True):
            with self.subTest(repeat=repeat):
                # A stacked remainder needs another slot for the filled bucket.
                self.backpack[:] = [(1925, 2)] + [(385, 1)] * 27
                if repeat:
                    self.backpack[0] = (1925, 1)
                    self.backpack[1] = (1925, 2)
                    self.use_on_loc(0, 17119)
                    self.ticks(2)
                    self.assertEqual(self.backpack[0], (4286, 1))
                inventory = self.backpack[:]
                with (patch.object(plugin, "_play_anim") as animate,
                      patch("content.skills.prayer.ectofuntus.mes") as message,
                      patch("engine.game.inv.inv_send") as send):
                    if not repeat:
                        self.use_on_loc(0, 17119)
                    self.ticks(4)
                    self.assertIsNone(self.player.slime_task)
                    self.assertEqual(self.backpack[:], inventory)
                    animate.assert_not_called()
                    send.assert_not_called()
                    message.assert_called_once_with(self.player, "You don't have enough inventory space.")

    def test_slime_late_loss_walk_and_replacement_cancel_unpaid_repeats(self):
        plugin = EctofuntusScript()
        plugin.startup(self.bus, self.server)
        for reason in ("lost", "walk", "replace"):
            with self.subTest(reason=reason):
                self.backpack[:] = [(385, 1)] * 26 + [(1925, 1)] * 2
                self.use_on_loc(26, 17119)
                self.ticks(2)
                self.assertIsNotNone(self.player.slime_task)
                if reason == "lost":
                    self.backpack[27] = None
                elif reason == "walk":
                    self.walk_click()
                else:
                    self.use(1987, 1937)
                with (patch.object(plugin, "_play_anim") as animate,
                      patch("content.skills.prayer.ectofuntus.mes") as message):
                    self.ticks(1)
                    self.assertIsNone(self.player.slime_task)
                    self.backpack[27] = (1925, 1)
                    self.ticks(4)
                    animate.assert_not_called()
                    message.assert_not_called()
                self.assertEqual(inv_count(self.backpack, 4286), 1)
                self.assertEqual(inv_count(self.backpack, 1925), 1)

    def test_slime_pool_fills_immediately_then_every_three_ticks_until_empty(self):
        EctofuntusScript().startup(self.bus, self.server)
        self.backpack[:3] = [(1925, 1)] * 3
        with patch("content.skills.prayer.ectofuntus.mes") as message:
            self.bus.publish("loc_u", 17119, session=self.player, info={"obj": 1925})
            for expected in (1, 1, 1, 2, 2, 2, 3):
                self.assertEqual(inv_count(self.backpack, 4286), expected)
                self.assertEqual(message.call_count, expected)
                self.ticks(1)
        self.assertIsNone(self.player.slime_task)

    def test_slime_collection_stops_on_floor_change(self):
        EctofuntusScript().startup(self.bus, self.server)
        self.backpack[:2] = [(1925, 1)] * 2
        self.bus.publish("loc_u", 17119, session=self.player, info={"obj": 1925})
        self.player.cur_level += 1
        self.ticks(3)
        self.assertEqual(inv_count(self.backpack, 4286), 1)
        self.assertIsNone(self.player.slime_task)

    def test_squeeze_restarts_matching_timer_even_on_expiry_tick(self):
        self.mix()
        self.backpack[4], self.backpack[0] = self.backpack[0], None
        self.ticks(18)
        self.use(1987, 1937)
        self.ticks(1)
        self.player.rebuild_sent = self.player.fully_ready = True
        self.player.ticks_sent = 21
        self.player.logged_in = True
        self.player.music_mode = 1
        main = PlayerMainProcess(self.bus, Mock(), Mock(), Mock())
        asyncio.run(main.process(self.player, 22))
        self.ticks(19)
        self.assertEqual(inv_count(self.backpack, 1995), 2)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 1993), 2)

    def test_churn_chooses_again_between_cycles_and_waits_repeat_delay(self):
        from content.skills.cooking.milk_churning import MilkChurningPlugin

        churn = MilkChurningPlugin()
        churn.startup(self.bus, self.server)
        self.backpack[:2] = [(6697, 1), (2130, 1)]
        self.bus.publish("loc_op1", 11695, session=self.player)
        self.assertEqual([o.max_quantity for o in self.player.pending_skill_menu.options], [0, 1, 2])
        self.reply(28, slot=2)
        self.assertEqual(self.player.churn_task.count, 2)
        self.ticks(8)
        self.assertEqual(self.backpack[:2], [(1985, 1), (2130, 1)])
        self.ticks(17)
        self.assertEqual(self.backpack[1], (2130, 1))
        self.ticks(1)
        self.assertEqual(self.backpack[1], (1985, 1))
        self.assertIsNone(self.player.churn_task)

    def test_interrupted_churn_never_resumes(self):
        from content.skills.cooking.milk_churning import MilkChurningPlugin

        churn = MilkChurningPlugin()
        churn.startup(self.bus, self.server)
        for reason in ("move", "close", "replace", "logout"):
            with self.subTest(reason=reason):
                self.backpack.clear()
                self.backpack[5] = (1927, 1)
                churn._begin_churning(self.player, 1, 1)
                self.ticks(7)
                if reason == "move":
                    self.player.cur_x += 1
                elif reason == "close":
                    if_close(self.player, self.bus)
                elif reason == "replace":
                    self.use(1987, 1937)
                else:
                    self.player.player_index = 1
                    logout = PlayerLogoutProcess({1: self.player}, Mock(), None, self.bus)
                    logout.queue_logout(self.player)
                    logout.process()
                self.ticks(10)
                self.assertIsNone(self.player.churn_task)
                self.assertEqual(self.backpack[5], (1927, 1))
                self.assertEqual(self.player.stats[STAT_COOKING][1], xp_for_level(99) * 100)

    def test_cleaning_is_immediate_unlimited_and_stops_for_missing_input(self):
        from content.skills.herblore.herblore import HerblorePlugin

        herbs = HerblorePlugin()
        herbs.startup(self.bus, self.server)
        self.player.stats[herbs.STAT] = [3, xp_for_level(3) * 100]
        self.backpack[:3] = [(199, 1)] * 3
        self.bus.publish("held_op1", 199, session=self.player, slot=0, obj_id=199)
        for expected in (1, 1, 2, 2, 3, 3):
            self.assertEqual(inv_count(self.backpack, 249), expected)
            self.ticks(1)
        self.assertIsNone(self.player.herblore_task)

    def test_altar_rechecks_eligibility_before_each_four_tick_repeat(self):
        from content.skills.prayer.prayer import BoneBuryScript

        BoneBuryScript().startup(self.bus, self.server)
        self.backpack[:3] = [(526, 1)] * 3
        self.bus.publish("loc_u", 409, session=self.player, info={"obj": 526, "id": 409})
        self.assertEqual(inv_count(self.backpack, 526), 2)
        self.ticks(3)
        self.assertEqual(inv_count(self.backpack, 526), 2)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 526), 1)
        self.player.hp = 0
        self.ticks(4)
        self.player.hp = 10
        self.ticks(4)
        self.assertEqual(inv_count(self.backpack, 526), 1)
        self.assertIsNone(self.player.offering_task)

    def test_ogre_xp_follows_one_roll_and_only_a_committed_output(self):
        stat = self.start_fletching()
        for tool, material, product, rate in ((946, 2862, 2864, 160), (1755, 2859, 2861, 250)):
            for amount in (2, 5, 6):
                with self.subTest(product=product, amount=amount):
                    self.backpack.clear()
                    self.backpack[2] = (product, 2147483648 - amount)
                    xp = self.player.stats[stat][1]
                    for overflow in (True, False):
                        self.use(tool, material)
                        self.reply(1)
                        with patch("random.randint", return_value=amount) as roll:
                            self.ticks(3)
                            roll.assert_called_once_with(2, 6)
                        self.assertIsNone(self.player.fletching_task)
                        if overflow:
                            self.assertEqual(self.backpack[1], (material, 1))
                            self.assertEqual(self.player.stats[stat][1], xp)
                            self.backpack[2] = (product, 2147483647 - amount)
                    self.assertEqual(self.backpack[2], (product, 2147483647))
                    self.assertIsNone(self.backpack[1])
                    self.assertEqual(self.player.stats[stat][1] - xp, amount * rate)

    def test_full_anvil_inventory_pays_per_bar_not_per_output(self):
        from api.stats.stats import STAT_SMITHING

        anvil = self.prepare_anvil()
        self.player.stats[STAT_SMITHING][0] = 99
        self.backpack[4:28] = [(946, 1)] * 24
        xp = self.player.stats[STAT_SMITHING][1]
        for child, product, count, bars in ((23, 4819, 15, 1), (11, 1321, 1, 2)):
            self.use_on_loc(next(i for i, item in enumerate(self.backpack) if item == (2349, 1)), anvil)
            self.button(312, child)
            self.ticks(5)
            self.assertEqual(inv_count(self.backpack, product), count)
            self.assertEqual(self.player.stats[STAT_SMITHING][1] - xp, bars * 1250)
            xp += bars * 1250
        self.assertEqual(inv_count(self.backpack, 2349), 0)

    def furnace(self):
        from content.skills.smithing.smithing import SmithingPlugin

        plugin = SmithingPlugin()
        self.server.dumps_loader = self.loader
        plugin.server = self.server
        plugin._resolve_data(self.server)
        production_task.bind(self.bus, "smithing_task")
        self.player.stats[plugin.STAT] = [99, xp_for_level(99) * 100]
        return plugin

    def test_furnace_prefers_complete_ores_then_pays_double_mould_per_bar(self):
        plugin = self.furnace()
        self.backpack[:6] = [(436, 1), (438, 1), (plugin._ammo_mould_id, 1),
                             (plugin._double_mould_id, 1), (2353, 1), (2353, 1)]
        plugin.dispatch(self.player, node="furnace")
        self.assertEqual(self.player.pending_skill_menu.options[0].item_id, 2349)
        self.reply(1)
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 2349), 1)
        self.backpack[1] = (436, 1)  # Copper alone cannot make bronze.
        xp = self.player.stats[plugin.STAT][1]
        plugin.dispatch(self.player, node="furnace")
        self.reply(1)
        self.ticks(7)
        self.assertEqual(inv_count(self.backpack, 2353), 2)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 2353), 0)
        self.assertEqual(inv_count(self.backpack, 2), 8)
        self.assertEqual(self.player.stats[plugin.STAT][1] - xp, 5120)

    def test_furnace_limits_each_bar_by_ore_and_recounts_coal_on_reply(self):
        plugin = self.furnace()
        self.backpack[:8] = [(440, 1)] * 3 + [(453, 1)] * 5
        plugin.dispatch(self.player, node="furnace")
        menu = self.player.pending_skill_menu
        self.assertEqual([o.max_quantity for o in menu.options], [0, 3, 0, 2, 0, 0, 0, 0])
        self.backpack[6:8] = [None, None]
        self.reply(28, slot=3)
        self.assertEqual(self.player.smithing_task.count, 1)
        self.backpack[6:8] = [(453, 1)] * 2
        self.ticks(10)
        self.assertIsNone(self.player.smithing_task)
        self.assertEqual(inv_count(self.backpack, 2353), 1)
        self.assertEqual(inv_count(self.backpack, 453), 3)
        self.assertEqual(inv_count(self.backpack, 440), 2)

    def test_double_mould_leaves_odd_bar_and_cannot_start_an_incomplete_batch(self):
        plugin = self.furnace()
        self.backpack[:4] = [(plugin._double_mould_id, 1)] + [(2353, 1)] * 3
        plugin.dispatch(self.player, node="furnace")
        self.assertEqual(self.player.pending_skill_menu.options[0].max_quantity, 1)
        self.reply(28)
        self.ticks(8)
        self.assertIsNone(self.player.smithing_task)
        self.assertEqual(inv_count(self.backpack, 2353), 1)
        self.assertEqual(inv_count(self.backpack, 2), 8)
        plugin.dispatch(self.player, node="furnace")
        with patch("content.skills.smithing.smithing.mes") as message:
            self.reply(28)
            message.assert_called_once_with(self.player, "You don't have enough steel bars.")
        self.assertIsNone(self.player.smithing_task)

    def test_mould_change_at_reply_caps_runs_in_both_directions(self):
        plugin = self.furnace()
        single, double = plugin._ammo_mould_id, plugin._double_mould_id
        for before, after, limit, balls in ((single, double, 4, 16), (double, single, 2, 8)):
            with self.subTest(before=before):
                self.backpack.clear()
                self.backpack[:5] = [(before, 1)] + [(2353, 1)] * 4
                plugin.dispatch(self.player, node="furnace")
                self.assertEqual(self.player.pending_skill_menu.max_quantity, limit)
                self.backpack[0] = (after, 1)
                self.reply(28)
                self.assertEqual(self.player.smithing_task.count, 2)
                self.ticks(16)
                self.assertIsNone(self.player.smithing_task)
                self.assertEqual(inv_count(self.backpack, 2), balls)
                self.assertEqual(inv_count(self.backpack, 2353), 4 - balls // 4)
                self.assertEqual(self.backpack[0], (after, 1))

    def test_cannonball_payment_uses_current_mould_or_stops_without_spending(self):
        plugin = self.furnace()
        for mould, bars, spent in ((plugin._double_mould_id, 3, 2),
                                  (plugin._double_mould_id, 1, 0), (None, 2, 0)):
            with self.subTest(mould=mould, bars=bars):
                self.backpack.clear()
                self.backpack[0] = (plugin._ammo_mould_id, 1)
                self.backpack[1:1 + bars] = [(2353, 1)] * bars
                xp = self.player.stats[plugin.STAT][1]
                plugin.dispatch(self.player, node="furnace")
                self.reply(28)
                self.ticks(7)
                self.backpack[0] = (mould, 1) if mould else None
                self.ticks(1)
                self.assertIsNone(self.player.smithing_task)
                self.assertEqual(inv_count(self.backpack, 2353), bars - spent)
                self.assertEqual(inv_count(self.backpack, 2), 4 * spent)
                self.assertEqual(self.player.stats[plugin.STAT][1] - xp, 2560 * spent)

    def test_restock_requires_fresh_selection_and_walk_cancels_payment(self):
        plugin = self.furnace()
        self.backpack[:2] = [(440, 1), (453, 1)]
        plugin.dispatch(self.player, node="furnace")
        self.assertEqual(self.player.pending_skill_menu.options[3].max_quantity, 0)
        self.backpack[2] = (453, 1)
        self.reply(1, slot=3)
        self.assertIsNone(getattr(self.player, "smithing_task", None))
        plugin.dispatch(self.player, node="furnace")
        self.reply(1, slot=3)
        self.ticks(4)
        self.walk_click()
        self.ticks(5)
        self.assertIsNone(self.player.smithing_task)
        self.assertEqual(self.backpack[:3], [(440, 1), (453, 1), (453, 1)])

    def test_iron_failure_consumes_only_ore_and_ring_prevents_a_second_roll(self):
        plugin = self.furnace()
        self.backpack[:2] = [(440, 1)] * 2
        xp = self.player.stats[plugin.STAT][1]
        plugin.rng = Mock()
        plugin.rng.random.return_value = 0.9
        plugin.dispatch(self.player, node="furnace")
        self.reply(28, slot=1)
        self.assertEqual(self.player.smithing_task.count, 2)
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 440), 1)
        self.assertEqual(inv_count(self.backpack, 2351), 0)
        self.assertEqual(self.player.stats[plugin.STAT][1], xp)
        self.ticks(4)
        self.worn[12] = (plugin._ring_id, 1)
        self.ticks(1)
        plugin.rng.random.assert_called_once()
        self.assertIsNone(self.player.smithing_task)
        self.assertEqual(inv_count(self.backpack, 2351), 1)
        self.assertEqual(self.player.stats[plugin.STAT][1] - xp, 1250)

    def test_failed_iron_stops_at_requested_count_or_last_live_ore(self):
        plugin = self.furnace()
        xp = self.player.stats[plugin.STAT][1]
        for requested, remaining in ((1, 1), (2, 0)):
            with self.subTest(requested=requested):
                plugin.rng = Mock()
                plugin.rng.random.return_value = 0.5
                self.backpack[:3] = [(440, 1), (440, 1), None]
                self.worn[12] = (plugin._ring_id, 1)
                plugin.dispatch(self.player, node="furnace")
                self.reply(requested, slot=1)
                self.ticks(4)
                self.assertEqual(inv_count(self.backpack, 440), 2)
                self.worn[12], self.backpack[2] = None, (plugin._ring_id, 1)
                if requested == 2:
                    self.backpack[1] = None
                with patch("content.skills.smithing.smithing.mes") as message:
                    self.ticks(1)
                    self.assertIsNone(self.player.smithing_task)
                    self.ticks(5)
                    message.assert_called_once_with(self.player, "The ore is too impure and you fail to refine it.")
                self.assertEqual(inv_count(self.backpack, 440), remaining)
                self.assertEqual(inv_count(self.backpack, 2351), 0)
                self.assertEqual(self.player.stats[plugin.STAT][1], xp)
                plugin.rng.random.assert_called_once()

    def test_iron_ore_lost_after_animation_cancels_before_roll(self):
        plugin = self.furnace()
        plugin.rng = Mock()
        xp = self.player.stats[plugin.STAT][1]
        self.backpack[0] = (440, 1)
        plugin.dispatch(self.player, node="furnace")
        self.reply(1, slot=1)
        self.ticks(4)
        self.backpack[0] = (453, 1)
        self.ticks(1)
        self.assertIsNone(self.player.smithing_task)
        plugin.rng.random.assert_not_called()
        self.assertEqual(self.backpack[0], (453, 1))
        self.assertEqual(inv_count(self.backpack, 2351), 0)
        self.assertEqual(self.player.stats[plugin.STAT][1], xp)

    def test_gold_bonus_uses_equipment_at_payment_and_does_not_stack(self):
        plugin = self.furnace()
        for cape, gloves, reward in ((None, None, 2250), (9795, None, 5620),
                                     (None, 776, 5620), (9796, 776, 5620)):
            with self.subTest(cape=cape, gloves=gloves):
                self.backpack[0] = (444, 1)
                xp = self.player.stats[plugin.STAT][1]
                plugin.dispatch(self.player, node="furnace")
                self.reply(1, slot=4)
                self.ticks(4)
                self.worn[1] = (cape, 1) if cape else None
                self.worn[9] = (gloves, 1) if gloves else None
                self.ticks(1)
                self.assertEqual(self.backpack[0], (2357, 1))
                self.assertEqual(self.player.stats[plugin.STAT][1] - xp, reward)

    def test_cannonball_pickup_effects_and_payment_repeat_each_eight_ticks(self):
        from content.skills.smithing.smithing import SEQ_PICKUP, SEQ_SMELT

        plugin = self.furnace()
        self.backpack[:3] = [(plugin._ammo_mould_id, 1), (plugin._steel_bar_id, 1),
                             (plugin._steel_bar_id, 1)]
        plugin.dispatch(self.player, node="furnace")
        self.reply(2)
        with patch("api.player_output.output._play_player_anim") as animate:
            for tick in range(1, 17):
                self.ticks(1)
                self.assertEqual(inv_count(self.backpack, plugin._cannonball_id), tick // 8 * 4)
                if tick in (1, 9):
                    animate.assert_called_once_with(self.player, self.player.combat, SEQ_SMELT, prio=0)
                elif tick % 4 == 0:
                    animate.assert_called_once_with(self.player, self.player.combat, SEQ_PICKUP, prio=0)
                else:
                    animate.assert_not_called()
                animate.reset_mock()
        self.assertIsNone(self.player.smithing_task)

    def test_held_registration_rejects_both_duplicates_and_preserves_slots(self):
        from api.script.script_dsl import on_op_held_u

        handler = Mock()
        on_op_held_u(self.bus, 946, 1511, handler)
        for pair in ((946, 1511), (1511, 946)):
            with self.assertRaises(ValueError):
                on_op_held_u(self.bus, *pair, Mock())
        self.use(1511, 946)
        handler.assert_called_once_with(session=self.player, first_obj=946, first_slot=1,
                                        second_obj=1511, second_slot=0)
        on_op_held_u(self.bus, 1511, 1511, handler)
        self.use(1511, 1511)
        self.assertEqual(handler.call_count, 2)

    def test_chocolate_grinding_uses_herblore_in_both_orders(self):
        from content.skills.herblore.herblore import HerblorePlugin

        CookingComboPlugin().startup(self.bus, self.server)
        HerblorePlugin().startup(self.bus, self.server)
        for first, second in ((233, 1973), (1973, 233)):
            with self.subTest(first=first):
                self.backpack.clear()
                self.backpack[2] = (1973, 1)
                self.use(first, second)
                self.assertIsNone(getattr(self.player, "pending_skill_menu", None))
                self.assertEqual(inv_count(self.backpack, 1975), 1)
                self.ticks(2)
                self.assertEqual(inv_count(self.backpack, 1975), 1)
                self.ticks(1)
                self.assertEqual(inv_count(self.backpack, 1975), 2)
                self.assertEqual(inv_count(self.backpack, 233), 1)
                self.ticks(3)
                self.assertIsNone(self.player.herblore_task)
        self.use(946, 1973)
        self.assertEqual(self.backpack[1], (1975, 1))
        self.player.stats[STAT_COOKING] = [99, xp_for_level(99) * 100]
        for ingredient in (1973, 1975):
            self.backpack.clear()
            self.use(1891, ingredient)
            self.ticks(3)
            self.assertEqual(inv_count(self.backpack, 1897), 1)

    def test_smithing_duplicate_nodes_fail_before_registration(self):
        from api.skills.skill_registry import SkillRegistry
        from content.skills.smithing import smithing

        self.server.dumps_loader = self.loader
        self.server.skill_registry = SkillRegistry()
        before = self.bus.stats()
        for anvils, furnaces in ((("anvil", "anvil"), ()), (("anvil",), ("anvil",)),
                                 (("anvil",), ("furnace", "furnace"))):
            with self.subTest(anvils=anvils, furnaces=furnaces), \
                    patch.multiple(smithing, ANVILS=anvils, FURNACES=furnaces):
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    smithing.SmithingPlugin().startup(self.bus, self.server)
                self.assertEqual(self.server.skill_registry.tables(), {})
                self.assertEqual(self.bus.stats(), before)

    def test_skill_registration_keeps_two_discovered_servers_independent(self):
        from api.parsers.component_names import COMPONENT_EVENTS
        from api.skills.skill_registry import SkillRegistry
        from engine.events.event_bus import EventBus
        from engine.events.plugin_scan import PluginScan
        from engine.interact.interaction_ops import resolve_op

        self.enterContext(patch.dict(COMPONENT_EVENTS))
        scan = PluginScan(("content.skills.fletching", "content.skills.smithing"))
        other = SimpleNamespace(bus=EventBus(), entity_defs=self.server.entity_defs)
        for server in (self.server, other):
            server.dumps_loader = self.loader
            server.skill_registry = SkillRegistry()
            self.assertEqual(scan.start(server.bus, server), 2)
        self.use(1511, 946)
        self.reply(1)
        other.bus.publish_unbound("player_tick", session=self.new_player("Other")[0])
        self.ticks(2)
        self.assertEqual(inv_count(self.backpack, 52), 0)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 52), 15)
        self.backpack[:2] = [(2347, 1), (2349, 1)]
        for op, verb, symbol in ((1, "Smith", "anvil"), (2, "Smelt", "furnace")):
            loc = sym_resolve.resolve_sym("loc", symbol)
            event, key = resolve_op(self.bus, "loc", op, loc, verb)
            self.assertTrue(self.bus.publish(event, key, session=self.player, info={"id": loc}))
            if op == 1:
                self.assertEqual(self.player.open_modal_ifaces, [312])
                self.close_modal()
            else:
                self.assertIsNotNone(self.player.pending_skill_menu)
        self.bus.publish("loc_op1_text", hash("smith"), session=self.player, info={"id": 999999})
        self.assertEqual(self.server.skill_registry.unresolved(), [("loc", 999999, "Smith", 1)])
        self.assertEqual(other.skill_registry.unresolved(), [])

    def start_fletching(self):
        from content.skills.fletching.fletching import FletchingPlugin

        self.server.dumps_loader = self.loader
        plugin = FletchingPlugin()
        plugin.startup(self.bus, self.server)
        self.player.stats[plugin.STAT] = [99, xp_for_level(99) * 100]
        return plugin.STAT

    def test_ammo_immediate_payments_use_limiting_stack_and_correct_message(self):
        stat = self.start_fletching()
        cases = (
            (819, 314, 23, 806, 4140, "feathers"),
            (9375, 314, 21, 877, 1050, "feathers"),
            (45, 877, 22, 879, 3520, "bolt tips"),
            (52, 314, 15, 53, 1500, "feathers"),
            (39, 53, 3, 882, 400, "arrow heads"),
            (19570, 19584, 7, 825, 700, "javelin heads"),
        )
        for first, second, units, output, reward, label in cases:
            with self.subTest(output=output):
                self.backpack.clear()
                xp = self.player.stats[stat][1]
                with patch("content.skills.fletching.fletching.mes") as message:
                    self.use(first, second, units + 5, units)
                    message.assert_called_once()
                    self.assertTrue(message.call_args.args[1].startswith(f"You attach {label} to {units} "))
                self.assertIsNone(getattr(self.player, "pending_skill_menu", None))
                self.assertIsNone(getattr(self.player, "fletching_task", None))
                self.assertEqual(inv_count(self.backpack, first), 5)
                self.assertEqual(inv_count(self.backpack, second), 0)
                self.assertEqual(inv_count(self.backpack, output), units)
                self.assertEqual(self.player.stats[stat][1] - xp, reward)

    def test_timed_ammo_caps_oversized_reply_and_pays_partial_set_once(self):
        stat = self.start_fletching()
        for first, second, output, rate in ((314, 52, 53, 100), (19584, 19572, 826, 200)):
            with self.subTest(output=output):
                self.backpack.clear()
                xp = self.player.stats[stat][1]
                self.use(first, second, 37, 32)
                self.assertEqual(self.player.pending_skill_menu.max_quantity, 3)
                self.reply(28)
                self.assertEqual(self.player.fletching_task.count, 3)
                self.assertEqual(self.player.stats[stat][1], xp)
                with patch("api.player_output.output._play_player_anim") as animate, \
                     patch("content.skills.fletching.fletching.mes") as message:
                    for tick, made in enumerate((15, 30, 32), 1):
                        self.ticks(1)
                        self.assertEqual(inv_count(self.backpack, first), 37 - made)
                        self.assertEqual(inv_count(self.backpack, second), 32 - made)
                        self.assertEqual(inv_count(self.backpack, output), made)
                        self.assertEqual(self.player.stats[stat][1] - xp, made * rate)
                        self.assertEqual(message.call_count, tick)
                    self.assertIsNone(self.player.fletching_task)
                    self.backpack[1] = (second, 5)
                    self.ticks(1)
                    self.assertEqual(inv_count(self.backpack, output), 32)
                    animate.assert_not_called()

    def test_ogre_ammo_pays_six_then_partial_set_from_live_feathers(self):
        stat = self.start_fletching()
        xp = self.player.stats[stat][1]
        self.use(314, 2864, 55, 14)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 3)
        self.reply(3)
        self.ticks(1)
        self.assertEqual(self.backpack[:3], [(314, 31), (2864, 8), (2865, 6)])
        self.assertEqual(self.player.stats[stat][1] - xp, 540)
        self.backpack[0] = (314, 11)
        self.ticks(1)
        self.assertEqual(self.backpack[:3], [(314, 3), (2864, 6), (2865, 8)])
        self.assertEqual(self.player.stats[stat][1] - xp, 720)
        self.assertIsNone(self.player.fletching_task)

    def test_ogre_and_brutal_arrow_walk_cancels_only_unpaid_set(self):
        from content.skills.fletching.fletching_defs import OGRE_AMMO

        stat = self.start_fletching()
        for recipe in OGRE_AMMO:
            if recipe.materials[0][0] != 2865:
                continue
            with self.subTest(product=recipe.product):
                self.backpack.clear()
                xp = self.player.stats[stat][1]
                attachment = recipe.materials[1][0]
                self.use(2865, attachment, 7, 7)
                self.reply(2)
                self.ticks(1)
                self.walk_click()
                self.ticks(2)
                self.assertEqual(self.backpack[:3], [(2865, 1), (attachment, 1), (recipe.product, 6)])
                self.assertEqual(self.player.stats[stat][1] - xp, round(recipe.xp * 600))
                self.assertIsNone(self.player.fletching_task)

    def test_ammo_reply_recounts_sets_and_respects_smaller_selection(self):
        self.start_fletching()
        self.use(52, 314, 45, 45)
        self.backpack[0] = (52, 15)
        self.reply(3)
        self.assertEqual(self.player.fletching_task.count, 1)
        self.ticks(1)
        self.assertIsNone(self.player.fletching_task)
        self.backpack.clear()
        self.use(52, 314, 45, 45)
        self.reply(1)
        self.ticks(2)
        self.assertEqual(inv_count(self.backpack, 53), 15)
        self.assertIsNone(self.player.fletching_task)

    def test_ammo_shrinking_stack_ends_on_last_payable_tick(self):
        stat = self.start_fletching()
        xp = self.player.stats[stat][1]
        self.use(52, 314, 45, 45)
        self.reply(3)
        self.ticks(1)
        self.backpack[0] = (52, 2)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 53), 17)
        self.assertEqual(self.player.stats[stat][1] - xp, 1700)
        self.assertIsNone(self.player.fletching_task)

    def test_ammo_replacement_and_failed_payment_stop_without_extra_xp(self):
        stat = self.start_fletching()
        xp = self.player.stats[stat][1]
        self.use(52, 314, 31, 31)
        self.reply(3)
        self.ticks(1)
        self.use(52, 314, 16, 16)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 53), 15)
        self.reply(2)
        self.backpack[2] = (53, 2147483647)
        before = self.backpack[:]
        self.ticks(2)
        self.assertEqual(self.backpack[:], before)
        self.assertEqual(self.player.stats[stat][1] - xp, 1500)
        self.assertIsNone(self.player.fletching_task)

    def test_log_reply_respects_offered_and_remaining_logs(self):
        self.start_fletching()
        for opened, remaining in ((1, 3), (3, 1), (1, 0)):
            with self.subTest(opened=opened, remaining=remaining):
                self.backpack.clear()
                self.backpack[2:opened + 1] = [(1511, 1)] * (opened - 1)
                self.use(946, 1511)
                self.backpack[1:4] = [(1511, 1)] * remaining + [None] * (3 - remaining)
                self.reply(28)
                if not remaining:
                    self.assertIsNone(getattr(self.player, "fletching_task", None))
                else:
                    self.assertEqual(self.player.fletching_task.count, 1)
                self.ticks(3)
                self.assertIsNone(getattr(self.player, "fletching_task", None))
                self.assertEqual(inv_count(self.backpack, 52), 15 if remaining else 0)

    def test_fletching_first_and_repeat_receipts_follow_each_recipe_cycle(self):
        self.start_fletching()
        for first, second, product, cycle, yield_count in (
            (946, 1511, 52, 3, 15), (1755, 1609, 45, 4, 12), (946, 22935, 1391, 4, 1),
            (50, 1777, 841, 2, 1), (9440, 9420, 9454, 2, 1), (4825, 1777, 4827, 2, 1),
        ):
            with self.subTest(product=product):
                self.backpack.clear()
                self.backpack[2] = (second, 1)
                if first not in (946, 1755):
                    self.backpack[3] = (first, 1)
                self.use(first, second)
                self.reply(2)
                for tick in range(1, 2 * cycle + 1):
                    self.ticks(1)
                    self.assertEqual(inv_count(self.backpack, product), tick // cycle * yield_count)
                self.assertIsNone(self.player.fletching_task)

    def test_anvil_animates_once_per_cycle_and_pays_on_fifth_tick(self):
        from content.skills.smithing.smithing import SEQ_SMITH

        anvil = self.prepare_anvil()
        self.use_on_loc(1, anvil)
        self.button(312, 6)
        self.count_reply(2)
        self.button(312, 9)
        with patch("api.player_output.output._play_player_anim") as animate:
            for tick in range(1, 11):
                self.ticks(1)
                if tick in (1, 6):
                    animate.assert_called_once_with(self.player, self.player.combat, SEQ_SMITH, prio=0)
                else:
                    animate.assert_not_called()
                animate.reset_mock()
                self.assertEqual(inv_count(self.backpack, 1205), tick // 5)
        self.assertIsNone(self.player.smithing_task)

    def test_fletching_lost_tool_stops_before_first_or_repeat_animation(self):
        self.start_fletching()
        for tool, material, cycle in ((946, 1511, 3), (1755, 1609, 4)):
            for elapsed in (0, cycle):
                with self.subTest(tool=tool, elapsed=elapsed):
                    self.backpack.clear()
                    self.backpack[2] = (material, 1)
                    self.use(tool, material)
                    self.reply(2)
                    self.ticks(elapsed)
                    self.backpack[0] = None
                    with patch("api.player_output.output._play_player_anim") as animate:
                        self.ticks(1)
                        animate.assert_not_called()
                    self.assertIsNone(self.player.fletching_task)
                    self.assertEqual(inv_count(self.backpack, material), 1 if elapsed else 2)

    def test_fletching_expired_level_blocks_animation_and_ogre_payment(self):
        stat = self.start_fletching()
        self.use(946, 1511)
        self.reply(1, slot=1)
        self.player.stats[stat][0] = 1
        with patch("api.player_output.output._play_player_anim") as animate, \
             patch("content.skills.fletching.fletching.mes") as message:
            self.ticks(3)
            animate.assert_not_called()
            message.assert_called_once_with(self.player, "You need a Fletching level of 5 to do that.")
        self.assertIsNone(self.player.fletching_task)
        for first, second in ((946, 2862), (1755, 2859), (2862, 2859), (4825, 1777)):
            with self.subTest(first=first):
                self.player.stats[stat][0] = 99
                self.use(first, second)
                self.reply(1)
                self.ticks(1)
                self.assertIsNotNone(self.player.fletching_task)
                before = self.backpack[:]
                xp = self.player.stats[stat][1]
                self.player.stats[stat][0] = 1
                self.ticks(2)
                self.assertIsNone(self.player.fletching_task)
                self.assertEqual(self.backpack[:], before)
                self.assertEqual(self.player.stats[stat][1], xp)

    def test_timed_broad_arrows_recheck_unlock_and_level_per_set(self):
        from content.skills.fletching.fletching_defs import VARBIT_BROADER_FLETCHING

        stat = self.start_fletching()
        for level, unlock in ((51, 1), (52, 0)):
            with self.subTest(level=level):
                self.backpack.clear()
                self.player.stats[stat][0] = 52
                self.player.varps.set_varbit(VARBIT_BROADER_FLETCHING, 1)
                self.use(11874, 53, 30, 30)
                self.reply(2)
                self.ticks(1)
                self.assertEqual(inv_count(self.backpack, 4160), 15)
                self.player.stats[stat][0] = level
                self.player.varps.set_varbit(VARBIT_BROADER_FLETCHING, unlock)
                xp = self.player.stats[stat][1]
                self.ticks(1)
                self.assertIsNone(self.player.fletching_task)
                self.assertEqual(inv_count(self.backpack, 4160), 15)
                self.assertEqual(self.player.stats[stat][1], xp)

    def test_anvil_checks_hammer_before_level_and_bars_before_effects(self):
        from api.stats.stats import STAT_SMITHING

        anvil = self.prepare_anvil()
        self.player.stats[STAT_SMITHING][0] = 99
        self.use_on_loc(1, anvil)
        self.button(312, 11)
        self.player.stats[STAT_SMITHING][0] = 1
        self.backpack[:3] = [None] * 3
        with patch("api.player_output.output._play_player_anim") as animate, \
             patch("api.player_output.output._synth_sound") as sound, \
             patch("content.skills.smithing.smithing.mes") as message:
            self.ticks(5)
            message.assert_called_once_with(self.player, "You need a hammer to work the metal with.")
            animate.assert_not_called()
            sound.assert_not_called()
        self.assertIsNone(self.player.smithing_task)

    def test_furnace_rechecks_secondary_ore_before_repeat_effects(self):
        from engine.interact.interaction_ops import resolve_op

        self.prepare_anvil()
        self.backpack[:4] = [(436, 1), (438, 1)] * 2
        furnace = sym_resolve.resolve_sym("loc", "furnace")
        event, key = resolve_op(self.bus, "loc", 2, furnace, "Smelt")
        self.bus.publish(event, key, session=self.player, info={"id": furnace})
        self.reply(2)
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 2349), 1)
        self.backpack[3] = None
        with patch("api.player_output.output._play_player_anim") as animate, \
             patch("api.player_output.output._synth_sound") as sound:
            self.ticks(1)
            animate.assert_not_called()
            sound.assert_not_called()
        self.assertIsNone(self.player.smithing_task)
        self.assertEqual(inv_count(self.backpack, 436), 1)

    def test_fletching_requires_held_tool_at_each_payment(self):
        stat = self.start_fletching()
        recipes = ((946, 1511, 52, 3), (1755, 1609, 45, 4),
                   (946, 2862, 2864, 3), (1755, 2859, 2861, 3))
        for tool, material, product, cycle in recipes:
            for loss in ("menu", "delay", "repeat"):
                with self.subTest(tool=tool, material=material, loss=loss):
                    self.backpack.clear()
                    self.backpack[2] = (material, 1)
                    self.use(tool, material)
                    if loss == "menu":
                        self.backpack[0] = None
                    self.reply(2)
                    self.assertIsNotNone(self.player.fletching_task)
                    if loss == "delay":
                        self.ticks(1)
                    elif loss == "repeat":
                        self.ticks(cycle)
                        self.assertEqual(inv_count(self.backpack, material), 1)
                        self.assertGreater(inv_count(self.backpack, product), 0)
                        self.assertEqual(inv_count(self.backpack, tool), 1)
                    self.backpack[0] = None
                    before = self.backpack[:]
                    xp = self.player.stats[stat][1]
                    with patch("content.skills.fletching.fletching.mes") as message:
                        self.ticks(cycle)
                        self.assertEqual(self.backpack[:], before)
                        self.assertEqual(self.player.stats[stat][1], xp)
                        self.assertIsNone(self.player.fletching_task)
                        message.assert_not_called()

    def test_fletching_drop_closes_menu_or_cancels_pending_payment(self):
        from api.combat.combat_weapon.combat_equipment import EquipmentDefs
        from api.inv_plugin.combat_equipment_ops import EquipCtx

        stat = self.start_fletching()
        self.server.combat_system.equip_ctx = EquipCtx(
            EquipmentDefs(self.server.entity_defs), self.server, None, None, None)
        ground = self.enterContext(patch("engine.game.ground_obj.get_ground_objs"))
        for tool, material, cycle in ((946, 1511, 3), (1755, 1609, 4)):
            for elapsed in (0, 1, cycle):
                with self.subTest(tool=tool, elapsed=elapsed):
                    self.backpack.clear()
                    self.backpack[2] = (material, 1)
                    self.use(material, tool)
                    if elapsed:
                        self.reply(2)
                        self.ticks(elapsed)
                        self.assertIsNotNone(self.player.fletching_task)
                    xp = self.player.stats[stat][1]
                    (opcode, _), data = client_encoders.if_buttonx(149 << 16, 7, 1, tool)
                    self.inputs._handle_client_packet(self.player, opcode, data)
                    self.assertEqual(inv_count(self.backpack, tool), 0)
                    self.assertIsNone(self.player.pending_skill_menu)
                    self.assertIsNone(getattr(self.player, "fletching_task", None))
                    self.reply(2)
                    self.ticks(cycle)
                    self.assertEqual(inv_count(self.backpack, material), 2 - (elapsed == cycle))
                    self.assertEqual(self.player.stats[stat][1], xp)
        self.assertEqual(ground.return_value.add.call_count, 6)

    def test_replaced_fletching_menu_pays_only_current_recipe_twice(self):
        stat = self.start_fletching()
        self.use(946, 1511)
        self.backpack[2:4] = [(946, 1), (1511, 1)]
        self.backpack[4] = (1609, 1)
        self.use(1609, 1755)
        self.reply(2)
        xp = self.player.stats[stat][1]
        for count in (1, 2):
            self.ticks(3)
            self.assertEqual(inv_count(self.backpack, 45), 12 * (count - 1))
            self.ticks(1)
            self.assertEqual(inv_count(self.backpack, 45), 12 * count)
            self.assertEqual(inv_count(self.backpack, 1609), 2 - count)
        self.assertGreater(self.player.stats[stat][1], xp)
        self.assertEqual(inv_count(self.backpack, 1511), 1)
        self.assertEqual(inv_count(self.backpack, 1755), 1)
        self.assertIsNone(self.player.fletching_task)

    def test_fletching_restocking_only_gem_cannot_finish_without_chisel(self):
        from content.interfaces import item_picker
        from net.protocol_defs_r243 import ClientProt

        stat = self.start_fletching()
        item_picker.ItemPickerScript().startup(self.bus, self.server)
        self.inputs.game = self.server
        self.use(1755, 1609)
        self.reply(1)
        self.inputs._handle_client_packet(self.player, ClientProt.CLIENT_CHEAT[0], b"item Opal\0")
        self.ticks(2)
        self.inputs._handle_client_packet(self.player, ClientProt.CLIENT_CHEAT[0], b"empty\0")
        interface, child = item_picker.CANVAS
        slot = self.player.main_modal_data.items.index(1609)
        (opcode, _), data = client_encoders.if_buttonx((interface << 16) | child, 1, slot, 1609)
        self.inputs._handle_client_packet(self.player, opcode, data)
        self.assertEqual(inv_count(self.backpack, 1755), 0)
        self.assertEqual(inv_count(self.backpack, 1609), 1)
        self.assertIsNotNone(self.player.fletching_task)
        xp = self.player.stats[stat][1]
        self.ticks(2)
        self.assertIsNone(self.player.fletching_task)
        self.assertEqual(inv_count(self.backpack, 1609), 1)
        self.assertEqual(inv_count(self.backpack, 45), 0)
        self.assertEqual(self.player.stats[stat][1], xp)

    def test_dragon_crossbow_rechecks_hammer_after_selection(self):
        stat = self.start_fletching()
        self.backpack[2] = (2347, 1)
        self.use(21952, 21918)
        self.reply(1)
        self.ticks(1)
        self.backpack[2] = None
        xp = self.player.stats[stat][1]
        with patch("content.skills.fletching.fletching.mes") as message:
            self.ticks(1)
            message.assert_called_once_with(self.player, "You need a hammer to do this.")
        self.assertEqual(self.backpack[:2], [(21952, 1), (21918, 1)])
        self.assertEqual(self.player.stats[stat][1], xp)
        self.assertIsNone(self.player.fletching_task)

    def test_composite_ogre_assembly_animates_before_third_tick_payment(self):
        stat = self.start_fletching()
        xp = self.player.stats[stat][1]
        self.use(2859, 2862)
        self.reply(1)
        self.assertEqual(self.player.fletching_task.anim, 1248)
        self.ticks(2)
        self.assertEqual(self.backpack[:2], [(2859, 1), (2862, 1)])
        self.assertEqual(self.player.stats[stat][1], xp)
        self.ticks(1)
        self.assertEqual(self.backpack[:2], [(4825, 1), None])
        self.assertEqual(self.player.stats[stat][1], xp + 4500)
        self.assertIsNone(self.player.fletching_task)

    def test_string_bow_from_inventory_and_quantity_packets(self):
        from content.skills.fletching.fletching import FletchingPlugin

        plugin = FletchingPlugin()
        plugin.startup(self.bus, self.server)
        self.player.stats[plugin.STAT] = [5, xp_for_level(5) * 100]
        self.use(50, 1777)
        self.reply(1)
        self.ticks(1)
        self.assertEqual(self.backpack[:2], [(50, 1), (1777, 1)])
        self.ticks(1)
        self.assertEqual(self.backpack[:2], [(841, 1), None])
        self.assertIsNone(self.player.fletching_task)

    def test_immediate_potion_repeats_only_at_four_ticks_and_respects_count(self):
        from content.skills.herblore.herblore import HerblorePlugin

        herbs = HerblorePlugin()
        herbs.startup(self.bus, self.server)
        self.player.stats[herbs.STAT] = [3, xp_for_level(3) * 100]
        self.backpack[:6] = [(91, 1), (221, 1)] * 3
        self.use(91, 221)
        self.reply(2)
        self.assertEqual(inv_count(self.backpack, 121), 1)
        self.ticks(3)
        self.assertEqual(inv_count(self.backpack, 121), 1)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 121), 2)
        self.ticks(4)
        self.assertEqual(inv_count(self.backpack, 121), 2)
        self.assertIsNone(self.player.herblore_task)

    def test_tending_rechecks_original_campfire_before_each_log(self):
        from api.stats.stats import STAT_FIREMAKING
        from content.skills.firemaking.campfire import CampfirePlugin
        from engine.game.loc_world import LocWorld

        self.server.dumps_loader = self.loader
        self.server.tick = 0
        world = self.server.loc_world = LocWorld(Mock(), {})
        plugin = CampfirePlugin()
        plugin.startup(self.bus, self.server)
        camp, replacement, *_ = sorted(plugin._campfire_loc_ids)
        tile = self.player.cur_x + 1, self.player.cur_z, self.player.cur_level
        plugin._spawn_campfire(*tile, camp, 10, 0, 30)
        self.backpack[:4] = [(590, 1)] + [(1511, 1)] * 3
        plugin._on_loc_use(self.player, info=dict(id=camp, x=tile[0], z=tile[1], obj=1511))
        for tick in range(1, 20):
            self.server.tick = tick
            world.begin_cycle(tick)
            if tick == 11:
                world.place_loc(*tile, replacement, 10, 0)
            self.ticks(1)
            self.assertEqual(inv_count(self.backpack, 1511), 2 if tick < 10 else 1)
        self.assertIsNone(self.player._campfire_tend_task)
        self.assertEqual(self.player.stats[STAT_FIREMAKING][1], 200 * plugin._logs[1511].xp)

    def reply(self, quantity, slot=0, player=None):
        uid = (270 << 16) | refs.SKILLMULTI_ITEMS[slot].child
        (opcode, _), payload = client_encoders.resume_pause_button(uid, quantity)
        self.inputs._handle_client_packet(player or self.player, opcode, payload)

    def button(self, interface, child, op=1):
        (opcode, _), payload = client_encoders.if_buttonx((interface << 16) | child, op)
        self.inputs._handle_client_packet(self.player, opcode, payload)

    def close_modal(self):
        (opcode, _), payload = client_encoders.close_modal()
        self.inputs._handle_client_packet(self.player, opcode, payload)

    def count_reply(self, amount):
        from net.protocol_defs_r243 import ClientProt
        self.inputs._handle_client_packet(self.player, ClientProt.RESUME_P_COUNTDIALOG[0],
                                          amount.to_bytes(4, signed=True))

    def use_on_loc(self, slot, loc_id):
        from engine.interact.interaction_dispatcher import InteractionDispatcher
        from engine.interact.interaction_processor import process_interaction

        definitions = SimpleNamespace(objs=self.server.entity_defs.objs, locs={})
        self.inputs.interactions = InteractionDispatcher(definitions, None)
        self.inputs.interactions.bus = self.bus
        self.player.prev_x, self.player.prev_z = self.player.cur_x, self.player.cur_z
        (opcode, _), payload = client_encoders.oploct(
            149 << 16, slot, self.backpack[slot][0], loc_id, self.player.cur_x + 1, self.player.cur_z)
        self.inputs._handle_client_packet(self.player, opcode, payload)
        process_interaction(self.player, None, self.bus, 1)

    def test_compost_bin_precedes_raw_food_and_range_uses_item_handler(self):
        from content.skills.cooking.cooking import CookingPlugin
        from content.skills.farming.farming import FarmingPlugin

        cooking = CookingPlugin()
        cooking.registry = Mock()
        cooking._nodes = cooking._resolve_nodes(self.server)
        cooking._on_use = Mock(wraps=cooking._on_use)
        cooking._register_hooks(self.bus, self.server)
        raw = next(food.raw_id for food in cooking._nodes.values() if food.byproduct_id)
        stove = next(loc for loc, surface in cooking._surfaces.items() if surface.kind == "range")
        farming = FarmingPlugin()
        farming.registry = Mock()
        farming._bin_variants.add(7808)
        farming._on_item_on_bin = Mock(return_value=False)
        farming._register_hooks(self.bus, self.server)
        self.backpack[0] = (raw, 1)
        with patch.object(cooking, "_begin_cooking") as cook:
            self.use_on_loc(0, 7808)
            farming._on_item_on_bin.assert_called_once()
            cooking._on_use.assert_not_called()
            cook.assert_not_called()
            self.use_on_loc(0, stove)
            cook.assert_called_once_with(self.player, cooking._nodes[raw], cooking._surfaces[stove], 1)

    def test_soda_ash_requires_heat_and_pays_on_second_tick_before_glass(self):
        from content.skills.crafting.crafting import CraftingPlugin
        from content.skills.crafting.crafting_defs import FURNACES, MOLTEN_GLASS_XP

        CraftingPlugin().startup(self.bus, self.server)
        before = self.player.stats[STAT_CRAFTING][1]
        self.backpack[:3] = [(401, 1), (401, 1), (1783, 1)]
        self.use_on_loc(0, 7808)  # Compost bin
        self.assertIsNone(getattr(self.player, "pending_skill_menu", None))
        self.use_on_loc(0, sym_resolve.resolve_sym("loc", "range"))
        self.reply(2)
        self.ticks(1)
        self.assertEqual(self.player.crafting_task.anim, 896)
        self.assertEqual(self.backpack[0], (401, 1))
        self.ticks(2)
        self.assertEqual(self.backpack[:2], [(1781, 1), (401, 1)])
        self.ticks(1)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(self.backpack[:2], [(1781, 1), (1781, 1)])
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before)
        self.use_on_loc(0, next(iter(FURNACES)))
        self.reply(1)
        self.ticks(2)
        self.assertEqual(self.backpack[:3], [(1775, 1), (1781, 1), (1925, 1)])
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before + MOLTEN_GLASS_XP * 100)

    def test_sand_on_furnace_returns_bucket_before_xp_and_keeps_paid_glass(self):
        from api.skills.skill_xp import stat_advance
        from content.skills.crafting.crafting import CraftingPlugin
        from content.skills.crafting.crafting_defs import FURNACES

        CraftingPlugin().startup(self.bus, self.server)
        self.backpack[:] = [(1783, 1), (1781, 1)] * 2 + [(385, 1)] * 24
        before = self.player.stats[STAT_CRAFTING][1]
        awards = []

        def award(player, stat, xp):
            awards.append((stat, xp, self.backpack[:2]))
            return stat_advance(player, stat, xp)

        self.use_on_loc(0, FURNACES[0])
        self.reply(2)
        with patch("api.skills.skilling_products.stat_advance", side_effect=award):
            self.ticks(1)
            self.assertEqual(self.backpack[:2], [(1783, 1), (1781, 1)])
            self.assertEqual(awards, [])
            self.ticks(2)
            self.assertEqual(awards, [(STAT_CRAFTING, 20, [(1775, 1), (1925, 1)])])
            self.backpack[3] = None
            self.ticks(3)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(self.backpack[:4], [(1775, 1), (1925, 1), (1783, 1), None])
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before + 2000)

    def test_molten_glass_aborts_without_partial_payment(self):
        from content.skills.crafting.crafting import CraftingPlugin
        from content.skills.crafting.crafting_defs import FURNACES

        CraftingPlugin().startup(self.bus, self.server)
        before = self.player.stats[STAT_CRAFTING][1]
        for failure in ("missing sand", "no bucket space", "walk"):
            with self.subTest(failure=failure):
                self.backpack[:] = [(1781, 1), (1783, 1)] + [None] * 26
                self.use_on_loc(0, FURNACES[0])
                self.reply(1)
                self.ticks(1)
                self.assertIsNotNone(self.player.crafting_task)
                if failure == "missing sand":
                    self.backpack[1] = None
                elif failure == "no bucket space":
                    # A stacked remainder leaves only one output slot.
                    self.backpack[1:] = [(1783, 2)] + [(385, 1)] * 26
                else:
                    self.walk_click()
                inventory = self.backpack[:]
                self.ticks(3)
                self.assertIsNone(self.player.crafting_task)
                self.assertEqual(self.backpack[:], inventory)
                self.assertEqual(self.player.stats[STAT_CRAFTING][1], before)

    def test_soda_ash_cancel_missing_input_and_late_space_loss(self):
        from content.skills.crafting.crafting import CraftingPlugin

        CraftingPlugin().startup(self.bus, self.server)
        before = self.player.stats[STAT_CRAFTING][1]
        self.backpack[0] = (401, 1)
        self.use_on_loc(0, sym_resolve.resolve_sym("loc", "range"))
        self.close_modal()
        self.reply(1)
        self.assertIsNone(getattr(self.player, "crafting_task", None))

        self.use_on_loc(0, sym_resolve.resolve_sym("loc", "forestry_fire"))
        self.reply(1)
        self.ticks(2)
        self.assertEqual(self.backpack[0], (1781, 1))
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], before)

        for target, failure in (("roving_fire", "walk"), ("fire", "missing"), ("fire_cook", "full")):
            with self.subTest(target=target):
                self.backpack[0] = (401, 2)
                self.use_on_loc(0, sym_resolve.resolve_sym("loc", target))
                self.reply(2)
                self.ticks(1)
                self.assertEqual(self.player.crafting_task.anim, 897)
                if failure == "walk":
                    self.walk_click()
                elif failure == "missing":
                    self.backpack[0] = None
                else:
                    self.backpack[1:] = [(385, 1)] * 27
                inventory = self.backpack[:]
                self.ticks(3)
                self.assertIsNone(self.player.crafting_task)
                self.assertEqual(self.backpack[:], inventory)
                self.assertEqual(self.player.stats[STAT_CRAFTING][1], before)

    def start_crafting(self):
        from content.skills.crafting.crafting import CraftingPlugin

        plugin = CraftingPlugin()
        plugin.startup(self.bus, self.server)
        self.player.stats[STAT_CRAFTING] = [99, xp_for_level(99) * 100]
        return plugin

    def test_gem_repeats_award_cut_and_crush_before_each_message(self):
        plugin = self.start_crafting()
        self.player.stats[STAT_CRAFTING][0] = 50
        self.backpack[2] = (1625, 1)
        self.use(1625, 1755)
        self.reply(2)
        initial = self.player.stats[STAT_CRAFTING][1]
        results = []

        def record(player, message):
            results.append((message, inv_count(self.backpack, 1609), inv_count(self.backpack, 1633),
                            player.stats[STAT_CRAFTING][1] - initial))

        with (patch.object(plugin.rng, "random", side_effect=[0.0, 0.999]),
              patch("content.skills.crafting.crafting.mes", side_effect=record)):
            self.ticks(1)
            self.assertEqual(inv_count(self.backpack, 1625), 2)
            self.ticks(2)
            self.assertEqual(inv_count(self.backpack, 1625), 1)
            self.ticks(2)
        self.assertEqual(results, [
            ("You cut the opal.", 1, 0, 1500),
            ("You mis-hit the chisel and smash the opal to pieces!", 1, 1, 1880),
        ])
        self.assertEqual(inv_count(self.backpack, 1755), 1)
        self.assertIsNone(self.player.crafting_task)

    def test_gem_single_cut_stops_before_roll_if_chisel_is_lost(self):
        plugin = self.start_crafting()
        self.player.stats[STAT_CRAFTING][0] = 50
        self.use(1755, 1625)
        self.ticks(1)
        self.backpack[0] = None
        xp = self.player.stats[STAT_CRAFTING][1]
        with patch.object(plugin.rng, "random", return_value=0.0) as roll:
            self.ticks(1)
            roll.assert_not_called()
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(self.backpack[1], (1625, 1))
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], xp)

    def test_gem_amethyst_rechecks_selected_level_tool_and_interruption(self):
        self.start_crafting()
        xp = self.player.stats[STAT_CRAFTING][1]
        for change in ("before_reply", "boost", "walk", "complete"):
            with self.subTest(change=change):
                self.player.stats[STAT_CRAFTING][0] = 89
                self.use(1755, 21347)
                if change == "before_reply":
                    self.backpack[0] = None
                self.reply(1, slot=3)
                if change == "before_reply":
                    self.assertIsNone(getattr(self.player, "crafting_task", None))
                self.ticks(1)
                if change == "boost":
                    self.player.stats[STAT_CRAFTING][0] = 88
                elif change == "walk":
                    self.walk_click()
                self.ticks(2)
                self.assertIsNone(getattr(self.player, "crafting_task", None))
                complete = change == "complete"
                self.assertEqual(inv_count(self.backpack, 21347), 0 if complete else 1)
                self.assertEqual(inv_count(self.backpack, 25853), 8 if complete else 0)
                self.assertEqual(self.player.stats[STAT_CRAFTING][1] - xp, 6000 if complete else 0)

    def open_gold(self):
        from content.skills.crafting.crafting import CraftingPlugin

        CraftingPlugin().startup(self.bus, self.server)
        self.player.stats[STAT_CRAFTING] = [99, xp_for_level(99) * 100]
        self.backpack[:4] = [(1592, 1)] + [(2357, 1)] * 3
        self.use_on_loc(1, 2030)

    def test_closed_gold_buttons_cannot_change_quantity_or_start_production(self):
        self.open_gold()
        self.assertEqual(self.player.varps.get_varp(2224), 1)
        self.close_modal()
        before = self.backpack[:]
        for child in (61, 63, 8):
            with self.subTest(child=child):
                self.button(446, child)
                self.assertEqual(self.player.varps.get_varp(2224), 1)
                self.assertIsNone(self.player.pending_input)
                self.assertIsNone(getattr(self.player, "crafting_task", None))
        self.ticks(15)
        self.assertEqual(self.backpack[:], before)
        self.assertEqual(self.player.stats[STAT_CRAFTING][1], xp_for_level(99) * 100)

    def test_gold_quantity_changes_supersede_prompts_and_duplicate_products(self):
        self.open_gold()
        for child, expected in ((61, 5), (62, 10), (64, 28), (60, 1)):
            with self.subTest(child=child):
                self.button(446, 63)
                self.assertIsNotNone(self.player.pending_input)
                self.button(446, child)
                self.count_reply(7)
                self.assertEqual(self.player.varps.get_varp(2224), expected)
        for amount, expected in ((0, 1), (50, 28), (-2, 2)):
            with self.subTest(amount=amount):
                self.button(446, 63)
                self.button(446, 61, op=2)
                self.count_reply(amount)
                self.count_reply(10)
                self.assertEqual(self.player.varps.get_varp(2224), expected)
        self.button(446, 63)
        self.button(446, 8)
        task = self.player.crafting_task
        self.ticks(1)
        self.button(446, 8)
        self.count_reply(22)
        self.assertIs(self.player.crafting_task, task)
        self.assertEqual(self.player.varps.get_varp(2224), 2)
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 1635), 2)
        self.assertIsNone(self.player.crafting_task)

    def test_silver_replaces_gold_without_accepting_its_clicks_or_reply(self):
        from content.skills.crafting.crafting import FURNACES

        self.open_gold()
        self.button(446, 63)
        self.backpack[4:8] = [(1609, 1), (2355, 1)] * 2
        self.bus.publish("loc_u_obj", 2355, session=self.player, info=dict(id=next(iter(FURNACES)), obj=2355))
        self.count_reply(5)
        self.assertEqual(self.player.varps.get_varp(2224), 1)
        self.button(6, 35)
        self.button(446, 61)
        self.button(446, 8)
        self.assertEqual(self.player.open_modal_ifaces, [6])
        self.assertEqual(self.player.varps.get_varp(2224), 1)
        self.count_reply(2)
        self.button(6, 7)
        self.button(6, 33)
        self.ticks(6)
        self.assertEqual(inv_count(self.backpack, 21081), 2)
        self.assertEqual(inv_count(self.backpack, 2357), 3)
        self.assertEqual(self.player.varps.get_varp(2224), 2)

    def test_command_replacement_cancels_make_x_but_overlay_does_not(self):
        from api.cheat.commands import cmd_if
        from api.player_output.ui_api import if_open_overlay

        self.open_gold()
        self.button(446, 63)
        if_open_overlay(self.player, 289)
        self.count_reply(2)
        self.assertEqual(self.player.varps.get_varp(2224), 2)
        self.button(446, 63)
        cmd_if(self.player, self.server, ["100"])
        self.count_reply(7)
        self.button(446, 8)
        self.assertEqual(self.player.open_modal_ifaces, [100])
        self.assertEqual(self.player.varps.get_varp(2224), 2)
        self.assertIsNone(getattr(self.player, "crafting_task", None))

    def test_logout_discards_gold_input_and_buttons(self):
        self.open_gold()
        self.button(446, 63)
        PlayerLogoutProcess({1: self.player}, Mock(), None, self.bus).queue_logout(self.player)
        self.count_reply(3)
        self.button(446, 61)
        self.button(446, 8)
        self.assertEqual(self.player.varps.get_varp(2224), 1)
        self.assertIsNone(getattr(self.player, "crafting_task", None))

    def open_tanner(self):
        from content.skills.crafting.crafting import CraftingPlugin

        CraftingPlugin().startup(self.bus, self.server)
        self.bus.publish("npc_op3", 3231, session=self.player)

    def test_tan_x_empty_requests_spend_nothing_and_allow_retry(self):
        self.open_tanner()
        self.backpack[:3] = [(995, 6), (1739, 1), (1739, 1)]
        before = self.backpack[:]
        for amount in (0, -2147483648):
            self.button(324, 133)
            self.count_reply(amount)
            self.count_reply(1)
            self.assertEqual(self.backpack[:], before)
            self.assertIsNone(self.player.pending_input)
            self.assertEqual(self.player.open_modal_ifaces, [324])
        self.button(324, 133)
        self.count_reply(-2)
        self.assertEqual(inv_count(self.backpack, 1743), 2)
        self.assertEqual(inv_count(self.backpack, 995), 0)
        self.assertEqual(self.player.open_modal_ifaces, [])

    def test_tanning_refusal_cancels_old_prompt_and_rechecks_live_hides(self):
        self.open_tanner()
        self.backpack[0] = (995, 2)
        self.button(324, 132)
        self.button(324, 149)
        self.assertIsNone(self.player.pending_input)
        self.assertEqual(self.player.open_modal_ifaces, [324])
        self.backpack[1:4] = [(1739, 1)] * 3
        self.count_reply(2)
        self.button(324, 141)
        self.assertEqual(self.player.open_modal_ifaces, [324])
        self.assertEqual(inv_count(self.backpack, 1739), 3)
        self.assertEqual(inv_count(self.backpack, 995), 2)
        self.backpack[4] = (995, 8)
        self.button(324, 133)
        self.backpack[1] = None
        self.count_reply(5)
        self.assertEqual(inv_count(self.backpack, 1743), 2)
        self.assertEqual(inv_count(self.backpack, 995), 4)
        self.assertEqual(self.player.open_modal_ifaces, [])

    def test_tan_x_cannot_charge_after_reopening_delay_or_logout(self):
        self.open_tanner()
        self.backpack[:2] = [(995, 1), (1739, 1)]
        before = self.backpack[:]
        self.button(324, 132)
        self.bus.publish("npc_op1", 3231, session=self.player)
        self.count_reply(1)
        self.assertEqual(self.backpack[:], before)
        self.button(324, 132)
        delay(self.player, 1)
        self.count_reply(1)
        self.ticks(1)
        self.count_reply(1)
        self.assertEqual(self.backpack[:], before)
        self.button(324, 132)
        self.assertIsNotNone(self.player.pending_input)
        PlayerLogoutProcess({1: self.player}, Mock(), None, self.bus).queue_logout(self.player)
        self.count_reply(1)
        self.assertIsNone(self.player.pending_input)
        self.assertEqual(self.backpack[:], before)

    def test_tan_all_rolls_back_both_inputs_when_output_does_not_fit(self):
        self.open_tanner()
        self.backpack[:] = [(995, 7), (1739, 2)] + [(385, 1)] * 26
        self.backpack.clear_modified()
        before = self.backpack[:]
        self.button(324, 125)
        self.assertEqual(self.backpack[:], before)
        self.assertFalse(self.backpack.modified)
        self.assertEqual(self.player.open_modal_ifaces, [324])
        self.backpack[2] = None
        self.button(324, 125)
        self.assertEqual(inv_count(self.backpack, 1743), 2)
        self.assertEqual(inv_count(self.backpack, 995), 1)
        self.assertEqual(self.player.open_modal_ifaces, [])

    def test_free_tanning_needs_only_hides_and_tan_five_respects_limit(self):
        from content.skills.crafting import crafting

        free = crafting.TanLeatherDef(1739, 1741, 0, 1)
        with patch.object(crafting, "TAN_LEATHERS", (free,)):
            self.open_tanner()
            self.backpack[:6] = [(1739, 1)] * 6
            self.button(324, 140)
        self.assertEqual(inv_count(self.backpack, 1741), 5)
        self.assertEqual(inv_count(self.backpack, 1739), 1)
        self.assertEqual(self.player.open_modal_ifaces, [])

    def test_tanning_rechecks_hides_and_payment_after_prompt(self):
        from content.skills.crafting.crafting import CraftingPlugin

        CraftingPlugin().startup(self.bus, self.server)
        self.backpack[:4] = [(995, 3)] + [(1739, 1)] * 3
        self.bus.publish("npc_op1", 3231, session=self.player)
        self.button(324, 132)
        self.close_modal()
        self.bus.publish("npc_op1", 3231, session=self.player)
        self.count_reply(2)
        self.assertEqual(inv_count(self.backpack, 1739), 3)
        self.button(324, 132)
        self.backpack[0] = (995, 1)
        self.count_reply(3)
        self.button(324, 132)
        self.assertIsNone(self.player.pending_input)
        self.assertEqual(inv_count(self.backpack, 1741), 1)
        self.assertEqual(inv_count(self.backpack, 995), 0)
        self.backpack[0] = (995, 2)
        self.button(324, 124)
        self.assertEqual(inv_count(self.backpack, 1739), 2)
        self.bus.publish("npc_op1", 3231, session=self.player)
        self.button(324, 148)
        self.assertEqual(inv_count(self.backpack, 1739), 1)

    def prepare_anvil(self):
        from api.parsers.component_names import COMPONENT_EVENTS
        from api.skills.skill_registry import SkillRegistry
        from content.skills.smithing.smithing import SmithingPlugin

        self.enterContext(patch.dict(COMPONENT_EVENTS))
        self.server.skill_registry = SkillRegistry()
        self.server.dumps_loader = self.loader
        smithing = SmithingPlugin()
        smithing.startup(self.bus, self.server)
        self.backpack[:4] = [(2347, 1)] + [(2349, 1)] * 3
        return sym_resolve.resolve_sym("loc", "anvil")

    def test_anvil_prefers_current_then_best_held_bar_and_keeps_saved_count(self):
        from api.stats.stats import STAT_SMITHING
        from content.skills.smithing.smithing_defs import VARBIT_SMITHING_BAR_TYPE
        from engine.interact.interaction_ops import resolve_op

        anvil = self.prepare_anvil()
        self.player.stats[STAT_SMITHING][0] = 99
        event, key = resolve_op(self.bus, "loc", 1, anvil, "Smith")
        self.backpack[4] = (2351, 1)
        self.use_on_loc(1, anvil)
        self.button(312, 4)
        self.close_modal()
        for expected in (1, 2):
            self.bus.publish(event, key, session=self.player, info={"id": anvil})
            self.assertEqual(self.player.open_modal_ifaces, [312])
            self.assertEqual(self.player.varps.get_varbit(VARBIT_SMITHING_BAR_TYPE), expected)
            self.assertEqual(self.player.varps.get_varp(2224), 5)
            self.close_modal()
            self.backpack[1:4] = [None] * 3

    def test_explicit_bar_and_product_cost_limit_the_run_without_changing_make_x(self):
        from api.stats.stats import STAT_SMITHING
        from content.skills.smithing.smithing_defs import VARBIT_SMITHING_BAR_TYPE

        anvil = self.prepare_anvil()
        self.player.stats[STAT_SMITHING][0] = 99
        self.backpack[4] = (2351, 1)
        self.player.varps.set_varbit(VARBIT_SMITHING_BAR_TYPE, 2)
        self.use_on_loc(1, anvil)
        self.assertEqual(self.player.varps.get_varbit(VARBIT_SMITHING_BAR_TYPE), 1)
        self.button(312, 6)
        self.count_reply(99)
        self.button(312, 11)  # Bronze scimitar costs two bars.
        self.assertEqual(self.player.smithing_task.count, 1)
        self.assertEqual(self.player.varps.get_varp(2224), 28)
        self.backpack[5] = (2349, 1)
        self.ticks(10)
        self.assertEqual(inv_count(self.backpack, 1321), 1)
        self.assertEqual(inv_count(self.backpack, 2351), 1)

    def test_gold_all_limits_run_to_bars_at_product_click(self):
        self.open_gold()
        self.button(446, 64)
        self.backpack[2:4] = [None, None]
        self.button(446, 8)
        self.assertEqual(self.player.crafting_task.count, 1)
        self.assertEqual(self.player.varps.get_varp(2224), 28)
        self.backpack[2] = (2357, 1)
        self.ticks(6)
        self.assertEqual(inv_count(self.backpack, 1635), 1)

    def test_death_discards_anvil_prompt_and_product_buttons(self):
        from api.stats.stats import STAT_SMITHING

        self.use_on_loc(1, self.prepare_anvil())
        self.button(312, 6)
        self.assertIsNotNone(self.player.pending_input)
        xp = self.player.stats[STAT_SMITHING][1]
        player_death(self.player, self.player.combat)
        self.count_reply(3)
        self.button(312, 9)
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 2349), 3)
        self.assertEqual(inv_count(self.backpack, 1205), 0)
        self.assertEqual(self.player.stats[STAT_SMITHING][1], xp)
        self.assertIsNone(self.player.pending_input)
        self.assertFalse(self.player.open_modal_ifaces)

    def test_equipping_first_dagger_cancels_anvil_repeat(self):
        from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_RIGHTHAND
        from api.inv_plugin.combat_equipment_ops import EquipCtx
        from api.stats.stats import STAT_SMITHING

        self.server.combat_system.equip_ctx = EquipCtx(
            EquipmentDefs(self.server.entity_defs), self.server, None, None, None)
        self.use_on_loc(1, self.prepare_anvil())
        self.button(312, 4)
        self.button(312, 9)
        self.ticks(5)
        self.assertIsNotNone(self.player.smithing_task)
        xp = self.player.stats[STAT_SMITHING][1]
        (opcode, _), data = client_encoders.if_buttonx(149 << 16, 3, 1, 1205)
        with patch("api.inv_plugin.combat_equipment_ops.after_equipment_change"):
            self.inputs._handle_client_packet(self.player, opcode, data)
        self.assertEqual(self.worn[WEARPOS_RIGHTHAND][0], 1205)
        self.assertIsNone(self.player.smithing_task)
        self.ticks(10)
        self.assertEqual(inv_count(self.backpack, 2349), 2)
        self.assertEqual(self.player.stats[STAT_SMITHING][1], xp)

    def test_logout_stops_fletching_before_payment(self):
        stat = self.start_fletching()
        self.use(946, 1511)
        self.reply(1)
        self.ticks(2)
        self.assertIsNotNone(self.player.fletching_task)
        xp = self.player.stats[stat][1]
        PlayerLogoutProcess({1: self.player}, Mock(), None, self.bus).queue_logout(self.player)
        self.ticks(3)
        self.assertIsNone(self.player.fletching_task)
        self.assertEqual(inv_count(self.backpack, 1511), 1)
        self.assertEqual(self.player.stats[stat][1], xp)

    def test_anvil_losing_hammer_between_payments_preserves_second_bar(self):
        anvil = self.prepare_anvil()
        self.use_on_loc(1, anvil)
        self.button(312, 6)
        self.count_reply(2)
        self.button(312, 9)
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 1205), 1)
        self.backpack[0] = None
        with patch("content.skills.smithing.smithing.mes") as message:
            self.ticks(5)
            message.assert_called_once_with(self.player, "You need a hammer to work the metal with.")
        self.assertEqual(inv_count(self.backpack, 2349), 2)
        self.assertEqual(inv_count(self.backpack, 1205), 1)
        self.assertIsNone(self.player.smithing_task)

    def test_anvil_count_close_reopen_and_tool_validation(self):
        anvil = self.prepare_anvil()

        def open_anvil():
            self.use_on_loc(1, anvil)
            self.assertEqual(self.player.open_modal_ifaces, [312])

        open_anvil()
        self.button(312, 6)
        self.close_modal()
        self.button(312, 4)
        self.button(312, 9)
        self.button(312, 6)
        self.assertIsNone(self.player.pending_input)
        self.assertIsNone(getattr(self.player, "smithing_task", None))
        open_anvil()
        self.count_reply(3)
        self.assertEqual(self.player.varps.get_varp(2224), 1)
        self.button(312, 4)
        self.assertEqual(self.player.varps.get_varp(2224), 5)
        self.backpack[0] = None
        self.button(312, 9)
        self.assertIsNone(getattr(self.player, "smithing_task", None))
        self.backpack[0] = (2347, 1)
        open_anvil()
        self.button(312, 6)
        self.count_reply(2)
        self.button(312, 9)
        self.ticks(1)
        self.button(312, 9)
        self.ticks(9)
        self.assertEqual(inv_count(self.backpack, 1205), 2)
        self.assertIsNone(self.player.smithing_task)

    def wine_menu(self):
        self.backpack[2:4] = [(1987, 1), (1937, 1)]
        self.use(1987, 1937)

    def test_revoked_wine_choice_cannot_start_production(self):
        self.wine_menu()
        self.player.ui.clear_events(270)
        self.reply(1)
        self.ticks(2)
        self.assertTrue(self.player.ui.contains_modal(270))
        self.assertEqual(inv_count(self.backpack, 1987), 2)
        self.assertEqual(inv_count(self.backpack, 1995), 0)

    def test_delayed_wine_choice_closes_without_starting_production(self):
        self.wine_menu()
        before = self.backpack[:]
        delay(self.player, 2)
        self.reply(1)
        self.assertFalse(self.player.ui.contains_modal(270))
        self.ticks(2)
        self.reply(1)
        self.ticks(22)
        self.assertEqual(self.backpack[:], before)

    def test_closed_wine_menu_cannot_restart_production(self):
        self.wine_menu()
        before = self.backpack[:]
        (opcode, _), payload = client_encoders.close_modal()
        self.inputs._handle_client_packet(self.player, opcode, payload)
        self.reply(2)
        self.ticks(22)
        self.assertEqual(self.backpack[:], before)
        self.assertEqual(self.player.stats[STAT_COOKING][1], xp_for_level(99) * 100)

    def walk_click(self):
        from net.packet_framing import JagBuf
        from net.protocol_defs_r243 import ClientProt

        self.player.running = False
        move = JagBuf()
        move.p2(3204)
        move.p2_alt3(3200)
        move.p1_alt1(0)
        self.inputs._handle_client_packet(self.player, ClientProt.MOVE_GAMECLICK[0], bytes(move.data[:move.pos]))
        self.assertEqual(self.player.target_x, 3204)

    def test_walk_cancels_first_anvil_payment_before_moving(self):
        self.use_on_loc(1, self.prepare_anvil())
        self.button(312, 9)
        self.ticks(4)
        self.assertIsNotNone(self.player.smithing_task)
        self.walk_click()
        self.assertIsNone(self.player.smithing_task)
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 2349), 3)

    def test_walk_cancels_menu_before_route_advances(self):
        self.wine_menu()
        self.walk_click()
        self.reply(2)
        self.ticks(3)
        self.assertEqual(inv_count(self.backpack, 1987), 2)

    def test_logout_discards_unanswered_menu(self):
        self.wine_menu()
        logout = PlayerLogoutProcess({1: self.player}, Mock(), None, self.bus)
        logout.queue_logout(self.player)
        self.reply(2)
        self.ticks(3)
        self.assertEqual(inv_count(self.backpack, 1987), 2)
        self.assertIsNone(self.player.pending_skill_menu)

    def test_invalid_replies_and_duplicate_do_not_change_the_run(self):
        self.wine_menu()
        for quantity, slot in ((2, 1), (29, 0), (65535, 0)):
            with self.subTest(quantity=quantity, slot=slot):
                self.reply(quantity, slot)
                self.assertIsNotNone(self.player.pending_skill_menu)
                self.assertIsNone(getattr(self.player, "wine_task", None))
        self.reply(1)
        self.ticks(1)
        self.reply(2)
        self.ticks(1)
        self.assertEqual(inv_count(self.backpack, 1995), 1)
        self.ticks(2)
        self.assertEqual(inv_count(self.backpack, 1995), 1)

    def test_chat_replacement_drops_both_old_skill_and_old_message_callbacks(self):
        self.wine_menu()
        callback = Mock()
        dialogs.mesbox(self.player, "Continue", callback)
        self.reply(2)
        self.ticks(3)
        self.assertEqual(inv_count(self.backpack, 1987), 2)
        self.wine_menu()
        (opcode, _), payload = client_encoders.resume_pause_button((229 << 16) | 4, 0)
        self.inputs._handle_client_packet(self.player, opcode, payload)
        callback.assert_not_called()
        self.reply(1)
        self.ticks(2)
        self.assertEqual(inv_count(self.backpack, 1995), 1)

    def test_two_players_use_different_menus_and_only_latest_selection_survives(self):
        from content.skills.cooking.milk_churning import MilkChurningPlugin
        from engine.game.inv import _get_inv

        MilkChurningPlugin().startup(self.bus, self.server)
        churn = sym_resolve.resolve_sym("loc", "dairy_churn")
        other, _ = self.new_player("Churn")
        other.combat = CombatState()
        other.player_info_state = PlayerInfoState(2)
        other.stats = init_stats()
        other.stats[STAT_COOKING] = [99, xp_for_level(99) * 100]
        _get_inv(other)[0] = (6697, 1)
        self.bus.publish("loc_op1", churn, session=self.player)
        self.wine_menu()
        self.bus.publish("loc_op1", churn, session=other)
        self.reply(1, slot=2)
        self.reply(2)
        self.reply(1, slot=2, player=other)
        self.ticks(3)
        for _ in range(8):
            self.bus.publish_unbound("player_tick", session=other)
        self.assertEqual(inv_count(self.backpack, 1995), 2)
        self.assertEqual(_get_inv(other)[0], (1985, 1))

    def test_flour_and_water_select_dough_by_displayed_slot(self):
        plugin = CookingComboPlugin()
        plugin.startup(self.bus, self.server)
        self.use(1933, 1929)
        entries = plugin._groups[frozenset((1933, 1929))]
        self.reply(1, slot=1)
        self.ticks(entries[1].combo.delay)
        self.assertEqual(inv_count(self.backpack, entries[1].product_id), 1)

    def test_all_combo_choices_count_one_make_per_complete_set(self):
        from content.skills.cooking.cooking_combo_defs import COMBOS

        plugin = CookingComboPlugin()
        plugin.startup(self.bus, self.server)
        recipes = {recipe for group in plugin._groups.values() for recipe in group}
        self.assertEqual({recipe.combo for recipe in recipes}, set(COMBOS))
        for recipe in recipes:
            with self.subTest(product=recipe.name):
                # Two complete sets, mixing the first and last alternatives.
                stock = [(group[index][0], 1) for group in recipe.inputs for index in (0, -1)]
                self.assertEqual(recipe.makes_available(stock), 2)
                self.assertEqual(recipe.makes_available(stock[:-1]), 1)
                self.assertEqual(recipe.makes_available(stock[:-2]), 0)

    def test_dough_pools_water_and_returns_each_vessel_in_recipe_order(self):
        CookingComboPlugin().startup(self.bus, self.server)
        self.backpack[2:6] = [(1933, 1), (1933, 1), (1929, 1), (1937, 1)]
        self.use(1921, 1933)  # Bowl first, with a bucket and a jug also held.
        menu = self.player.pending_skill_menu
        self.assertEqual([option.max_quantity for option in menu.options], [3] * 4)
        self.reply(28, slot=1)
        self.assertEqual(self.player.cooking_combo_task.count, 3)
        for made, (water, empty) in enumerate(((1937, 1935), (1929, 1925), (1921, 1923)), 1):
            self.ticks(3)
            self.assertEqual(inv_count(self.backpack, water), 0)
            self.assertEqual(inv_count(self.backpack, empty), 1)
            self.assertEqual(inv_count(self.backpack, 1931), made)
            self.assertEqual(inv_count(self.backpack, 1953), made)
        self.assertIsNone(self.player.cooking_combo_task)

    def test_dough_late_space_loss_keeps_second_payment_and_xp_atomic(self):
        CookingComboPlugin().startup(self.bus, self.server)
        xp = self.player.stats[STAT_COOKING][1]
        self.backpack[2:26] = [(1933, 1), (1929, 1)] + [(385, 1)] * 22
        self.use(1933, 1937)
        self.reply(2, slot=2)  # Pizza bases return both the pot and the water vessel.
        self.ticks(5)
        self.assertEqual(inv_count(self.backpack, 2283), 1)
        self.assertEqual(inv_count(self.backpack, 1935), 1)
        self.assertEqual(inv_count(self.backpack, 1931), 1)
        self.backpack[27] = (385, 1)
        before = self.backpack[:]
        with patch("api.player_output.ui_api._message") as message:
            self.ticks(1)
            message.assert_called_once_with(self.player, CookingComboPlugin.FULL_MSG)
        self.assertIsNone(self.player.cooking_combo_task)
        self.assertEqual(self.backpack[:], before)
        self.assertEqual(self.player.stats[STAT_COOKING][1] - xp, 100)

    def test_tuna_returns_a_bowl_only_for_the_corn_used_at_payment(self):
        CookingComboPlugin().startup(self.bus, self.server)
        for clicked, paid, bowls in ((5988, 7088, 1), (7088, 5988, 0)):
            with self.subTest(paid=paid):
                self.backpack.clear()
                self.use(clicked, 7086)
                self.ticks(2)
                self.backpack[0] = (paid, 1)
                self.ticks(1)
                self.assertEqual(inv_count(self.backpack, 7068), 1)
                self.assertEqual(inv_count(self.backpack, 1923), bowls)
                self.assertEqual(inv_count(self.backpack, paid), 0)
                self.assertIsNone(self.player.cooking_combo_task)

    def test_pizza_walk_preserves_first_reward_and_unpaid_ingredients(self):
        CookingComboPlugin().startup(self.bus, self.server)
        xp = self.player.stats[STAT_COOKING][1]
        self.backpack[2:4] = [(2289, 1), (2140, 1)]
        self.use(2142, 2289)
        self.reply(2)
        self.ticks(3)
        self.walk_click()
        self.ticks(2)
        self.assertEqual(self.backpack[:4], [(2293, 1), None, (2289, 1), (2140, 1)])
        self.assertEqual(self.player.stats[STAT_COOKING][1] - xp, 2600)
        self.assertIsNone(self.player.cooking_combo_task)

    def test_pizza_recounts_toppings_on_reply_and_switches_at_payment(self):
        CookingComboPlugin().startup(self.bus, self.server)
        self.backpack[2:4] = [(2289, 1), (2140, 1)]
        self.use(2289, 2142)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.backpack[3] = None
        self.reply(28)
        self.assertEqual(self.player.cooking_combo_task.count, 1)
        self.ticks(1)
        self.backpack[1] = (2140, 1)
        self.ticks(1)
        self.assertIsNone(self.player.cooking_combo_task)
        self.assertEqual(inv_count(self.backpack, 2293), 1)
        self.assertEqual(inv_count(self.backpack, 2140), 0)
        self.assertEqual(inv_count(self.backpack, 2289), 1)

    def test_pie_shortcut_stops_if_last_filling_disappears_before_payment(self):
        CookingComboPlugin().startup(self.bus, self.server)
        self.use(2140, 2315)
        self.assertEqual(self.player.cooking_combo_task.count, 1)
        self.ticks(2)
        self.backpack[0] = None
        self.ticks(1)
        self.assertIsNone(self.player.cooking_combo_task)
        self.assertEqual(inv_count(self.backpack, 2315), 1)
        self.assertEqual(inv_count(self.backpack, 2319), 0)

    def test_pineapple_counts_fruit_only_and_rechecks_knife_each_cut(self):
        CookingComboPlugin().startup(self.bus, self.server)
        self.backpack[2] = (2114, 1)
        self.use(946, 2114)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.backpack[3] = (2114, 1)
        self.reply(28)
        self.assertEqual(self.player.cooking_combo_task.count, 2)
        self.ticks(1)
        self.assertEqual(self.backpack[0], (946, 1))
        self.backpack[0] = None
        with patch("content.skills.cooking.cooking_combo.mes") as message:
            self.ticks(1)
            message.assert_called_once_with(self.player, "You need a knife to do that.")
        self.assertIsNone(self.player.cooking_combo_task)
        self.assertEqual(inv_count(self.backpack, 2118), 4)
        self.assertEqual(inv_count(self.backpack, 2114), 2)

    def test_chopping_without_bowl_refuses_and_walk_cancels_pending_cut(self):
        CookingComboPlugin().startup(self.bus, self.server)
        with patch("content.skills.cooking.cooking_combo.mes") as message:
            self.use(1982, 946)
            message.assert_called_once()
            self.assertIn("don't have everything", message.call_args.args[1])
        self.assertIsNone(getattr(self.player, "cooking_combo_task", None))
        self.backpack[2] = (1923, 1)
        self.use(1982, 946)
        self.ticks(1)
        self.assertIsNotNone(self.player.cooking_combo_task)
        self.walk_click()
        self.ticks(3)
        self.assertIsNone(self.player.cooking_combo_task)
        self.assertEqual(self.backpack[:3], [(1982, 1), (946, 1), (1923, 1)])

    def test_count_prompt_and_skill_menu_replace_each_other(self):
        from api.player_output.ui_api import count_dialog
        from net.protocol_defs_r243 import ClientProt

        callback = Mock()
        self.wine_menu()
        count_dialog(self.player, "How many?", callback)
        self.reply(1)
        self.ticks(2)
        self.assertEqual(inv_count(self.backpack, 1987), 2)
        self.wine_menu()
        self.inputs._handle_client_packet(self.player, ClientProt.RESUME_P_COUNTDIALOG[0], (2).to_bytes(4))
        callback.assert_not_called()
        self.reply(1)
        self.ticks(2)
        self.assertEqual(inv_count(self.backpack, 1995), 1)

    def test_crafting_menu_counts_inputs_without_consuming_tools(self):
        plugin = self.start_crafting()
        orb = sym_resolve.resolve_sym("obj", "water_orb")
        staff = sym_resolve.resolve_sym("obj", "water_battlestaff")
        for first, second, extra, product, ticks in (
            (1391, orb, [(orb, 1)], staff, 3),
            (22251, 1743, [(1743, 1)] * 3 + [(22251, 1), (4819, 29), (2347, 1)], 22269, 4),
            (1785, 1775, [], 1919, 3),
            (1063, 10113, [(1063, 1)], 10077, 4),
        ):
            with self.subTest(product=product):
                self.backpack.clear()
                self.backpack[2:2 + len(extra)] = extra
                self.use(first, second)
                self.assertEqual(self.player.pending_skill_menu.options[0].max_quantity, 1)
                self.reply(28)
                self.assertEqual(self.player.crafting_task.count, 1)
                self.ticks(ticks)
                self.assertEqual(inv_count(self.backpack, product), 1)
                self.assertIsNone(self.player.crafting_task)

    def test_pottery_counts_clay_then_only_the_selected_unfired_shape(self):
        plugin = self.start_crafting()
        self.backpack[:2] = [(1761, 1)] * 2
        plugin._on_potters_wheel(self.player)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.backpack[1] = None
        self.reply(28)
        self.assertEqual(self.player.crafting_task.count, 1)
        self.ticks(5)
        self.backpack[1:3] = [(1789, 1)] * 2
        plugin._on_pottery_oven_op(self.player)
        self.assertEqual([o.max_quantity for o in self.player.pending_skill_menu.options], [1, 2])
        self.reply(28)
        self.ticks(6)
        self.assertIsNone(self.player.crafting_task)
        self.assertEqual(self.backpack[:3], [(1931, 1), (1789, 1), (1789, 1)])

    def test_loom_requires_a_new_offer_after_restock_and_counts_complete_sets(self):
        plugin = self.start_crafting()
        self.backpack[:4] = [(5931, 1)] * 4
        plugin._on_loom_op(self.player)
        self.assertEqual([o.max_quantity for o in self.player.pending_skill_menu.options], [0, 1, 2, 0])
        self.backpack[4:16] = [(5933, 1)] * 12
        self.reply(28, slot=0)
        self.assertIsNone(getattr(self.player, "crafting_task", None))
        plugin._on_loom_op(self.player)
        self.backpack[15] = None
        self.reply(28, slot=0)
        self.assertEqual(self.player.crafting_task.count, 1)
        self.backpack[15] = (5933, 1)
        self.ticks(6)
        self.assertEqual(inv_count(self.backpack, 5376), 1)
        self.assertEqual(inv_count(self.backpack, 5933), 6)
        self.assertIsNone(self.player.crafting_task)

    def test_spinning_pools_alternatives_only_for_the_selected_recipe(self):
        plugin = self.start_crafting()
        self.backpack[:3] = [(9436, 1), (6051, 1), (1779, 1)]
        plugin._on_spin_wheel_op(self.player)
        self.assertEqual([o.max_quantity for o in self.player.pending_skill_menu.options], [0, 1, 2, 1, 0])
        self.backpack[3] = (6043, 1)
        self.reply(28, slot=2)
        self.assertEqual(self.player.crafting_task.count, 2)
        self.ticks(10)
        self.assertEqual(inv_count(self.backpack, 9438), 2)
        self.assertEqual(inv_count(self.backpack, 6051), 1)
        self.assertIsNone(self.player.crafting_task)

    def test_wheel_and_loom_keep_their_modes_and_selected_recipes(self):
        from api.player_output import ui_api
        from content.skills.crafting.crafting import CraftingPlugin

        plugin = CraftingPlugin()
        plugin.server = self.server
        production_task.bind(self.bus, "crafting_task")
        self.player.stats[STAT_CRAFTING] = [99, xp_for_level(99) * 100]
        for action, mode, materials, slot, ticks, product in (
            (plugin._on_spin_wheel_op, 16, [(1779, 1)], 1, 5, 1777),
            (plugin._on_loom_op, 35, [(5933, 1)] * 6, 0, 3, 5376),
        ):
            with self.subTest(action=action.__name__):
                self.backpack.clear()
                self.backpack[:len(materials)] = materials
                with patch.object(ui_api, "run_client_script", wraps=ui_api.run_client_script) as scripts:
                    action(self.player)
                setup = scripts.call_args.args
                self.assertEqual((setup[1], setup[2], setup[5 + slot]), (2046, mode, product))
                self.reply(1, slot=slot)
                self.ticks(ticks)
                self.assertEqual(inv_count(self.backpack, product), 1)

    def start_herblore(self):
        from content.skills.herblore.herblore import HerblorePlugin

        herbs = HerblorePlugin()
        herbs.startup(self.bus, self.server)
        self.player.stats[herbs.STAT] = [99, xp_for_level(99) * 100]
        return herbs.STAT

    def test_herblore_options_cap_each_recipe_even_after_restock(self):
        self.start_herblore()
        self.backpack[2:7] = [(249, 1), (251, 1)] + [(227, 1)] * 3
        self.use(227, 249)
        menu = self.player.pending_skill_menu
        self.assertEqual([(o.item_id, o.max_quantity) for o in menu.options], [(91, 2), (93, 1)])
        self.backpack[7] = (251, 1)
        self.reply(28, slot=1)
        self.ticks(4)
        self.assertEqual(inv_count(self.backpack, 93), 1)
        self.assertEqual(inv_count(self.backpack, 251), 1)
        self.assertEqual(inv_count(self.backpack, 249), 2)
        self.assertIsNone(self.player.herblore_task)

    def test_finished_potion_recounts_secondary_before_start(self):
        self.start_herblore()
        self.backpack[2:4] = [(91, 1), (221, 1)]
        self.use(221, 91)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.backpack[3] = None
        self.reply(28)
        self.assertEqual(inv_count(self.backpack, 121), 1)
        self.assertIsNone(self.player.herblore_task)
        self.backpack[3] = (221, 1)
        self.ticks(4)
        self.assertEqual(inv_count(self.backpack, 121), 1)

    def test_tar_counts_whole_batches_and_checks_pestle_before_animation(self):
        stat = self.start_herblore()
        self.backpack[2:5] = [(249, 1), (249, 1), (233, 1)]
        self.use(249, 1939, 1, 31)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.reply(28)
        self.assertEqual(self.player.herblore_task.count, 2)
        self.assertEqual(inv_count(self.backpack, 10142), 15)
        self.assertEqual(inv_count(self.backpack, 1939), 16)
        self.assertEqual(self.backpack[4], (233, 1))
        xp = self.player.stats[stat][1]
        self.backpack[4] = None
        with patch("api.player_output.output._play_player_anim") as animate:
            self.ticks(4)
            animate.assert_not_called()
        self.assertIsNone(self.player.herblore_task)
        self.assertEqual(inv_count(self.backpack, 1939), 16)
        self.assertEqual(self.player.stats[stat][1], xp)

    def test_tar_shortage_message_and_one_batch_shortcut(self):
        self.start_herblore()
        self.backpack[2:4] = [(233, 1), (249, 1)]
        with patch("content.skills.herblore.herblore.mes") as message:
            self.use(1939, 249, 14)
            message.assert_called_once_with(self.player, "You don't have all the ingredients needed to make this.")
        self.use(1939, 249, 29)
        self.assertEqual(inv_count(self.backpack, 10142), 15)
        self.assertEqual(inv_count(self.backpack, 1939), 14)
        self.assertIsNone(self.player.herblore_task)

    def test_cape_water_recipes_pay_only_cleaning_xp_after_exchange(self):
        from api.skills import skill_xp
        from content.skills.herblore.herblore_defs import CLEANING_HERBS, UNF_POTIONS, VIAL_WATER_ID

        stat = self.start_herblore()
        self.worn[1] = (13342, 1)
        water = {p.herb: p for p in UNF_POTIONS if p.base == VIAL_WATER_ID}
        self.assertEqual(len(water), 14)
        with patch.object(skill_xp, "XP_RATE", 1.125):
            for herb in CLEANING_HERBS:
                if herb.clean not in water:
                    continue
                with self.subTest(grimy=herb.grimy):
                    potion = water[herb.clean]
                    self.assertEqual(potion.xp, 0)
                    self.backpack.clear()
                    xp = self.player.stats[stat][1]
                    with patch.object(skill_xp, "_add_xp", wraps=skill_xp._add_xp) as award:
                        self.use(VIAL_WATER_ID, herb.grimy)
                    amount = round(herb.xp * 1.125 * 100)
                    award.assert_called_once_with(self.player, stat, amount)
                    self.assertEqual(self.player.stats[stat][1], xp + amount)
                    self.assertEqual(self.backpack[:2], [(potion.unf, 1), None])
                    self.assertIsNone(self.player.herblore_task)

    def test_cape_requires_back_slot_and_keeps_payment_atomic(self):
        stat = self.start_herblore()
        xp = self.player.stats[stat][1]
        self.worn[3] = (9774, 1)
        self.use(199, 227)
        self.assertEqual(self.backpack[:2], [(199, 1), (227, 1)])
        self.worn[3] = None
        self.worn[1] = (9775, 1)
        refused = ExchangePlan(ExchangeResult.MISSING_INPUT, None)
        with patch("engine.game.inv.inv_plan_exchange", return_value=refused) as plan:
            self.use(199, 227)
            plan.assert_called_once()
        self.assertEqual(self.backpack[:2], [(199, 1), (227, 1)])
        self.assertEqual(self.player.stats[stat][1], xp)
        self.assertIsNone(self.player.herblore_task)

    def test_cape_rechecks_reply_boost_and_walk_before_repeat(self):
        stat = self.start_herblore()
        for change in ("cape", "boost", "walk", "complete"):
            with self.subTest(change=change):
                self.backpack.clear()
                self.worn[1] = (13280, 1)
                self.player.stats[stat][0] = 5
                xp = self.player.stats[stat][1]
                self.backpack[2:4] = [(201, 1), (227, 1)]
                self.use(201, 227)
                if change == "cape":
                    self.worn[1] = None
                self.reply(2)
                self.ticks(3)
                self.assertEqual(inv_count(self.backpack, 93), 0 if change == "cape" else 1)
                if change == "boost":
                    self.player.stats[stat][0] = 4
                elif change == "walk":
                    self.walk_click()
                self.ticks(1)
                made = {"cape": 0, "boost": 1, "walk": 1, "complete": 2}[change]
                self.assertEqual(inv_count(self.backpack, 93), made)
                self.assertEqual(inv_count(self.backpack, 201), 2 - made)
                self.assertEqual(self.player.stats[stat][1], xp + 380 * made)
                self.assertIsNone(getattr(self.player, "herblore_task", None))

    def test_cape_uses_grimy_stock_and_rechecks_worn_cape(self):
        stat = self.start_herblore()
        self.worn[1] = (9774, 1)
        self.backpack[2:6] = [(199, 1), (227, 1), (249, 1), (227, 1)]
        self.use(199, 227)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.reply(28)
        self.assertEqual(inv_count(self.backpack, 91), 1)
        xp = self.player.stats[stat][1]
        self.worn[1] = None
        self.ticks(4)
        self.assertIsNone(self.player.herblore_task)
        self.assertEqual(inv_count(self.backpack, 199), 1)
        self.assertEqual(inv_count(self.backpack, 249), 1)
        self.assertEqual(inv_count(self.backpack, 227), 2)
        self.assertEqual(self.player.stats[stat][1], xp)

    def test_super_combat_menu_rechecks_all_four_ingredients_on_repeat(self):
        from content.skills.herblore.herblore import HerblorePlugin

        plugin = HerblorePlugin()
        plugin.startup(self.bus, self.server)
        self.player.stats[plugin.STAT] = [99, xp_for_level(99) * 100]
        self.backpack[:8] = [(269, 1), (2436, 1), (2440, 1), (2442, 1)] * 2
        self.use(269, 2436)
        self.assertEqual(self.player.pending_skill_menu.max_quantity, 2)
        self.reply(2)
        self.assertEqual(inv_count(self.backpack, 12695), 1)
        self.backpack[7] = None
        self.ticks(4)
        self.assertEqual(inv_count(self.backpack, 12695), 1)
        self.assertEqual(inv_count(self.backpack, 269), 1)
        self.assertIsNone(self.player.herblore_task)

    def test_unfinished_potion_menu_requires_level_and_uses_selected_quantity(self):
        from content.skills.herblore.herblore import HerblorePlugin

        herbs = HerblorePlugin()
        herbs.startup(self.bus, self.server)
        self.backpack[:4] = [(249, 1), (227, 1)] * 2
        self.player.stats[herbs.STAT] = [1, 0]
        self.use(249, 227)
        self.assertIsNone(getattr(self.player, "pending_skill_menu", None))
        self.assertEqual(inv_count(self.backpack, 249), 2)
        self.player.stats[herbs.STAT] = [3, xp_for_level(3) * 100]
        self.use(227, 249)
        self.reply(1)
        self.ticks(4)
        self.assertEqual(inv_count(self.backpack, 91), 1)
        self.assertEqual(inv_count(self.backpack, 249), 1)
