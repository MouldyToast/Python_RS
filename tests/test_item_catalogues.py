import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.player_output.interfaces import IfEvent
from content.interfaces import item_picker
from content.interfaces.tournament_supplies import tournament_supplies as supplies
from engine.game.inv import inv_count
from engine.game.player_queue import process_queues, process_timers, queue_action
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from net import client_encoders, interface_output
from net.protocol_defs_r243 import ClientProt
from tests.bank_fixture import BankPacketTestCase


class ItemCatalogueTests(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("engine.game.inv._STACKABLE", {995}))
        self.server._tournament_supplies_items = [385]
        supplies.TournamentSuppliesScript().startup(self.bus, self.server)
        item_picker.ItemPickerScript().startup(self.bus, self.server)

    def ticks(self, count=2):
        for tick in range(count):
            process_queues(self.player)
            self.bus.publish_unbound("player_tick", session=self.player, tick=tick)
            process_timers(self.player)

    def test_closed_supplies_cannot_configure_or_give_sharks(self):
        supplies.open_supplies(self.player, self.server)
        self.packet(client_encoders.close_modal())
        self.output.clear()
        self.ticks()
        configured = self.output[:]
        self.button(supplies.LIST_COMP, 4, 0, 385)
        self.reply(2)
        self.assertEqual(inv_count(self.backpack, 385), 0)
        self.assertEqual(configured, [])
        self.assertIsNone(self.player.pending_input)

    def test_supplies_do_not_accept_clicks_before_setup_or_after_logout(self):
        supplies.open_supplies(self.player, self.server)
        self.output.clear()
        self.ticks(1)
        self.button(supplies.LIST_COMP, 1, 0, 385)
        self.button(supplies.COMP_CATALOGUE_LIST, 1, 0)
        self.button(supplies.COMP_LOADOUT_APPLY, 1)
        self.assertTrue(self.backpack.is_empty())
        self.assertEqual(self.output, [])
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
        self.ticks()
        self.button(supplies.LIST_COMP, 4, 0, 385)
        self.assertIsNone(self.player.pending_input)
        self.assertEqual(self.output, [])

    def test_picker_claims_setup_and_stale_clicks_without_falling_through(self):
        component = item_picker.CANVAS
        key = component[0] << 16 | component[1]
        extended, ordinary = Mock(return_value=False), Mock()
        self.bus.subscribe("if_buttonx", key, extended)
        self.bus.subscribe("if_button", key, ordinary)
        item_picker.open_picker(self.player, self.server, "Shark")
        self.button(component, 1, 0, 385)
        self.ticks()
        self.button(component, 1, 0, 995)
        self.assertTrue(self.backpack.is_empty())
        extended.assert_not_called()
        ordinary.assert_not_called()

    def test_revoked_slot_op_cannot_grant_items_or_cancel_the_current_prompt(self):
        supplies.open_supplies(self.player, self.server)
        self.ticks()
        self.button(supplies.LIST_COMP, 4, 0, 385)
        prompt = self.player.pending_input
        self.assertIsNotNone(prompt)
        self.player.ui.set_events(*supplies.LIST_COMP, 0, 0, IfEvent.Op10)
        self.button(supplies.LIST_COMP, 1, 0, 385)
        self.assertTrue(self.backpack.is_empty())
        self.assertIs(self.player.pending_input, prompt)
        self.player.ui.set_events(*supplies.LIST_COMP, 0, 0, IfEvent.Op1)
        self.button(supplies.LIST_COMP, 1, 0, 385)
        self.assertEqual(inv_count(self.backpack, 385), 1)
        self.assertIsNone(self.player.pending_input)

    def test_legacy_apply_requires_a_writable_configured_modal(self):
        supplies.open_supplies(self.player, self.server)
        self.ticks()
        self.button(supplies.COMP_CATALOGUE_LIST, 1, 0)
        group, child = supplies.COMP_LOADOUT_APPLY
        packet = ClientProt.IF_BUTTON, (group << 16 | child).to_bytes(4, "big")
        self.player.main_modal_read_only = True
        self.packet(packet)
        self.assertTrue(self.backpack.is_empty())
        self.player.main_modal_read_only = False
        self.packet(packet)
        self.assertEqual(self.backpack[:], supplies.LOADOUTS[0]["inv"])

    def test_supply_slot_identity_ops_and_one_shot_count(self):
        self.server._tournament_supplies_items.append(995)
        supplies.open_supplies(self.player, self.server)
        self.ticks()
        self.button(supplies.LIST_COMP, 4, 0, 385)
        prompt = self.player.pending_input
        self.assertIsNotNone(prompt)
        for op, slot, item in ((1, -1, 385), (4, 2, 385), (1, 0, 995), (1, 0, -1),
                               (2, 1, 995), (3, 1, 995), (5, 0, 385), (10, 1, 385)):
            with self.subTest(op=op, slot=slot, item=item):
                self.output.clear()
                self.button(supplies.LIST_COMP, op, slot, item)
                self.assertIs(self.player.pending_input, prompt)
                self.assertEqual(self.output, [])
                self.assertTrue(self.backpack.is_empty())
        self.reply(2)
        self.reply(8)
        self.assertEqual(inv_count(self.backpack, 385), 2)
        self.button(supplies.LIST_COMP, 4, 1, 995)
        self.button(supplies.LIST_COMP, 2, 0, 385)
        self.reply(50)
        self.assertEqual(inv_count(self.backpack, 995), 0)
        self.assertEqual(inv_count(self.backpack, 385), 7)
        self.button(supplies.LIST_COMP, 3, 0, 385)
        self.button(supplies.LIST_COMP, 1, 1, 995)
        self.assertEqual(inv_count(self.backpack, 385), 17)
        self.assertEqual(inv_count(self.backpack, 995), 1)

    def test_replacement_and_same_picker_reopen_discard_prior_setup(self):
        from api.cheat.commands import dispatch

        dispatch(self.player, self.server, "supplies")
        self.ticks(1)
        dispatch(self.player, self.server, "item Shark")
        self.output.clear()
        self.ticks(1)
        self.button(supplies.LIST_COMP, 1, 0, 385)
        self.button(item_picker.CANVAS, 1, 0, 385)
        self.assertEqual(self.output, [])
        dispatch(self.player, self.server, "pick Coins")
        self.output.clear()
        self.ticks(1)
        self.assertEqual(self.output, [])
        self.ticks(1)
        self.button(item_picker.CANVAS, 1, 0, 385)
        self.assertTrue(self.backpack.is_empty())
        self.button(item_picker.CANVAS, 5, 1, 995)
        self.assertEqual(inv_count(self.backpack, 995), 100)

    def test_player_tick_can_replace_supplies_on_setup_tick(self):
        from api.cheat.commands import dispatch

        self.player.rebuild_sent = self.player.fully_ready = self.player.logged_in = True
        self.player.ticks_sent = 0
        main = PlayerMainProcess(self.bus, Mock(), Mock(), Mock())
        order = []

        def replace(session, tick, **_):
            order.append("tick")
            if tick == 2:
                dispatch(session, self.server, "pick Coins")

        async def run():
            dispatch(self.player, self.server, "supplies")
            queue_action(self.player, 2, lambda _: order.append("queue"))
            self.bus.subscribe_unbound("player_tick", replace)
            await main.process(self.player, 1)
            await main.process(self.player, 2)
            self.assertEqual(order, ["tick", "queue", "tick"])
            self.assertIsNone(self.player.main_modal_data)
            await main.process(self.player, 3)
            self.assertIsNone(self.player.main_modal_data)
            await main.process(self.player, 4)

        with patch.object(supplies, "_configure", wraps=supplies._configure) as old:
            asyncio.run(run())
            old.assert_not_called()
        self.button(item_picker.CANVAS, 5, 1, 995)
        self.assertEqual(inv_count(self.backpack, 995), 100)

    def test_picker_grants_only_occupied_slots_and_labelled_ops(self):
        from api.player_output.interfaces import IfEvent
        from net.interface_codecs import set_events

        item_picker.open_picker(self.player, self.server, "Shark")
        self.ticks()
        results, _ = item_picker._search(self.server, "Shark")
        mask = IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4 | IfEvent.Op5 | IfEvent.Op10
        self.assertEqual(self.output[-1][1], set_events(*item_picker.CANVAS, 0, len(results) - 1, mask))
        self.button(item_picker.CANVAS, 4, 0, 385)
        prompt = self.player.pending_input
        self.assertIsNotNone(prompt)
        for op, slot, item in ((9, 0, 385), (1, len(results), 385), (1, 1, 385), (4, 0, 386)):
            with self.subTest(op=op, slot=slot, item=item):
                self.button(item_picker.CANVAS, op, slot, item)
                self.assertIs(self.player.pending_input, prompt)
        self.reply(3)
        self.assertEqual(inv_count(self.backpack, 385), 3)
        self.button(item_picker.CANVAS, 4, 0, 385)
        self.button(item_picker.CANVAS, 10, 0, 385)
        self.reply(2)
        self.assertEqual(inv_count(self.backpack, 385), 3)
        self.assertEqual(self.output[-1], interface_output.trigger_on_dialog_abort())
        self.assertIn(self.server.entity_defs.objs[385].raw["desc"].encode(), self.output[-2][1])

    def test_active_prompt_is_cancelled_by_close_replacement_and_logout(self):
        for boundary in ("close", "replace", "logout"):
            with self.subTest(boundary=boundary):
                supplies.open_supplies(self.player, self.server)
                self.ticks()
                self.button(supplies.LIST_COMP, 4, 0, 385)
                self.assertIsNotNone(self.player.pending_input)
                if boundary == "close":
                    self.packet(client_encoders.close_modal())
                elif boundary == "replace":
                    item_picker.open_picker(self.player, self.server, "Coins")
                else:
                    PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
                self.reply(5)
                self.button(supplies.LIST_COMP, 1, 0, 385)
                self.assertTrue(self.backpack.is_empty())

    def test_preview_apply_and_examine_are_bound_to_current_open(self):
        from engine.game.inv import get_inv

        supplies.open_supplies(self.player, self.server)
        self.ticks()
        loadout = supplies.LOADOUTS[0]
        preview = get_inv(self.player, supplies.INV_PREVIEW)
        self.button(supplies.LIST_COMP, 4, 0, 385)
        prompt = self.player.pending_input
        for component, op, slot, item in (
            (supplies.COMP_CATALOGUE_LIST, 1, len(supplies.LOADOUTS), -1),
            (supplies.COMP_CATALOGUE_LIST, 1, 0, 385),
            (supplies.COMP_CATALOGUE_LIST, 2, 0, -1),
            (supplies.COMP_LOADOUT_APPLY, 1, 0, -1),
            (supplies.WORN_SLOT_COMPS[0], 10, -1, -1),
        ):
            self.button(component, op, slot, item)
            self.assertIs(self.player.pending_input, prompt)
            self.assertTrue(preview.is_empty())
        self.button(supplies.COMP_CATALOGUE_LIST, 1, 0)
        self.assertIsNone(self.player.pending_input)
        self.assertEqual(preview[:], loadout["worn"] + loadout["inv"])
        self.output.clear()
        self.button(supplies.PREVIEW_ITEMS, 10, 0, 385)
        self.button(supplies.PREVIEW_ITEMS, 10, 28, 385)
        self.assertEqual(self.output, [])
        self.button(supplies.PREVIEW_ITEMS, 10, 0, loadout["inv"][0][0])
        self.assertEqual(len(self.output), 1)
        self.output.clear()
        self.button(supplies.WORN_SLOT_COMPS[0], 10, 1)
        self.assertEqual(self.output, [])
        self.button(supplies.WORN_SLOT_COMPS[0], 10)
        self.assertEqual(len(self.output), 1)
        self.button(supplies.COMP_LOADOUT_APPLY, 1, 0)
        self.assertTrue(self.worn.is_empty())
        self.button(supplies.COMP_LOADOUT_APPLY, 1)
        self.assertEqual(self.worn[:], loadout["worn"])
        self.assertEqual(self.backpack[:], loadout["inv"])
        self.backpack.clear()
        self.worn.clear()
        self.packet(client_encoders.close_modal())
        self.button(supplies.COMP_LOADOUT_APPLY, 1)
        supplies.open_supplies(self.player, self.server)
        self.button(supplies.COMP_LOADOUT_APPLY, 1)
        self.ticks()
        self.button(supplies.COMP_LOADOUT_APPLY, 1)
        self.assertTrue(preview.is_empty())
        self.assertTrue(self.worn.is_empty())
        self.assertTrue(self.backpack.is_empty())

    def test_paired_shop_replaces_picker_and_owns_item_aware_clicks(self):
        from api.mechanics.shop_stock import ShopStock
        from api.sailing.boat_shop import INV_SHIPYARD_SHOP
        from content.skills.sailing import sailing_shipyard

        sailing_shipyard._register_supply_shop(self.bus, self.server)
        item_picker.open_picker(self.player, self.server, "Shark")
        self.ticks()
        self.button(item_picker.CANVAS, 1, 0, 385)
        self.assertEqual(inv_count(self.backpack, 385), 1)
        self.button(item_picker.CANVAS, 4, 0, 385)

        self.server.obj_types = {4819: SimpleNamespace(cost=2)}
        stock = ShopStock(INV_SHIPYARD_SHOP, 5, [(4819, 1000)], self.server.obj_types,
                          sells_at=1300, buys_at=500)
        self.server.sailing_content = SimpleNamespace(shops=SimpleNamespace(supplies=stock))
        self.server.tick = 2
        self.server._players = {1: self.player}
        self.backpack[1] = (995, 100)
        self.bus.publish("npc_op3", sailing_shipyard.NPC_SHIPYARD_MANAGER_VIS, session=self.player)
        self.reply(5)
        self.button(item_picker.CANVAS, 1, 0, 385)
        self.button(item_picker.CANVAS, 2, 1, 4819)
        self.assertEqual(inv_count(self.backpack, 385), 1)
        self.assertEqual(inv_count(self.backpack, 4819), 1)
        self.assertEqual(inv_count(self.backpack, 995), 98)
        self.assertEqual(stock.counts[4819], 999)

    def test_full_and_partial_supplies_preserve_feedback(self):
        supplies.open_supplies(self.player, self.server)
        self.ticks()
        self.backpack[:27] = [(1323, 1)] * 27
        self.button(supplies.LIST_COMP, 2, 0, 385)
        self.assertEqual(inv_count(self.backpack, 385), 1)
        self.assertIn(b"to take that many", self.output[-1][1])
        self.button(supplies.LIST_COMP, 1, 0, 385)
        self.assertIn(b"inventory space.", self.output[-1][1])
        self.assertEqual(inv_count(self.backpack, 385), 1)
