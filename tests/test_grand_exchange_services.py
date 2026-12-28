"""Regression tests for the in-game exchange's service and fill ordering."""

from engine.world import current_world
import json
from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch, call

from api.grand_exchange import ge_offer as model
from api.grand_exchange import ge_price_manager as prices
from api.grand_exchange import ge_repository as repository
from api.player.player import Player
from api.player_output.dialogs_plugin import DialogsPlugin
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import SIDEMODAL, if_close_sub, if_open_main_modal
from content.grand_exchange import grand_exchange as ge
from content.grand_exchange.ge_initial_stock import INITIAL_STOCK, SYSTEM_OWNER
from engine.events.event_bus import EventBus
from engine.game.inv import inv_count
from engine.game.player_queue import delay, process_queues
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.client_encoders import if_buttonx
from net.messages import MoveGameClick
from net.protocol import encode_game_click
from net.protocol_defs_r243 import ClientProt
from tests.fixtures import DUMPS


class GuidePriceTests(unittest.TestCase):
    def test_pending_trades_survive_restart_and_catch_up_at_same_cycle(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "prices.json"
            now = 100_000
            with (patch.multiple(prices, PRICE_FILE=str(path), _prices={100: 100.0},
                                 _pending={}, _last_update=now),
                  patch.object(prices.time, "time", side_effect=lambda: now)):
                prices.post_trade(100, 2, 200)
                prices.post_trade(100, 3, 300)
                prices.post_trade(101, 2, 10)
                prices.post_trade(101, 3, 20)
                data = json.loads(path.read_text())
                self.assertEqual(data["last_update"], now)
                self.assertEqual(data["pending"], {"100": [[2, 200], [3, 300]], "101": [[2, 10], [3, 20]]})
                self.assertEqual(prices.get_guide_price(100), 100)
                self.assertEqual(prices.get_guide_price(102, {102: SimpleNamespace(cost=30)}), 30)

                # A restart restores the same pending fills and runs one overdue cycle.
                prices._prices.clear()
                prices._pending.clear()
                now += prices.UPDATE_INTERVAL_SECS
                prices.load_prices()
                self.assertEqual(prices._prices, {100: 101.25, 101: 16.0})
                self.assertEqual(prices._pending, {})
                self.assertEqual(prices._last_update, now)
                self.assertEqual(json.loads(path.read_text())["pending"], {})

    def test_downward_clamp_and_no_file_fallback(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            with (patch.multiple(prices, PRICE_FILE=str(path), _prices={100: 100.0},
                                 _pending={}, _last_update=0.0),
                  patch.object(prices.time, "time", return_value=100_000)):
                prices.load_prices()
                self.assertEqual(prices._last_update, 100_000)
                self.assertEqual(prices.get_guide_price(999), 1)
                prices._pending[100] = [(20, 10)]
                prices.update_prices()
                self.assertEqual(prices._prices[100], 98.75)


class OfferMatchingTests(unittest.TestCase):
    @staticmethod
    def offer(owner, type_, price, quantity, created_at, *, obj_id=385, slot=0, status=None):
        offer = model.GEOffer(owner, slot, type_, obj_id, quantity, price, created_at=created_at)
        offer.status = offer.active_status() if status is None else status
        return offer

    def test_buy_matches_best_price_then_oldest_and_keeps_fill_side_effect_order(self):
        buyer = SimpleNamespace(username="buyer", invs={})
        older_player = SimpleNamespace(username="older", invs={})
        arriving = self.offer("buyer", model.TYPE_BUY, 150, 5, 10)
        older = self.offer("older", model.TYPE_SELL, 100, 2, 1)
        newer = self.offer("newer", model.TYPE_SELL, 100, 2, 2)
        dearer = self.offer("dearer", model.TYPE_SELL, 125, 10, 0)
        ignored = [
            self.offer("buyer", model.TYPE_SELL, 90, 2, 0, slot=1),
            self.offer("too-expensive", model.TYPE_SELL, 151, 10, 0),
            self.offer("other-item", model.TYPE_SELL, 1, 10, 0, obj_id=1),
            self.offer("same-side", model.TYPE_BUY, 1, 10, 0),
            self.offer("inactive", model.TYPE_SELL, 1, 10, 0, status=0),
        ]
        book = {(o.owner, o.slot): o for o in (dearer, newer, older, arriving, *ignored)}
        trace = []
        notify = ge._notify_owner

        def on_notify(offer):
            trace.append(("notify", offer.owner, offer.completed_count, arriving.completed_count))
            notify(offer)

        def on_trade(obj_id, quantity, price):
            trace.append(("trade", obj_id, quantity, price, arriving.completed_count))

        with (patch.multiple(repository, offer_book=book, collection_data={}),
              patch.object(current_world(), "_players", {1: buyer, 2: older_player}),
              patch.object(ge, "_notify_owner", side_effect=on_notify),
              patch.object(ge, "_send_offer") as send,
              patch.object(ge, "_synth_sound") as sound,
              patch.object(ge, "inv_send"),
              patch.object(prices, "post_trade", side_effect=on_trade)):
            ge._match_offer(buyer, arriving)
            self.assertEqual(repository.collection_data["buyer"]["0"], [[385, 5], [995, 225], None])
            self.assertEqual(repository.collection_data["older"]["0"], [None, [995, 200]])
            self.assertEqual(repository.collection_data["newer"]["0"], [None, [995, 200]])
            self.assertEqual(repository.collection_data["dearer"]["0"], [None, [995, 125]])
            self.assertEqual(repository.get_collection_inv(older_player, 0)[1], (995, 200))
            self.assertEqual(list(repository.get_collection_inv(buyer, 0)), [(385, 5), (995, 225), None])
        self.assertEqual(trace, [
            ("notify", "older", 2, 0), ("trade", 385, 2, 100, 2),
            ("notify", "newer", 2, 2), ("trade", 385, 2, 100, 4),
            ("notify", "dearer", 1, 4), ("trade", 385, 1, 125, 5),
        ])
        self.assertEqual(send.call_args_list, [call(older_player, older), call(buyer, arriving)])
        sound.assert_called_once_with(older_player, ge.SOUND_GE_COIN_POUCH, delay=0)
        self.assertEqual((arriving.completed_count, arriving.completed_gold, arriving.status), (5, 525, 5))
        self.assertEqual((older.status, newer.status, dearer.status), (13, 13, 10))
        self.assertTrue(all(o.completed_count == 0 for o in ignored))

    def test_sell_matches_highest_resting_bid_and_preserves_aggressor_refresh(self):
        seller = SimpleNamespace(username="seller", invs={})
        arriving = self.offer("seller", model.TYPE_SELL, 100, 3, 5)
        high = self.offer("higher", model.TYPE_BUY, 120, 2, 2)
        low = self.offer("lower", model.TYPE_BUY, 110, 5, 1)
        book = {(o.owner, o.slot): o for o in (low, high, arriving)}
        with (patch.multiple(repository, offer_book=book, collection_data={}),
              patch.object(current_world(), "_players", {1: seller}),
              patch.object(ge, "_send_offer") as send,
              patch.object(ge, "inv_send"),
              patch.object(prices, "post_trade") as post):
            ge._match_offer(seller, arriving)
            self.assertEqual(repository.collection_data["seller"]["0"], [None, [995, 350], None])
            self.assertEqual(repository.collection_data["higher"]["0"], [[385, 2], None])
            self.assertEqual(repository.collection_data["lower"]["0"], [[385, 1], None])
        self.assertEqual(post.call_args_list, [call(385, 2, 120), call(385, 1, 110)])
        send.assert_called_once_with(seller, arriving)
        self.assertEqual((arriving.completed_count, arriving.completed_gold, arriving.status), (3, 350, 13))
        self.assertEqual((high.status, low.status), (5, 2))

    def test_no_compatible_offer_does_not_touch_collection_or_price_service(self):
        buyer = SimpleNamespace(username="buyer", invs={})
        arriving = self.offer("buyer", model.TYPE_BUY, 10, 2, 5)
        seller = self.offer("seller", model.TYPE_SELL, 11, 3, 1)
        book = {(o.owner, o.slot): o for o in (seller, arriving)}
        with (patch.multiple(repository, offer_book=book, collection_data={}),
              patch.object(current_world(), "_players", {1: buyer}),
              patch.object(ge, "_send_offer") as send,
              patch.object(ge, "inv_send") as inv_send,
              patch.object(prices, "post_trade") as post):
            ge._match_offer(buyer, arriving)
            self.assertEqual(repository.collection_data, {})
        send.assert_not_called()
        inv_send.assert_not_called()
        post.assert_not_called()
        self.assertEqual((arriving.completed_count, arriving.status), (0, 2))


class ExchangeRepositoryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "grand_exchange.json"
        state = patch.multiple(repository, GE_DATA_DIR=directory.name, GE_DATA_FILE=self.path,
                               offer_book={}, collection_data={}, history_data={})
        state.start()
        self.addCleanup(state.stop)

    def test_offline_payouts_and_offer_state_survive_restart_and_login(self):
        offer = model.GEOffer("buyer", 7, model.TYPE_BUY, 385, 5, 120,
                           completed_count=3, completed_gold=300,
                           status=model.STATUS_BUY_ACTIVE, created_at=42.0)
        repository.offer_book[(offer.owner, offer.slot)] = offer
        repository.deposit_to_collection("buyer", 7, 0, 385, 2)
        repository.deposit_to_collection("buyer", 7, 0, 385, 1)
        repository.deposit_to_collection("buyer", 7, 1, 995, 60)
        entry = {"obj_id": 379, "quantity": 2, "price": 200, "type": model.TYPE_SELL}
        repository.add_history("buyer", entry)
        repository.save_ge_data()
        expected = {
            "offers": [{
                "owner": "buyer", "slot": 7, "offer_type": model.TYPE_BUY,
                "obj_id": 385, "quantity": 5, "price": 120, "completed_count": 3,
                "completed_gold": 300, "status": model.STATUS_BUY_ACTIVE, "created_at": 42.0,
            }],
            "collections": {"buyer": {"7": [[385, 3], [995, 60]]}},
            "history": {"buyer": [entry]},
        }
        self.assertEqual(json.loads(self.path.read_text()), expected)

        repository.offer_book.clear()
        repository.collection_data.clear()
        repository.history_data.clear()
        repository.load_ge_data()
        self.assertEqual(repository.offer_book[("buyer", 7)], offer)
        self.assertEqual(repository.history_data, expected["history"])
        player = SimpleNamespace(username="Buyer", invs={})
        send = Mock()
        with patch.object(ge, "_send") as live_send:
            ge._on_player_login(player, send=send)
        live_send.assert_not_called()
        send.assert_called_once_with(*ge.stockmarket_slot(7, model.STATUS_BUY_ACTIVE,
                                                           385, 120, 5, 3, 300),
                                     "UPDATE_STOCKMARKET_SLOT(slot=7)")
        inv = repository.get_collection_inv(player, 7)
        self.assertEqual(list(inv), [(385, 3), (995, 60), None])
        self.enterContext(patch.object(current_world(), "_players", {1: player}))
        repository.deposit_to_collection("buyer", 7, 0, 385, 2)
        self.assertEqual(inv[0], (385, 5))
        self.assertEqual(repository.collection_data["buyer"]["7"][0], [385, 5])
        inv[0] = None
        inv[1] = None
        repository.save_collection_state(player)
        repository.save_ge_data()
        self.assertEqual(json.loads(self.path.read_text())["collections"], {})

    def test_history_retains_last_twenty_per_owner_in_original_order(self):
        for i in range(23):
            repository.add_history("alice", {"obj_id": i})
            repository.add_history("bob", {"obj_id": i + 100})
        repository.save_ge_data()
        repository.history_data.clear()
        repository.load_ge_data()
        self.assertEqual(repository.history_data, {
            "alice": [{"obj_id": i} for i in range(3, 23)],
            "bob": [{"obj_id": i + 100} for i in range(3, 23)],
        })

    def test_legacy_save_missing_optional_fields_preserves_defaults(self):
        self.path.write_text(json.dumps({"offers": [{
            "owner": "legacy", "slot": 0, "offer_type": model.TYPE_SELL,
            "obj_id": 385, "quantity": 4, "price": 100,
        }]}))
        repository.load_ge_data()
        offer = repository.offer_book[("legacy", 0)]
        self.assertEqual((offer.completed_count, offer.completed_gold,
                          offer.status, offer.created_at), (0, 0, 0, 0.0))
        self.assertEqual(repository.collection_data, {})
        self.assertEqual(repository.history_data, {})

    def test_missing_or_invalid_save_does_not_overwrite_existing_state(self):
        offer = model.GEOffer("buyer", 0, model.TYPE_BUY, 385, 5, 120)
        repository.offer_book[("buyer", 0)] = offer
        repository.deposit_to_collection("buyer", 0, 0, 385, 1)
        repository.add_history("buyer", {"obj_id": 379})
        repository.load_ge_data()
        self.path.write_text("{invalid")
        with self.assertLogs("rsprox.content.ge", level="ERROR"):
            repository.load_ge_data()
        self.assertEqual(repository.offer_book, {("buyer", 0): offer})
        self.assertEqual(repository.collection_data, {"buyer": {"0": [[385, 1], None]}})
        self.assertEqual(repository.history_data, {"buyer": [{"obj_id": 379}]})

    def test_plugin_startup_abort_and_bank_collection_use_shared_repository(self):
        offer = model.GEOffer("buyer", 0, model.TYPE_BUY, 385, 5, 120,
                           completed_count=3, completed_gold=300,
                           status=model.STATUS_BUY_ACTIVE, created_at=42.0)
        repository.offer_book[("buyer", 0)] = offer
        repository.deposit_to_collection("buyer", 0, 0, 385, 3)
        repository.deposit_to_collection("buyer", 0, 1, 995, 60)
        repository.save_ge_data()
        repository.offer_book.clear()
        repository.collection_data.clear()

        player = Player(username="buyer")
        player.varps = Mock()
        server = SimpleNamespace(_players={1: player}, obj_types={}, packet_registry=None)
        bus = EventBus()
        with (patch.object(prices, "load_prices"),
              patch.object(ge, "inv_send"),
              patch.object(ge, "_send_stockmarket_slot") as send_slot,
              patch.object(ge, "_flush_varps")):
            self.enterContext(patch.object(current_world(), "_players", server._players))
            ge.GrandExchangePlugin().startup(bus, server)
            self.assertIs(repository.get_all_sessions(), server._players)
            self.assertEqual(repository.offer_book[("buyer", 0)], offer)
            self.assertEqual(sum(o.owner == SYSTEM_OWNER for o in repository.offer_book.values()),
                             len(INITIAL_STOCK))
            self.assertTrue(bus.publish_unbound("player_login", session=player))
            ge._on_abort(player, 0)
            cancelled = repository.offer_book[("buyer", 0)]
            self.assertEqual(cancelled.status, offer.cancelled_status())
            self.assertEqual(repository.collection_data["buyer"]["0"], [[385, 3], [995, 300], None])
            self.assertEqual(repository.history_data, {})

            player.ui = InterfaceState()
            player.open_modal_ifaces = [465, 467]
            player.varps.get_varbit.return_value = 0
            player.ui.set_events(465, 6, 0, 0, ge.IfEvent.Op2)
            self.assertTrue(bus.publish("if_button", (ge.IFACE_GE_OFFERS << 16) | 6,
                                        session=player, op=2, sub=0))
            send_slot.assert_called_with(player, 0)
            player.varps.set_varbit.assert_called_once_with(ge.VARBIT_SELECTED_SLOT, 0)
            bank = ge.get_inv(player, ge.INV_BANK)
            self.assertEqual(inv_count(bank, 385), 3)
            self.assertEqual(inv_count(bank, 995), 300)
            self.assertNotIn(("buyer", 0), repository.offer_book)
            self.assertNotIn("buyer", repository.collection_data)
            self.assertEqual(repository.history_data["buyer"], [{
                "obj_id": 385, "quantity": 3, "price": 300, "type": model.TYPE_BUY,
            }])
            saved = json.loads(self.path.read_text())
            self.assertEqual(saved["collections"], {})
            self.assertEqual(saved["history"], repository.history_data)
            self.assertTrue(all(o["owner"] == SYSTEM_OWNER for o in saved["offers"]))


class ExchangeInputTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.multiple(
            repository, GE_DATA_DIR=directory, GE_DATA_FILE=Path(directory) / "ge.json",
            offer_book={}, collection_data={}, history_data={},
        ))
        self.enterContext(patch.object(prices, "load_prices"))
        self.enterContext(patch.object(prices, "_prices", {}))
        self.enterContext(patch("engine.game.inv._STACKABLE", {386, 995}))
        for name in ("inv_send", "_send", "_synth_sound", "mes"):
            self.enterContext(patch.object(ge, name))
        self.output = self.enterContext(patch("api.player_output.ui_api._send_now"))
        self.packets = self.enterContext(patch("api.player_output.output._send"))
        store = VarbitStore()
        store.load_names(DUMPS)
        store.defs.update({4396: (563, 0, 30), 4397: (563, 31, 31),
                           4439: (375, 4, 7), 4398: (5851, 0, 7)})
        self.player = Player(username="Trader", varps=PlayerVarps(store))
        self.player.ui = InterfaceState()
        self.player.logged_in = True
        self.player.open_modal_ifaces = []
        self.player.player_info_state = Mock()
        self.player.incoming_packets = deque()
        self.pv = self.player.varps
        self.backpack = ge._get_inv(self.player)
        self.bus = EventBus()
        registry = PacketHandlerRegistry()
        server = SimpleNamespace(packet_registry=registry, _players={1: self.player}, obj_types={
            385: SimpleNamespace(stockmarket=True, tradeable=True, certlink=386, certtemplate=-1,
                                 stackable=False, cost=1234, name="Shark"),
            386: SimpleNamespace(stockmarket=False, certlink=385, certtemplate=799),
            995: SimpleNamespace(stockmarket=False, certlink=-1, certtemplate=-1, stackable=True),
        })
        DialogsPlugin().startup(self.bus, server)
        ge.GrandExchangePlugin().startup(self.bus, server)
        repository.offer_book.clear()
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda _: False), self.bus, None,
                                         None, packet_registry=registry)

    def send(self, packet):
        prot, payload = packet
        self.player.incoming_packets.append((prot[0], payload))
        self.inputs.process(self.player)

    def click(self, child, sub=-1, op=1, obj=-1, group=465):
        self.send(if_buttonx(group << 16 | child, op, sub, obj))

    def open(self, op=1):
        self.assertTrue(self.bus.publish(f"loc_op{op}", ge.LOC_GE_BOOTH, session=self.player))

    def test_index_requires_live_pair_grant_and_expired_delay(self):
        delay(self.player, 2)
        self.click(7, 3)
        self.assertEqual(self.pv.get_varbit(4439), 0)
        process_queues(self.player)
        process_queues(self.player)
        self.click(7, 3)
        self.assertEqual(self.pv.get_varbit(4439), 0)
        self.open()
        delay(self.player, 2)
        self.click(7, 3)
        process_queues(self.player)
        self.click(7, 3)
        self.assertEqual(self.pv.get_varbit(4439), 0)
        process_queues(self.player)
        self.click(7, 3, op=2)
        self.click(7)
        self.click(7, 3, obj=385)
        self.player.ui.clear_events(465)
        self.click(7, 3)
        self.assertEqual(self.pv.get_varbit(4439), 0)
        self.assertFalse(any(c.args[-1] == "CS2_750" for c in self.output.call_args_list))
        self.open()
        self.click(7, 3)
        self.assertEqual(self.pv.get_varbit(4439), 1)
        self.assertEqual(self.output.call_args.args[-1], "CS2_750")


    def search(self, obj=385):
        self.send((ClientProt.RESUME_P_OBJDIALOG, obj.to_bytes(2)))

    def count(self, value):
        self.send((ClientProt.RESUME_P_COUNTDIALOG, value.to_bytes(4)))

    def test_buy_search_price_confirmation_abort_and_collection(self):
        self.backpack[0] = (995, 5000)
        self.open()
        self.search()
        self.click(26, 0)
        self.assertIsNone(self.player.pending_input)
        self.click(14, 3)
        self.search(65535)
        self.search()
        self.assertEqual(self.pv.get_varp(1151), -1)
        self.click(26, 0)
        self.count(50)
        self.search()
        self.assertEqual(self.pv.get_varp(5753), 1234)
        self.assertEqual(self.pv.get_varp(5851), 0)
        self.assertIn(((111, 10), bytes.fromhex("00000000 04d20000 7916")),
                      [c.args[1:3] for c in self.packets.call_args_list])
        self.click(26, 7)
        self.count(3)
        self.click(26, 12)
        self.count(800)
        self.count(400)
        delay(self.player, 1)
        self.click(30)
        self.assertEqual(self.backpack[0], (995, 5000))
        process_queues(self.player)
        self.click(30)
        self.click(30)
        offer = repository.offer_book["trader", 7]
        self.assertEqual((offer.quantity, offer.price, self.backpack[0]), (3, 800, (995, 2600)))
        self.click(14, 2)
        self.click(26, 12)
        self.assertIsNone(self.player.pending_input)
        self.click(23, 0)
        collection = repository.get_collection_inv(self.player, 7)
        self.assertEqual(collection[1], (995, 2400))
        self.click(23, 3, obj=995)
        self.click(24, 3, obj=385)
        self.click(24, 3, op=10, obj=995)
        self.click(12, 4, op=2, obj=995, group=402)
        self.assertEqual(collection[1], (995, 2400))
        self.click(24, 3, op=2, obj=995)
        self.assertEqual(self.backpack[0], (995, 5000))
        self.assertEqual(repository.offer_book, {})

    def test_sell_validates_live_inventory_and_all_from_one(self):
        self.open()
        self.click(8, 4)
        self.backpack[0] = (386, 4)
        self.click(0, 0, obj=385, group=467)
        self.click(0, 0, op=10, obj=386, group=467)
        self.assertEqual(self.pv.get_varp(1151), -1)
        self.click(0, 0, obj=386, group=467)
        self.assertEqual(self.pv.get_varp(1151), 385)
        self.click(26, 7)
        self.count(1)
        self.click(26, 6)
        self.assertEqual(self.pv.get_varbit(4396), 4)
        self.backpack[0] = (386, 3)
        self.click(30)
        self.assertEqual(repository.offer_book, {})
        self.click(26, 6)
        self.click(30)
        self.assertIsNone(self.backpack[0])
        self.assertEqual(repository.offer_book["trader", 1].quantity, 3)
        self.click(8, 2, op=2)
        self.open(3)
        self.click(6, 3, obj=386, group=402)
        self.click(6, 3, op=10, obj=385, group=402)
        self.assertIn(("trader", 1), repository.offer_book)
        self.click(6, 3, op=3, obj=385, group=402)
        self.assertEqual(inv_count(ge.get_inv(self.player, ge.INV_BANK), 385), 3)
        self.assertEqual(repository.offer_book, {})

    def test_history_and_collection_require_the_displayed_window(self):
        self.click(2, group=383)
        self.assertFalse(self.player.open_modal_ifaces)
        self.open()
        self.click(3)
        self.assertEqual(self.player.open_modal_ifaces, [383])
        self.click(2, group=383)
        self.assertEqual(self.player.open_modal_ifaces, [465, 467])
        self.backpack[0] = (995, 2000)
        self.click(7, 3)
        self.search()
        self.click(30)
        self.open(3)
        self.click(7, 2, op=2)
        self.assertTrue(repository.offer_book["trader", 0].is_active)
        self.open()
        self.click(7, 2, op=2)
        self.click(3, group=402)
        self.assertEqual(self.backpack[0], (995, 766))
        self.open(3)
        delay(self.player, 1)
        self.click(3, group=402)
        self.assertEqual(self.backpack[0], (995, 766))
        process_queues(self.player)
        self.click(3, group=402)
        self.assertEqual(self.backpack[0], (995, 2000))

    def test_replies_expire_on_delay_back_reopen_replacement_walk_side_and_logout(self):
        for action in ("delay", "back", "reopen", "replace", "walk", "side", "logout"):
            with self.subTest(action=action):
                self.open()
                self.click(7, 3)
                if action in ("back", "reopen", "side", "logout"):
                    self.search()
                    self.click(26, 12)
                prompt = self.player.pending_input
                self.assertIsNotNone(prompt)
                if action == "delay":
                    delay(self.player, 1)
                    self.search()
                    process_queues(self.player)
                elif action == "back":
                    self.click(4)
                elif action == "reopen":
                    self.open()
                elif action == "replace":
                    if_open_main_modal(self.player, 42)
                elif action == "walk":
                    self.send(encode_game_click(MoveGameClick(3223, 3218, 0)))
                elif action == "side":
                    if_close_sub(self.player, SIDEMODAL)
                else:
                    PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
                self.assertIsNone(self.player.pending_input)
                prompt(385)
                self.search()
                self.count(99)
                self.click(30)
                self.assertEqual(self.pv.get_varp(1151), -1)
                self.assertEqual(self.pv.get_varp(5753), 0)
                self.assertFalse(repository.offer_book)


