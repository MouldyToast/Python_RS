from contextlib import ExitStack
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import SIDEMODAL, close_modals, if_close_sub, if_open_main_modal
from engine.game.movement import clear_route
from engine.game.player_queue import delay, process_queues
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.client_encoders import if_buttonx, resume_pause_button
from net.messages import MoveGameClick
from net.protocol import encode_game_click
from net.script_codecs import run_client_script
from api.bank import bank_storage
from api.mechanics.owned_slots import SlotRefusal, plan_owned_slot
from api.sailing.boat_shop import BoatStock
from api.sailing.dock_definitions import DOCK_BY_NAME, DOCK_BY_SHIPWRIGHT_ID
from api.sailing.sailing_state import (
    BoatLocation, boat_hp_varbits, get_sailing_state, saved_boat_name, set_saved_boat_name, store_boat_hp,
    _SLOT_FACILITIES_UNALT, _SLOT_OWNED, _SLOT_TYPE, boat_slot_varbit, hotspot_varbit,
)
from api.stats.stats import xp_for_level
from content.skills.sailing import sailing_shipyard as shop
from content.skills.sailing.sailing_defs import RAFT_TYPE, VB_LAST_PERSONAL_BOAT
from engine.game.inv import INV_BANK, INV_INVENTORY, get_inv
from engine.events.event_bus import EventBus


class OwnedSlotTests(unittest.TestCase):
    def test_sparse_ownership_counts_all_occupied_slots(self):
        self.assertIs(plan_owned_slot([1, 0, 1], 2), SlotRefusal.LIMIT)
        self.assertEqual(plan_owned_slot([1, 0, 1], 3), 1)
        self.assertEqual(plan_owned_slot([0, 1, 0], 2), 0)
        self.assertIs(plan_owned_slot([1, 1], 3), SlotRefusal.FULL)
        self.assertIs(plan_owned_slot([], 3), SlotRefusal.FULL)


