"""Regression tests for the in-game exchange's service and fill ordering."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch, call

from api.grand_exchange import ge_price_manager as prices
from content.grand_exchange import grand_exchange as ge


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

        with (patch.multiple(ge, _offer_book=book, _collection_data={},
                             _sessions_ref={1: buyer, 2: older_player}),
              patch.object(ge, "_notify_owner", side_effect=on_notify),
              patch.object(ge, "_send_offer") as send,
              patch.object(ge, "_synth_sound") as sound,
              patch.object(ge, "inv_send"),
              patch.object(prices, "post_trade", side_effect=on_trade)):
            ge._match_offer(buyer, arriving)
            self.assertEqual(ge._collection_data["buyer"]["0"], [[385, 5], [995, 225], None])
            self.assertEqual(ge._collection_data["older"]["0"], [None, [995, 200]])
            self.assertEqual(ge._collection_data["newer"]["0"], [None, [995, 200]])
            self.assertEqual(ge._collection_data["dearer"]["0"], [None, [995, 125]])
            self.assertEqual(ge._get_collection_inv(older_player, 0)[1], (995, 200))
            self.assertEqual(list(ge._get_collection_inv(buyer, 0)), [(385, 5), (995, 225), None])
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
        with (patch.multiple(ge, _offer_book=book, _collection_data={}, _sessions_ref={1: seller}),
              patch.object(ge, "_send_offer") as send,
              patch.object(ge, "inv_send"),
              patch.object(prices, "post_trade") as post):
            ge._match_offer(seller, arriving)
            self.assertEqual(ge._collection_data["seller"]["0"], [None, [995, 350], None])
            self.assertEqual(ge._collection_data["higher"]["0"], [[385, 2], None])
            self.assertEqual(ge._collection_data["lower"]["0"], [[385, 1], None])
        self.assertEqual(post.call_args_list, [call(385, 2, 120), call(385, 1, 110)])
        send.assert_called_once_with(seller, arriving)
        self.assertEqual((arriving.completed_count, arriving.completed_gold, arriving.status), (3, 350, 13))
        self.assertEqual((high.status, low.status), (5, 2))

    def test_no_compatible_offer_does_not_touch_collection_or_price_service(self):
        buyer = SimpleNamespace(username="buyer", invs={})
        arriving = self.offer("buyer", ge.TYPE_BUY, 10, 2, 5)
        seller = self.offer("seller", ge.TYPE_SELL, 11, 3, 1)
        book = {(o.owner, o.slot): o for o in (seller, arriving)}
        with (patch.multiple(ge, _offer_book=book, _collection_data={}, _sessions_ref={1: buyer}),
              patch.object(ge, "_send_offer") as send,
              patch.object(ge, "inv_send") as inv_send,
              patch.object(prices, "post_trade") as post):
            ge._match_offer(buyer, arriving)
            self.assertEqual(ge._collection_data, {})
        send.assert_not_called()
        inv_send.assert_not_called()
        post.assert_not_called()
        self.assertEqual((arriving.completed_count, arriving.status), (0, 2))
