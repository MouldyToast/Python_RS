"""Synthetic purchases and repair confirmations through the service handlers."""

from contextlib import ExitStack
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.mechanics.owned_slots import SlotRefusal, plan_owned_slot
from api.sailing.boat_shop import BoatStock
from api.sailing.sailing_state import BoatLocation, get_sailing_state, saved_boat_name, set_saved_boat_name
from api.stats.stats import xp_for_level
from content.skills.sailing import sailing_shipyard as shop
from content.skills.sailing.sailing_defs import (
    DOCK_BY_NAME, RAFT_TYPE, VB_LAST_PERSONAL_BOAT, _SLOT_OWNED, _SLOT_FACILITIES_UNALT,
    boat_slot_varbit, hotspot_varbit, stored_boat_hp_varbit,
)
from engine.game.inv import INV_INVENTORY, get_inv


class OwnedSlotTests(unittest.TestCase):
    def test_sparse_ownership_counts_all_occupied_slots(self):
        self.assertIs(plan_owned_slot([1, 0, 1], 2), SlotRefusal.LIMIT)
        self.assertEqual(plan_owned_slot([1, 0, 1], 3), 1)
        self.assertEqual(plan_owned_slot([0, 1, 0], 2), 0)
        self.assertIs(plan_owned_slot([1, 1], 3), SlotRefusal.FULL)
        self.assertIs(plan_owned_slot([], 3), SlotRefusal.FULL)