class ShipyardServiceTests(unittest.TestCase):
    def setUp(self):
        self.model = SimpleNamespace(key="raft", stats={})
        self.owned = boat_slot_varbit(2, _SLOT_OWNED)
        self.first_hp, _ = boat_hp_varbits(1)
        self.hp, self.max_hp = boat_hp_varbits(2)
        self.bits = {self.owned: 1, self.hp: 10, self.first_hp: 5}
        self.varps = {}
        self.region = object()
        self.session = SimpleNamespace(
            username="Fixture", invs={}, ui=InterfaceState(), logged_in=True, running=False,
            player_info_state=Mock(), cur_x=3222, cur_z=3218, cur_level=0, _shipyard_active=True,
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
        self.part_stats = SimpleNamespace(hitpoints=25)
        parts = Mock()
        self.fitted = parts.fitted
        self.fitted.return_value.stats.return_value = self.part_stats
        self.manager = SimpleNamespace(index=25, type_id=shop.NPC_SHIPYARD_MANAGER, name="Manager",
                                       spawn_generation=0, dead=False, level=0, cur_x=3222, cur_z=3219)
        self.server = SimpleNamespace(
            npc_world={25: self.manager},
            sailing_content=SimpleNamespace(
                boat_parts={0: parts},
                shops=SimpleNamespace(boat_stock=(
                    BoatStock(1, 0, 2, 3, 10, 100, "Fixture", 2, 0, 1),
                )),
            ),
        )
        self.inventory = get_inv(self.session, INV_INVENTORY)
        self.inventory[0] = (shop.OBJ_COINS, 1000)
        stack = self.enterContext(ExitStack())
        for name in ("_flush_varps", "inv_send", "mes"):
            stack.enter_context(patch.object(shop, name))
        self.fade = stack.enter_context(patch("api.sailing.sailing_ui_helpers._send_now"))
        self.addCleanup(clear_route, self.session)
        self.dialog = stack.enter_context(patch.object(dialogs, "choice_dialog", wraps=dialogs.choice_dialog))
        stack.enter_context(patch.object(dialogs, "_flush_varps"))
        stack.enter_context(patch.object(dialogs, "_send"))
        stack.enter_context(patch("api.player_output.ui_api.mes"))
        self.output = stack.enter_context(patch("api.player_output.ui_api._send_now"))
        stack.enter_context(patch("api.player_output.output._synth_sound"))
        stack.enter_context(patch("engine.process.player_input_process._flush_varps"))
        self.server.sailing_content.facilities = SimpleNamespace(hotspots_by_type={}, facilities={})
        self.server.sailing_content.schematics = SimpleNamespace(by_item={})
        self.bus = EventBus()
        shop.SailingShipyardScript().startup(self.bus, self.server)
        self.server.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda _: False), self.bus, None, None,
                                         packet_registry=self.server.packet_registry)

    def open_shop(self, name="Port Sarim"):
        npc_id = DOCK_BY_NAME[name].shipwright_npc_id
        self.assertTrue(self.bus.publish("npc_op3", npc_id, session=self.session,
                                         npc=SimpleNamespace(type_id=npc_id), info={}))

    def packet(self, encoded):
        prot, payload = encoded
        self.inputs._handle_client_packet(self.session, prot[0], payload)

    def click(self, child, op=1, sub=-1, obj=-1):
        self.packet(if_buttonx(819 << 16 | child, op, sub, obj))

    def select(self, index=0):
        self.click(38, 1, index * 12)

    def buy(self, op=1):
        self.click(26, op)

    def test_delayed_selection_and_retry(self):
        self.open_shop()
        delay(self.session, 2)
        self.select()
        self.assertEqual(self.varps[3869], -1)
        process_queues(self.session)
        self.select()
        self.assertEqual(self.varps[3869], -1)
        process_queues(self.session)
        self.select()
        self.assertEqual(self.varps[3869], 0)

    def test_replacement_without_bus(self):
        self.open_shop()
        self.select()
        self.assertEqual(self.varps[3869], 0)
        if_open_main_modal(self.session, 212)
        self.assertEqual(self.varps[3869], -1)
        self.assertIsNone(self.session.main_modal_data)

    def test_live_row_grants_examine_direct_buy_and_stale_children(self):
        self.open_shop()
        for child, op, sub, obj in ((34, 2, 0, -1), (38, 2, 1, -1), (38, 2, 12, -1),
                                     (38, 2, 0, 3), (38, 6, 0, -1), (38, 1, 0, 2)):
            self.click(child, op, sub, obj)
        self.click(38, 10, 0)
        self.assertIn("Size: Fixture", shop.mes.call_args.args[1])
        self.assertEqual(self.varps[3869], -1)
        self.session.ui.clear_events(819)
        self.select()
        self.click(38, 2, 0)
        self.assertEqual(self.varps[3869], -1)
        self.assertEqual(self.inventory[0], (995, 1000))
        self.open_shop()
        self.click(38, 5, 0)
        self.assertEqual(self.inventory[0], (995, 900))

    def test_reopen_replaces_selection_and_delivery_dock(self):
        self.open_shop()
        self.select()
        self.open_shop("Civitas illa Fortis")
        self.assertEqual(self.varps[3869], -1)
        self.varps[3869] = 0
        self.buy()
        self.select()
        self.select()
        self.assertEqual(self.varps[3869], -1)
        self.buy()
        self.select()
        for button in range(26, 30):
            self.click(button, sub=0)
            self.click(button, obj=3)
        self.click(22)
        delay(self.session, 1)
        self.buy()
        self.click(38, 2, 0)
        self.assertEqual(self.inventory[0], (995, 1000))
        process_queues(self.session)
        self.click(29)
        self.assertEqual(self.inventory[0], (995, 900))
        self.assertEqual(get_sailing_state(self.session).boats[1].location, BoatLocation("docked", "Civitas illa Fortis"))

    def test_interruptions_revoke_both_halves_and_stale_purchases(self):
        for action in ("side", "walk", "logout"):
            with self.subTest(action=action):
                self.open_shop()
                self.select()
                self.varps[3870] = 3
                if action == "side":
                    if_close_sub(self.session, SIDEMODAL)
                    self.assertEqual(self.session.open_modal_ifaces, [819])
                elif action == "walk":
                    self.packet(encode_game_click(MoveGameClick(3223, 3218, 0)))
                else:
                    PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.session)
                self.assertIsNone(self.session.main_modal_data)
                self.assertNotIn(819, self.session.ui.events)
                self.assertNotIn(806, self.session.ui.events)
                self.assertEqual((self.varps[3869], self.varps[3870]), (-1, -1))
                self.select()
                self.buy()
                self.click(38, 2, 0)
                self.assertEqual(self.inventory[0], (995, 1000))

    def ask_repair(self):
        self.assertTrue(self.bus.publish("npc_op4", self.manager.type_id, session=self.session,
                                         npc=self.manager, info={}))

    def confirm(self):
        self.ask_repair()
        self.dialog.assert_called_once()
        return self.dialog.call_args.args[3]

    def test_sparse_purchase_refuses_at_cap_then_fills_gap(self):
        self.open_shop()
        self.select()
        self.bits[boat_slot_varbit(4, _SLOT_OWNED)] = 1
        set_saved_boat_name(self.session.varps, 4, (0, 3, 2))
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        self.assertFalse(self.bits.get(boat_slot_varbit(1, _SLOT_OWNED)))
        self.session.stats[shop.STAT_SAILING] = (50, xp_for_level(50) * 100)
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000 - 100))
        self.assertEqual(self.bits[boat_slot_varbit(1, _SLOT_OWNED)], 1)
        self.assertEqual(self.bits[hotspot_varbit(1, 0)], 15)
        self.assertEqual(self.bits[boat_slot_varbit(1, _SLOT_FACILITIES_UNALT)], 1)
        self.assertEqual(self.bits[boat_slot_varbit(4, _SLOT_OWNED)], 1)
        self.assertEqual(saved_boat_name(self.session.varps, 1), RAFT_TYPE.initial_name)
        self.assertEqual(saved_boat_name(self.session.varps, 4), (0, 3, 2))
        self.assertEqual(get_sailing_state(self.session).boats[1].location,
                         BoatLocation("docked", "Port Sarim"))
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000 - 100))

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
        close_modals(self.session)
        self.buy()
        self.open_shop()
        self.select()
        close_modals(self.session)
        self.click(38, 2, 0)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        self.open_shop()
        self.select()
        self.inventory[0] = (shop.OBJ_COINS, 99)
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 99))
        self.assertFalse(self.bits.get(boat_slot_varbit(1, _SLOT_OWNED)))

    def test_purchase_binds_delivery_context_and_preserves_existing_boat(self):
        state = get_sailing_state(self.session)
        other = DOCK_BY_NAME["Catherby"]
        original = BoatLocation("docked", other.name, (1000, 2000, 4))
        state.record(2, "skiff", original)
        state.return_point = other.return_coords
        # No shop opens from an unregistered NPC (including a forged dock in info).
        self.assertFalse(self.bus.publish("npc_op3", -1, session=self.session,
                                          npc=SimpleNamespace(type_id=-1), info={"dock": other}))
        self.assertFalse(self.session.open_modal_ifaces)
        self.open_shop()
        self.select()
        # A drained current level is not a refusal when the base level is sufficient.
        self.session.stats[shop.STAT_SAILING] = (1, xp_for_level(15) * 100)
        self.buy()
        self.assertEqual(state.active_boat_slot, 2)
        self.assertEqual(state.return_point, other.return_coords)
        self.assertEqual(state.boats[2].location, original)
        self.assertEqual(state.boats[1].location, BoatLocation("docked", "Port Sarim"))
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000 - 100))
        # The delivery is part of the existing save segment; no new format needed.
        from api.sailing.sailing_state import SailingState
        restored = SailingState.from_save(self.session, state.to_save())
        restored.reconcile_owned_slots(self.session)
        self.assertEqual(restored, state)
        close_modals(self.session)
        self.assertIsNone(self.session.main_modal_data)
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000 - 100))

    def test_purchase_keeps_legacy_active_slot(self):
        self.bits[VB_LAST_PERSONAL_BOAT] = 2
        self.open_shop()
        self.select()
        self.buy()
        self.assertEqual(get_sailing_state(self.session).active_boat_slot, 2)
        self.assertEqual(get_sailing_state(self.session).boats[1].location,
                         BoatLocation("docked", "Port Sarim"))

    def test_purchase_limits_use_base_xp_thresholds(self):
        self.open_shop()
        self.select()
        with patch.object(shop, "plan_owned_slot", return_value=shop.SlotRefusal.LIMIT) as plan:
            for level, limit in ((15, 2), (50, 3), (78, 4), (91, 5)):
                with self.subTest(level=level):
                    xp = xp_for_level(level) * 100
                    self.session.stats[shop.STAT_SAILING] = (99, xp - 1)
                    self.buy()
                    self.assertEqual(plan.call_args.args[1], limit - 1)
                    self.session.stats[shop.STAT_SAILING] = (1, xp)
                    self.buy()
                    self.assertEqual(plan.call_args.args[1], limit)

    def test_registered_existing_shipwrights_use_the_same_dock_for_both_services(self):
        self.session._shipyard_active = False
        bus = self.bus
        for npc_id, dock in DOCK_BY_SHIPWRIGHT_ID.items():
            with self.subTest(dock=dock.name), patch.object(shop, "open_boat_selection") as select:
                npc = SimpleNamespace(type_id=npc_id)
                self.assertTrue(bus.publish("npc_op3", npc_id, session=self.session, npc=npc, info={}))
                self.assertIs(self.session.main_modal_data.dock, dock)
                close_modals(self.session)
                self.assertTrue(bus.publish("npc_op4", npc_id, session=self.session, npc=npc, info={}))
                select.assert_called_once_with(self.session, dock, self.server, shop._shipyard_boat_selected, purpose="shipyard")
        self.assertFalse(bus.publish("npc_op3", -1, session=self.session, npc=SimpleNamespace(type_id=-1)))

    def test_shipyard_exit_returns_to_the_visit_entry_and_releases_preview(self):
        self.session._shipyard_active = False
        dock = DOCK_BY_NAME["Aldarin"]
        origin = (dock.ret[0] + 1, dock.ret[1], dock.level)
        self.session.cur_x, self.session.cur_z, self.session.cur_level = origin
        state = get_sailing_state(self.session)
        state.record(2, "raft", BoatLocation("docked", dock.name))
        with (
            patch("api.sailing.sailing_ui_helpers._fade_to_black"),
            patch("api.sailing.sailing_ui_helpers._fade_from_black"),
            patch("api.sailing.sailing_ui_helpers._flush_varps"),
            patch.object(shop, "_shipyard_teleport"),
            patch.object(shop, "telejump") as move,
            patch("content.skills.sailing.sailing_sidepanel.if_open_overlay") as restore,
            patch.object(shop, "get_region_manager") as manager,
        ):
            shop._shipyard_boat_selected(self.session, dock, 2, self.server)
            process_queues(self.session)
            self.assertEqual(self.session._shipyard_return_coords, origin)
            self.session._shipyard_active = True
            self.session.cur_x, self.session.cur_z = 100, 200
            self.bus.publish("loc_op1", shop.LOC_SHIPYARD_PORTAL_EXIT, session=self.session)
            process_queues(self.session)
            process_queues(self.session)
            process_queues(self.session)
            restore.assert_called_once_with(self.session, 593, (161, 76))
            move.assert_called_once_with(self.session, *origin)
            manager.return_value.free.assert_called_once_with(self.region)
            self.assertFalse(self.session._shipyard_active)
            self.assertIsNone(self.session._shipyard_return_coords)
            self.assertEqual(state.boats[2].location, BoatLocation("docked", dock.name))

    def test_shipyard_logout_saves_at_entry_and_releases_preview(self):
        from content.skills.sailing.sailing_gangplank import SailingPersistence
        dock = DOCK_BY_NAME["Port Roberts"]
        origin = (dock.ret[0] + 1, dock.ret[1], dock.level)
        self.session._shipyard_return_coords = origin
        self.session.cur_x, self.session.cur_z, self.session.cur_level = (
            shop.SHIPYARD_PLAYER_X, shop.SHIPYARD_PLAYER_Z, shop.SHIPYARD_PLAYER_LEVEL)
        self.session.worldentity_ride = (123, 100, 200, 0)
        state = get_sailing_state(self.session)
        location = BoatLocation("docked", dock.name)
        state.record(2, "raft", location)
        saved = SailingPersistence().save(self.session)
        self.assertEqual((self.session.cur_x, self.session.cur_z, self.session.cur_level), origin)
        self.assertIsNone(self.session.worldentity_ride)
        self.assertEqual(saved, state.to_save())
        self.assertEqual(state.boats[2].location, location)
        self.assertEqual(self.bits[shop.VB_BUSY], 0)
        self.assertEqual(self.bits[shop.VB_MINIMAP_STATE], 0)
        with patch.object(shop, "get_region_manager") as manager:
            shop._logout_shipyard(self.session)
            shop._logout_shipyard(self.session)
            manager.return_value.free.assert_called_once_with(self.region)
        self.assertFalse(self.session._shipyard_active)
        self.assertIsNone(self.session._shipyard_return_coords)

    def test_shipyard_save_does_not_replace_an_unrelated_teleport_destination(self):
        from content.skills.sailing.sailing_gangplank import SailingPersistence
        self.session._shipyard_return_coords = DOCK_BY_NAME["Port Sarim"].return_coords
        self.session._shipyard_region = Mock()
        self.session._shipyard_region.contains.return_value = False
        elsewhere = (100, 200, 0)
        self.session.cur_x, self.session.cur_z, self.session.cur_level = elsewhere
        SailingPersistence().save(self.session)
        self.assertEqual((self.session.cur_x, self.session.cur_z, self.session.cur_level), elsewhere)

    def test_shipyard_return_uses_reachable_neighbour_only_if_origin_blocked(self):
        from engine.routefinder.collision_flags import LOC
        origin = (10, 20, 0)
        loader = SimpleNamespace(collision=Mock(), can_travel=Mock())
        loader.collision.get.return_value = 0
        server = SimpleNamespace(map_loader=loader)
        self.assertEqual(shop._shipyard_exit_tile(server, origin), origin)
        loader.collision.get.side_effect = lambda x, z, level: LOC if (x, z) == origin[:2] else 0
        loader.can_travel.side_effect = lambda level, x, z, dx, dz, **kw: (dx, dz) == (1, 0)
        self.assertEqual(shop._shipyard_exit_tile(server, origin), (11, 20, 0))
        loader.can_travel.return_value = False
        loader.can_travel.side_effect = None
        self.assertEqual(shop._shipyard_exit_tile(server, origin), origin)

    @unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
    def test_packed_purchase_delivers_selected_boat_at_registered_dock(self):
        from api.cache.cache_store import CacheStore
        from api.cache.catalog_tables import read_catalog_tables
        from api.cache.db_repository import DbRepository
        from api.sailing.boat_definitions import load_sailing_boat_definitions
        from api.sailing.boat_part_definitions import load_sailing_boat_parts
        from api.sailing.boat_shop import load_boat_stock

        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        db = DbRepository(cache)
        boats = load_sailing_boat_definitions(db)
        stock = load_boat_stock(db, read_catalog_tables(db, 39, 40, 41), boats)
        self.server.sailing_content.shops.boat_stock = stock
        self.server.sailing_content.boat_parts = load_sailing_boat_parts(db, boats)
        index = next(i for i, entry in enumerate(stock) if entry.type_id == 1)
        entry = stock[index]
        self.inventory[0] = (shop.OBJ_COINS, entry.cost)
        self.session.stats[shop.STAT_SAILING] = (1, xp_for_level(entry.level_required) * 100)
        dock = DOCK_BY_NAME["Civitas illa Fortis"]
        self.open_shop(dock.name)
        self.select(index)
        self.buy()
        self.assertIsNone(self.inventory[0])
        self.assertEqual(self.bits[boat_slot_varbit(1, _SLOT_TYPE)], entry.type_id)
        self.assertEqual(self.bits[self.first_hp], 80)
        boat = get_sailing_state(self.session).boats[1]
        self.assertEqual((boat.type, boat.location), ("skiff", BoatLocation("docked", dock.name)))

    def test_shop_selection_and_price_follow_loaded_stock_order(self):
        first = BoatStock(8, 2, 11, 12, 10, 75, "First", 3, 1, 4)
        second = BoatStock(7, 0, 13, 14, 10, 125, "Second", 2, 0, 1)
        self.server.sailing_content.shops.boat_stock = (first, second)
        self.open_shop()
        self.select(1)
        packet = self.output.call_args.args[1:3]
        self.assertEqual(packet, run_client_script(9772, 8548, -1, 1, shop._boat_stock_description(second), 1, 0, 1))
        self.assertIn(b"Size: Second", packet[1])
        self.assertIn(b"Player capacity: 2", packet[1])
        self.buy()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000 - 125))
        self.assertEqual(self.bits[boat_slot_varbit(1, _SLOT_TYPE)], 0)
        close_modals(self.session)
        self.assertIsNone(self.session.main_modal_data)

    def test_stale_repair_context_and_invalid_choices_do_not_charge(self):
        for choice in (0, 3, 4):
            self.dialog.reset_mock()
            confirm = self.confirm()
            confirm(choice)
            confirm(1)  # declined or malformed quote is consumed
        for field, replacement in (
            ("_shipyard_active", False), ("_shipyard_region", object()),
            ("_shipyard_boat_type", SimpleNamespace(**vars(self.model))),
            ("_shipyard_boat_slot", 1),
        ):
            with self.subTest(field=field):
                self.dialog.reset_mock()
                confirm = self.confirm()
                old = getattr(self.session, field)
                setattr(self.session, field, replacement)
                confirm(1)
                setattr(self.session, field, old)
        self.dialog.reset_mock()
        confirm = self.confirm()
        self.bits[self.owned] = 0
        confirm(2)
        self.assertEqual(self.bits[self.hp], 10)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        self.fade.assert_not_called()

    def test_repair_requotes_changed_damage_and_prices_per_missing_hp(self):
        confirm = self.confirm()
        self.assertIn("750 coins", self.dialog.call_args.args[1])
        self.inventory[0] = (shop.OBJ_COINS, 749)
        confirm(1)
        self.assertEqual(self.bits[self.hp], 10)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 749))
        self.inventory[0] = (shop.OBJ_COINS, 2000)
        self.dialog.reset_mock()
        confirm = self.confirm()
        self.part_stats.hitpoints = 30
        confirm(2)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 2000))
        self.assertEqual(self.bits.get(shop.VB_REPAIR_WARNING_DISMISSED, 0), 0)
        self.dialog.reset_mock()
        confirm = self.confirm()
        self.assertIn("1,000 coins", self.dialog.call_args.args[1])
        confirm(2)
        confirm(2)
        self.assertEqual(self.bits[self.hp], 30)
        self.assertEqual(self.bits[self.max_hp], 30)
        self.assertEqual(self.bits[self.first_hp], 5)
        self.assertEqual(self.bits[shop.VB_SIDEPANEL_HP], 30)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        self.assertEqual(self.varps[shop.VP_TRACKING_COINS_LOST], 1000)
        self.assertEqual(self.bits[shop.VB_REPAIR_WARNING_DISMISSED], 1)
        self.fade.reset_mock()
        self.session._shipyard_region = object()
        shop.mes.reset_mock()
        process_queues(self.session)
        process_queues(self.session)
        self.fade.assert_not_called()
        process_queues(self.session)
        self.fade.assert_any_call(self.session, *run_client_script(948, 0, 0, 0, 255, 15), "CS2_948_FADE_OVERLAY")
        shop.mes.assert_not_called()
        self.session._shipyard_region = self.region
        # Saved "don't ask again" skips only the quote, not the fee/checks.
        self.bits[self.hp] = 29
        self.dialog.reset_mock()
        self.ask_repair()
        self.dialog.assert_not_called()
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 950))

    def test_repair_bank_fallback_preserves_tab_invariants_and_does_not_split_payment(self):
        bank = get_inv(self.session, INV_BANK)
        bank[0] = (shop.OBJ_COINS, 700)
        bank[1] = (1323, 1)
        bank_storage.set_tab_size(self.session, 1, 2)
        self.inventory[0] = (shop.OBJ_COINS, 100)
        confirm = self.confirm()
        confirm(1)
        self.assertEqual(self.bits[self.hp], 10)
        self.assertEqual(bank[0], (shop.OBJ_COINS, 700))
        bank[0] = (shop.OBJ_COINS, 750)
        self.dialog.reset_mock()
        self.confirm()(1)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 100))
        self.assertEqual(bank[0], (1323, 1))
        self.assertIsNone(bank[1])
        self.assertEqual(bank_storage.tab_size(self.session, 1), 1)
        self.assertEqual(self.bits[self.hp], 25)

    def test_repair_refuses_untouched_and_zero_hp_boats_and_uses_latest_quote(self):
        self.bits[self.hp] = 0  # legacy uninitialized, not a damaged boat
        self.ask_repair()
        self.dialog.assert_not_called()
        store_boat_hp(self.session.varps, 2, 0, 25)
        self.ask_repair()
        self.dialog.assert_not_called()
        store_boat_hp(self.session.varps, 2, 24, 25)
        stale = self.confirm()
        self.dialog.reset_mock()
        current = self.confirm()
        stale(1)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        current(1)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 950))

    def test_repair_reply_after_respawn_requires_fresh_quote(self):
        self.ask_repair()
        self.manager.spawn_generation += 1
        (opcode, _), payload = resume_pause_button(219 << 16 | 1, 1)
        self.inputs._handle_client_packet(self.session, opcode, payload)
        self.assertIsNone(self.session.pending_chat)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        self.assertEqual(self.bits[self.hp], 10)
        self.ask_repair()
        self.inputs._handle_client_packet(self.session, opcode, payload)
        self.inputs._handle_client_packet(self.session, opcode, payload)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 250))
        self.assertEqual(self.bits[self.hp], 25)
        self.fade.reset_mock()
        clear_route(self.session)
        for _ in range(3):
            process_queues(self.session)
        self.fade.assert_any_call(self.session, *run_client_script(948, 0, 0, 0, 255, 15), "CS2_948_FADE_OVERLAY")
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 250))

    def test_repair_rechecks_live_npc_and_changed_health(self):
        confirm = self.confirm()
        self.manager.cur_x += 6
        confirm(1)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        self.manager.cur_x -= 6
        self.dialog.reset_mock()
        confirm = self.confirm()
        self.bits[self.hp] = 11
        confirm(1)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 1000))
        self.assertEqual(self.bits[self.hp], 11)

    def test_repair_prefers_inventory_and_keeps_coin_metadata(self):
        from engine.game.item import item_stack
        self.inventory[0] = item_stack(shop.OBJ_COINS, 1000, {"fixture": 1})
        bank = get_inv(self.session, INV_BANK)
        bank[0] = (shop.OBJ_COINS, 1000)
        self.confirm()(1)
        self.assertEqual(self.inventory[0], (shop.OBJ_COINS, 250))
        self.assertEqual(self.inventory[0].meta, {"fixture": 1})
        self.assertEqual(bank[0], (shop.OBJ_COINS, 1000))

    def test_repair_requires_active_owned_selection_before_dialog(self):
        self.bits[self.owned] = 0
        self.ask_repair()
        self.bits[self.owned] = 1
        self.session._shipyard_active = False
        self.ask_repair()
        self.dialog.assert_not_called()
        self.fitted.assert_not_called()


if __name__ == "__main__":
    unittest.main()
