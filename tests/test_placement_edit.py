"""Synthetic facility edits exercise the delayed mutation boundary."""
from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from engine.events.event_bus import EventBus
from engine.packet_handler_registry import PacketHandlerRegistry
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from engine.game.player_queue import delay, process_queues
from api.instances.instance_region import InstanceRegion
from api.sailing.facility_definitions import SailingFacilityDefinition, SailingHotspotDefinition
from api.stats.stats import STAT_CONSTRUCTION, STAT_SAILING, xp_for_level
from content.skills.sailing import sailing_shipyard as shop
from api.sailing.sailing_state import boat_slot_varbit, hotspot_varbit, _SLOT_OWNED
from engine.game.inv import INV_INVENTORY, INV_WORN, get_inv


class PlacementEditTests(unittest.TestCase):
    def setUp(self):
        self.bus = EventBus()
        dialogs.register_dialog_packets(self.bus, PacketHandlerRegistry())
        self.model = SimpleNamespace(key="skiff", subscene_base=(100, 200), stats={})
        hotspot = SailingHotspotDefinition(0, 123, 103, 201, 1, 1, 0, 1, 199, (200, 201))
        self.region = InstanceRegion(0, 0, 6400, 64, 0, 0, 0, 8, 8)
        self.key = hotspot_varbit(2, 0)
        self.values = {boat_slot_varbit(2, _SLOT_OWNED): 1, self.key: 1}
        self.session = SimpleNamespace(username="Fixture", invs={}, _shipyard_active=True,
            _shipyard_boat_type=self.model, _shipyard_boat_slot=2, _shipyard_region=self.region,
            cur_x=6403, cur_z=66, cur_level=1, player_info_state=Mock(), ui=InterfaceState(),
            stats={STAT_SAILING: [30, xp_for_level(30)*100], STAT_CONSTRUCTION: [30, xp_for_level(30)*100]},
            varps=SimpleNamespace(get_varbit=lambda key: self.values.get(key, 0),
                                 set_varbit=self.values.__setitem__, set_varp=Mock()))
        self.old = SailingFacilityDefinition(200, (124,), (), 1, 1, "Old fixture", 0)
        self.new = SailingFacilityDefinition(201, (125,), ((100, 3),), 20, 20, "New fixture", 0)
        repo = Mock()
        repo.hotspots_for.return_value = (hotspot,)
        repo.get_hotspot.side_effect = lambda _, index: hotspot if index == 0 else None
        repo.get_facility_by_dbrow.return_value = (self.new, 1)
        repo.build_limit_refusal.return_value = None
        repo.get_facility.side_effect = lambda _, hotspot, option: (self.old, self.new)[option]
        self.server = SimpleNamespace(sailing_content=SimpleNamespace(
            facilities=repo, boats={1: SimpleNamespace(row_id=9998)},
            workbench=SimpleNamespace(hammers={29775}, saws={24880})))
        worn = get_inv(self.session, INV_WORN)
        worn[3], worn[5] = (24880, 1), (29775, 1)
        self.backpack = get_inv(self.session, INV_INVENTORY)
        self.backpack[0] = (100, 3)
        stack = self.enterContext(ExitStack())
        for name in ("_flush_varps", "set_sidepanel_events", "inv_send", "mes", "run_client_script"):
            stack.enter_context(patch.object(shop, name))
        self.queue = stack.enter_context(patch.object(shop, "queue_action"))
        self.cargo = stack.enter_context(patch.object(shop, "_fit_cargo_after_facility_change", return_value=True))
        self.collision = stack.enter_context(patch("api.sailing.boat_scene.toggle_facility_collision"))
        self.zones = stack.enter_context(patch("api.sailing.boat_scene.send_we_zone_block"))
        stack.enter_context(patch("api.player_output.ui_api.run_client_script"))
        stack.enter_context(patch("api.player_output.output._synth_sound"))

        stack.enter_context(patch("api.player_output.ui_api._send_now"))
        edit = shop._capture_facility_edit(self.session, self.model, 2, 0, self.server)
        shop._open_customisation(self.session, self.server, edit)

    def queue_build(self):
        shop._handle_facility_build_trigger(self.session, 201, self.server)
        self.queue.assert_called_once()
        return self.queue.call_args.args[2]

    def test_valid_edit_consumes_materials_once_and_places_on_selected_slot(self):
        commit = self.queue_build()
        commit(self.session)
        self.assertIsNone(self.backpack[0])
        self.assertEqual(self.values[self.key], 2)
        self.assertEqual(self.collision.call_count, 2)
        self.zones.assert_called_once()
        commit(self.session)
        self.zones.assert_called_once()

    def test_changed_floor_aborts_delayed_build_and_releases_busy(self):
        commit = self.queue_build()
        self.session.cur_level = 0
        commit(self.session)
        self.assertEqual(self.values[shop.VB_BUSY], 0)
        self.assertEqual(self.values[self.key], 1)
        self.assertEqual(self.backpack[0], (100, 3))
        self.cargo.assert_not_called()
        self.collision.assert_not_called()
        self.zones.assert_not_called()

    def test_changed_floor_aborts_delayed_removal(self):
        self.modify()
        process_queues(self.session)
        self.choose(1)
        self.choose(1)
        self.session.cur_level = 0
        self.queue.call_args.args[2](self.session)
        self.assertEqual(self.values[shop.VB_BUSY], 0)
        self.assertEqual(self.values[self.key], 1)
        self.cargo.assert_not_called()
        self.collision.assert_not_called()
        self.zones.assert_not_called()

    def test_stale_context_and_value_preserve_inventory_and_placement(self):
        commit = self.queue_build()
        changes = (("_shipyard_active", False), ("_shipyard_boat_slot", 1),
                   ("_shipyard_boat_type", SimpleNamespace(**vars(self.model))),
                   ("_shipyard_region", SimpleNamespace(**vars(self.region))))
        for field, replacement in changes:
            with self.subTest(field=field):
                old = getattr(self.session, field)
                setattr(self.session, field, replacement)
                commit(self.session)
                setattr(self.session, field, old)
        self.values[boat_slot_varbit(2, _SLOT_OWNED)] = 0
        commit(self.session)
        self.values[boat_slot_varbit(2, _SLOT_OWNED)] = 1
        self.values[self.key] = 0
        commit(self.session)
        self.assertEqual(self.values[self.key], 0)
        self.assertEqual(self.backpack[0], (100, 3))
        self.cargo.assert_not_called()
        self.collision.assert_not_called()
        self.zones.assert_not_called()

    def test_requirements_checked_before_queue_and_at_commit(self):
        self.session.stats[STAT_CONSTRUCTION] = [19, xp_for_level(19)*100]
        shop._handle_facility_build_trigger(self.session, 201, self.server)
        self.queue.assert_not_called()
        self.session.stats[STAT_CONSTRUCTION] = [20, xp_for_level(20)*100]
        commit = self.queue_build()
        self.session.stats[STAT_SAILING] = [19, xp_for_level(19)*100]
        commit(self.session)
        self.assertEqual(self.values[self.key], 1)
        self.assertEqual(self.backpack[0], (100, 3))
        self.cargo.assert_not_called()
        self.zones.assert_not_called()

    def test_changed_materials_or_option_do_not_commit(self):
        commit = self.queue_build()
        self.backpack[0] = (100, 2)
        commit(self.session)
        self.assertEqual(self.backpack[0], (100, 2))
        self.backpack[0] = (100, 3)
        self.server.sailing_content.facilities.get_facility.side_effect = None
        self.server.sailing_content.facilities.get_facility.return_value = self.old
        commit(self.session)
        self.assertEqual(self.backpack[0], (100, 3))
        self.assertEqual(self.values[self.key], 1)
        self.cargo.assert_not_called()
        self.zones.assert_not_called()

    def test_invalid_hotspot_and_unowned_slot_never_queue(self):
        self.server.sailing_content.facilities.get_hotspot.return_value = None
        self.server.sailing_content.facilities.get_hotspot.side_effect = None
        shop._handle_facility_build_trigger(self.session, 201, self.server)
        self.server.sailing_content.facilities.get_hotspot.return_value = Mock()
        self.values[boat_slot_varbit(2, _SLOT_OWNED)] = 0
        shop._handle_facility_build_trigger(self.session, 201, self.server)
        self.queue.assert_not_called()
        self.server.sailing_content.facilities.get_facility_by_dbrow.assert_not_called()

    def modify(self):
        ui_api.close_modals(self.session)
        self.session.varps.flush_changed = lambda: ()
        self.session.packet_writer = Mock()
        self.session.writer = Mock()
        shop._handle_facility_op5(self.session, {"id": self.old.loc_id, "x": 6403, "z": 65}, self.server)
        self.assertTrue(self.session.ui.contains_modal(219))

    def choose(self, pick):
        dialogs.handle_resume_pausebutton(self.bus, self.session, (219, 1, pick), {})

    def test_replace_transfers_busy_to_the_panel_until_close(self):
        self.modify()
        process_queues(self.session)
        self.choose(2)
        self.assertEqual(self.session.open_modal_ifaces, [939])
        self.assertEqual(self.values[shop.VB_BUSY], 1)
        ui_api.clear_chat_dialog(self.session)
        self.assertEqual(self.values[shop.VB_BUSY], 1)
        ui_api.close_modals(self.session)
        self.assertEqual(self.values[shop.VB_BUSY], 0)

    def test_modify_busy_ends_with_its_menu(self):
        for reason in ("early", "replacement", "delay", "decline", "no"):
            with self.subTest(reason=reason):
                self.modify()
                if reason == "early":
                    self.choose(3)
                elif reason == "replacement":
                    dialogs.mesbox(self.session, "Replacement", None)
                process_queues(self.session)
                if reason not in ("early", "replacement"):
                    self.assertEqual(self.values[shop.VB_BUSY], 1)
                    if reason == "delay":
                        delay(self.session, 2)
                        self.choose(2)
                        delay(self.session, 0)
                    elif reason == "no":
                        self.choose(1)
                        self.assertEqual(self.values[shop.VB_BUSY], 1)
                        self.choose(2)
                    else:
                        self.choose(3)
                self.assertFalse(self.session.ui.contains_modal(219))
                self.assertEqual(self.values.get(shop.VB_BUSY, 0), 0)
                ui_api.clear_chat_dialog(self.session)
                self.queue.assert_not_called()

    def test_stale_dialog_and_queued_removal_cannot_remove_new_placement(self):
        self.modify()
        process_queues(self.session)
        self.choose(1)
        self.values[self.key] = 2
        self.choose(1)
        self.queue.assert_not_called()
        self.values[self.key] = 1
        self.modify()
        self.choose(1)
        self.choose(1)
        self.queue.assert_called_once()
        self.assertEqual(self.values[shop.VB_BUSY], 1)
        self.values[self.key] = 2
        self.queue.call_args.args[2](self.session)
        self.assertEqual(self.values[shop.VB_BUSY], 0)
        self.assertEqual(self.values[self.key], 2)
        self.cargo.assert_not_called()
        self.collision.assert_not_called()
        self.zones.assert_not_called()

    def test_already_fitted_option_does_not_consume_materials(self):
        self.values[self.key] = 2
        with patch("api.player_output.ui_api.mes"):
            shop._handle_facility_build_trigger(self.session, 201, self.server)
        self.queue.assert_not_called()
        self.assertEqual(self.backpack[0], (100, 3))
        self.zones.assert_not_called()

    def test_unlock_is_rechecked_at_delayed_commit(self):
        from dataclasses import replace
        self.new = replace(self.new, required_unlocks=(999,))
        repo = self.server.sailing_content.facilities
        repo.get_facility_by_dbrow.return_value = (self.new, 1)
        shop._handle_facility_build_trigger(self.session, 201, self.server)
        self.queue.assert_not_called()
        self.values[999] = 1
        commit = self.queue_build()
        self.values[999] = 0
        commit(self.session)
        self.assertEqual(self.backpack[0], (100, 3))
        self.assertEqual(self.values[self.key], 1)
        self.collision.assert_not_called()
        self.zones.assert_not_called()

    def test_repeated_material_rows_are_counted_together(self):
        from dataclasses import replace
        self.new = replace(self.new, materials=((100, 2), (100, 2)))
        self.server.sailing_content.facilities.get_facility_by_dbrow.return_value = (self.new, 1)
        shop._handle_facility_build_trigger(self.session, 201, self.server)
        self.queue.assert_not_called()
        self.assertEqual(self.backpack[0], (100, 3))
        self.backpack[0] = (100, 4)
        commit = self.queue_build()
        commit(self.session)
        self.assertIsNone(self.backpack[0])
        self.assertEqual(self.values[self.key], 2)