class ShipyardServiceTests(unittest.TestCase):
    def setUp(self):
        self.model = SimpleNamespace(key="fixture", stats={})
        self.owned = boat_slot_varbit(2, _SLOT_OWNED)
        self.hp = stored_boat_hp_varbit(2)
        self.bits = {self.owned: 1, self.hp: 10, stored_boat_hp_varbit(1): 5}
        self.varps = {}
        self.region = object()
        self.session = SimpleNamespace(
            username="Fixture", invs={}, _shipyard_active=True,
            _shipyard_boat_type=self.model, _shipyard_boat_slot=2,
            _shipyard_region=self.region, open_modal_ifaces=[],
            stats={shop.STAT_SAILING: (15, xp_for_level(15) * 100)},
            varps=SimpleNamespace(
                get_varbit=lambda key: self.bits.get(key, 0),
                set_varbit=self.bits.__setitem__,
                get_varp=lambda key: self.varps.get(key, 0),
                set_varp=self.varps.__setitem__,
            ),
        )
        self.server = SimpleNamespace(
            sailing_hull_keel_definitions=object(),
            sailing_boat_stock=(BoatStock(1, 0, 2, 3, 10, 100, "Fixture", 2, 0, 1),),
        )
        self.inventory = get_inv(self.session, INV_INVENTORY)
        self.inventory[0] = (shop.OBJ_COINS, 2 * shop.REPAIR_COST)
        stack = self.enterContext(ExitStack())
        for name in ("_flush_varps", "_if_settext", "_if_sethide", "_if_setevents",
                     "inv_send", "mes", "run_client_script"):
            stack.enter_context(patch.object(shop, name))
        self.queue = stack.enter_context(patch.object(shop, "queue_action"))
        self.dialog = stack.enter_context(patch("api.player_output.dialogs.choice_dialog"))
        stack.enter_context(patch("api.player_output.ui_api.mes"))
        self.overlay = stack.enter_context(patch("api.player_output.ui_api._open_sub"))
        stack.enter_context(patch("api.player_output.output._synth_sound"))
        self.fitted = stack.enter_context(patch.object(
            shop, "fitted_hull_keel", return_value=SimpleNamespace(hitpoints=25)))
        stack.enter_context(patch.object(shop, "if_open_main_side_pair",
            side_effect=lambda session, main, side, **kw:
                setattr(session, "open_modal_ifaces", [main, side])))

    def open_shop(self):
        shop._handle_shipwright_buy(self.session, {}, self.server,
                                    npc=SimpleNamespace(type_id=shop.NPC_SHIPWRIGHT_PORT_SARIM))

    def select(self):
        shop._handle_omnishop_list_click(self.session, op=1, sub=0)

    def buy(self, op=1):
        shop._handle_omnishop_buy_button(self.session, shop.COMP_OMNISHOP_BUTTON_1, op=op)

    def confirm(self):
        shop._handle_manager_repair(self.session, {}, self.server)
        self.dialog.assert_called_once()
        return self.dialog.call_args.args[3]

    def test_sparse_purchase_refuses_at_cap_then_fills_gap(self):
        self.open_shop()
        self.select()
        self.bits[shop._BOAT_OWNED_VBS[3]] = 1
        set_saved_boat_name(self.session.varps, 4, (0, 3, 2))
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST))
        self.assertFalse(self.bits.get(shop._BOAT_OWNED_VBS[0]))
        self.session.stats[shop.STAT_SAILING] = (50, xp_for_level(50) * 100)
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST - 100))
        self.assertEqual(self.bits[shop._BOAT_OWNED_VBS[0]], 1)
        self.assertEqual(self.bits[hotspot_varbit(1, 0)], 15)
        self.assertEqual(self.bits[boat_slot_varbit(1, _SLOT_FACILITIES_UNALT)], 1)
        self.assertEqual(self.bits[shop._BOAT_OWNED_VBS[3]], 1)
        self.assertEqual(saved_boat_name(self.session.varps, 1), RAFT_TYPE.initial_name)
        self.assertEqual(saved_boat_name(self.session.varps, 4), (0, 3, 2))
        self.assertEqual(get_sailing_state(self.session).boats[1].location,
                         BoatLocation("docked", "Port Sarim"))
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST - 100))

    def test_purchase_requires_open_modal_valid_selection_op_level_and_funds(self):
        self.select()
        self.buy()
        self.open_shop()
        self.buy()  # no selection
        self.select()
        self.buy(op=2)
        # A visible boost cannot bypass the packed purchase requirement.
        self.session.stats[shop.STAT_SAILING] = (99, xp_for_level(10) * 100 - 1)
        self.buy()
        self.session.stats[shop.STAT_SAILING] = (15, xp_for_level(15) * 100)
        self.session.open_modal_ifaces = []
        self.buy()
        self.open_shop()
        self.select()
        shop._handle_omnishop_close(self.session)
        shop._handle_omnishop_list_click(self.session, op=2, sub=0)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST))
        self.open_shop()
        self.select()
        self.inventory[0] = (shop.OBJ_COINS, 99)
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 99))
        self.assertFalse(self.bits.get(shop._BOAT_OWNED_VBS[0]))

    def test_purchase_binds_delivery_context_and_preserves_existing_boat(self):
        state = get_sailing_state(self.session)
        other = DOCK_BY_NAME["Catherby"]
        original = BoatLocation("docked", other.name, (1000, 2000, 4))
        state.record(2, "skiff", original)
        state.return_point = other.return_coords
        # No shop opens from an unregistered NPC (including a forged dock in info).
        shop._handle_shipwright_buy(self.session, {"dock": other}, self.server,
                                    npc=SimpleNamespace(type_id=-1))
        self.assertFalse(shop._boat_shop_is_open(self.session))
        self.open_shop()
        self.select()
        # A drained current level is not a refusal when the base level is sufficient.
        self.session.stats[shop.STAT_SAILING] = (1, xp_for_level(15) * 100)
        self.buy()
        self.assertEqual(state.active_boat_slot, 2)
        self.assertEqual(state.return_point, other.return_coords)
        self.assertEqual(state.boats[2].location, original)
        self.assertEqual(state.boats[1].location, BoatLocation("docked", "Port Sarim"))
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST - 100))
        # The delivery is part of the existing save segment; no new format needed.
        from api.sailing.sailing_state import SailingState
        restored = SailingState.from_save(self.session, state.to_save())
        restored.reconcile_owned_slots(self.session)
        self.assertEqual(restored, state)
        shop._handle_omnishop_close(self.session)
        self.assertIsNone(self.session._boat_shop_dock)
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST - 100))

    def test_purchase_keeps_legacy_active_slot(self):
        self.bits[VB_LAST_PERSONAL_BOAT] = 2
        self.open_shop()
        self.select()
        self.buy()
        self.assertEqual(get_sailing_state(self.session).active_boat_slot, 2)
        self.assertEqual(get_sailing_state(self.session).boats[1].location,
                         BoatLocation("docked", "Port Sarim"))

    def test_purchase_limits_use_base_xp_thresholds(self):
        for level, limit in ((15, 2), (50, 3), (78, 4), (91, 5)):
            with self.subTest(level=level):
                xp = xp_for_level(level) * 100
                self.assertEqual(shop._max_boats(xp - 1), limit - 1)
                self.assertEqual(shop._max_boats(xp), limit)

    @unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
    def test_packed_purchase_delivers_selected_boat_at_registered_dock(self):
        from api.cache.cache_store import CacheStore
        from api.cache.catalog_tables import read_catalog_tables
        from api.cache.db_repository import DbRepository
        from api.sailing.boat_definitions import load_sailing_boat_definitions
        from api.sailing.boat_shop import load_boat_stock

        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        db = DbRepository(cache)
        stock = load_boat_stock(db, read_catalog_tables(db, 39, 40, 41),
                                load_sailing_boat_definitions(db))
        self.server.sailing_boat_stock = stock
        index = next(i for i, entry in enumerate(stock) if entry.type_id == 1)
        entry = stock[index]
        self.inventory[0] = (shop.OBJ_COINS, entry.cost)
        self.session.stats[shop.STAT_SAILING] = (1, xp_for_level(entry.level_required) * 100)
        self.open_shop()
        shop._handle_omnishop_list_click(self.session, op=1, sub=index * 12)
        self.buy()
        self.assertIsNone(self.inventory[0])
        self.assertEqual(self.bits[shop._BOAT_TYPE_VBS[0]], entry.type_id)
        boat = get_sailing_state(self.session).boats[1]
        self.assertEqual((boat.type, boat.location), ("skiff", BoatLocation("docked", "Port Sarim")))

    def test_shop_selection_and_price_follow_loaded_stock_order(self):
        first = BoatStock(8, 2, 11, 12, 10, 75, "First", 3, 1, 4)
        second = BoatStock(7, 0, 13, 14, 10, 125, "Second", 2, 0, 1)
        self.server.sailing_boat_stock = (first, second)
        self.open_shop()
        shop._handle_omnishop_list_click(self.session, op=1, sub=12)
        self.assertIn("Size: Second", shop.run_client_script.call_args.args[-2])
        self.assertIn("Player capacity: 2", shop.run_client_script.call_args.args[-2])
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST - 125))
        self.assertEqual(self.bits[shop._BOAT_TYPE_VBS[0]], 0)
        shop._handle_omnishop_close(self.session)
        self.assertEqual(self.session._boat_shop_stock, ())

    def test_stale_repair_context_and_invalid_choices_do_not_charge(self):
        confirm = self.confirm()
        for choice in (0, 3, 4):
            confirm(choice)
        for field, replacement in (
            ("_shipyard_active", False), ("_shipyard_region", object()),
            ("_shipyard_boat_type", SimpleNamespace(**vars(self.model))),
            ("_shipyard_boat_slot", 1),
        ):
            with self.subTest(field=field):
                old = getattr(self.session, field)
                setattr(self.session, field, replacement)
                confirm(1)
                setattr(self.session, field, old)
        self.bits[self.owned] = 0
        confirm(2)
        self.assertEqual(self.bits[self.hp], 10)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2 * shop.REPAIR_COST))
        self.queue.assert_not_called()

    def test_repair_checks_funds_and_current_max_then_charges_once(self):
        confirm = self.confirm()
        self.inventory[0] = (shop.OBJ_COINS, shop.REPAIR_COST - 1)
        confirm(1)
        self.assertEqual(self.bits[self.hp], 10)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, shop.REPAIR_COST - 1))
        self.inventory[0] = (shop.OBJ_COINS, 2 * shop.REPAIR_COST)
        self.fitted.return_value.hitpoints = 30
        confirm(2)
        confirm(2)
        self.assertEqual(self.bits[self.hp], 30)
        self.assertEqual(self.bits[stored_boat_hp_varbit(1)], 5)
        self.assertEqual(self.bits[shop.VB_SIDEPANEL_HP], 30)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, shop.REPAIR_COST))
        self.assertEqual(self.varps[shop.VP_TRACKING_COINS_LOST], shop.REPAIR_COST)
        self.queue.assert_called_once()
        reveal = self.queue.call_args.args[2]
        self.overlay.reset_mock()
        self.session._shipyard_region = object()
        reveal(self.session)
        self.overlay.assert_not_called()
        self.session._shipyard_region = self.region
        reveal(self.session)
        self.overlay.assert_called_once()

    def test_repair_requires_active_owned_selection_before_dialog(self):
        self.bits[self.owned] = 0
        shop._handle_manager_repair(self.session, {}, self.server)
        self.bits[self.owned] = 1
        self.session._shipyard_active = False
        shop._handle_manager_repair(self.session, {}, self.server)
        self.dialog.assert_not_called()
        self.fitted.assert_not_called()


if __name__ == "__main__":
    unittest.main()
