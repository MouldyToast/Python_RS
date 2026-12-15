"""Regression tests for the in-game exchange's service and fill ordering."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch, call

from api.grand_exchange import ge_price_manager as prices
from api.grand_exchange import ge_repository as repository
from api.player.player import Player
from content.grand_exchange import grand_exchange as ge
from content.grand_exchange.ge_initial_stock import INITIAL_STOCK, SYSTEM_OWNER
from engine.events.event_bus import EventBus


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
        offer = ge.GEOffer(owner, slot, type_, obj_id, quantity, price, created_at=created_at)
        offer.status = offer.active_status() if status is None else status
        return offer

    def test_buy_matches_best_price_then_oldest_and_keeps_fill_side_effect_order(self):
        buyer = SimpleNamespace(username="buyer", invs={})
        older_player = SimpleNamespace(username="older", invs={})
        arriving = self.offer("buyer", ge.TYPE_BUY, 150, 5, 10)
        older = self.offer("older", ge.TYPE_SELL, 100, 2, 1)
        newer = self.offer("newer", ge.TYPE_SELL, 100, 2, 2)
        dearer = self.offer("dearer", ge.TYPE_SELL, 125, 10, 0)
        ignored = [
            self.offer("buyer", ge.TYPE_SELL, 90, 2, 0, slot=1),
            self.offer("too-expensive", ge.TYPE_SELL, 151, 10, 0),
            self.offer("other-item", ge.TYPE_SELL, 1, 10, 0, obj_id=1),
            self.offer("same-side", ge.TYPE_BUY, 1, 10, 0),
            self.offer("inactive", ge.TYPE_SELL, 1, 10, 0, status=0),
        ]
        book = {(o.owner, o.slot): o for o in (dearer, newer, older, arriving, *ignored)}
        trace = []
        notify = ge._notify_owner

        def on_notify(offer):
            trace.append(("notify", offer.owner, offer.completed_count, arriving.completed_count))
            notify(offer)

        def on_trade(obj_id, quantity, price):
            trace.append(("trade", obj_id, quantity, price, arriving.completed_count))

        with (patch.multiple(repository, offer_book=book, collection_data={},
                             sessions_ref={1: buyer, 2: older_player}),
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
        arriving = self.offer("seller", ge.TYPE_SELL, 100, 3, 5)
        high = self.offer("higher", ge.TYPE_BUY, 120, 2, 2)
        low = self.offer("lower", ge.TYPE_BUY, 110, 5, 1)
        book = {(o.owner, o.slot): o for o in (low, high, arriving)}
        with (patch.multiple(repository, offer_book=book, collection_data={}, sessions_ref={1: seller}),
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
        arriving = self.offer("buyer", ge.TYPE_BUY, 10, 2, 5)
        seller = self.offer("seller", ge.TYPE_SELL, 11, 3, 1)
        book = {(o.owner, o.slot): o for o in (seller, arriving)}
        with (patch.multiple(repository, offer_book=book, collection_data={}, sessions_ref={1: buyer}),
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
                               offer_book={}, collection_data={}, history_data={},
                               sessions_ref={})
        state.start()
        self.addCleanup(state.stop)

    def test_offline_payouts_and_offer_state_survive_restart_and_login(self):
        offer = ge.GEOffer("buyer", 7, ge.TYPE_BUY, 385, 5, 120,
                           completed_count=3, completed_gold=300,
                           status=ge.STATUS_BUY_ACTIVE, created_at=42.0)
        repository.offer_book[(offer.owner, offer.slot)] = offer
        repository.deposit_to_collection("buyer", 7, 0, 385, 2)
        repository.deposit_to_collection("buyer", 7, 0, 385, 1)
        repository.deposit_to_collection("buyer", 7, 1, 995, 60)
        entry = {"obj_id": 379, "quantity": 2, "price": 200, "type": ge.TYPE_SELL}
        repository.add_history("buyer", entry)
        repository.save_ge_data()
        expected = {
            "offers": [{
                "owner": "buyer", "slot": 7, "offer_type": ge.TYPE_BUY,
                "obj_id": 385, "quantity": 5, "price": 120, "completed_count": 3,
                "completed_gold": 300, "status": ge.STATUS_BUY_ACTIVE, "created_at": 42.0,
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
        send.assert_called_once_with(*ge.stockmarket_slot(7, ge.STATUS_BUY_ACTIVE,
                                                           385, 120, 5, 3, 300),
                                     "UPDATE_STOCKMARKET_SLOT(slot=7)")
        inv = repository.get_collection_inv(player, 7)
        self.assertEqual(list(inv), [(385, 3), (995, 60), None])
        repository.sessions_ref[1] = player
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
            "owner": "legacy", "slot": 0, "offer_type": ge.TYPE_SELL,
            "obj_id": 385, "quantity": 4, "price": 100,
        }]}))
        repository.load_ge_data()
        offer = repository.offer_book[("legacy", 0)]
        self.assertEqual((offer.completed_count, offer.completed_gold,
                          offer.status, offer.created_at), (0, 0, 0, 0.0))
        self.assertEqual(repository.collection_data, {})
        self.assertEqual(repository.history_data, {})

    def test_missing_or_invalid_save_does_not_overwrite_existing_state(self):
        offer = ge.GEOffer("buyer", 0, ge.TYPE_BUY, 385, 5, 120)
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
        offer = ge.GEOffer("buyer", 0, ge.TYPE_BUY, 385, 5, 120,
                           completed_count=3, completed_gold=300,
                           status=ge.STATUS_BUY_ACTIVE, created_at=42.0)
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
        with (patch.object(ge, "_server_ref", None),
              patch.object(prices, "load_prices"),
              patch.object(ge, "register_interface_handler"),
              patch.object(ge, "inv_send"),
              patch.object(ge, "_send_stockmarket_slot") as send_slot,
              patch.object(ge, "_flush_varps")):
            ge.GrandExchangePlugin().startup(bus, server)
            self.assertIs(repository.sessions_ref, server._players)
            self.assertEqual(repository.offer_book[("buyer", 0)], offer)
            self.assertEqual(sum(o.owner == SYSTEM_OWNER for o in repository.offer_book.values()),
                             len(INITIAL_STOCK))
            self.assertTrue(bus.publish_unbound("player_login", session=player))
            ge._on_abort(player, server, 0)
            cancelled = repository.offer_book[("buyer", 0)]
            self.assertEqual(cancelled.status, offer.cancelled_status())
            self.assertEqual(repository.collection_data["buyer"]["0"], [[385, 3], [995, 300], None])
            self.assertEqual(repository.history_data, {})

            # Use the registered collect-all button, with the real bank inventory.
            self.assertTrue(bus.publish("if_button", (ge.IFACE_GE_OFFERS << 16) | 6,
                                        session=player, op=2))
            send_slot.assert_called_with(player, 0)
            player.varps.set_varbit.assert_called_once_with(ge.VARBIT_SELECTED_SLOT, 0)
            bank = ge.get_inv(player, ge.INV_BANK)
            self.assertEqual(ge.inv_count(bank, 385), 3)
            self.assertEqual(ge.inv_count(bank, 995), 300)
            self.assertNotIn(("buyer", 0), repository.offer_book)
            self.assertNotIn("buyer", repository.collection_data)
            self.assertEqual(repository.history_data["buyer"], [{
                "obj_id": 385, "quantity": 3, "price": 300, "type": ge.TYPE_BUY,
            }])
            saved = json.loads(self.path.read_text())
            self.assertEqual(saved["collections"], {})
            self.assertEqual(saved["history"], repository.history_data)
            self.assertTrue(all(o["owner"] == SYSTEM_OWNER for o in saved["offers"]))
