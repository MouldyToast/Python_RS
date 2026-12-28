"""Packed inventory capacity and real item costs, plus native item-click routing."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch
import os

from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
from api.cache.inv_type import decode_inv_capacity
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import SIDEMODAL, if_close_sub, if_open_main_modal
from engine.game.player_queue import advance_recurring_timers, delay, process_queues, process_timers
from engine.process.player_logout_process import PlayerLogoutProcess
from api.sailing.boat_shop import INV_SHIPYARD_SHOP, SHOP_STOCK, load_shipyard_shop
from content.interfaces import item_picker
from content.skills.sailing import sailing_shipyard as shop
from engine.events.event_bus import EventBus
from engine.game.inv import Inv, INV_INVENTORY, get_inv, inv_count
from engine.game.item import item_stack
from engine.game.obj_type_decoder import decode_obj
from engine.game.npc_type_decoder import decode_npc
from engine.process.player_input_process import PlayerInputProcess
from net.client_encoders import if_buttonx


class InvTypeTests(TestCase):
    def test_strict_capacity_decoder(self):
        self.assertEqual(decode_inv_capacity(b"\x02\x01\x00\x00"), 256)
        self.assertEqual(decode_inv_capacity(b"\x00"), 0)
        for bad in (b"", b"\x02\x00", b"\x03\x00", b"\x02\x00\x05\x01"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                decode_inv_capacity(bad)


@skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class SupplyShopTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cls.cache.close)
        group = read_group_files(cls.cache, 2, ArchiveIndex.parse(cls.cache, 2), 10)
        ids = [obj for obj, _ in SHOP_STOCK] + [995, 31965, 33075, 1323]
        cls.types = {obj: decode_obj(obj, group[obj]) for obj in ids}

    def setUp(self):
        self.stock = load_shipyard_shop(self.cache, self.types)
        self.server = SimpleNamespace(
            obj_types=self.types, tick=0, _players={}, entity_defs=SimpleNamespace(objs={}),
            sailing_content=SimpleNamespace(shops=SimpleNamespace(supplies=self.stock)),
        )
        self.inv = Inv(INV_INVENTORY, 28)
        self.enterContext(patch("engine.game.inv._STACKABLE", None))

    def test_placed_manager_has_packed_service_options(self):
        files = read_group_files(self.cache, 2, ArchiveIndex.parse(self.cache, 2), 9)
        for obj in (shop.NPC_SHIPYARD_MANAGER, shop.NPC_SHIPYARD_MANAGER_VIS):
            npc = decode_npc(obj, files[obj])
            self.assertEqual(npc.ops[3], "Trade")
            self.assertEqual(npc.ops[4], "Repair-boat")
        spawns = json.loads((Path(__file__).resolve().parents[1] / "data/npc_spawns.json")
                            .read_text(encoding="utf-8"))
        self.assertTrue(any(entry["npc_id"] == shop.NPC_SHIPYARD_MANAGER_VIS for entry in spawns))

    def test_packed_capacity_prices_and_temporary_projection(self):
        self.assertEqual(self.stock.capacity, 5)
        display = self.stock.display()
        self.assertEqual(display.inv_id, INV_SHIPYARD_SHOP)
        self.assertEqual(display.scope, "shared")
        self.assertEqual(tuple(display), SHOP_STOCK)
        self.assertEqual([self.stock.price(self.types, obj, buying=True) for obj, _ in SHOP_STOCK],
                         [2, 5, 39, 195, 75000])
        self.assertEqual([self.stock.price(self.types, obj, buying=False) for obj, _ in SHOP_STOCK],
                         [1, 2, 15, 75, 28846])

    def test_partial_purchase_affordability_and_capacity(self):
        self.inv[0] = (995, 400)
        self.stock.restock(3)
        self.assertEqual(self.stock.buy(self.inv, self.server, 31964, 5), 2)
        self.assertEqual(inv_count(self.inv, 995), 10)
        self.assertEqual(inv_count(self.inv, 31964), 2)
        self.assertEqual(self.stock.counts[31964], 498)
        self.stock.restock(4)
        self.stock.restock(4)
        self.assertEqual(self.stock.counts[31964], 499)
        self.stock.restock(9)
        self.assertEqual(self.stock.counts[31964], 500)

    def test_zero_stock_identity_and_refusal(self):
        self.inv[0] = (995, 100)
        self.stock.counts[4819] = 0
        self.assertEqual(self.stock.display()[0], (4819, 0))
        self.assertEqual(self.stock.buy(self.inv, self.server, 4819, 1), 0)
        self.assertEqual(self.inv[0], (995, 100))

    def test_specialist_sales_notes_and_decay(self):
        self.inv[0] = (31965, 5)
        self.inv[1] = (1323, 1)
        self.stock.restock(0)
        self.assertEqual(self.stock.sell(self.inv, self.server, 0, 31965, 10), 5)
        self.assertEqual(inv_count(self.inv, 995), 375)
        self.assertEqual(self.stock.counts[31964], 505)
        self.assertEqual(self.stock.sell(self.inv, self.server, 1, 1323, 1), 0)
        self.stock.restock(3)
        self.assertEqual(self.stock.counts[31964], 502)

    def test_atomic_refusals_full_inventory_stale_and_metadata(self):
        self.inv[:] = [(995, 1000)] + [(1323, 1)] * 27
        before = self.inv[:]
        self.assertEqual(self.stock.buy(self.inv, self.server, 31964, 1), 0)
        self.assertEqual(self.inv[:], before)
        self.assertEqual(self.stock.counts[31964], 500)
        self.inv[2] = item_stack(31964, 1, {"charges": 3})
        self.assertEqual(self.stock.sell(self.inv, self.server, 2, 31964, 1), 0)
        self.assertEqual(self.stock.sell(self.inv, self.server, 1, 31964, 1), 0)
        self.assertEqual(self.inv[2].meta, {"charges": 3})

    def test_sale_cannot_destroy_items_if_payment_will_not_fit(self):
        self.inv[:] = [(4819, 2)] + [(1323, 1)] * 27
        before = self.inv[:]
        self.assertEqual(self.stock.sell(self.inv, self.server, 0, 4819, 1), 0)
        self.assertEqual(self.inv[:], before)
        self.assertEqual(self.stock.counts[4819], 1000)

    def test_native_button_claims_only_shop_context_and_refreshes_viewers(self):
        bus = EventBus()
        shop._register_supply_shop(bus, self.server)
        item_picker.ItemPickerScript().startup(bus, self.server)
        # Retain an obsolete persistent display from an existing save.
        # The shop must neither read it as stock nor overwrite its rows.
        old = Inv(INV_SHIPYARD_SHOP, 28)
        old[0] = (4819, 99999)

        def visitor(name):
            bits = {}
            return SimpleNamespace(username=name, invs={}, logged_in=True, ui=InterfaceState(),
                                   packet_writer=Mock(), writer=Mock(),
                                   open_modal_ifaces=[], varps=SimpleNamespace(
                                       get_varbit=lambda key: bits.get(key, 0),
                                       set_varbit=bits.__setitem__))

        session = visitor("buyer")
        session.invs[INV_SHIPYARD_SHOP] = old
        viewer = visitor("viewer")
        self.server._players = {1: session, 2: viewer}
        backpack = get_inv(session, INV_INVENTORY)
        backpack[0] = (995, 100)
        self.enterContext(patch.object(shop, "_flush_varps"))
        self.enterContext(patch("api.player_output.ui_api._send_now"))
        self.enterContext(patch.object(shop, "mes"))
        send = self.enterContext(patch.object(shop, "inv_send", wraps=shop.inv_send))
        self.enterContext(patch("engine.process.player_input_process._flush_varps"))
        input_process = PlayerInputProcess(Mock(), Mock(handles=lambda _: False), bus, None, None)

        def click(iface, child, op, slot, obj):
            prot, payload = if_buttonx(iface << 16 | child, op, slot, obj)
            input_process._handle_client_packet(session, prot[0], payload)

        self.assertTrue(bus.publish("npc_op3", shop.NPC_SHIPYARD_MANAGER_VIS, session=session))
        self.assertEqual(session.open_modal_ifaces, [300, 301])
        self.assertEqual(old[0], (4819, 99999))
        self.assertEqual(session.main_modal_data[0], (4819, 1000))
        self.assertTrue(bus.publish("npc_op3", shop.NPC_SHIPYARD_MANAGER, session=viewer))
        self.assertIsNot(session.main_modal_data, viewer.main_modal_data)
        delay(session, 1)
        click(300, 8, 1, -1, -1)
        click(300, 16, 2, 1, 4819)
        self.assertEqual(session.varps.get_varbit(shop.VB_SHOP_QUANTITY), 0)
        process_queues(session)
        click(300, 16, 1, 1, 4819)
        self.assertIn("2 coins each", shop.mes.call_args.args[1])
        click(300, 16, 2, 0, 4819)
        click(300, 16, 2, 1, 4820)  # stale item id
        self.assertEqual(backpack[0], (995, 100))
        click(300, 8, 1, -1, -1)  # quantity mode Buy-1
        click(300, 16, 1, 1, 4819)
        self.assertEqual(inv_count(backpack, 4819), 1)
        self.assertEqual(inv_count(backpack, 995), 98)
        self.assertEqual(viewer.main_modal_data[0], (4819, 999))
        click(301, 0, 2, 1, 4820)  # wrong inventory id
        self.assertEqual(inv_count(backpack, 4819), 1)
        click(301, 0, 2, 1, 4819)
        self.assertEqual(inv_count(backpack, 4819), 0)
        self.assertEqual(inv_count(backpack, 995), 99)
        session.ui.clear_events(300)
        click(300, 16, 2, 1, 4819)
        self.assertEqual(inv_count(backpack, 4819), 0)
        self.assertIn(INV_SHIPYARD_SHOP, session.inv_transmitted)
        if_close_sub(session, SIDEMODAL)
        self.assertNotIn(INV_SHIPYARD_SHOP, session.inv_transmitted)
        self.assertIsNone(session.main_modal_data)
        self.assertFalse(session._timers)
        click(300, 16, 2, 1, 4819)
        self.assertEqual(inv_count(backpack, 4819), 0)
        self.stock.counts[4819] = 990
        self.server.tick += 1
        send.reset_mock()

        def tick(player):
            advance_recurring_timers(player)
            process_queues(player)
            bus.publish_unbound("player_tick", session=player)
            process_timers(player)

        for player in (session, viewer, viewer):
            tick(player)
        send.assert_called_once_with(viewer, viewer.main_modal_data, force_full=True)
        self.assertEqual(viewer.main_modal_data[0], (4819, 991))
        if_open_main_modal(viewer, 212)
        self.assertIsNone(viewer.main_modal_data)
        bus.publish("npc_op3", shop.NPC_SHIPYARD_MANAGER, session=session)
        self.assertEqual(session.main_modal_data[0], (4819, 991))
        PlayerLogoutProcess({}, Mock(), bus=bus).queue_logout(session)
        self.assertIsNone(session.main_modal_data)
        self.assertNotIn(INV_SHIPYARD_SHOP, session.inv_transmitted)
        send.reset_mock()
        self.server.tick += 1
        tick(session)
        tick(viewer)
        self.assertFalse(session._timers)
        self.assertFalse(viewer._timers)
        click(300, 16, 2, 1, 4819)
        send.assert_not_called()
        self.assertEqual(old[0], (4819, 99999))