class OfferTransactionTests(unittest.TestCase):
    """Exercise the original interface entry points with real inventories."""

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "grand_exchange.json"
        self.server = SimpleNamespace(obj_types={
            385: SimpleNamespace(stockmarket=True, certlink=386, certtemplate=-1, stackable=False),
            386: SimpleNamespace(stockmarket=True, certlink=385, certtemplate=799, stackable=False),
            995: SimpleNamespace(stockmarket=False, certlink=-1, certtemplate=-1, stackable=True),
        })
        for state in (
            patch.multiple(repository, GE_DATA_DIR=directory.name, GE_DATA_FILE=self.path,
                           offer_book={}, collection_data={}, history_data={}),
            patch("engine.game.inv._STACKABLE", {386, 995}),
        ):
            state.start()
            self.addCleanup(state.stop)

    def player(self, *, slot=1, offer_type=0, quantity=3, price=120, obj_id=385):
        player = Player(username="Trader")
        player.varps = Mock()
        player.varps.get_varp.side_effect = {
            ge.VARP_TRADINGPOST_SEARCH: obj_id, ge.VARP_NEWOFFER_PRICE: price,
        }.__getitem__
        varbits = {
            ge.VARBIT_SELECTED_SLOT: slot,
            ge.VARBIT_NEWOFFER_TYPE: offer_type,
            ge.VARBIT_NEWOFFER_QUANTITY: quantity,
        }
        player.varps.get_varbit.side_effect = varbits.__getitem__
        return player

    def test_confirm_buy_reserves_coins_before_matching_and_preserves_send_order(self):
        player = self.player()
        backpack = ge._get_inv(player)
        backpack[0] = (995, 500)
        trace = []
        original_match = ge._match_offer
        original_save = repository.save_ge_data

        def match(session, offer):
            trace.append("match")
            self.assertIs(repository.offer_book[("trader", 0)], offer)
            self.assertEqual(backpack[0], (995, 140))
            original_match(session, offer)

        def save():
            trace.append("save")
            original_save()

        with (patch.object(ge, "_match_offer", side_effect=match),
              patch.object(ge, "_flush_varps", side_effect=lambda *_: trace.append("flush")),
              patch.object(ge, "_send_offer", side_effect=lambda *_: trace.append("offer")),
              patch.object(ge, "_synth_sound", side_effect=lambda _, sound, **kw: trace.append((sound, kw["delay"]))),
              patch.object(ge, "inv_send", side_effect=lambda *_: trace.append("inventory")),
              patch.object(repository, "save_ge_data", side_effect=save),
              patch("time.time", return_value=42.0)):
            ge._on_confirm(player, self.server)
        offer = repository.offer_book[("trader", 0)]
        self.assertEqual((offer.obj_id, offer.quantity, offer.price, offer.status, offer.created_at),
                         (385, 3, 120, model.STATUS_BUY_ACTIVE, 42.0))
        self.assertEqual(trace, ["match", "flush", "offer",
                                 (ge.SOUND_GE_OFFER_PLACED, 5),
                                 (ge.SOUND_GE_COIN_POUCH, 0), "inventory", "save"])
        self.assertEqual(player.varps.set_varp.call_args_list, [
            call(ge.VARP_GE_LAST_OFFER_ITEM, 385), call(ge.VARP_GE_LAST_OFFER_QUANTITY, 3),
            call(ge.VARP_GE_LAST_OFFER_PRICE, 120), call(ge.VARP_NEWOFFER_PRICE, 0),
            call(ge.VARP_TRADINGPOST_SEARCH, -1),
        ])
        self.assertEqual(player.varps.set_varbit.call_args_list, [
            call(ge.VARBIT_NEWOFFER_QUANTITY, 0),
            call(ge.VARBIT_SELECTED_SLOT, 0),
        ])
        self.assertEqual(json.loads(self.path.read_text())["offers"][0]["created_at"], 42.0)

    def test_confirm_errors_preserve_validation_priority_and_inventory(self):
        cases = [
            ({"slot": 0, "obj_id": 0}, "Invalid slot."),
            ({"obj_id": 0, "quantity": 0}, "You haven't selected an item."),
            ({"quantity": 0, "price": 0}, "You must choose a quantity."),
            ({"price": 0}, "You must set a price."),
            ({"obj_id": 995}, "This item can't be traded on the Grand Exchange."),
            ({"quantity": 2_147_483_647, "price": 2}, "Total cost exceeds the maximum."),
            ({"quantity": 5}, "You don't have enough coins."),
            ({"offer_type": 1}, "You don't have enough of that item."),
            ({"offer_type": 2}, "Invalid offer type."),
        ]
        for settings, message in cases:
            with self.subTest(settings=settings):
                player = self.player(**settings)
                backpack = ge._get_inv(player)
                backpack[0] = (995, 500)
                with (patch.object(ge, "mes") as mes,
                      patch.object(ge, "_match_offer") as match,
                      patch.object(ge, "inv_send") as send):
                    ge._on_confirm(player, self.server)
                mes.assert_called_once_with(player, message)
                match.assert_not_called()
                send.assert_not_called()
                player.varps.set_varbit.assert_not_called()
                self.assertEqual(backpack[0], (995, 500))
                self.assertEqual(repository.offer_book, {})
                self.assertFalse(self.path.exists())

        existing = model.GEOffer("trader", 0, 0, 385, 1, 1)
        repository.offer_book[("trader", 0)] = existing
        player = self.player(obj_id=995)
        with patch.object(ge, "mes") as mes:
            ge._on_confirm(player, self.server)
        mes.assert_called_once_with(player, "That slot already has an offer.")
        self.assertIs(repository.offer_book[("trader", 0)], existing)

    def test_sell_removes_notes_first_and_abort_returns_unsold_items(self):
        player = self.player(offer_type=1, quantity=4)
        backpack = ge._get_inv(player)
        backpack[0] = (386, 2)
        for i in range(1, 5):
            backpack[i] = (385, 1)
        with (patch.object(ge, "_flush_varps"),
              patch.object(ge, "_send_offer"),
              patch.object(ge, "_synth_sound"),
              patch.object(ge, "inv_send")):
            ge._on_confirm(player, self.server)
            offer = repository.offer_book[("trader", 0)]
            self.assertEqual(offer.status, model.STATUS_SELL_ACTIVE)
            self.assertEqual(list(backpack)[:5], [None, None, None, (385, 1), (385, 1)])
            offer.completed_count = 1
            offer.completed_gold = 120
            collection = repository.get_collection_inv(player, 0)
            collection[1] = (995, 120)
            ge._on_abort(player, 0)
            cancelled = repository.offer_book[("trader", 0)]
            self.assertEqual((cancelled.status, cancelled.completed_count, cancelled.completed_gold,
                              cancelled.created_at), (13, 1, 120, offer.created_at))
            self.assertEqual(list(collection), [(385, 3), (995, 120), None])
            self.assertEqual(repository.collection_data["trader"]["0"],
                             [[385, 3], [995, 120], None])
            self.assertEqual(repository.history_data, {})

    def test_both_slot_interfaces_preserve_note_options_partial_pickup_and_history(self):
        for details in (True, False):
            with self.subTest(details=details):
                repository.offer_book.clear()
                repository.collection_data.clear()
                repository.history_data.clear()
                player = self.player()
                backpack = ge._get_inv(player)
                offer = model.GEOffer("trader", 0, 0, 385, 5, 120,
                                   completed_count=3, completed_gold=360, status=2)
                repository.offer_book[("trader", 0)] = offer
                collection = repository.get_collection_inv(player, 0)

                def collect(op):
                    if details:
                        ge._collect_payout_slot(player, self.server, op, 0)
                    else:
                        ge._collect_payout_slot(player, self.server, op, 0, slot=0)

                with (patch.object(ge, "inv_send") as inv_send,
                      patch.object(ge, "_send_stockmarket_slot"),
                      patch.object(ge, "_flush_varps"),
                      patch.object(ge, "mes") as mes):
                    # For stacks >1, op1 is noted and op2 is unnoted.
                    collection[0] = (385, 3)
                    collect(1)
                    self.assertIsNone(collection[0])
                    self.assertEqual(backpack[0], (386, 3))
                    # An active offer with an empty collection stays open.
                    self.assertIs(repository.offer_book[("trader", 0)], offer)
                    self.assertEqual(repository.history_data, {})
                    # Simulate the remaining two items filling.
                    offer.completed_count = 5
                    offer.completed_gold = 600
                    offer.status = offer.complete_status()
                    collection[0] = (385, 2)
                    for i in range(1, backpack.size - 1):
                        backpack[i] = (999, 1)
                    collect(2)
                    self.assertEqual(backpack[backpack.size - 1], (385, 1))
                    self.assertEqual(collection[0], (385, 1))
                    mes.assert_called_with(player, "Not enough space in your inventory.")
                    self.assertEqual(repository.history_data, {})
                    inv_send.reset_mock()
                    # No room for the final unnoted item (single item: op1).
                    collect(1)
                    inv_send.assert_not_called()
                    self.assertEqual(collection[0], (385, 1))
                    # Bank pickup keeps the original item id and closes the slot.
                    collect(3)
                    self.assertEqual(inv_count(ge.get_inv(player, ge.INV_BANK), 385), 1)
                    self.assertIsNone(collection[0])
                    self.assertNotIn(("trader", 0), repository.offer_book)
                    self.assertEqual(repository.history_data["trader"], [
                        {"obj_id": 385, "quantity": 5, "price": 600, "type": 0}])
                    self.assertNotIn("trader", repository.collection_data)

    def test_collect_all_uses_original_ids_and_all_three_inventory_slots(self):
        player = self.player()
        repository.offer_book[("trader", 0)] = model.GEOffer("trader", 0, 0, 385, 2, 10, status=5)
        collection = repository.get_collection_inv(player, 0)
        collection[0] = (385, 2)
        collection[1] = (995, 15)
        collection[2] = (379, 1)
        with (patch.object(ge, "inv_send"),
              patch.object(ge, "_send_stockmarket_slot"),
              patch.object(ge, "_flush_varps")):
            ge._on_collect_all(player, self.server, op=2)
        bank = ge.get_inv(player, ge.INV_BANK)
        self.assertEqual(list(bank)[:3], [(385, 2), (995, 15), (379, 1)])
        self.assertEqual(list(collection), [None, None, None])
        self.assertEqual(repository.offer_book, {})
        self.assertEqual(repository.collection_data, {})
        self.assertEqual(repository.history_data, {})

    def test_side_panel_selection_uses_next_free_slot_and_counts_both_forms(self):
        self.server.obj_types[385].tradeable = True
        self.server.obj_types[385].name = "Fixture item"
        player = self.player(slot=0)
        backpack = ge._get_inv(player)
        backpack[0] = (386, 2)
        backpack[1] = (385, 1)
        for slot in (0, 1):
            repository.offer_book[("trader", slot)] = model.GEOffer("trader", slot, 0, 385, 1, 1)
        with (patch.object(prices, "get_guide_price", return_value=123),
              patch.object(ge, "_flush_varps") as flush):
            ge._on_side_panel_click(player, self.server.obj_types, sub=0, op=1)
        self.assertEqual(player.varps.set_varbit.call_args_list, [
            call(ge.VARBIT_NEWOFFER_QUANTITY, 3),
            call(ge.VARBIT_NEWOFFER_TYPE, 1), call(ge.VARBIT_SELECTED_SLOT, 3),
        ])
        self.assertEqual(player.varps.set_varp.call_args_list, [
            call(ge.VARP_TRADINGPOST_SEARCH, 385), call(ge.VARP_NEWOFFER_PRICE, 123)])
        flush.assert_called_once_with(player)

    def test_single_payout_op2_notes_when_possible_and_preserves_unnoted_fallback(self):
        player = self.player()
        repository.offer_book[("trader", 0)] = model.GEOffer("trader", 0, 0, 385, 5, 120)
        collection = repository.get_collection_inv(player, 0)
        with patch.object(ge, "inv_send"):
            collection[0] = (385, 1)
            ge._collect_payout_slot(player, self.server, 2, 0)
            collection[0] = (379, 1)
            ge._collect_payout_slot(player, self.server, 2, 0, slot=0)
        self.assertEqual(list(ge._get_inv(player))[:2], [(386, 1), (379, 1)])
        self.assertEqual(list(collection), [None, None, None])
        self.assertIn(("trader", 0), repository.offer_book)
        self.assertEqual(repository.history_data, {})
